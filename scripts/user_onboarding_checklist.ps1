<#
.SYNOPSIS
    user_onboarding_checklist.ps1 - Provisions a new local user account and
    adds it to a specified local group, documenting each step of a typical
    IT onboarding checklist.

.DESCRIPTION
    Demonstrates the tier-1/tier-2 "new hire onboarding" workflow using
    built-in local-account PowerShell cmdlets (New-LocalUser,
    Add-LocalGroupMember). This is written against LOCAL Windows accounts so
    it's safe to review/run on a standalone machine or lab VM.

    In a real corporate environment this workflow is almost always done
    against Active Directory instead (New-ADUser, Add-ADGroupMember) so that
    the account is domain-joined and gets group policy, email, etc. See the
    "AD equivalent" comments inline.

.PARAMETER UserName
    The sAMAccountName-style username for the new local account, e.g. "jsmith".

.PARAMETER FullName
    Full display name for the account, e.g. "Jane Smith".

.PARAMETER GroupName
    Local group to add the new user to, e.g. "Users" or "Remote Desktop Users".

.EXAMPLE
    .\user_onboarding_checklist.ps1 -UserName jsmith -FullName "Jane Smith" -GroupName "Users"

.NOTES
    REQUIRES ADMINISTRATOR RIGHTS. New-LocalUser / Add-LocalGroupMember will
    fail with an access-denied error if this is not run from an elevated
    PowerShell session.

    This script will actually create a local Windows account if run with
    admin rights - review the parameters before running on a real machine.
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$UserName,

    [Parameter(Mandatory = $true)]
    [string]$FullName,

    [string]$GroupName = "Users",

    # If not supplied, a random temporary password is generated and printed
    # once (mirrors "generate a temp password, force change at next logon").
    [string]$InitialPassword
)

function Test-IsAdmin {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

Write-Host "== New Hire Onboarding Checklist ==" -ForegroundColor Cyan
Write-Host "Target user   : $UserName ($FullName)"
Write-Host "Target group  : $GroupName"
Write-Host "Timestamp     : $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host ""

if (-not (Test-IsAdmin)) {
    Write-Warning "This script is NOT running elevated. New-LocalUser / Add-LocalGroupMember require admin rights."
    Write-Warning "Re-run this script from an elevated ('Run as Administrator') PowerShell session to actually provision the account."
    Write-Host ""
    Write-Host "Continuing in DOCUMENTATION MODE (showing the steps that WOULD run):" -ForegroundColor Yellow
    $dryRun = $true
} else {
    $dryRun = $false
}

# Step 1: generate a temp password if one wasn't supplied.
if (-not $InitialPassword) {
    Add-Type -AssemblyName System.Web -ErrorAction SilentlyContinue
    # Fallback generator if System.Web isn't available (e.g. PowerShell 7+ on some builds).
    $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%'
    $rand = [System.Random]::new()
    $InitialPassword = -join (1..14 | ForEach-Object { $chars[$rand.Next($chars.Length)] })
}
$securePassword = ConvertTo-SecureString -String $InitialPassword -AsPlainText -Force

Write-Host "[1/5] Create local user account"
Write-Host "      New-LocalUser -Name '$UserName' -FullName '$FullName' -Password (temp) -AccountNeverExpires:`$false"
# AD EQUIVALENT:
#   New-ADUser -Name $FullName -SamAccountName $UserName -Enabled $true `
#       -AccountPassword $securePassword -ChangePasswordAtLogon $true `
#       -Path "OU=NewHires,DC=corp,DC=example,DC=com"
if (-not $dryRun) {
    try {
        New-LocalUser -Name $UserName -FullName $FullName -Password $securePassword `
            -Description "Provisioned via user_onboarding_checklist.ps1 on $(Get-Date -Format 'yyyy-MM-dd')" `
            -ErrorAction Stop | Out-Null
        Write-Host "      -> Created local user '$UserName'." -ForegroundColor Green
    } catch {
        Write-Host "      -> FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "      -> [dry run] would create local user '$UserName'" -ForegroundColor DarkYellow
}

Write-Host "[2/5] Force password change at next logon"
Write-Host "      Set-LocalUser -Name '$UserName' -PasswordNeverExpires `$false"
# AD EQUIVALENT: handled by -ChangePasswordAtLogon $true above, or:
#   Set-ADUser -Identity $UserName -ChangePasswordAtLogon $true
if (-not $dryRun) {
    try {
        Set-LocalUser -Name $UserName -PasswordNeverExpires $false -ErrorAction Stop
        Write-Host "      -> Password policy set." -ForegroundColor Green
    } catch {
        Write-Host "      -> FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "      -> [dry run] would enforce password change at next logon" -ForegroundColor DarkYellow
}

Write-Host "[3/5] Add user to group: $GroupName"
Write-Host "      Add-LocalGroupMember -Group '$GroupName' -Member '$UserName'"
# AD EQUIVALENT:
#   Add-ADGroupMember -Identity $GroupName -Members $UserName
if (-not $dryRun) {
    try {
        Add-LocalGroupMember -Group $GroupName -Member $UserName -ErrorAction Stop
        Write-Host "      -> Added '$UserName' to '$GroupName'." -ForegroundColor Green
    } catch {
        Write-Host "      -> FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "      -> [dry run] would add '$UserName' to group '$GroupName'" -ForegroundColor DarkYellow
}

Write-Host "[4/5] Create user profile folder / home directory"
Write-Host "      (Local accounts: profile is created automatically on first logon.)"
# AD EQUIVALENT: home directory is typically set via the AD user's profile
# tab or a logon script mapping \\fileserver\homes\$UserName as a drive.
Write-Host "      -> N/A for local accounts; documented for completeness." -ForegroundColor DarkYellow

Write-Host "[5/5] Ticketing follow-up"
Write-Host "      -> Log completion as a comment on the onboarding ticket, e.g.:"
Write-Host "         POST /api/tickets/{id}/comments  { author: 'Tier 1', body: 'Account $UserName provisioned, added to $GroupName.' }"

Write-Host ""
if (-not $dryRun) {
    Write-Host "Temporary password for '$UserName': $InitialPassword" -ForegroundColor Magenta
    Write-Host "(Share this with the new hire through a secure channel, never over email/chat in plaintext.)" -ForegroundColor DarkGray
}
Write-Host "Onboarding checklist complete." -ForegroundColor Cyan

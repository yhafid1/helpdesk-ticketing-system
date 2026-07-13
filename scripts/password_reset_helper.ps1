<#
.SYNOPSIS
    password_reset_helper.ps1 - Demonstrates a tier-1 password reset flow
    for a local Windows account, with clear notes on the Active Directory
    equivalent.

.DESCRIPTION
    "Reset my password" / "I'm locked out" is one of the single most common
    helpdesk ticket categories (see the seeded tickets in this project).
    This script demonstrates that workflow end-to-end against a LOCAL
    Windows user account using Set-LocalUser, and documents exactly how the
    same flow maps to Active Directory using Set-ADAccountPassword +
    Unlock-ADAccount, which is what you'd actually use in a domain
    environment.

    LOCAL ACCOUNT DEMO (what this script actually runs):
      - Set-LocalUser -Password         : sets a new password
      - Unlock-LocalAccount equivalent  : local accounts don't lock the same
        way AD does; we clear it by ensuring the account is enabled via
        Enable-LocalUser.

    REAL AD ENVIRONMENT (documented, not executed here):
      - Set-ADAccountPassword -Identity $UserName -NewPassword $securePassword -Reset
      - Unlock-ADAccount -Identity $UserName
      - Set-ADUser -Identity $UserName -ChangePasswordAtLogon $true

.PARAMETER UserName
    The local username whose password should be reset.

.PARAMETER NewPassword
    Optional. If omitted, a random temporary password is generated.

.EXAMPLE
    .\password_reset_helper.ps1 -UserName jsmith

.NOTES
    REQUIRES ADMINISTRATOR RIGHTS to actually change a password. Without
    elevation, this script runs in documentation/dry-run mode and only
    prints the commands that would be executed.
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$UserName,

    [string]$NewPassword
)

function Test-IsAdmin {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

Write-Host "== Password Reset Helper ==" -ForegroundColor Cyan
Write-Host "Target user: $UserName"
Write-Host "Timestamp:   $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host ""
Write-Host "This is a LOCAL ACCOUNT DEMO. See script header comments for the" -ForegroundColor DarkGray
Write-Host "Active Directory equivalent (Set-ADAccountPassword / Unlock-ADAccount)." -ForegroundColor DarkGray
Write-Host ""

if (-not $NewPassword) {
    $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%'
    $rand = [System.Random]::new()
    $NewPassword = -join (1..14 | ForEach-Object { $chars[$rand.Next($chars.Length)] })
}
$securePassword = ConvertTo-SecureString -String $NewPassword -AsPlainText -Force

$dryRun = -not (Test-IsAdmin)
if ($dryRun) {
    Write-Warning "Not running elevated - showing DOCUMENTATION MODE only (no changes will be made)."
}

$localUser = Get-LocalUser -Name $UserName -ErrorAction SilentlyContinue

Write-Host "[1/4] Locate local account"
if ($localUser) {
    Write-Host "      Found local user '$UserName' (Enabled: $($localUser.Enabled))" -ForegroundColor Green
} else {
    Write-Host "      No local account named '$UserName' exists on this machine." -ForegroundColor Yellow
    Write-Host "      (Continuing to demonstrate the commands that would run against a real account.)"
}
# AD EQUIVALENT: Get-ADUser -Identity $UserName -Properties LockedOut

Write-Host "[2/4] Reset password"
Write-Host "      Set-LocalUser -Name '$UserName' -Password (new temp password)"
# AD EQUIVALENT:
#   Set-ADAccountPassword -Identity $UserName -Reset -NewPassword $securePassword
#   Set-ADUser -Identity $UserName -ChangePasswordAtLogon $true
if (-not $dryRun -and $localUser) {
    try {
        Set-LocalUser -Name $UserName -Password $securePassword -ErrorAction Stop
        Write-Host "      -> Password reset for '$UserName'." -ForegroundColor Green
    } catch {
        Write-Host "      -> FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "      -> [dry run / account not found] no change made" -ForegroundColor DarkYellow
}

Write-Host "[3/4] Unlock / re-enable account"
Write-Host "      Enable-LocalUser -Name '$UserName'"
# AD EQUIVALENT: Unlock-ADAccount -Identity $UserName
if (-not $dryRun -and $localUser) {
    try {
        Enable-LocalUser -Name $UserName -ErrorAction Stop
        Write-Host "      -> Account enabled/unlocked." -ForegroundColor Green
    } catch {
        Write-Host "      -> FAILED: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "      -> [dry run / account not found] no change made" -ForegroundColor DarkYellow
}

Write-Host "[4/4] Ticketing follow-up"
Write-Host "      -> Log the reset as a ticket comment, e.g.:"
Write-Host "         POST /api/tickets/{id}/comments  { author: 'Tier 1', body: 'Password reset for $UserName, user notified via phone.' }"
Write-Host "      -> PATCH /api/tickets/{id}  { status: 'resolved' }"

Write-Host ""
if (-not $dryRun -and $localUser) {
    Write-Host "New temporary password for '$UserName': $NewPassword" -ForegroundColor Magenta
    Write-Host "(Verify caller identity via your org's standard verification steps before sharing this.)" -ForegroundColor DarkGray
}
Write-Host "Password reset workflow complete." -ForegroundColor Cyan

<#
.SYNOPSIS
    printer_queue_diagnostics.ps1 - Lists printers and print jobs, flags
    stuck/error jobs, and optionally clears them.

.DESCRIPTION
    Printer issues are one of the most common tier-1 helpdesk tickets
    ("my document won't print", "the queue is stuck"). This script uses the
    built-in PrintManagement module (Get-Printer, Get-PrintJob) to:
      1. List all printers and their status
      2. List jobs in each queue and flag anything stuck in an error state
      3. Optionally clear stuck jobs (with -ClearStuckJobs, off by default)

.PARAMETER PrinterName
    Optional: limit the check to a single printer by name. Defaults to all
    printers on the system.

.PARAMETER ClearStuckJobs
    Switch. If set, actually removes jobs that are flagged as stuck/error.
    Without this switch the script only reports what it finds (safe default).

.EXAMPLE
    .\printer_queue_diagnostics.ps1
    .\printer_queue_diagnostics.ps1 -PrinterName "HP LaserJet 3rd Floor"
    .\printer_queue_diagnostics.ps1 -ClearStuckJobs

.NOTES
    Reading printer/job status does not require admin rights. Clearing jobs
    (-ClearStuckJobs) may require admin rights depending on printer
    permissions and local policy.
#>

param(
    [string]$PrinterName,
    [switch]$ClearStuckJobs
)

# Statuses that indicate a job is stuck and likely needs manual intervention.
$STUCK_STATUSES = @("Error", "PaperOut", "PaperJam", "Offline", "UserIntervention", "Blocked")

Write-Host "== Printer Queue Diagnostics ==" -ForegroundColor Cyan
Write-Host "Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host ""

if (-not (Get-Command Get-Printer -ErrorAction SilentlyContinue)) {
    Write-Warning "The PrintManagement module (Get-Printer/Get-PrintJob) is not available on this system."
    Write-Warning "This module ships with Windows but may need 'Add-WindowsFeature Print-Server' on Server SKUs,"
    Write-Warning "or may simply be absent from this sandbox/CI environment. Exiting gracefully."
    exit 0
}

try {
    $printers = if ($PrinterName) {
        Get-Printer -Name $PrinterName -ErrorAction Stop
    } else {
        Get-Printer -ErrorAction Stop
    }
} catch {
    Write-Host "ERROR: could not enumerate printers: $($_.Exception.Message)" -ForegroundColor Red
    exit 2
}

if (-not $printers) {
    Write-Host "No printers found on this system." -ForegroundColor Yellow
    exit 0
}

$totalStuck = 0

foreach ($printer in $printers) {
    Write-Host "-- Printer: $($printer.Name) --" -ForegroundColor White
    Write-Host "   Driver: $($printer.DriverName)   PortName: $($printer.PortName)   Status: $($printer.PrinterStatus)"

    $jobs = Get-PrintJob -PrinterName $printer.Name -ErrorAction SilentlyContinue

    if (-not $jobs) {
        Write-Host "   Queue is empty." -ForegroundColor Green
        Write-Host ""
        continue
    }

    foreach ($job in $jobs) {
        $isStuck = $false
        foreach ($status in $STUCK_STATUSES) {
            if ($job.JobStatus -match $status) { $isStuck = $true; break }
        }

        $line = "   Job #{0}: '{1}' submitted by {2}, status={3}, pages={4}" -f `
            $job.Id, $job.DocumentName, $job.UserName, $job.JobStatus, $job.TotalPages

        if ($isStuck) {
            Write-Host "$line  <-- FLAGGED (stuck/error)" -ForegroundColor Red
            $totalStuck++

            if ($ClearStuckJobs) {
                try {
                    Remove-PrintJob -PrinterName $printer.Name -ID $job.Id -ErrorAction Stop
                    Write-Host "     -> Cleared job #$($job.Id)." -ForegroundColor Green
                } catch {
                    Write-Host "     -> Failed to clear job #$($job.Id): $($_.Exception.Message)" -ForegroundColor Red
                }
            }
        } else {
            Write-Host $line
        }
    }
    Write-Host ""
}

Write-Host "== Summary ==" -ForegroundColor Cyan
Write-Host "Stuck/error jobs found: $totalStuck"

if ($totalStuck -gt 0 -and -not $ClearStuckJobs) {
    Write-Host "Re-run with -ClearStuckJobs to clear these jobs from their queues." -ForegroundColor Yellow
    exit 1
}

exit 0

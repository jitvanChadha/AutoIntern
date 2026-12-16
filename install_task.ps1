# Creates (or replaces) a Windows scheduled task that runs the internship refresh.
#   powershell -ExecutionPolicy Bypass -File install_task.ps1            -> every 3 hours, starting 09:00
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -EveryHours 24  -> once a day
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -Time 20:30
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -Remove    -> delete the task
param([string]$Time = "09:00", [int]$EveryHours = 3, [switch]$Remove)

$name = "Internship Refresh"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    return
}
# pythonw.exe runs with no console window, so no stray Ctrl+C can stop the run; output goes to logs\refresh.log
$pyw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pyw) { throw "pythonw.exe not found. Install Python 3.11+ from python.org and tick 'Add python.exe to PATH'." }
$script = Join-Path $PSScriptRoot "scheduled_run.pyw"
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
if ($EveryHours -lt 24) {
    # repeat through the day: 09:00, 12:00, 15:00 ... (closed listings are re-checked only on the first run each day)
    $trigger.Repetition = (New-ScheduledTaskTrigger -Once -At $Time -RepetitionInterval (New-TimeSpan -Hours $EveryHours) `
        -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
}
# StartWhenAvailable: if the laptop was off at 9, run as soon as it's back on
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime

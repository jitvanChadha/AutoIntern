# Creates (or replaces) two Windows scheduled tasks: the internship refresh, and the dashboard at login.
#   powershell -ExecutionPolicy Bypass -File install_task.ps1            -> every 3 hours, starting 09:00
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -EveryHours 24  -> once a day
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -Time 20:30
#   powershell -ExecutionPolicy Bypass -File install_task.ps1 -Remove    -> delete both tasks
# Approved recruiter emails go out daily at -MailAt in -MailZone (default 09:00 India Standard Time).
param([string]$Time = "09:00", [int]$EveryHours = 3, [string]$MailAt = "09:00", [string]$MailZone = "India Standard Time", [switch]$Remove)

$name = "Internship Refresh"
$dash = "AutoIntern Dashboard"
$mail = "AutoIntern Mail"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Unregister-ScheduledTask -TaskName $dash -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $mail -Confirm:$false -ErrorAction SilentlyContinue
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
# StartWhenAvailable: if the laptop was off at 9, run as soon as it's back on. Battery: run unplugged too.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null

# The dashboard: started at login and kept running by dashboard_service.pyw (it restarts it if it stops)
$svc = Join-Path $PSScriptRoot "dashboard_service.pyw"
$dashAction = New-ScheduledTaskAction -Execute $pyw -Argument "`"$svc`"" -WorkingDirectory $PSScriptRoot
$dashSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $dash -Action $dashAction -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME) `
    -Settings $dashSettings -Force | Out-Null
Start-ScheduledTask -TaskName $dash

# Approved recruiter emails: once a day at $MailAt in $MailZone, converted to this computer's clock
$zone = [TimeZoneInfo]::FindSystemTimeZoneById($MailZone)
$there = [datetime]::ParseExact($MailAt, "HH:mm", $null)
$local = [TimeZoneInfo]::ConvertTime([datetime]::SpecifyKind($there, "Unspecified"), $zone, [TimeZoneInfo]::Local)
$mailAction = New-ScheduledTaskAction -Execute $pyw -Argument "`"$(Join-Path $PSScriptRoot 'scheduled_mail.pyw')`"" -WorkingDirectory $PSScriptRoot
$mailSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName $mail -Action $mailAction -Trigger (New-ScheduledTaskTrigger -Daily -At $local) `
    -Settings $mailSettings -Force | Out-Null
Get-ScheduledTask -TaskName $name, $dash, $mail | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime

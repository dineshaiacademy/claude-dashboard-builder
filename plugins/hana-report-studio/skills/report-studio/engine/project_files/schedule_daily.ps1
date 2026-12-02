<#
  Registers a Windows Task Scheduler job that refreshes this report every day.
  Usage:  powershell -ExecutionPolicy Bypass -File schedule_daily.ps1 -Time 06:30 [-TaskName "HRS Executive Sales"] [-Remove]
  - Runs as the current user (no password stored). Runs missed jobs as soon as the PC is available.
  - Retries 3 times, 10 minutes apart, if HANA is unreachable.
#>
param(
  [string]$Time = "06:30",
  [string]$TaskName = "",
  [switch]$Remove
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $TaskName) { $TaskName = "HANA Report Studio - " + (Split-Path $here -Leaf) }
if ($Remove) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false; Write-Host "Removed '$TaskName'"; exit 0 }
$action   = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$here\refresh.cmd`"" -WorkingDirectory $here
$trigger  = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) `
            -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
  -Description "Refreshes $here\report.yaml (HANA -> Excel -> HTML dashboard)" -Force | Out-Null
Write-Host "Scheduled '$TaskName' daily at $Time."
Write-Host "Run now:  Start-ScheduledTask -TaskName '$TaskName'     Logs: $here\logs\refresh.log"

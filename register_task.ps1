# 숨결담 홈페이지 자동 게시: 매시간 pythonw sync.py --log 실행 (한 번만 실행하면 됨)
$name = "숨결담 홈페이지 자동 게시"
$action = New-ScheduledTaskAction -Execute "C:\Users\mix10\AppData\Local\Programs\Python\Python311\pythonw.exe" -Argument "sync.py --log" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddHours(7) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Description "네이버 블로그 새 글을 홈페이지에 반영 (sync.py)" -Force | Out-Null
Start-ScheduledTask -TaskName $name; Start-Sleep 20
Get-ScheduledTaskInfo -TaskName $name | Select-Object LastRunTime, LastTaskResult, NextRunTime
Get-Content (Join-Path $PSScriptRoot "sync.log") -Encoding UTF8 -Tail 4

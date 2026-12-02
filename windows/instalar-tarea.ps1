# Arranca el nodo de Forjarr al iniciar sesión, oculto (sin ventana). Ejecutar una vez.
$raiz = Split-Path -Parent $PSScriptRoot
$py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python.exe).Source }
$accion = New-ScheduledTaskAction -Execute $py -Argument "-m forjarr node" -WorkingDirectory $raiz
$disparo = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "Forjarr nodo" -Action $accion -Trigger $disparo -Settings $ajustes -Force | Out-Null
Start-ScheduledTask -TaskName "Forjarr nodo"
Write-Host "Listo: el nodo arranca solo al iniciar sesion. Registro en %APPDATA%\Forjarr"

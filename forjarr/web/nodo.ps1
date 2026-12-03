# Forjarr: instalador del nodo para Windows.
#   irm http://TU-SERVIDOR:8108/nodo.ps1 | iex
# Instala lo que falte (Python y ffmpeg con winget), descarga Forjarr, lo deja arrancando solo al iniciar sesión
# y el nodo aparece en la pestaña Nodos del servidor esperando a que lo aceptes.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Servidor = '__SERVIDOR__'                      # lo rellena el servidor al servir este archivo
if ($Servidor -like '__*') { $Servidor = '' }   # descargado de GitHub: el nodo busca el servidor en la red
$Servidores = '__SERVIDORES__'                  # todas las direcciones del servidor (casa, Tailscale, WireGuard, pública)
if ($Servidores -like '__*') { $Servidores = '' }
$Invita = '__INVITA__'                          # invitación de un solo uso (nodos de fuera de casa)
if ($Invita -like '__*') { $Invita = '' }
$Dir   = Join-Path $env:LOCALAPPDATA 'Forjarr'
$App   = Join-Path $Dir 'app'
$Tarea = 'Forjarr nodo'
$Log   = Join-Path $env:APPDATA 'Forjarr\forjarr.log'
$Zip   = '__ZIP__'                              # servido por el servidor: su propio código (mismo que él)
if ($env:FORJARR_ZIP) { $Zip = $env:FORJARR_ZIP }   # el nodo, al actualizarse solo, pide el de su servidor
if ($Zip -like '__*') { $Zip = 'https://github.com/nemesbak/forjarr/archive/refs/heads/main.zip' }

function Linea($t, $c = 'Gray') { Write-Host "  $t" -ForegroundColor $c }
function Paso($t) { Write-Host "  > $t" -ForegroundColor Cyan }
function Bien($t) { Write-Host "  ok  $t" -ForegroundColor Green }
function Mal($t)  { Write-Host "  !!  $t" -ForegroundColor Yellow }

function Recargar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Python-Real {
    # el «python» de la Microsoft Store es un acceso directo vacío: no cuenta
    foreach ($c in @(Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        if ($c.Source -notlike '*WindowsApps*') { return $c.Source }
    }
    $null
}

function Cabecera {
    Clear-Host
    Write-Host ''
    Write-Host '   FORJARR  ' -ForegroundColor Black -BackgroundColor DarkYellow -NoNewline
    Write-Host '  nodo para Windows' -ForegroundColor White
    Write-Host ''
    if ($Servidor) { Linea "Servidor: $Servidor" 'DarkGray' } else { Linea 'Servidor: se busca solo en tu red' 'DarkGray' }
    $t = Get-ScheduledTask -TaskName $Tarea -ErrorAction SilentlyContinue
    if (-not $t) { Linea 'Estado:   no instalado' 'DarkGray' }
    elseif ($t.State -eq 'Running') { Linea 'Estado:   instalado y en marcha' 'Green' }
    else { Linea "Estado:   instalado, parado ($($t.State))" 'Yellow' }
    Write-Host ''
}

function Parar-Nodo {
    # la tarea y cualquier nodo arrancado a mano, con sus ffmpeg: lo que estaban convirtiendo vuelve solo a la cola
    Get-ScheduledTask -TaskName $Tarea -ErrorAction SilentlyContinue | Stop-ScheduledTask -ErrorAction SilentlyContinue
    $nodos = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
               Where-Object { $_.CommandLine -match '-m\s+forjarr\s+node' })
    if (-not $nodos) { return }
    $ids = $nodos.ProcessId
    $hijos = @(Get-CimInstance Win32_Process | Where-Object { $ids -contains $_.ParentProcessId })
    Paso "Cerrando el nodo que estaba en marcha ($($nodos.Count) proceso(s), $($hijos.Count) trabajo(s))..."
    foreach ($p in $hijos + $nodos) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
}

function Instalar {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Mal 'Falta winget (App Installer de la Microsoft Store). Instálalo y vuelve a intentarlo.'; return
    }
    if (-not (Python-Real)) {
        Paso 'Instalando Python 3.12...'
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Null
        Recargar-Path
    }
    $py = Python-Real
    if (-not $py) { Mal 'No encuentro Python tras instalarlo. Cierra esta ventana y repite la línea.'; return }
    Bien "Python: $py"

    if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) {
        Paso 'Instalando ffmpeg...'
        winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements | Out-Null
        Recargar-Path
    }
    $ff = (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue).Source
    if (-not $ff) { Mal 'No encuentro ffmpeg tras instalarlo. Cierra esta ventana y repite la línea.'; return }
    Bien "ffmpeg: $ff"

    Paso 'Instalando psutil (para pausarse mientras juegas)...'
    & $py -m pip install --user --quiet --disable-pip-version-check psutil 2>$null | Out-Null

    Paso 'Descargando Forjarr...'
    $tmp = Join-Path $env:TEMP "forjarr-$(Get-Random).zip"
    Invoke-WebRequest $Zip -OutFile $tmp -UseBasicParsing
    $ext = Join-Path $env:TEMP "forjarr-$(Get-Random)"
    Expand-Archive $tmp $ext -Force
    Parar-Nodo
    if (Test-Path $App) { Remove-Item $App -Recurse -Force }
    New-Item -ItemType Directory -Force $Dir | Out-Null
    Move-Item (Get-ChildItem $ext -Directory | Select-Object -First 1).FullName $App
    Remove-Item $tmp, $ext -Recurse -Force -ErrorAction SilentlyContinue
    Bien "Forjarr en $App"

    if ($Servidor) { [Environment]::SetEnvironmentVariable('FORJARR_SERVER', $Servidor, 'User') }
    if ($Invita) { [Environment]::SetEnvironmentVariable('FORJARR_INVITA', $Invita, 'User') }
    if ($Servidores) { [Environment]::SetEnvironmentVariable('FORJARR_SERVERS', $Servidores, 'User') }
    if (-not [Environment]::GetEnvironmentVariable('FORJARR_NODE_NAME', 'User')) {   # al actualizar se respeta el que tenga
        [Environment]::SetEnvironmentVariable('FORJARR_NODE_NAME', $env:COMPUTERNAME, 'User')
    }

    Paso 'Creando el arranque automático...'
    $pyw = Join-Path (Split-Path $py) 'pythonw.exe'
    if (-not (Test-Path $pyw)) { $pyw = $py }
    $accion  = New-ScheduledTaskAction -Execute $pyw -Argument '-X utf8 -m forjarr node' -WorkingDirectory $App
    $disparo = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0 `
               -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $Tarea -Action $accion -Trigger $disparo -Settings $ajustes -Force | Out-Null
    Start-ScheduledTask -TaskName $Tarea
    Bien 'Nodo en marcha. Arrancará solo cada vez que inicies sesión.'
    Write-Host ''
    $web = if ($Servidor) { $Servidor } else { 'la web de Forjarr' }
    Linea "Ahora abre $web, ve a Nodos y pulsa Aceptar en «$env:COMPUTERNAME»." 'White'
}

function Ver-Estado {
    if (Test-Path $Log) { Get-Content $Log -Tail 15 | ForEach-Object { Linea $_ } }
    else { Linea 'Todavía no hay registro.' 'DarkGray' }
}

function Desinstalar {
    Get-ScheduledTask -TaskName $Tarea -ErrorAction SilentlyContinue | Stop-ScheduledTask -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $Tarea -Confirm:$false -ErrorAction SilentlyContinue
    if (Test-Path $App) { Remove-Item $App -Recurse -Force }
    [Environment]::SetEnvironmentVariable('FORJARR_SERVER', $null, 'User')
    [Environment]::SetEnvironmentVariable('FORJARR_INVITA', $null, 'User')
    [Environment]::SetEnvironmentVariable('FORJARR_SERVERS', $null, 'User')
    [Environment]::SetEnvironmentVariable('FORJARR_NODE_NAME', $null, 'User')
    Bien 'Nodo desinstalado. Python y ffmpeg se quedan por si los usas para otra cosa.'
}

# Sin menú: $env:FORJARR_ACCION='actualizar'; irm .../nodo.ps1 | iex
if ($env:FORJARR_ACCION -in 'actualizar', 'instalar', '1') {
    $env:FORJARR_ACCION = $null
    Cabecera; Instalar; return
}

while ($true) {
    Cabecera
    Linea '[1] Instalar o actualizar' 'White'
    Linea '[2] Ver el registro del nodo' 'White'
    Linea '[3] Parar o arrancar' 'White'
    Linea '[4] Desinstalar' 'White'
    Linea '[0] Salir' 'White'
    Write-Host ''
    $o = Read-Host '  Elige'
    Write-Host ''
    try {
        switch ($o) {
            '1' { Instalar }
            '2' { Ver-Estado }
            '3' {
                $t = Get-ScheduledTask -TaskName $Tarea -ErrorAction SilentlyContinue
                if (-not $t) { Mal 'No está instalado.' }
                elseif ($t.State -eq 'Running') { Stop-ScheduledTask -TaskName $Tarea; Bien 'Parado.' }
                else { Start-ScheduledTask -TaskName $Tarea; Bien 'Arrancado.' }
            }
            '4' { Desinstalar }
            '0' { return }
            default { continue }
        }
    } catch { Mal $_.Exception.Message }
    Write-Host ''
    Read-Host '  Pulsa Intro para volver al menú' | Out-Null
}

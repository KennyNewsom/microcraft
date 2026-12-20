param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory

try {
    $panelPort = 8787
    if ($env:MICROCRAFT_CONTROL_PORT) {
        if (-not [int]::TryParse($env:MICROCRAFT_CONTROL_PORT, [ref]$panelPort) -or $panelPort -lt 1 -or $panelPort -gt 65535) {
            throw 'MICROCRAFT_CONTROL_PORT must be between 1 and 65535.'
        }
    }
    $panelUrl = "http://127.0.0.1:$panelPort/"
    function Test-PanelReady {
        try {
            $state = Invoke-RestMethod -Uri ($panelUrl + 'api/state') -TimeoutSec 2
            return $state.max -eq 4 -and $null -ne $state.used
        } catch { return $false }
    }
    if (-not (Test-PanelReady)) {
        if ($CheckOnly) { throw "Panel is not ready at $panelUrl" }
        $bridge = @(Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" | Where-Object {
            $_.CommandLine -match 'host[/\\]server\.js'
        })
        if ($bridge.Count -eq 0) {
            . "$PSScriptRoot\select_board.ps1"
            $selectedBoard = Select-MicrocraftBoard
            if (!$selectedBoard) { exit 0 }
            Write-Host 'Starting the bridge. The micro:bit must be connected and waiting on its L screen.'
            $logDirectory = Join-Path $projectDirectory 'logs'
            New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
            $launcher = Join-Path $PSScriptRoot 'start_microcraft.ps1'
            Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -WorkingDirectory $projectDirectory -ArgumentList @(
                '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $launcher + '"'), '-SelectedBoard', $selectedBoard
            ) -RedirectStandardOutput (Join-Path $logDirectory 'panel-launch.log') -RedirectStandardError (Join-Path $logDirectory 'panel-launch-errors.log') | Out-Null
        }
        Write-Host 'Waiting for the control panel. The 10,000-packet startup check takes about 70 seconds.'
        $deadline = [DateTime]::UtcNow.AddSeconds(150)
        while (-not (Test-PanelReady)) {
            if ([DateTime]::UtcNow -ge $deadline) {
                throw 'The panel did not start. Check logs\panel-launch.log and logs\panel-launch-errors.log. If the board shows X instead of L, press its reset button and try again. No reflash is needed.'
            }
            Start-Sleep -Milliseconds 500
        }
    }
    Write-Host "Control panel ready: $panelUrl"
    if (-not $CheckOnly) { Start-Process $panelUrl }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

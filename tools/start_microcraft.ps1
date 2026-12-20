param([switch]$CheckOnly, [switch]$Benchmark, [string]$SelectedBoard)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory

try {
    . "$PSScriptRoot\select_board.ps1"
    if ($Benchmark) {
        $SelectedBoard = Select-MicrocraftBoard -Action 'benchmark'
        if (!$SelectedBoard) { exit 0 }
        Write-Host 'Stop the server and disconnect MakeCode before testing. The selected board will reset between speeds.'
        & python -u tools/benchmark_baud.py --board-id $SelectedBoard
        exit $LASTEXITCODE
    }
    $nodeCommand = Get-Command node.exe -ErrorAction Stop
    $settings = & $nodeCommand.Source host/network.js --launcher
    if ($LASTEXITCODE -ne 0) { throw 'Check microcraft.local.json and the network settings.' }
    $network = ConvertFrom-Json -InputObject $settings
    if ($network.playit) {
        $playitService = Get-Service -Name playitd -ErrorAction SilentlyContinue
        if (!$playitService) { throw 'Install the playitd Windows service or run the agent manually with npm.cmd run start:playit. See docs/playit.md.' }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $projectDirectory '.tools\viaproxy\plugins\MicrocraftIdentity.jar'))) {
        throw 'Run npm.cmd run setup:versions first.'
    }
    if ($CheckOnly) {
        Write-Host "Project: $projectDirectory"
        Write-Host "Node: $($nodeCommand.Source)"
        Write-Host "Listener: $($network.host):$($network.port)"
        if ($network.playit) { Write-Host "playit service: $($playitService.Status)" }
        Write-Host 'Launcher checks passed. No programs started.'
        exit 0
    }

    if ($network.playit -and $playitService.Status -ne 'Running') {
        Write-Host 'Starting playit.gg. Windows may request administrator permission for its service.'
        try { Start-Service -Name playitd -ErrorAction Stop }
        catch {
            # Elevate only service startup; the Minecraft server runs normally.
            $serviceStarter = Start-Process -FilePath 'powershell.exe' -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList @(
                '-NoProfile', '-Command', '"try { Start-Service -Name playitd -ErrorAction Stop } catch { exit 1 }"'
            )
            if ($serviceStarter.ExitCode -ne 0) { throw 'Could not start playit.gg.' }
        }
        $playitService.Refresh()
        $playitService.WaitForStatus('Running', [TimeSpan]::FromSeconds(15))
    }

    $runningBridge = @(Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" | Where-Object {
        $_.CommandLine -match 'host[/\\]server\.js'
    })
    if ($runningBridge.Count -gt 0) {
        Write-Host 'A Microcraft bridge is already running.'
        exit 0
    }
    if (!$SelectedBoard) { $SelectedBoard = Select-MicrocraftBoard }
    if (!$SelectedBoard) { exit 0 }
    $env:MICROCRAFT_SELECTED_BOARD = $SelectedBoard
    $env:MICROCRAFT_ONLINE_MODE = 'true'
    $env:MICROCRAFT_COMPAT = 'true'
    Write-Host 'Starting Microcraft with the 10,000-packet check.'
    Write-Host 'The bridge detects the micro:bit automatically; COM numbers may change.'
    Write-Host 'Keep this window open. Press Ctrl+C to stop the server.'
    & $nodeCommand.Source (Join-Path $projectDirectory 'host\server.js') --launcher
    exit $LASTEXITCODE
} catch {
    Write-Host "Startup failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

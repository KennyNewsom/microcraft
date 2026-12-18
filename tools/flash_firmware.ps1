param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
try {
    $boards = @(Get-Volume | Where-Object { $_.FileSystemLabel -eq 'MICROBIT' -and $_.DriveLetter })
    if ($boards.Count -ne 1) { throw 'Connect exactly one micro:bit with a USB data cable. Its MICROBIT drive must be visible.' }
    $bridge = @(Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" | Where-Object {
        $_.CommandLine -match 'host[/\\]server\.js'
    })
    if ($bridge.Count -gt 0) { throw 'Stop the Microcraft bridge before reflashing. World changes are checkpointed on the PC; close the server window, then run this launcher again.' }
    $compiler = Join-Path $projectDirectory '.tools\xpack-arm-none-eabi-gcc-15.2.1-1.1\bin\arm-none-eabi-g++.exe'
    if (-not (Test-Path -LiteralPath $compiler)) { throw 'The ARM compiler is missing. Run python tools/get_compiler.py first.' }
    $drive = [string]$boards[0].DriveLetter + ':\'
    Write-Host "Board: $drive"
    if ($CheckOnly) { Write-Host 'Flash checks passed. Nothing was built or flashed.'; exit 0 }
    Write-Host 'Building current bare-metal Microcraft firmware...'
    & python tools/build_baremetal.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed. Firmware was not flashed.' }
    $image = Join-Path $projectDirectory 'build\MICROCRAFT.hex'
    Copy-Item -LiteralPath $image -Destination (Join-Path $drive 'MICROCRAFT.hex') -Force
    Write-Host 'Firmware copied. Wait for the micro:bit to finish flashing and show L.'
    Write-Host 'Your saved worlds remain on this PC. Start Microcraft when you are ready.'
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }

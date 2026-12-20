function Select-MicrocraftBoard {
    param([string]$Action = 'start the server')
    $json = & python host/ports.py --list
    if ($LASTEXITCODE -ne 0) { throw 'Could not list micro:bits.' }
    $boards = @(ConvertFrom-Json -InputObject $json | ForEach-Object { $_ })
    if (!$boards.Count) { throw 'No micro:bit detected. Connect it with a USB data cable.' }
    if ($boards.Count -eq 1) { return $boards[0].boardId }

    $names = $null
    if (Test-Path -LiteralPath 'microcraft.local.json') {
        $names = (Get-Content -Raw -LiteralPath 'microcraft.local.json' | ConvertFrom-Json).boardNames
    }
    Write-Host "Choose a micro:bit to $Action"
    for ($i = 0; $i -lt $boards.Count; $i++) {
        $id = $boards[$i].boardId
        $name = $names.$id
        if (!$name) { $name = 'micro:bit' }
        Write-Host ('  {0}. {1}  {2}  (ID ending {3})' -f ($i+1), $name, $boards[$i].port, $id.Substring([Math]::Max(0, $id.Length-8)))
    }
    while ($true) {
        $answer = Read-Host 'Enter a number or Q to cancel'
        if ($null -eq $answer -or $answer -eq 'q') { return }
        $number = 0
        if ([int]::TryParse($answer, [ref]$number) -and $number -ge 1 -and $number -le $boards.Count) {
            return $boards[$number-1].boardId
        }
        Write-Host "Choose a number from 1 to $($boards.Count)."
    }
}

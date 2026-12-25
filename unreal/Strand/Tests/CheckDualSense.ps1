# Test gameplay through Unreal's player input path using fixed HID fixtures.
# Pass -Log to check an existing -StrandPadTest run without launching the game.
[CmdletBinding()]
param([string]$Editor, [string]$Log)
$ErrorActionPreference = 'Stop'
if (!$Log) {
    $game = (Resolve-Path "$PSScriptRoot\..\Strand.uproject").Path
    $root = Split-Path $game
    if (!$Editor) {
        $Editor = @($env:UE_5_9_ROOT, "$HOME\Epic Games\UE_5.9", "$env:ProgramFiles\Epic Games\UE_5.9") |
            Where-Object { $_ } |
            ForEach-Object { Join-Path $_ 'Engine\Binaries\Win64\UnrealEditor.exe' } |
            Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    }
    if (!$Editor) { throw 'Pass -Editor with the path to UnrealEditor.exe.' }
    $Log = Join-Path $root ("Saved\Logs\DualSense-" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + ".log")
    $settings = (Get-Content -LiteralPath "$root\Config\Battle4K.txt" -Raw).Trim()
    $options = @('-game','-unattended','-RenderOffscreen','-nosound','-nosplash','-windowed',
        '-ResX=1600','-ResY=900','-benchmark','-benchmarkseconds=8','-fps=30',
        '-ModelContextProtocolPort=17695','-StrandSeed=948','-StrandMelee=3','-StrandThirdPerson',
        '-StrandPadTest',"-abslog=$Log","-ExecCmds=$settings,t.MaxFPS 0")
    & $Editor $game @options | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Unreal failed. See $Log" }
}
$lines = Get-Content -LiteralPath $Log
if ($lines -match 'Error:|Fatal error|Failed to compile') { throw "Unreal reported errors. See $Log" }
$expected = [ordered]@{
    'Join' = '40 waiting 0 '
    'Fly and breathe fire' = '60 waiting 0 stick 1\.00 fire 1 breathing 1'
    'Change view' = '85 waiting 0 .*firstperson 1'
    'Pause' = '110 .*paused 1'
    'Resume' = '150 .*paused 0'
    'Open settings' = '166 settings 1 hero 3'
    'Cancel settings' = '178 settings 0 hero 3'
    'Choose swordswoman' = '196 settings 0 hero 0 waiting 1'
    'Raise guard' = '219 settings 0 hero 0 waiting 0 guard 1\.00'
    'Strike' = '235 settings 0 hero 0 waiting 0 .*attack (0\.[1-9]|1\.)'
}
foreach ($check in $expected.GetEnumerator()) {
    if (!($lines -match ('StrandPadTest frame ' + $check.Value))) {
        throw "Failed controller check '$($check.Key)'. See $Log"
    }
    Write-Output "Passed  $($check.Key)"
}
Write-Output "Simulated input complete. USB and Bluetooth hardware still require a connected controller."

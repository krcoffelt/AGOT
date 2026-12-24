# A real-time pass through both views. Unreal's -benchmark and -fps flags
# force fixed simulation steps and would invalidate the game's frame timer.
[CmdletBinding()]
param(
    [string]$Editor,
    [int]$Seed = 948,
    [ValidateRange(12,80)][int]$Duration = 40,
    [switch]$Native,
    [switch]$Capped,
    [switch]$Saddle
)

$ErrorActionPreference = 'Stop'
$game = (Resolve-Path "$PSScriptRoot\..\Strand.uproject").Path
$root = Split-Path $game
if (!$Editor) {
    $Editor = @($env:UE_5_9_ROOT, "$HOME\Epic Games\UE_5.9", "$env:ProgramFiles\Epic Games\UE_5.9") |
        Where-Object { $_ } |
        ForEach-Object { Join-Path $_ 'Engine\Binaries\Win64\UnrealEditor.exe' } |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (!$Editor) { throw 'Pass -Editor with the path to UnrealEditor.exe.' }
$report = Join-Path $root ("Saved\Rendering\" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $report | Out-Null
$settings = (Get-Content -LiteralPath "$root\Config\Battle4K.txt" -Raw).Trim()
if ($Native) { $settings += ',r.DynamicRes.OperationMode 0,r.ScreenPercentage 100,r.AntiAliasingMethod 2,r.TemporalAA.Quality 2,r.TemporalAACurrentFrameWeight 0.12' }
if (!$Capped) { $settings += ',t.MaxFPS 0' }
$sample = $Duration + 8
$finish = $sample + 3
$run = @('-game','-unattended','-RenderOffscreen','-nosound','-nosplash','-windowed',
    '-ResX=3840','-ResY=2160',"-seconds=$finish", "-StrandSample=$sample",
    '-ModelContextProtocolPort=17695',"-StrandSeed=$Seed","-ExecCmds=$settings")
if (!$Saddle) { $run += '-StrandThirdPerson' }
Write-Output "Capturing $Duration seconds after warm-up in $report"
foreach ($hero in 3,4) {
    $view = if ($hero -eq 3) { 'Flight' } else { 'Combat' }
    $log = "$report\$view.log"
    $shot = "$root\Saved\Screenshots\WindowsEditor\StrandDemo_$($hero)_$($sample.ToString('000')).png"
    $backup = "$report\$view-previous.png"
    if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) {
        Write-Warning "Another Unreal session is sharing this machine during the $view test."
    }
    if (Test-Path -LiteralPath $shot) { Copy-Item -LiteralPath $shot -Destination $backup }
    $start = Get-Date
    try {
        & $Editor $game @run "-StrandMelee=$hero" "-StrandDemo=$hero" "-abslog=$log" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Unreal failed. See $log" }
        $lines = Get-Content -LiteralPath $log
        $stats = $lines | Select-String 'StrandDemo: (hero|average ms|render scale)'
        if ($stats.Count -lt 2 -or ($lines -match 'Error:|Failed to compile') -or
            !($lines -match 'Tracing Screenshot .*taken with size: 3840 x 2160') -or
            !($lines -match "StrandMelee hero=$hero .*deployed=21000")) {
            throw "Missing timing data or render error. See $log"
        }
        $stats.Line | Tee-Object -FilePath "$report\Timings.txt" -Append
        if (!(Test-Path -LiteralPath $shot) -or (Get-Item -LiteralPath $shot).LastWriteTime -lt $start) {
            throw "Missing $view capture. See $log"
        }
        Copy-Item -LiteralPath $shot -Destination "$report\$view.png"
    } finally {
        if (Test-Path -LiteralPath $backup) {
            Copy-Item -LiteralPath $backup -Destination $shot
            Remove-Item -LiteralPath $backup
        }
    }
}
Write-Output "Logs, timings and captures saved in $report"

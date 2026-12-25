[CmdletBinding()]
param([string]$Editor, [string[]]$Runs=@("Black","Green","Pad","Keys","Flight"), [switch]$Film)
$ErrorActionPreference = "Stop"
if (!$Editor) {
    $Editor = @($env:UE_5_9_ROOT,"$HOME/Epic Games/UE_5.9","$env:ProgramFiles/Epic Games/UE_5.9") |
        Where-Object { $_ } | ForEach-Object { Join-Path $_ "Engine/Binaries/Win64/UnrealEditor-Cmd.exe" } |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (!$Editor) {throw "UE 5.9 editor required"}
$root=(Resolve-Path "$PSScriptRoot/..").Path
foreach($run in $Runs) {
    $log="$root/Saved/Logs/Proof$run.log"
    $argsUE=@("$root/Strand.uproject","-game","-windowed","-unattended","-RenderOffscreen","-nosound",
        "-NoLiveCoding","-nosplash","-ResX=1280","-ResY=720","-StrandSeed=948","-benchmark","-fps=20",
        "-ModelContextProtocolPort=17750","-abslog=$log")
    $duration=340
    switch ($run) {
        "Pad" { $argsUE+=@("-SiegeHero=0","-SiegePadTest"); $duration=8.5 }
        "Keys" { $argsUE+=@("-SiegeHero=4","-SiegeKeysTest"); $duration=8.5 }
        "Flight" { $argsUE+=@("-SiegeHero=3","-SiegePadTest","-SiegePhase=5"); $duration=8.5 }
        "Black" { $argsUE+="-SiegeTour=0"; if($Film){$argsUE+="-SiegeFilm"} }
        "Green" { $argsUE+="-SiegeTour=4" }
        "Field" { $argsUE+=@("-StrandField","-StrandMelee=4","-StrandDemo=4");$duration=68 }
        default {throw "Unknown run $run"}
    }
    $argsUE+="-benchmarkseconds=$duration"
    $quoted=$argsUE|ForEach-Object { '"'+$_+'"' }
    $proc=Start-Process -FilePath $Editor -ArgumentList $quoted -Wait -PassThru -WindowStyle Hidden
    $lines=Get-Content -LiteralPath $log
    if($proc.ExitCode -ne 0 -or $lines -match "Fatal error|Assertion failed|Error:") { throw "Unreal failed in $log" }
    $checks=switch($run) {
        "Pad" { 'frame=51 .*duty=3 mounted=1','frame=67 .*view=1','frame=83 .*mounted=0','frame=130 .*guard=1','frame=155 .*swing=0\.[1-9]' }
        "Keys" { 'frame=26 .*duty=1','frame=67 .*view=1','frame=83 .*engine=1','frame=106 .*engine=0 bolts=13' }
        "Flight" { 'frame=67 hero=3 .*view=1','frame=155 hero=3' }
        "Field" { 'StrandMelee hero=4 .*deployed=21000','WATCH phase=1' }
        default { 1..10 | ForEach-Object {"SIEGE .*phase=$_ .*count=21000"} }
    }
    foreach ($check in $checks) { if (!($lines -match $check)) { throw "Missing $check in $log" } }
    Write-Output "Passed $run"
}

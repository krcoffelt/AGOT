# Run in an x64 developer PowerShell with cl.exe on PATH.
[CmdletBinding()]
param([string]$OutputFolder)
if (!$OutputFolder) { $OutputFolder=Join-Path $PSScriptRoot "../Saved/SiegeChecks" }
$ErrorActionPreference="Stop"
$compiler=Get-Command cl.exe -ErrorAction SilentlyContinue
if (!$compiler) { throw "Use a Visual Studio x64 developer PowerShell with the Windows SDK." }
$source=(Resolve-Path "$PSScriptRoot/../Source/Strand/Core").Path
New-Item -ItemType Directory -Path $OutputFolder -Force | Out-Null
Push-Location $OutputFolder
try {
    $opts=@('/nologo','/std:c++20','/permissive-','/O2','/EHsc','/utf-8',"/I$source",'/D_CRT_SECURE_NO_WARNINGS')
    $cpp=(Get-ChildItem "$source/Strand*.cpp").FullName
    & $compiler @opts /MP4 /c @cpp
    if($LASTEXITCODE) { throw "Core compilation failed" }
    $obj=$cpp|ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_)+'.obj' }
    foreach($name in @('weapon','duel','live_scale','siege_guidance','siege_effects','siege_evac','siege','siege_roles','siege_flight','siege_columns','siege_armies','storm','pad','scenery','plan')) {
        & $compiler @opts "$PSScriptRoot/${name}_test.cpp" @obj "/Fe:$name.exe"
        if($LASTEXITCODE) { throw "Compilation failed for $name" }
        $runs=switch($name) {
            'siege' { @('948','321','42 a','948 g','948 d','948 b','948 c','948 k','948 f','42 n 30','948 n 60') }
            'siege_columns' { @('0 2','1 3','2 1','5 2','6 1','7 1') }
            default { 'default' }
        }
        foreach($run in $runs) {
            $params=@()
            if($run -ne 'default'){ $params=$run.Split(' ') }
            $log=$name+'_'+$run.Replace(' ','_')+'.txt'
            & "./$name.exe" @params > $log
            if($LASTEXITCODE) { throw "$name $run failed. See $log" }
            Write-Output "Passed $name $run"
        }
    }
} finally {
    Pop-Location
}

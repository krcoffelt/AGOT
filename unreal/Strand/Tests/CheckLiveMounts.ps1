# Validate local mount packages before a play check. Optionally compare to a known working Content folder.
[CmdletBinding()]
param([string]$ReferenceContent)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../Content')).Path

function Test-MountFile([string]$Relative) {
    $path=Join-Path $root $Relative
    if (!(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -eq 0) {
        throw "Missing mount asset $Relative"
    }
    if ($ReferenceContent) {
        $other=Join-Path $ReferenceContent $Relative
        if ((Get-FileHash -LiteralPath $path).Hash -ne (Get-FileHash -LiteralPath $other).Hash) {
            throw "Mount asset differs from the reference at $Relative"
        }
    }
}
foreach ($coat in 'Pale','Rust') {
    $stem='StrandData/dragon_'+$coat.ToLowerInvariant()
    foreach ($ext in '.sbone','.sanim','_tack.smesh','_reins.smesh') { Test-MountFile ($stem+$ext) }
    $rig=Get-Content -LiteralPath (Join-Path $root ($stem+'.sbone'))
    $anim=[IO.File]::ReadAllBytes((Join-Path $root ($stem+'.sanim')))
    $n=[BitConverter]::ToUInt32($anim,4)
    $clips=[BitConverter]::ToUInt32($anim,8)
    $rows=[BitConverter]::ToUInt32($anim,12)
    if ([Text.Encoding]::ASCII.GetString($anim,0,4) -ne 'SANM' -or $n -ne 310 -or $rows -lt 1 -or $clips -lt 1 -or
        $anim.Length -ne 16+28*$clips+48*$n*$rows -or $rig[291] -notmatch '^Saddle ' -or $rig[292] -notmatch '^Rider 291 ') {
        throw "$coat has a stand-in or an incompatible rig. Restore the complete local mount assets before live testing."
    }
    foreach ($lod in '','_lod1','_lod2') {
        foreach ($part in 'hide','wingskin','knight') { Test-MountFile ($stem+$lod+'_'+$part+'.smesh') }
    }
    foreach ($part in 'Hide','WingSkin','Knight') {
        foreach ($map in 'BaseColor','Normal','ORM') {
            Test-MountFile "Strand/Textures/T_${coat}_${part}_${map}.uasset"
        }
    }
    Write-Output "$coat passed with $n joints, $clips clips and $rows animation rows."
}
foreach ($item in 'rider_seat.txt','rider_saddle.smesh','rider_left.smesh','rider_right.smesh','rider_left.sanim','rider_right.sanim') {
    Test-MountFile "StrandData/$item"
}

@echo off
setlocal
set "EDITOR=%UE_5_9_ROOT%\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%EDITOR%" set "EDITOR=%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%EDITOR%" set "EDITOR=%ProgramFiles%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%EDITOR%" (
    echo Set UE_5_9_ROOT to your Unreal Engine 5.9 installation and try again.
    pause
    exit /b 1
)
start "" "%EDITOR%" "%~dp0Strand.uproject" -game %* -StrandSeed=948 -windowed -ResX=1920 -ResY=1080 -nosplash -ExecCmds="r.Streaming.PoolSize 3072,r.Streaming.Boost 2"

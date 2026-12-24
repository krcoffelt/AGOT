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
if /i "%~1"=="4K" goto uhd
start "" "%EDITOR%" "%~dp0Strand.uproject" -game -StrandMelee=4 -StrandSeed=948 -windowed -ResX=1920 -ResY=1080 -nosplash -ExecCmds="r.Streaming.PoolSize 3072,r.Streaming.Boost 2"
exit /b

:uhd
set /p PROFILE=<"%~dp0Config\Battle4K.txt"
start "" "%EDITOR%" "%~dp0Strand.uproject" -game -StrandMelee=3 -StrandThirdPerson -StrandSeed=948 -fullscreen -ForceRes -ResX=3840 -ResY=2160 -nosplash -ExecCmds="%PROFILE%"

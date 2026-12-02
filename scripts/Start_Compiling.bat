@echo off
setlocal
set PATH=%PATH%;C:\Program Files\STMicroelectronics\st_toolset\stvp;C:\Program Files (x86)\STMicroelectronics\st_toolset\stvp;C:\Program Files (x86)\SDCC\bin;C:\SDCC\usr\local\bin
cd /d "%~dp0.."

sdcc --version
make clean
make
if errorlevel 1 (
    echo Build fehlgeschlagen!
    pause
    exit /b 1
)

STVP_CmdLine -BoardName=ST-LINK -ProgMode=SWIM -Port=USB -Device=STM8S105x6 -FileProg=build\firmware.hex -verbose -no_loop
pause
exit /b 0

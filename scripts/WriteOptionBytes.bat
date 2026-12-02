@echo off
setlocal
set PATH=%PATH%;C:\Program Files\STMicroelectronics\st_toolset\stvp;C:\Program Files (x86)\STMicroelectronics\st_toolset\stvp
cd /d "%~dp0.."

STVP_CmdLine -BoardName=ST-LINK -ProgMode=SWIM -Port=USB -Device=STM8S105x6 -FileOption=scripts\optionbytes.hex -verbose -no_loop
pause
exit /b 0

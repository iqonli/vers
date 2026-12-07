@echo off
setlocal
set "VERS_PS=%~dp0..\powershell\vers.ps1"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%VERS_PS%" %*
exit /b %ERRORLEVEL%

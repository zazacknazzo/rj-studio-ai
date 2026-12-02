@echo off
setlocal
chcp 65001 >nul
title Livia - Preparar Windows 10
echo Este passo prepara WSL 2 e Docker Engine. O Windows sera mantido.
echo O WhatsApp continua no Mac; este pacote nao ativa a Livia.
echo Conecte o Acer na tomada e na internet.
echo.
set "LIVIA_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "LIVIA_PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%LIVIA_PS%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Preparar-Acer.ps1"
echo.
pause
endlocal

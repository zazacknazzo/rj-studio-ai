@echo off
setlocal
chcp 65001 >nul
title Livia - Preparar Windows 10
echo Este passo prepara WSL 2 e Docker Engine. O Windows sera mantido.
echo Este pacote nao ativa WhatsApp. Confira o atendimento no Mac separadamente.
echo Conecte o Acer na tomada e na internet.
echo.
set "LIVIA_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "LIVIA_PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%LIVIA_PS%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Preparar-Acer.ps1"
echo.
pause
endlocal

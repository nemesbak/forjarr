@echo off
rem Forjarr — nodo para Windows. Necesita Python 3.10+ y ffmpeg en el PATH (o FFMPEG=ruta\ffmpeg.exe).
rem Opcional: "pip install psutil" para poder congelar la CPU cuando abres un juego.
rem Si el servidor no se encuentra solo: set FORJARR_SERVER=http://192.168.1.x:8108
cd /d "%~dp0.."
title Forjarr - nodo
python -m forjarr node
pause

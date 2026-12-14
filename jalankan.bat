@echo off
REM Double-click file ini untuk update SV + LS sekali jalan.
cd /d %~dp0
python sampling_recap.py %*
echo.
echo Selesai. Cek log_sampling.txt kalau ada error.
pause

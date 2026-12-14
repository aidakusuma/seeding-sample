@echo off
REM Dipakai Task Scheduler (tanpa pause). Jangan di-double-click.
cd /d %~dp0
python sampling_recap.py >> log_scheduler.txt 2>&1

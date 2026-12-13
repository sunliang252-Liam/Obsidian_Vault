@echo off
rem push_vps_daily.cmd - 本机行情增量推到 VPS（VPS 自己拉不到 Tushare，改由本机推）
rem Scheduled: Windows Task Scheduler "VaultPushVPS" every day 19:10
setlocal
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
set PY=C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe
set ROOT=D:\Workspace\Obsidian_Vault
set LOGDIR=%ROOT%\.tmp
set LOG=%LOGDIR%\vps_push.log
if not exist "%LOGDIR%" mkdir "%LOGDIR%"

echo ================ %date% %time% ================ >> "%LOG%"
"%PY%" "%ROOT%\tools\push_vps_daily.py" --days 20 >> "%LOG%" 2>&1
echo ---- exit %ERRORLEVEL% ---- >> "%LOG%"
endlocal

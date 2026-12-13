@echo off
rem daily_update.cmd - nightly data refresh + LHB email
rem Scheduled: Windows Task Scheduler "VaultDailyUpdate" every day 18:30
rem Missed days are backfilled automatically on the next run.
setlocal
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
set ROOT=D:\Workspace\Obsidian_Vault
set PY=C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe
set LOGDIR=%ROOT%\.tmp
set LOG=%LOGDIR%\daily_update.log
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
cd /d %ROOT%

echo ================ %date% %time% ================ >> "%LOG%"

rem 1) ensure WSL PostgreSQL + ro-sql are running (non-blocking)
wsl.exe -d Ubuntu -u root -e bash -lc "systemctl start postgresql ro-sql" >nul 2>&1
ping -n 6 127.0.0.1 >nul

rem 2) A-share daily bars / adj factor / limit / daily basic
echo [1/4] A-share quotes >> "%LOG%"
"%PY%" tools\tushare_update_local.py >> "%LOG%" 2>&1

rem 3) Dragon-tiger list (stock + institution/branch detail)
echo [2/4] LHB data >> "%LOG%"
"%PY%" tools\tushare_lhb_update.py >> "%LOG%" 2>&1

rem 4) HK daily bars + snapshot
echo [3/4] HK quotes >> "%LOG%"
"%PY%" tools\futu_hk_daily_update.py >> "%LOG%" 2>&1

rem 5) LHB daily report + email
echo [4/4] LHB report + mail >> "%LOG%"
"%PY%" tools\lhb_report.py --send >> "%LOG%" 2>&1

echo ---- done ---- >> "%LOG%"
endlocal

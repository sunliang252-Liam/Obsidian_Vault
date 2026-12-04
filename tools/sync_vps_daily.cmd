@echo off
rem DSH-VPS daily report sync - wrapper for Windows Scheduled Task
rem Triggers: at logon (+2 min) and daily 21:45
rem Purpose: pull the VPS-generated announcement report into the Obsidian vault
setlocal
set "PY=C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
set "SYNC=D:\Workspace\Obsidian_Vault\tools\sync_vps_daily.py"
set "VAULT=D:\Workspace\Obsidian_Vault"
set "LOG=%USERPROFILE%\.dsh\storages\ann_daily_sync.log"
if not exist "%USERPROFILE%\.dsh\storages" mkdir "%USERPROFILE%\.dsh\storages"
echo [%DATE% %TIME%] ==== start ==== >> "%LOG%"
"%PY%" "%SYNC%" --vault "%VAULT%" --days 14 >> "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
echo [%DATE% %TIME%] ==== end (exit %RC%) ==== >> "%LOG%"
endlocal & exit /b %RC%

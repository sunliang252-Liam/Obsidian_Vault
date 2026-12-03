@echo off
rem ============================================================
rem DSH-VPS日报入库 · 计划任务包装脚本
rem 由 Windows 计划任务调用：开机登录后 2 分钟 + 每天 21:45
rem 作用：把 VPS 21:00 生成的公告日报拉回本机并落进 Obsidian
rem 日志：%USERPROFILE%\.dsh\storages\ann_daily_sync.log
rem ============================================================
setlocal
set PY=C:\Users\SYJ-LSS\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe
set SYNC=D:\Workspace\Obsidian_Vault\tools\sync_vps_daily.py
set VAULT=D:\Workspace\Obsidian_Vault
set LOG=%USERPROFILE%\.dsh\storages\ann_daily_sync.log

echo [%DATE% %TIME%] ==== 开始 ==== >> "%LOG%"
"%PY%" "%SYNC%" --vault "%VAULT%" --days 14 >> "%LOG%" 2>&1
echo [%DATE% %TIME%] ==== 结束（exit %ERRORLEVEL%）==== >> "%LOG%"
endlocal

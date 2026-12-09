@echo off
rem start_local_db.cmd — 保持 WSL 里的 PostgreSQL + ro-sql 常驻（开机/登录后由计划任务调用）
rem 作用：WSL2 在没有进程时会自动停掉整个虚拟机，导致本地数据库"忽然连不上"。
rem       这里起一个 sleep infinity 的进程把 VM 钉住，并确保两个服务已启动。
setlocal
wsl.exe -d Ubuntu -u root -e bash -lc "systemctl start postgresql ro-sql 2>/dev/null; exec sleep infinity"
endlocal

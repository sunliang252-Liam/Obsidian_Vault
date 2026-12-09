' start_local_db.vbs — 静默启动本地数据库常驻进程（供计划任务调用，不弹窗）
Dim sh
Set sh = CreateObject("WScript.Shell")
sh.Run "cmd /c """ & "D:\Workspace\Obsidian_Vault\tools\start_local_db.cmd" & """", 0, False

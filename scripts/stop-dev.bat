@echo off
REM 停止本地开发服务 (Windows)
echo [stop] 查找并终止 uvicorn / vite 进程...
taskkill /F /IM python.exe /FI "WINDOWTITLE eq Elseware-Backend*" 2>nul
taskkill /F /IM node.exe /FI "WINDOWTITLE eq Elseware-Frontend*" 2>nul
echo [stop] 完成
pause

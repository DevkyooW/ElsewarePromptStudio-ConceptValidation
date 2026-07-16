@echo off
REM ============================================================
REM Elseware Prompt Studio - 本地开发启动脚本 (Windows)
REM 用法: scripts\start-dev.bat [--with-frontend]
REM 单独后端: scripts\start-dev.bat backend
REM 单独前端: scripts\start-dev.bat frontend
REM 同时启动 (默认): scripts\start-dev.bat all
REM ============================================================

setlocal enabledelayedexpansion

cd /d "%~dp0\.."

set MODE=all
if not "%~1"=="" set MODE=%~1

REM ---------------- 后端启动 ----------------
:start_backend
if "%MODE%"=="frontend" goto start_frontend

echo.
echo [1/2] 启动后端 (FastAPI @ http://127.0.0.1:8000)
echo --------------------------------------------------------

REM 0) 检查 venv
if not exist ".venv\Scripts\python.exe" (
    echo [错误] 未找到 Python 虚拟环境 .venv
    echo 请先创建:  python -m venv .venv
    echo 然后安装:   .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

REM 1) 检查 .env
if not exist ".env" (
    if exist ".env.example" (
        echo [.env] 未找到，正在从模板复制 .env.example ^> .env
        copy /Y ".env.example" ".env" >nul
    )
)

REM 2) 启动 uvicorn
echo 启动 uvicorn ...
start "Elseware-Backend" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload"

REM 3) 等待后端就绪
echo 等待健康检查 ...
:wait_backend
timeout /t 2 /nobreak >nul
curl -sf http://127.0.0.1:8000/health >nul 2>&1 && goto backend_ready
echo   等待中...
goto wait_backend

:backend_ready
echo [OK] 后端已就绪: http://127.0.0.1:8000/health
echo       API 文档: http://127.0.0.1:8000/api/docs

if "%MODE%"=="backend" goto end

REM ---------------- 前端启动 ----------------
:start_frontend
echo.
echo [2/2] 启动前端 (Vite @ http://127.0.0.1:5173)
echo --------------------------------------------------------

cd /d "%~dp0\..\frontend"

REM 检查 node_modules
if not exist "node_modules" (
    echo 首次运行，正在安装 npm 依赖（可能需要几分钟）...
    call npm install
    if errorlevel 1 (
        echo [错误] npm install 失败
        pause
        exit /b 1
    )
)

echo 启动 Vite 开发服务器 ...
start "Elseware-Frontend" cmd /k "npm run dev -- --host 127.0.0.1 --port 5173"

echo 等待 Vite 启动 ...
:wait_frontend
timeout /t 2 /nobreak >nul
curl -sf -o nul http://127.0.0.1:5173/ && goto frontend_ready
echo   等待中...
goto wait_frontend

:frontend_ready
echo [OK] 前端已就绪: http://127.0.0.1:5173

:end
echo.
echo ============================================================
echo  Elseware Prompt Studio 已启动
echo ============================================================
echo   前端 (浏览器):  http://127.0.0.1:5173
echo   后端 API:       http://127.0.0.1:8000
echo   API 文档:       http://127.0.0.1:8000/api/docs
echo   健康检查:       http://127.0.0.1:8000/health
echo ============================================================
echo.
echo 关闭对应终端窗口即可停止服务。
echo.
pause
endlocal

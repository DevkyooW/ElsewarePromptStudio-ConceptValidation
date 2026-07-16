#!/usr/bin/env bash
# 停止本地开发服务 (Linux/macOS/Git Bash)
# 用法: ./scripts/stop-dev.sh

echo "[stop] 查找并终止 uvicorn / vite 进程..."

# 优雅终止 uvicorn (FastAPI)
pkill -f "uvicorn backend.app.main:app" 2>/dev/null && echo "  - uvicorn 已停止" || echo "  - uvicorn 未运行"

# 终止 vite
pkill -f "vite" 2>/dev/null && echo "  - vite 已停止" || echo "  - vite 未运行"

echo "[stop] 完成"

#!/usr/bin/env bash
# ============================================================
# Elseware Prompt Studio - 本地开发启动脚本 (Linux/macOS/Git Bash)
# 用法: ./scripts/start-dev.sh [all|backend|frontend]
# ============================================================

set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MODE="${1:-all}"
PIDS=()

cleanup() {
  echo ""
  echo "[stop] 终止启动的子进程..."
  for pid in "${PIDS[@]:-}"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  exit 0
}
trap cleanup INT TERM

# ------------------------------------------------------------
# 后端
# ------------------------------------------------------------
start_backend() {
  echo
  echo "[1/2] 启动后端 (FastAPI @ http://127.0.0.1:8000)"
  echo "--------------------------------------------------------"

  # venv
  if [[ ! -x ".venv/Scripts/python.exe" && ! -x ".venv/bin/python" ]]; then
    echo "[错误] 未找到 Python 虚拟环境 .venv"
    echo "请先: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
  fi

  PY=".venv/Scripts/python.exe"
  [[ -x ".venv/bin/python" ]] && PY=".venv/bin/python"

  # .env
  if [[ ! -f ".env" && -f ".env.example" ]]; then
    echo "[.env] 复制模板 .env.example -> .env"
    cp ".env.example" ".env"
  fi

  echo "启动 uvicorn ..."
  "$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload &
  PIDS+=($!)

  # 等健康
  echo -n "等待健康检查 "
  for i in {1..30}; do
    if curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1; then
      echo
      echo "[OK] 后端已就绪: http://127.0.0.1:8000/health"
      echo "      API 文档: http://127.0.0.1:8000/api/docs"
      return 0
    fi
    echo -n "."
    sleep 1
  done
  echo
  echo "[错误] 后端启动超时"
  exit 1
}

# ------------------------------------------------------------
# 前端
# ------------------------------------------------------------
start_frontend() {
  echo
  echo "[2/2] 启动前端 (Vite @ http://127.0.0.1:5173)"
  echo "--------------------------------------------------------"

  cd "$ROOT/frontend"

  if [[ ! -d "node_modules" ]]; then
    echo "首次运行: npm install"
    npm install
  fi

  echo "启动 Vite 开发服务器 ..."
  npm run dev -- --host 127.0.0.1 --port 5173 &
  PIDS+=($!)

  echo -n "等待 Vite "
  for i in {1..30}; do
    if curl -sf -o /dev/null http://127.0.0.1:5173/; then
      echo
      echo "[OK] 前端已就绪: http://127.0.0.1:5173"
      return 0
    fi
    echo -n "."
    sleep 1
  done
  echo
  echo "[错误] 前端启动超时"
  exit 1
}

# ------------------------------------------------------------
case "$MODE" in
  all)
    start_backend
    start_frontend
    ;;
  backend)
    start_backend
    ;;
  frontend)
    start_frontend
    ;;
  *)
    echo "用法: $0 [all|backend|frontend]"
    exit 1
    ;;
esac

echo
echo "============================================================"
echo " Elseware Prompt Studio 已启动"
echo "============================================================"
echo "  前端 (浏览器):  http://127.0.0.1:5173"
echo "  后端 API:       http://127.0.0.1:8000"
echo "  API 文档:       http://127.0.0.1:8000/api/docs"
echo "  健康检查:       http://127.0.0.1:8000/health"
echo "============================================================"
echo
echo "按 Ctrl+C 停止所有服务"

# 阻塞等待子进程
wait

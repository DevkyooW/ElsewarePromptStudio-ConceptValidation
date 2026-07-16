# Claude Agent SDK 集成

> 把 Claude Code 作为"长跑型"代理进程并行托管在你的 FastAPI 后端里。

---

## 1. 决策记录

**问题**：你需要一个稳定的、与 FastAPI 集成良好的方式，让用户/系统能并发起多个 Claude Code 代理任务，且每个任务在隔离的工作目录里自主读写文件、调用工具。

**调研结论**（基于 Anthropic 官方文档）：

| 候选 | 评价 |
|---|---|
| Anthropic Client SDK | 太底层 — 需要自己实现工具循环，不适合托管 |
| Claude Code CLI 直接 shell 调用 | 进程难管理，输出难解析，无并发控制 |
| **Claude Agent SDK** | ✅ 官方为这种场景设计；Python/TS 双实现；subprocess 抽象可控；`ClaudeSDKClient` 支持多轮交互；可设 `cwd` / `setting_sources` / `env` 隔离 |
| Managed Agents (Anthropic 托管 REST API) | 需要数据出境，本地化部署不友好 |

**并发方式**：Claude Agent SDK **没有内置线程池**，但每个 `query()` / `ClaudeSDKClient()` 是独立 asyncio 任务。用标准 asyncio 模式实现并发控制即可：
- `asyncio.Semaphore(N)` 控制同时在跑的进程数
- `asyncio.create_task` + dict 跟踪所有 session 任务
- 不在请求热路径用 `gather`（避免一个慢 session 阻塞其他调度）

---

## 2. 架构

```
                              FastAPI 进程
  ┌────────────────────────────────────────────────────────────┐
  │                                                            │
  │   POST /api/agent/sessions                                 │
  │            │                                               │
  │            ▼                                               │
  │   ┌──────────────────────────────────┐                     │
  │   │  AgentService (singleton)        │                     │
  │   │  - in-memory session registry    │                     │
  │   │  - asyncio.Semaphore(N)          │◀──── N = max_concurrent
  │   │  - per-tenant cwd creation       │                     │
  │   └──────────────┬───────────────────┘                     │
  │                  │ asyncio.create_task                     │
  │                  ▼                                          │
  │   ┌────────────────────────────────────┐                   │
  │   │ asyncio task pool (unbounded)      │                   │
  │   │   task_1  task_2  task_3  ...      │                   │
  │   └────┬───────┬───────┬────────────────┘                   │
  │        │       │       │                                    │
  │   acquires semaphore (N at most in flight)                  │
  │        │       │       │                                    │
  │        ▼       ▼       ▼                                    │
  │   ┌────────┐ ┌────────┐ ┌────────┐                          │
  │   │ claude │ │ claude │ │ claude │   ◀── one subprocess each│
  │   │  CLI   │ │  CLI   │ │  CLI   │       (~1 GiB RAM each)  │
  │   │ cwd=t1 │ │ cwd=t2 │ │ cwd=t3 │                          │
  │   └───┬────┘ └───┬────┘ └───┬────┘                          │
  │       │          │          │                               │
  │       ▼          ▼          ▼                               │
  │      Anthropic API (api.anthropic.com)                      │
  │                                                            │
  └────────────────────────────────────────────────────────────┘
```

每个 session 一个独立 subprocess，互不共享内存。semaphore 决定**同时**有几个。

---

## 3. 安装

### 3.1 Python 包

```bash
pip install claude-agent-sdk>=0.2.111
```

需要 Python 3.10+。Windows / macOS / Linux 全平台支持。

### 3.2 Claude Code CLI

TypeScript SDK 会捆绑 CLI 作为可选依赖。Python SDK 不捆绑，需单独安装：

```bash
# 标准安装
npm install -g @anthropic-ai/claude-code

# 或离线安装（已 bundle 在项目里）
scripts/bundle-offline.sh  # 把 node_modules 打包
```

### 3.3 API 密钥

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...
```

或在 `config/ai.yaml` 直接填写（不推荐）。

---

## 4. 配置（config/ai.yaml）

```yaml
agent_sdk:
  enabled: true
  max_concurrent_sessions: 4        # 同时在跑的代理上限
  default_model: "claude-sonnet-4-6"
  max_turns: 20                     # 每个 session 最多 agentic 轮数
  per_session_timeout_seconds: 600  # 单 session 超时
  cwd_root: "./data/agent_sessions"
  isolated: true                    # 多租户隔离（推荐生产开启）
  permission_mode: "acceptEdits"    # acceptEdits / default / dontAsk / bypassPermissions
  allowed_tools:
    - "Read"
    - "Edit"
    - "Write"
    - "Glob"
    - "Grep"
    - "Bash"
```

### 4.1 容量规划

| 机器 | 最大并发 session | 备注 |
|---|---|---|
| 2 vCPU / 4 GiB RAM | 2 | 开发机 |
| 4 vCPU / 8 GiB RAM | 4-6 | 推荐生产 |
| 8 vCPU / 16 GiB RAM | 8-12 | 高负载 |

经验值：**每个并发 session 约 1 GiB RAM**。公式：

```
max_concurrent = (host_RAM_GB - 2_GB_overhead) / 1_GB_per_session
```

### 4.2 多租户隔离

`isolated: true` 时 SDK 不会读取全局 `~/.claude/CLAUDE.md`、共享设置、auto-memory。每个 session 仅看见自己的 `cwd`。配合每租户 `tenant_id` 派生独立子目录，实现：

```
data/agent_sessions/
├── tenant_alice/      # cwd for tenant "alice"
│   └── CLAUDE.md      # 可放租户专属提示
├── tenant_bob/        # cwd for tenant "bob"
└── tenant_proj_acme/  # cwd for project "acme"
```

---

## 5. API

所有端点都需要 JWT 鉴权（`Authorization: Bearer <token>`）。租户通过 JWT 中的 `sub` 推断。

### 5.1 `POST /api/agent/sessions`

提交新 session。

```bash
curl -X POST http://127.0.0.1:8000/api/agent/sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "List all .py files in /opt/elseware and group them by directory.",
    "tenant_id": "alice",                          # 可选，默认 = JWT sub
    "system_prompt": "You are a senior Python reviewer.",
    "model": "claude-sonnet-4-6",                  # 可选
    "extra_allowed_tools": ["WebSearch"]           # 可选
  }'
```

**响应**（202 Accepted 风格，立即返回）：
```json
{
  "session_id": "agt_5b9f3a2e8c1d4f6a",
  "status": "queued",
  "queued_position": 1
}
```

### 5.2 `GET /api/agent/sessions/{id}`

轮询 session 状态与所有消息。

```json
{
  "session_id": "agt_5b9f3a2e8c1d4f6a",
  "tenant_id": "alice",
  "status": "completed",
  "model": "claude-sonnet-4-6",
  "created_at": "2026-06-27T10:00:00Z",
  "started_at": "2026-06-27T10:00:01Z",
  "finished_at": "2026-06-27T10:00:42Z",
  "duration_seconds": 41.2,
  "turn_count": 6,
  "message_count": 14,
  "result_text": "Found 47 .py files across 12 directories...",
  "error": null,
  "cwd": "/opt/elseware/data/agent_sessions/alice",
  "messages": [
    {"role": "assistant", "content": "I'll start by listing the files...", "tool_name": null},
    {"role": "tool_use",   "content": "", "tool_name": "Glob", "tool_input": {"pattern": "**/*.py"}},
    {"role": "tool_result","content": "...", "tool_name": null},
    ...
  ],
  "prompt": "...",
  "system_prompt": "..."
}
```

### 5.3 `GET /api/agent/sessions/{id}/stream`

NDJSON 流式输出（适合长任务做实时 UI）：

```bash
curl -N http://127.0.0.1:8000/api/agent/sessions/agt_xxx/stream \
  -H "Authorization: Bearer $TOKEN"
```

每行一个 JSON 对象：
```json
{"session_id":"agt_xxx","status":"running","turn":3,"role":"assistant","content":"Reading...","tool_name":null,"done":false}
{"session_id":"agt_xxx","status":"running","turn":3,"role":"tool_use","content":"","tool_name":"Read","tool_input":{"file_path":"..."}}
{"session_id":"agt_xxx","status":"completed","turn":6,"done":true,"result_text":"...","error":null}
```

### 5.4 `DELETE /api/agent/sessions/{id}`

取消一个正在跑 / 排队中的 session。

### 5.5 `GET /api/agent/sessions`

列出当前用户的 session（最多 500 条）。

### 5.6 `GET /api/agent/stats`

调度器状态：

```json
{
  "enabled": true,
  "sdk_available": true,
  "max_concurrent": 4,
  "in_flight": 2,
  "queued": 1,
  "by_status": {"running": 2, "queued": 1, "completed": 47, "failed": 1},
  "total_sessions": 51
}
```

---

## 6. 用法示例

### 6.1 Python SDK 直接调用（不经过 HTTP）

```python
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions

async def refactor_file(path: str, instruction: str):
    async for msg in query(
        prompt=f"Read {path} and {instruction}. Make minimal changes only.",
        options=ClaudeAgentOptions(
            cwd="/tmp/work",
            allowed_tools=["Read", "Edit"],
            permission_mode="acceptEdits",
            max_turns=5,
        ),
    ):
        print(msg)

asyncio.run(refactor_file("app/main.py", "add type hints"))
```

### 6.2 通过本服务的 HTTP API 并发提交

```python
import asyncio
import httpx

TOKEN = "..."
BASE = "http://127.0.0.1:8000"

async def submit(client, prompt):
    r = await client.post(
        f"{BASE}/api/agent/sessions",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={"prompt": prompt, "tenant_id": "batch-job"},
    )
    return r.json()["session_id"]

async def poll(client, sid):
    while True:
        r = await client.get(
            f"{BASE}/api/agent/sessions/{sid}",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        s = r.json()
        if s["status"] in ("completed", "failed", "cancelled", "timeout"):
            return s
        await asyncio.sleep(2)

async def run_batch(prompts):
    async with httpx.AsyncClient() as client:
        sids = await asyncio.gather(*[submit(client, p) for p in prompts])
        results = await asyncio.gather(*[poll(client, sid) for sid in sids])
        return results

prompts = [
    "Find TODO comments in app/ and group by priority",
    "Audit security headers in nginx config",
    "Translate README.md to Simplified Chinese",
]
results = asyncio.run(run_batch(prompts))
```

服务端会自动用 `Semaphore(4)` 限制并发不超过 4。提交 10 个也只会同时跑 4 个。

### 6.3 通过 SSE 流订阅进度

```python
import httpx
import json

with httpx.stream(
    "GET",
    f"{BASE}/api/agent/sessions/{sid}/stream",
    headers={"Authorization": f"Bearer {TOKEN}"},
) as r:
    for line in r.iter_lines():
        if not line:
            continue
        event = json.loads(line)
        if event.get("done"):
            print("Final:", event.get("result_text"))
            break
        print(f"[{event['role']}] {event.get('content', '')[:100]}")
```

---

## 7. 运维

### 7.1 监控指标

- **in_flight** — 当前占用 semaphore 的 session 数（应 < max_concurrent）
- **queued** — 排队等待的 session 数（持续增长 → 需要扩容）
- **failure rate** — failed / total，告警阈值 > 5%
- **p99 duration** — 单 session 完成时间，> per_session_timeout → 大多数超时

### 7.2 日志

所有 session 结束（不论成功失败）会写一行到 `data/agent_audit.log`：

```json
{"ts":"2026-06-27T10:00:42Z","session_id":"agt_xxx","tenant_id":"alice","model":"claude-sonnet-4-6","status":"completed","turn_count":6,"duration_s":41.2,"messages":14,"error":null}
```

可用于：审计、计费、问题复盘、模型质量回溯。

### 7.3 优雅关闭

`SIGTERM` → `agent_service.stop()` 取消所有 in-flight task。subprocess 会被 Python GC 回收，CLI 进程退出码非零但下次启动可恢复（会话状态本身是 ephemeral in-memory）。

> **生产建议**：把 session 元数据持久化到 Postgres，重启后从数据库恢复；当前 MVP 是内存态，重启会丢。

### 7.4 已知限制

| 限制 | 缓解 |
|---|---|
| 没有顶层 session 超时（SDK 层） | 用 `per_session_timeout_seconds` + `asyncio.wait_for` 兜底 |
| 单 session 内存随轮数线性增长 | 设 `max_turns` 上限 |
| 大量并发 → 内存耗尽 | 用 `max_concurrent_sessions` 限制 |
| SDK 缺失 → 端点返回 503 | 服务继续运行，文档/配置不受影响 |

---

## 8. 故障排查

**Q: `503 Claude Agent SDK is not enabled`**  
A: 没装 SDK：`pip install claude-agent-sdk`。或 `agent_sdk.enabled: false`。重启服务。

**Q: 提交后 session 卡在 `queued` 不动**  
A: 所有 in-flight session 都未结束。看 `/api/agent/stats` — `in_flight == max_concurrent` 表明已满。等，或调大并发数。

**Q: 立刻失败 `failed`，error = "FileNotFoundError: claude"**  
A: 系统找不到 Claude Code CLI。装：`npm install -g @anthropic-ai/claude-code`。

**Q: 中文输入正常但输出乱码**  
A: 检查 `LANG`/`LC_ALL` 环境变量。容器里设 `ENV LANG=C.UTF-8`。

**Q: 关闭隔离后租户间能看到对方文件？**  
A: 把 `agent_sdk.isolated: true`。否则 SDK 会读 `~/.claude/projects/` 共享历史。

---

## 9. 文件清单

| 文件 | 作用 |
|---|---|
| `backend/app/services/agent_service.py` | 核心：semaphore + 调度 + 多租户 cwd |
| `backend/app/api/agent.py` | REST 端点：submit / get / list / cancel / stream / stats |
| `backend/app/schemas/agent.py` | Pydantic 请求/响应模型 |
| `backend/app/core/config.py` | Settings 字段（AGENT_SDK_*） |
| `config/ai.yaml` | `agent_sdk.*` 配置 |
| `requirements.txt` | `claude-agent-sdk>=0.2.111` |

---

## 10. 后续路线

- [ ] 持久化 session 元数据到 Postgres（重启可恢复）
- [ ] WebSocket 替代 NDJSON 流
- [ ] 队列溢出时自动扩容临时容器（Modal / Daytona）
- [ ] 子代理扇出：主代理自动 spawn N 个 worker 并行处理子任务
- [ ] OpenTelemetry 集成（trace 每个 session 的工具调用延迟）

📘 **相关**：
- [架构总览](架构总览.md)
- [部署指南](部署指南.md)
- [安全说明](安全说明.md)

# Elseware Prompt Studio — Web App 项目简报

## 项目定位

Elseware Prompt Studio — 将AI提示词生成器从Claude Code skill系统转为可多人使用的Web平台。

## 与Skill项目的关系

### 独立推进
- **Skill项目**（`d:\提示词skill\`）：继续用于日常提示词生成，持续迭代
- **Web App项目**（`d:\提示词skill\elseware-prompt-studio\`）：独立开发，不干扰skill工作流

### 定期同步
- Skill使用过程中产生的**新想法、新规则、新流程**需要定期同步到Web App设计
- 同步方向：Skill → Web App（单向，除非Web App开发中发现需要改skill）
- **提醒机制**：每次skill有重大迭代时，检查是否需要更新Web App的设计或架构

### 数据隔离
- Web App的项目数据（数据库、文件存储）**默认不与本地skill项目互通**
- 除非用户明确说"需要互通"或"克隆"，否则两者完全独立
- 本地skill项目的knowledge-base.md、project-config.md等**不自动同步**到Web App

## 技术栈

| 层 | 技术 | 说明 |
|----|------|------|
| 后端 | Python + FastAPI | AI生态最好，异步支持 |
| 前端 | React + TypeScript | 组件丰富，Markdown编辑器成熟 |
| 数据库 | PostgreSQL | 结构化数据+JSON字段 |
| 文件存储 | 本地磁盘 → S3兼容 | Markdown文件+多媒体资产 |
| 任务队列 | Celery + Redis | AI异步生成 |
| AI路由 | **9router** (npm) | 模型路由聚合、分级调用、格式翻译 |
| 部署 | Docker Compose | 先本地后上云 |

## AI集成架构

### 三层调用方式

```
┌─────────────────────────────────────────────────────┐
│                Elseware Prompt Studio                 │
│                   Backend (FastAPI)                   │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │            AI Service Layer                   │   │
│  │                                               │   │
│  │  ┌─────────────────────────────────────┐     │   │
│  │  │      Model Router (9router)         │     │   │
│  │  │  • Anthropic-compatible endpoint    │     │   │
│  │  │  • OpenAI-compatible endpoint       │     │   │
│  │  │  • Smart 3-tier fallback            │     │   │
│  │  │  • Format translation               │     │   │
│  │  │  • RTK token saver (-20-40%)        │     │   │
│  │  └──────────┬──────────────────────────┘     │   │
│  │             │                                │   │
│  │  ┌──────────┴──────────────────────────┐     │   │
│  │  │      Direct API (fallback)          │     │   │
│  │  │  • Anthropic SDK (Python)           │     │   │
│  │  │  • OpenAI SDK (Python)              │     │   │
│  │  └─────────────────────────────────────┘     │   │
│  │                                               │   │
│  │  ┌─────────────────────────────────────┐     │   │
│  │  │      Agent Tools (optional)         │     │   │
│  │  │  • Claude Code CLI (subprocess)     │     │   │
│  │  │  • mimo code / Hermes code          │     │   │
│  │  │  • 通过后端subprocess调用            │     │   │
│  │  └─────────────────────────────────────┘     │   │
│  └──────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

### 9router集成（推荐）

[9router](https://github.com/decolua/9router) 是一个开源的AI模型路由器（MIT协议，⭐18K+），支持：
- **40+提供商、100+模型**：Anthropic/OpenAI/Gemini/DeepSeek/Groq等
- **格式翻译**：OpenAI ↔ Claude ↔ Gemini 协议互转
- **Smart 3-tier fallback**：订阅→便宜→免费，自动降级
- **RTK Token Saver**：压缩tool输出，节省20-40% token
- **Docker部署**：一行命令启动

**部署方式：**
```bash
# Docker Compose（与Elseware Prompt Studio一起部署）
docker run -p 20128:20128 decolua/9router
```

**后端调用：**
```python
# 通过9router的OpenAI-compatible端点调用
import httpx

async def call_via_9router(prompt, model, tier):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://9router:20128/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,  # 如 "kr/claude-sonnet-4-5"
                "messages": [{"role": "user", "content": prompt}],
                "stream": True
            }
        )
        return response
```

### 分级调用策略

| 任务类型 | 模型层级 | 示例模型 | 说明 |
|----------|----------|----------|------|
| **简单任务** | Tier 1（便宜/快速） | Claude Haiku / GPT-4o-mini | 格式校验、元信息生成、简单翻译 |
| **标准任务** | Tier 2（平衡） | Claude Sonnet / GPT-4o | 提示词生成、知识库提取、风格审核 |
| **复杂任务** | Tier 3（高端） | Claude Opus / GPT-4o | 长上下文推理、复杂分镜设计、多模态分析 |
| **Agent任务** | Agent工具 | Claude Code / mimo code | 需要工具调用的复杂工作流 |

**路由逻辑：**
```python
def select_tier(task_type, context_length, needs_multimodal):
    if task_type in ["format_check", "metadata", "simple_translation"]:
        return "tier_1"  # Haiku/GPT-4o-mini
    elif task_type in ["prompt_generation", "knowledge_extract", "style_review"]:
        return "tier_2"  # Sonnet/GPT-4o
    elif context_length > 100000 or needs_multimodal or task_type == "complex_reasoning":
        return "tier_3"  # Opus/GPT-4o
    elif task_type == "agent_workflow":
        return "agent"   # Claude Code/mimo code
    else:
        return "tier_2"  # 默认
```

### Agent工具集成

Agent工具（如Claude Code、mimo code、Hermes code）可以通过后端subprocess调用：

```python
import subprocess
import asyncio

async def run_agent_task(prompt, tool="claude-code"):
    """通过subprocess调用agent工具"""
    if tool == "claude-code":
        process = await asyncio.create_subprocess_exec(
            "claude", "-p", prompt,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
    elif tool == "mimo-code":
        process = await asyncio.create_subprocess_exec(
            "mimo", "-p", prompt,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
    stdout, stderr = await process.communicate()
    return stdout.decode()
```

**Agent工具适用场景：**
- 需要多步推理的复杂任务（如从剧本构建完整知识库）
- 需要工具调用的任务（如读取文件、搜索代码库）
- 需要长上下文的任务（如分析完整剧本）

### 协议支持

| 协议 | 支持方式 | 说明 |
|------|----------|------|
| **Anthropic兼容** | 9router + 直接调用 | 9router支持格式翻译，直接调用用Anthropic SDK |
| **OpenAI兼容** | 9router + 直接调用 | 9router原生支持，直接调用用OpenAI SDK |
| **Gemini** | 9router | 通过9router的格式翻译 |
| **本地模型** | 直接调用 | 通过Ollama等本地模型服务 |

### 配置管理

```python
# AI配置示例
AI_CONFIG = {
    "router": {
        "enabled": True,
        "endpoint": "http://9router:20128/v1",
        "api_key": "from_env"
    },
    "direct": {
        "anthropic": {
            "api_key": "from_env",
            "base_url": "https://api.anthropic.com"
        },
        "openai": {
            "api_key": "from_env",
            "base_url": "https://api.openai.com/v1"
        }
    },
    "tiers": {
        "tier_1": {"model": "claude-haiku-4-5-20251001", "max_tokens": 4096},
        "tier_2": {"model": "claude-sonnet-4-5-20250514", "max_tokens": 8192},
        "tier_3": {"model": "claude-opus-4-5-20250514", "max_tokens": 16384}
    },
    "agent": {
        "tool": "claude-code",  # claude-code / mimo-code / hermes-code
        "timeout": 300
    }
}
```

## 知识库存储方案：混合模式

```
PostgreSQL（结构化数据）              文件系统（内容+资产）
├── 用户/项目/权限                    ├── knowledge-base.md
├── 角色元数据（名字/集数范围/关系）   ├── projectBrief.md
├── 场景元数据（座位布局/灯光配置）    ├── project-config.md
├── 提示词生成记录                    ├── prompts/*.md
├── 资产元数据（类型/关联/路径）       ├── scripts/*.txt
└── 人物关系表                        └── image-assets/
```

- Markdown文件保持可读性、可编辑性
- 数据库支持结构化查询
- 资产文件独立存储，数据库存引用路径和元数据
- 图片/视频上传到文件系统，后续可迁移到S3

## 核心功能

1. **项目创建引导** → 移植skill的问答流程
2. **知识库自动构建** → AI读取剧本，生成结构化数据+Markdown
3. **提示词生成** → 移植skill的7条规范+补充原则，流式输出
4. **Markdown编辑器** → 左侧编辑+右侧预览
5. **资产管理** → 图片/视频上传、与角色/场景关联
6. **多人协作** → 用户认证、项目共享、权限管理

**完整功能清单：** 见 [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md)（9大类、50+功能项）

## 开发阶段

| 阶段 | 内容 | 周期 | 状态 |
|------|------|------|------|
| Phase 1 MVP | 项目管理+知识库+AI生成+预览 | 2-3周 | 🔲 未开始 |
| Phase 2 多用户 | 认证+权限+资产管理 | 2周 | 🔲 未开始 |
| Phase 3 多模型 | 流式生成+版本管理 | 2周 | 🔲 未开始 |
| Phase 4 可视化 | 关系图+布局编辑器+协作 | 2周 | 🔲 未开始 |

## 待确认事项

- [ ] AI API Key的管理方式（环境变量/数据库加密存储）
- [ ] 前端Markdown编辑器选型（Monaco Editor / CodeMirror / TipTap）
- [ ] 资产存储的初始容量规划
- [ ] 多用户场景下的并发生成限制

## 变更日志

| 日期 | 变更 |
|------|------|
| 2026-06-27 | 项目创建，架构设计完成 |

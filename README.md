# Elseware Prompt Studio
## 当前仓库仅用作概念梳理和验证，并不能应用于生产或测试环境。
## This project is currently under a very early concept validation. Not guaranteed for any of its function.
> AI 镜头提示词生成、标注、质量追踪与导出工具 — 为短剧/影视工业化场景设计。

[![Status](https://img.shields.io/badge/status-MVP-yellow)]()
[![Python](https://img.shields.io/badge/python-3.11+-blue)]()
[![React](https://img.shields.io/badge/react-18-61dafb)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## ✨ 核心能力

- 🎬 **镜头提示词生成** — 多模型路由（Claude Opus / Sonnet / Haiku），多 Tier 成本与质量分级
- 🏷️ **标注与修改** — 每个 batch 记录生成次数、人工修改、修改后版本
- 📊 **7 维度质量比对** — 后台异步调用大模型对原版 vs 修改版做差异分析并打分（0-5）
- 📦 **数据导出** — JSON / JSONL / Markdown，按 batch / 集 / 剧 / 自定义范围导出，可直接用作后训练数据集
- ⚙️ **YAML 配置系统** — 全局 + 每模块独立配置文件，UI 实时双向同步，文件冲突以磁盘为准
- 🛡️ **企业级安全** — JWT + bcrypt，TLS 1.2/1.3，CORS，HSTS，速率限制
- 🚀 **零外部依赖部署** — 所有依赖（whl、离线包、TLS 证书脚本）预打包；onboarding wizard 引导
- 🌓 **现代 UI 美学** — 大圆角、悬停微动效、跟随系统/浏览器深浅色切换

---

## 🚀 快速开始（本地）

### 一键启动（开发模式）

**Windows:**
```cmd
scripts\start-dev.bat
```

**Linux / macOS / Git Bash:**
```bash
./scripts/start-dev.sh
```

脚本会自动：
1. 创建 Python 虚拟环境（如不存在）
2. 复制 `.env.example → .env`
3. 安装 Python 依赖 + npm 依赖
4. 启动后端 (http://127.0.0.1:8000)
5. 启动前端 (http://127.0.0.1:5173)
6. 等待健康检查通过

打开浏览器访问 **http://127.0.0.1:5173**，按照 **8 步引导** 完成首次配置。

> 首次启动时没有数据库也没关系 — UI 会引导你配置数据库/Redis/AI/管理员账户。
> 在生产环境，请使用 Docker Compose 启动完整栈（含 Postgres / Redis / Nginx）。

### 停止服务

**Windows:**  `scripts\stop-dev.bat`  
**Linux/macOS:**  `./scripts/stop-dev.sh`

---

## 📖 文档目录

| 文档 | 用途 |
|---|---|
| [docs/快速上手.md](docs/快速上手.md) | 5 分钟跑起来 + 第一条标注 |
| [docs/部署指南.md](docs/部署指南.md) | 生产环境部署（Docker + Nginx + TLS） |
| [docs/配置系统.md](docs/配置系统.md) | YAML 配置层级、修改方式、冲突解决 |
| [docs/标注与导出.md](docs/标注与导出.md) | 标注流程、7 维度比对、导出用于微调 |
| [docs/架构总览.md](docs/架构总览.md) | 系统架构、数据流、模块划分 |
| [docs/安全说明.md](docs/安全说明.md) | 加密、认证、HTTPS、速率限制 |
| [docs/Agent集成.md](docs/Agent集成.md) | Claude Agent SDK 并发托管方案 |
| [config/CONFIG-GUIDE.md](config/CONFIG-GUIDE.md) | 配置文件路径速查 |

---

## 🧱 技术栈

| 层 | 技术 |
|---|---|
| 前端 | React 18 + Vite + TypeScript + Tailwind CSS + Zustand + Recharts + Lucide |
| 后端 | FastAPI + Uvicorn + SQLAlchemy 2 (async) + Pydantic v2 |
| 数据库 | PostgreSQL 16 |
| 缓存/队列 | Redis 7 |
| AI 路由 | 9router（可选）— 支持 Claude / GPT / Gemini / OSS 模型聚合 |
| 反向代理 | Nginx 1.27 (TLS 1.2/1.3) |
| 认证 | JWT (HS256) + bcrypt + RBAC |
| 部署 | Docker Compose / 裸机 systemd |

---

## 📁 项目结构

```
elseware-prompt-studio/
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── api/             # 路由：config, onboard, annotations
│   │   ├── core/            # 配置、认证、中间件、安全
│   │   ├── models/          # 数据模型
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # 业务逻辑（标注、比对、导出）
│   │   ├── tasks/           # 后台任务（比对队列）
│   │   ├── ai/              # AI 调用封装
│   │   └── main.py          # FastAPI 入口
│   ├── alembic/             # 数据库迁移
│   └── Dockerfile
├── frontend/                 # React 前端
│   ├── src/
│   │   ├── api/             # API 客户端
│   │   ├── components/      # UI 组件
│   │   │   ├── theme/       # 主题系统（跟随系统深浅色）
│   │   │   ├── layout/      # 布局
│   │   │   ├── ui/          # 基础组件 (Button/Card/Input/Badge/Tabs)
│   │   │   ├── config/      # 配置面板
│   │   │   ├── onboard/     # 引导向导
│   │   │   └── annotations/ # 标注列表/比对/导出
│   │   ├── pages/           # 页面
│   │   ├── stores/          # Zustand 状态
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
├── config/                   # YAML 配置文件（每个模块独立）
│   ├── global.yaml
│   ├── database.yaml
│   ├── redis.yaml
│   ├── security.yaml
│   ├── ai.yaml
│   ├── storage.yaml
│   ├── onboarding.yaml
│   ├── modules/             # 模块独立配置
│   │   ├── prompts.yaml
│   │   ├── knowledge-base.yaml
│   │   └── annotation.yaml
│   └── CONFIG-GUIDE.md      # 配置文件路径速查
├── nginx/                    # Nginx 反向代理 + TLS
│   ├── nginx.conf
│   └── conf.d/
├── scripts/                  # 启动/部署/证书脚本
│   ├── start-dev.bat / .sh
│   ├── stop-dev.bat / .sh
│   ├── bundle-offline.sh    # 离线打包依赖
│   ├── generate-dev-certs.sh
│   └── setup-letsencrypt.sh
├── docs/                     # 中文文档
├── data/                     # 运行时数据（自动创建）
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🤝 贡献与许可

MIT License. 详见 `LICENSE` 文件。

---

## 📮 反馈

遇到问题？请在项目内提交 issue 或联系开发团队。

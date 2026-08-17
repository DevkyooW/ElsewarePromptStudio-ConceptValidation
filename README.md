# Elseware Prompt Studio

面向影视、短剧与视觉内容生产的 AI 工作台。系统将剧本版本、规则/语义拆解、场次摘要、Agent 工作流、VFX 资料、生图 Hub、异步任务、权限、额度和使用统计整合在同一项目空间。

当前系统版本只读取 [`config/global.yaml`](config/global.yaml) 中的 `version`，不再在多个位置维护版本号。

## 架构

```text
浏览器
  │ HTTP / 可选 HTTPS
  ▼
Nginx ── 静态 React 前端
  ├── /api/* ───── FastAPI ── PostgreSQL
  │                    ├────── Redis / 后台队列
  │                    ├────── data/ 持久化文件
  │                    └────── OpenCode Runner（隔离执行）
  └── /router/* ── 9Router（仅通过 Nginx 暴露）
```

LLM（Agent）提供商与图片生成提供商是两套隔离配置。用户自定义 LLM 接入点仅归本人使用；生图 Hub 统一向系统内各生图入口提供模型、权限、任务和额度能力。

## 生产环境首次部署

推荐 Linux x86_64/arm64、2 核 CPU、4 GB 内存、20 GB 可用磁盘。最低可在 2 GB 内存运行，部署脚本会在低内存主机上创建 swap。需要 root/sudo、互联网连接，以及防火墙放行准备使用的端口。

默认部署策略是所有通用环境都能工作的“服务器 IP + HTTP + 80 端口”。它不要求域名或证书，也不会暴露 PostgreSQL、Redis、后端、OpenCode Runner 或 9Router 的内部端口。

```bash
git clone <repository-url> elseware-prompt-studio
cd elseware-prompt-studio
sudo bash deploy.sh
```

脚本会安装 Docker Compose、生成独立的数据库/Redis/JWT 密钥、构建前后端、启动全部服务并等待 `/health` 成功。安装完成后访问：

```text
http://服务器IP/
```

首次打开按引导创建管理员。检查状态与日志：

```bash
docker compose ps
curl -fsS http://127.0.0.1/health
docker compose logs -f backend
```

重复执行 `sudo bash deploy.sh` 是升级模式，会保留 `.env`、`config/`、`data/` 和 Docker 数据卷。生产升级前仍应先执行系统备份。

## 网络访问与 HTTPS

网络入口由三层共同决定：Docker 的宿主机端口映射、Nginx server block、后端的 CORS/Trusted Hosts/SSL 状态。只改其中一项会产生“页面能开但 API 失败”“登录失败”或 Nginx 无法启动等问题。因此必须使用统一入口 [`scripts/elsewarectl`](scripts/elsewarectl)，它会校验输入、先执行 `nginx -t`、失败时恢复旧配置，再重建后端与 Nginx。

### 恢复为 IP + HTTP（救援模式）

以下命令可在网页完全打不开时通过 SSH 执行。`full open` 指接受任意 Host 和 Origin，目的是恢复管理入口；恢复后建议尽快配置明确域名。

```bash
cd /opt/elseware                 # 替换为实际安装目录
sudo scripts/elsewarectl network reset-ip
```

更换 HTTP 端口，例如 8080：

```bash
sudo scripts/elsewarectl network reset-ip 8080
```

随后访问 `http://服务器IP:8080/`，并同步放行云安全组/主机防火墙。此命令是网络配置错误后的固定逃生通道，不依赖网页可用。

### 使用域名或更换端口

先确保 DNS 的 A/AAAA 记录指向服务器，再进入域名 HTTP 模式：

```bash
sudo scripts/elsewarectl network domain studio.example.com
```

指定外部 HTTP/HTTPS 端口：

```bash
sudo scripts/elsewarectl network domain studio.example.com 8080 8443
```

端口必须在 1–65535 内且不能相同。非标准端口需要在 URL 中显式填写。

### ACME 自动证书

HTTP-01 要求域名已解析到本机，并且公网可直接访问 80 端口：

```bash
sudo scripts/elsewarectl cert acme studio.example.com admin@example.com
```

命令先启用 ACME challenge 路径，签发成功后才切换 HTTPS；签发失败不会把当前 HTTP 管理入口替换成不可启动的 TLS 配置。证书保存在 `/etc/letsencrypt`。应为续期配置定时任务；仓库内的 `deploy/tls/renew-certs.sh` 可用于续期后校验并重载 Nginx。

HTTP-01 不适合外部 80 端口不可达的网络。仓库保留阿里云 DNS-01 支持；其他 DNS 服务商需要增加对应 API hook，不能用同一套凭据通用完成。

### 导入已有证书

支持 PEM 格式证书链和未加密私钥。工具会验证 PEM、校验证书与私钥是否匹配，并设置权限：

```bash
sudo scripts/elsewarectl cert import studio.example.com /path/fullchain.pem /path/privkey.pem
```

不建议在网页中粘贴私钥：当前后端是非特权容器，让网页直接修改宿主机 Nginx、端口和 `/etc/letsencrypt` 必须授予 Docker socket 或 root helper，任何后台漏洞都会因此升级为宿主机控制权。当前安全实现以 SSH/终端工具为准；“设置 → 网络访问”的安全落地需要后续增加独立、最小权限、带一次性授权和审计的宿主机守护进程，不能直接由 Web API 执行 shell。

## 配置冲突与运行规则

- `.env` 是容器启动参数和网络安全边界的权威来源。
- `nginx/conf.d/default.conf` 是实际入口路由的权威来源。
- `deploy.state` 记录部署工具上次成功应用的网络模式。
- `config/*.yaml` 管理应用业务配置；网页保存经过串行文件队列和 schema 校验。
- 网络配置必须由 `elsewarectl` 原子应用，不与通用 YAML 编辑器混写。
- 新 Nginx 配置先校验，失败回滚；后端健康检查通过才视为切换成功。
- `.env` 的环境变量优先于 YAML 中同名运行参数。排障时应先看容器实际环境，而不是只看页面显示值。

如果网页设置与磁盘文件冲突，配置中心会显示冲突信息；业务 YAML 以磁盘文件为准重新加载。网络入口配置不采用这一自动覆盖逻辑，避免一次错误保存切断管理连接。

## 备份与导出

系统专用备份包含 PostgreSQL 自定义格式 dump、`data/`、`config/`、Nginx、`.env` 和部署状态，包含密钥与用户数据，文件权限为 `600`：

```bash
sudo scripts/elsewarectl backup system
sudo scripts/elsewarectl backup system /mnt/backup
```

明文/数据文件导出仅收集项目、工作区、资产、生图任务和 VFX 等可读文件，主动排除 `.env`、数据库凭据和提供商 API Key：

```bash
sudo scripts/elsewarectl backup plain
sudo scripts/elsewarectl backup plain /mnt/export
```

默认输出目录是 `data/backups/`。下载到本机：

```bash
scp root@服务器IP:/opt/elseware/data/backups/elseware-system-*.tar.gz ./
```

系统备份用于灾难恢复；明文导出用于迁移、审阅或人工归档，二者不能互相替代。恢复系统备份前应停止写入并验证归档完整性。

## 本地开发

Windows：

```cmd
scripts\start-dev.bat
```

Linux/macOS：

```bash
./scripts/start-dev.sh
```

前端默认 `http://127.0.0.1:5173`，后端默认 `http://127.0.0.1:8000`。生产环境不要使用开发服务器。

## 常用维护命令

```bash
docker compose ps
docker compose logs --tail=200 backend nginx
docker compose restart backend
docker compose up -d --build
docker compose down                 # 保留数据卷
```

不要执行 `docker compose down -v`，除非明确要删除数据库、Redis 和 9Router 持久化数据。

## 主要目录

| 路径 | 内容 |
|---|---|
| `backend/` | FastAPI API、服务、队列与持久化逻辑 |
| `frontend/` | React/Vite 用户界面 |
| `config/` | 全局、AI、生图、安全与模块 YAML |
| `data/` | 项目、资产、任务及其他运行数据 |
| `deploy/` | IP、域名、HTTPS Nginx 模板与 ACME hook |
| `scripts/elsewarectl` | 网络救援、证书和备份控制入口 |
| `docker-compose.yml` | 通用生产容器编排 |

## 安全提示

- `.env`、系统备份和证书私钥不得提交 Git 或发送到不可信位置。
- 生产环境完成救援后，应从 full-open IP 模式切换到明确域名和 HTTPS。
- 数据库、Redis、Runner 与 9Router 默认只在 Docker 内部网络通信。
- 云安全组和系统防火墙仍需由服务器管理员配置，应用无法代替云厂商放行端口。

项目使用 MIT License，详见 [`LICENSE`](LICENSE)。

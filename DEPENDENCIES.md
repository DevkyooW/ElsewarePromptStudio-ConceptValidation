# Elseware Prompt Studio — Dependencies Documentation

All dependencies with version, purpose, and security notes.

---

## Local Dependency Check

Run this from the project root on Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check-dependencies.ps1
```

The checker verifies Python imports, npm packages, Docker availability, the
9router `/models` endpoint, and optional `claude-agent-sdk` support.

Integration notes:

- 9router is integrated through `docker-compose.yml` as the `9router` service
  under the `full` profile and through `config/ai.yaml -> router.endpoint`.
- Docker must be installed and available in `PATH` before 9router can be pulled
  or started locally.
- `claude-agent-sdk` is optional at runtime. If it is missing, `/api/agent/*`
  returns 503 while the rest of the app remains available.

---

## Python Dependencies (requirements.txt)

### Web Framework

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| fastapi | ≥0.115.0 | Async web framework | MIT | Input validation via Pydantic |
| uvicorn[standard] | ≥0.34.0 | ASGI server | BSD-3 | Production: run behind nginx |
| python-multipart | ≥0.0.18 | File upload parsing | MIT | Validates MIME types |

### Database

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| sqlalchemy | ≥2.0.0 | ORM + SQL toolkit | MIT | Prevents SQL injection via parameterized queries |
| asyncpg | ≥0.30.0 | Async PostgreSQL driver | Apache-2.0 | TLS connections to PostgreSQL supported |
| alembic | ≥1.14.0 | Database migrations | MIT | Version-controlled schema changes |

### AI SDKs

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| anthropic | ≥0.42.0 | Anthropic Claude API | MIT | API keys stored in env vars |
| openai | ≥1.58.0 | OpenAI API | Apache-2.0 | API keys stored in env vars |
| httpx | ≥0.28.0 | Async HTTP client | BSD-3 | TLS verification enabled by default |

### Task Queue

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| celery[redis] | ≥5.4.0 | Distributed task queue | BSD-3 | Redis auth via password |
| redis | ≥5.2.0 | Redis client | MIT | Password authentication |

### Authentication & Security

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| python-jose[cryptography] | ≥3.3.0 | JWT token handling | MIT | Supports RS256/HS256; keys in env vars |
| passlib[bcrypt] | ≥1.7.4 | Password hashing | BSD-3 | bcrypt with automatic salt generation |
| cryptography | ≥43.0.0 | Crypto primitives | Apache-2.0/BSD-3 | Industry-standard; regular security updates |
| slowapi | ≥0.1.9 | Rate limiting | MIT | Per-IP rate limiting; Redis backend |
| python-dotenv | ≥1.0.1 | Env var loading | BSD-3 | Secrets never committed to repo |

### Markdown

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| markdown | ≥3.7 | Markdown parsing | BSD-3 | Sanitize output to prevent XSS |
| pygments | ≥2.18.0 | Syntax highlighting | BSD-2 | Code block rendering |

### Utilities

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| pydantic | ≥2.10.0 | Data validation | MIT | Input sanitization at API boundary |
| pydantic-settings | ≥2.6.0 | Settings management | MIT | Type-safe config from env vars |
| aiofiles | ≥24.1.0 | Async file I/O | Apache-2.0 | Non-blocking file operations |
| python-magic | ≥0.4.27 | MIME type detection | MIT | Validates uploaded file types |

### Development

| Package | Version | Purpose | License | Security Notes |
|---------|---------|---------|---------|----------------|
| pytest | ≥8.3.0 | Testing framework | MIT | |
| pytest-asyncio | ≥0.24.0 | Async test support | Apache-2.0 | |
| black | ≥24.10.0 | Code formatter | MIT | |
| ruff | ≥0.8.0 | Linter | MIT | |

---

## Infrastructure Dependencies (Docker)

### Nginx

| Component | Version | Purpose | License | Security Notes |
|-----------|---------|---------|---------|----------------|
| nginx | 1.27-alpine | Reverse proxy + TLS | BSD-2 | TLS 1.2/1.3 only; security headers |

**Nginx modules used:**
- `ngx_http_ssl_module` — TLS termination
- `ngx_http_limit_req_module` — Rate limiting
- `ngx_http_limit_conn_module` — Connection limiting
- `ngx_http_headers_module` — Security headers
- `ngx_http_gzip_module` — Response compression

### PostgreSQL

| Component | Version | Purpose | License | Security Notes |
|-----------|---------|---------|---------|----------------|
| postgres | 16-alpine | Primary database | PostgreSQL | Password auth; TLS connections |

**Security configuration:**
- Password authentication (SCRAM-SHA-256)
- No external port exposure (internal network only)
- Regular backups recommended

### Redis

| Component | Version | Purpose | License | Security Notes |
|-----------|---------|---------|---------|----------------|
| redis | 7-alpine | Cache + rate limit store | BSD-3 | Password required; no external port |

**Security configuration:**
- `requirepass` enabled
- No external port exposure
- Used for: session cache, rate limit counters, task queue

### 9router (Optional)

| Component | Version | Purpose | License | Security Notes |
|-----------|---------|---------|---------|----------------|
| 9router | latest | AI model router | MIT | API key authentication |

### Certbot (Production)

| Component | Version | Purpose | License | Security Notes |
|-----------|---------|---------|---------|----------------|
| certbot | latest | Let's Encrypt client | Apache-2.0 | Auto-renewal; ACME protocol |

---

## TLS/SSL Configuration

### Supported Protocols

| Protocol | Status | Notes |
|----------|--------|-------|
| TLS 1.0 | ❌ Disabled | Deprecated, insecure |
| TLS 1.1 | ❌ Disabled | Deprecated, insecure |
| TLS 1.2 | ✅ Enabled | Minimum for security |
| TLS 1.3 | ✅ Enabled | Preferred, fastest handshake |

### Cipher Suites (nginx)

```
ECDHE-ECDSA-AES128-GCM-SHA256
ECDHE-RSA-AES128-GCM-SHA256
ECDHE-ECDSA-AES256-GCM-SHA384
ECDHE-RSA-AES256-GCM-SHA384
ECDHE-ECDSA-CHACHA20-POLY1305
ECDHE-RSA-CHACHA20-POLY1305
DHE-RSA-AES128-GCM-SHA256
DHE-RSA-AES256-GCM-SHA384
```

All suites use:
- Forward secrecy (ECDHE/DHE)
- Authenticated encryption (GCM/CHACHA20-POLY1305)
- Strong key lengths (128/256-bit)

### Certificate Management

| Environment | Method | Auto-Renewal |
|-------------|--------|--------------|
| Development | Self-signed (`scripts/generate-dev-certs.sh`) | Manual |
| Production | Let's Encrypt (`scripts/setup-letsencrypt.sh`) | Cron job (every 60 days) |

---

## Security Features Summary

### Authentication

- **JWT tokens** (HS256, configurable to RS256)
- **bcrypt password hashing** (automatic salt, configurable rounds)
- **Role-based access control** (admin/editor/viewer)
- **Token expiration** (7-day access, 30-day refresh)

### Network Security

- **HTTPS enforced** (HTTP → HTTPS redirect)
- **TLS 1.2+ only** (no legacy protocols)
- **HSTS** (1-year max-age, includeSubDomains)
- **Security headers** (CSP, X-Frame-Options, X-Content-Type-Options, etc.)

### Rate Limiting

| Endpoint | Rate | Burst | Purpose |
|----------|------|-------|---------|
| General API | 60/min | 20 | Normal usage |
| Auth endpoints | 5/min | 5 | Brute force prevention |
| AI endpoints | 2/min | 5 | Cost control |

### Input Validation

- **Pydantic models** validate all API inputs
- **SQLAlchemy ORM** prevents SQL injection
- **File type validation** via python-magic
- **Request size limits** (50MB max body)

### Container Security

- **Non-root user** in Docker container
- **Minimal base image** (python:3.12-slim)
- **Multi-stage build** (no build tools in production)
- **Health checks** for all services

---

## Version Pinning Strategy

| Category | Strategy | Reason |
|----------|----------|--------|
| Web framework | `>=` minor | Get security patches |
| Database | `>=` minor | Stability + security |
| AI SDKs | `>=` minor | API compatibility |
| Security libs | `>=` patch | Security fixes |
| Dev tools | `>=` minor | Not in production |

All versions use `>=` to allow security patches while preventing breaking changes.

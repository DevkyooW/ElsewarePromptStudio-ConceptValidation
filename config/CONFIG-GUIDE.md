# Configuration Guide

All configuration files are in the `config/` directory.

## File Map

| File | Purpose | GUI Location | Overrides |
|------|---------|--------------|-----------|
| `global.yaml` | App name, debug, log level | Settings → General | Hardcoded defaults |
| `database.yaml` | PostgreSQL connection | Settings → Database | `.env` secrets |
| `redis.yaml` | Redis connection | Settings → Redis | `.env` secrets |
| `security.yaml` | JWT, CORS, rate limits, TLS, headers | Settings → Security | `.env` secrets |
| `ai.yaml` | AI models, 9router, direct API | Settings → AI | `.env` secrets |
| `storage.yaml` | File paths, upload limits | Settings → Storage | — |
| `modules/prompts.yaml` | Prompt generation rules | Settings → Prompts | — |
| `modules/knowledge-base.yaml` | Knowledge base rules | Settings → Knowledge Base | — |
| `onboarding.yaml` | Onboard wizard state | — | — |

## Directory Structure

```
config/
├── CONFIG-GUIDE.md          # This file
├── global.yaml              # Global app settings
├── database.yaml            # PostgreSQL connection
├── redis.yaml               # Redis connection
├── security.yaml            # Security settings
├── ai.yaml                  # AI configuration
├── storage.yaml             # Storage settings
├── onboarding.yaml          # Onboard state (auto-managed)
└── modules/                 # Feature-specific configs
    ├── prompts.yaml         # Prompt generation rules
    └── knowledge-base.yaml  # KB building rules
```

## Precedence Rules

Configuration values are resolved in this order (highest priority first):

1. **`config/modules/*.yaml`** — Feature-specific overrides
2. **`config/*.yaml`** — Global config files
3. **`.env`** — Secrets only (API keys, passwords)
4. **Hardcoded defaults** — In `backend/app/core/config_schemas.py`

## Conflict Resolution

If a config file is modified externally while the app is running:

- The **file version always wins** by default
- GUI will show a conflict warning via `GET /api/config/conflicts`
- User can choose:
  - **Keep File Version** — Reload from disk
  - **Overwrite** — Write in-memory version to file

## Backup System

Every config save creates a backup:

- `config/global.yaml` → `config/global.yaml.bak`
- Last 3 backups are kept: `.bak`, `.bak.1`, `.bak.2`
- Oldest backup is automatically deleted

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/config/` | GET | Get all config (merged) |
| `/api/config/{section}` | GET | Get one section |
| `/api/config/{section}` | PUT | Save one section |
| `/api/config/{section}/schema` | GET | Get JSON schema for GUI |
| `/api/config/validate` | POST | Dry-run validation |
| `/api/config/conflicts` | GET | Detect conflicts |
| `/api/config/conflicts/resolve` | POST | Resolve conflict |
| `/api/config/guide` | GET | This file content |

## Onboarding Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/onboard/status` | GET | Current onboard status |
| `/api/onboard/check` | GET | Is onboarding needed? |
| `/api/onboard/steps` | GET | All steps with status |
| `/api/onboard/step/{id}` | POST | Complete a step |
| `/api/onboard/preflight` | POST | Run connectivity checks |
| `/api/onboard/admin` | POST | Create admin account |
| `/api/onboard/complete` | POST | Finalize onboard |
| `/api/onboard/reset` | POST | Reset onboard state |

## Secrets Management

Sensitive values (API keys, passwords) should be stored in `.env`:

```bash
# .env (not committed to git)
JWT_SECRET_KEY=your-secret-key-here
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
POSTGRES_PASSWORD=your-db-password
REDIS_PASSWORD=your-redis-password
```

The `.env` file is loaded by pydantic-settings and takes precedence for empty YAML values.

## Adding New Config Sections

1. Add Pydantic schema to `backend/app/core/config_schemas.py`
2. Register in `SCHEMA_REGISTRY` or `MODULE_SCHEMA_REGISTRY`
3. Create YAML file in `config/` or `config/modules/`
4. GUI form is auto-generated from the JSON schema

## Offline Deployment

For servers without internet access:

1. Run `scripts/bundle-offline.sh` on a connected machine
2. Copy the `offline-bundle/` directory to the target server
3. Run `scripts/deploy.sh` on the target server
4. Complete the onboarding wizard in the browser

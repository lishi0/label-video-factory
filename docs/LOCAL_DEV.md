# 本地启动（Windows）

Web 和 API **不会自动运行**，需要分别启动。

## 最快方式（两个终端）

**终端 1 — API（端口 8001，避开 Docker 占用的 8000）**

```powershell
cd "D:\video automation\apps\api"
python run_dev.py
```

**终端 2 — Web（端口 3001）**

```powershell
cd "D:\video automation"
pnpm dev:web
```

浏览器打开：**http://localhost:3001**

或在仓库根目录：

```powershell
pnpm dev:api   # 终端 1
pnpm dev:web   # 终端 2
```

### 演示账号（本地测试）

登录页：**http://localhost:3001/login**

若无法注册，在 `apps/api` 执行：

```powershell
python scripts/seed_demo_user.py
```

| 字段 | 值 |
|------|-----|
| 邮箱 | `demo@example.com` |
| 密码 | `demo12345` |
| 角色 | 组织管理员 |

若登录仍失败，先确认 API 已重启（修改 `.env` 后必须重启 `python run_dev.py`），且 `http://localhost:8001/ready` 中 `postgres` 为 `ok`。

## 检查是否正常

| 地址 | 期望结果 |
|------|----------|
| http://localhost:3001 | 首页（200） |
| http://localhost:8001/health | `{"status":"ok","service":"api",...}` |
| http://localhost:8001/docs | Swagger 文档 |

PowerShell 检查端口：

```powershell
netstat -ano | findstr ":3001"
netstat -ano | findstr ":8001"
```

应看到 `LISTENING`。

## 常见问题

### 3001 打不开

**原因**：Next.js 未启动。改端口不会自动起服务，必须先运行 `pnpm dev:web`。

### 8000 被占用

Docker 或其他项目常占用 8000。本项目本地 API 默认改用 **8001**（见 `.env` 与 `apps/web/.env.local`）。

### 首页显示 API 未连接

1. 确认 API 在 8001 运行：`Invoke-WebRequest http://localhost:8001/health`
2. 若刚改 `.env.local`，需**重启** `pnpm dev:web`
3. 需要数据库时：`docker compose up -d postgres redis` 后 `cd apps/api && python -m alembic upgrade head`

### 登录失败 / 数据库连接失败

**常见原因**：本机 **5432** 已被其他项目的 PostgreSQL 占用（例如 `ai-sales-os-postgres-1`）。  
本项目 Docker 将 Postgres 映射到 **5433**，Redis 映射到 **6380**，请确认 `.env` 中：

```env
DATABASE_URL=postgresql+asyncpg://lvf:lvf_dev_password@localhost:5433/label_video_factory
REDIS_URL=redis://localhost:6380/0
```

启动并迁移：

```powershell
docker compose up -d postgres redis
cd apps/api
python -m alembic upgrade head
```

验证连接：

```powershell
cd apps/api
python -c "import asyncio; from app.health import check_postgres; from app.database import engine; print(asyncio.run(check_postgres(engine)))"
```

若仍失败，检查端口占用：

```powershell
netstat -ano | findstr ":5433"
docker compose ps
```

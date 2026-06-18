# Label Video Factory

标签打印机行业智能短视频生产系统 — Monorepo 基础设施（Phase 0）。

完整规格见 [SPEC.md](./SPEC.md)，架构见 [docs/architecture/OVERVIEW.md](./docs/architecture/OVERVIEW.md)。

## 目录结构

```
apps/
  api/          FastAPI 后端（/health, /ready）
  web/          Next.js 前端（API 连接状态页）
workers/
  celery-worker/  Celery 示例任务
packages/
  shared-types/   跨端 TypeScript 类型
infra/docker/     Docker 构建文件
docs/architecture/ 架构文档
video_auto_editor/  早期 CLI 粗剪原型（legacy）
```

## 环境要求

- Node.js 20+
- pnpm 10+
- Python 3.12+
- Docker Desktop（PostgreSQL / Redis / MinIO）

## 快速启动

### 1. 复制环境变量

```powershell
Copy-Item .env.example .env
```

### 2. 启动基础设施

```powershell
docker compose up -d postgres redis minio minio-init
```

### 3. 安装依赖

```powershell
pnpm install
pip install -r apps/api/requirements.txt
pip install -r workers/celery-worker/requirements.txt
```

### 4. 数据库迁移

```powershell
cd apps/api
alembic upgrade head
cd ../..
```

### 5. 启动开发服务

```powershell
# 终端 1 — API
cd apps/api
python run_dev.py

# 终端 2 — Web（端口 3001，避免与 3000 冲突）
pnpm --filter @lvf/web dev

# 终端 3 — Worker（可选）
cd workers/celery-worker
celery -A worker.celery_app worker --loglevel=info
```

访问 http://localhost:3001 查看 API 连接状态。

本地启动说明见 [docs/LOCAL_DEV.md](./docs/LOCAL_DEV.md)。

**注意**：Web（3001）和 API（8001）需各开一个终端手动启动；8000 常被 Docker 占用，本地 API 默认使用 **8001**。

### 一键 Docker（全部服务）

```powershell
docker compose up --build
```

## 健康检查

| 服务 | 端点 |
|------|------|
| API | http://localhost:8001/health |
| API 就绪 | http://localhost:8001/ready |
| MinIO 控制台 | http://localhost:9001 |

## 测试

```powershell
# API
cd apps/api && pytest -q

# Worker（eager 模式，无需 Redis）
cd workers/celery-worker && pytest -q

# Web 类型检查
pnpm --filter @lvf/web typecheck

# 全部（Turbo）
pnpm test
```

## 停止服务

```powershell
docker compose down
```

## 实施阶段

- **Phase 0** ✅ Monorepo、Docker、健康检查、CI
- **Phase 2** ✅ 热点搜索、关键词、参考视频评分
- **Phase 3** ✅ AI 脚本与模板、拍摄清单
- **Phase 4** ✅ 素材中心（上传、S3/本地存储、FFprobe、片段分析）
- **Phase 5** ✅ 时间轴匹配、FFmpeg 9:16 渲染、预览水印
- **Phase 6** ✅ 审核批注、版本管理、MP4/SRT/元数据导出
- **Phase 7** ✅ 发布记录、表现数据回流、模板优化洞察

### Phase 1 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/auth/register` | 注册组织 + 管理员 |
| POST | `/api/v1/auth/login` | 登录 |
| GET | `/api/v1/auth/me` | 当前用户 |
| CRUD | `/api/v1/brands` | 品牌管理 |
| CRUD | `/api/v1/products` | 产品管理 |
| CRUD | `/api/v1/projects` | 项目管理 |

### Phase 4 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/projects/{id}/assets` | 上传素材（multipart） |
| GET | `/api/v1/projects/{id}/assets` | 素材列表 |
| GET | `/api/v1/assets/{id}` | 素材详情 + 片段 |
| PATCH | `/api/v1/assets/{id}` | 更新标签/关联拍摄任务 |
| POST | `/api/v1/assets/{id}/analyze` | 重新 FFprobe 分析 |
| DELETE | `/api/v1/assets/{id}` | 删除素材 |

默认使用本地存储（`data/assets`）。生产或联调 MinIO 时设置 `ASSET_STORAGE_BACKEND=s3`。

### Phase 5 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/projects/{id}/timeline/generate` | 模板 + 素材自动匹配 |
| GET | `/api/v1/projects/{id}/timeline` | 最新时间轴 |
| GET | `/api/v1/timelines/{id}` | 时间轴详情 |
| POST | `/api/v1/timelines/{id}/render` | FFmpeg 渲染 |
| GET | `/api/v1/projects/{id}/renders` | 渲染任务列表 |
| GET | `/api/v1/renders/{id}` | 渲染详情 |
| GET | `/api/v1/renders/{id}/file` | 下载 MP4 |

渲染输出目录：`data/renders`（可通过 `RENDER_OUTPUT_PATH` 配置）。本地渲染需要 **FFmpeg**。

### Phase 6 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/renders/{id}/publish` | 渲染结果发布为视频版本 |
| GET | `/api/v1/projects/{id}/video-versions` | 版本列表 |
| POST | `/api/v1/video-versions/{id}/submit-review` | 提交审核 |
| POST | `/api/v1/video-versions/{id}/approve` | 批准（审核员） |
| POST | `/api/v1/video-versions/{id}/reject` | 驳回 |
| POST | `/api/v1/video-versions/{id}/comments` | 时间点评论 |
| POST | `/api/v1/video-versions/{id}/export` | 多格式导出包 |
| GET | `/api/v1/exports/{id}/download/{format}` | 下载 MP4/SRT/JSON |

导出目录：`data/exports`（`EXPORT_OUTPUT_PATH`）。

### Phase 7 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/projects/{id}/publications` | 登记平台发布 |
| GET | `/api/v1/projects/{id}/publications` | 发布记录列表 |
| POST | `/api/v1/publications/{id}/metrics` | 录入表现指标 |
| GET | `/api/v1/projects/{id}/analytics/summary` | 数据汇总 |
| POST | `/api/v1/projects/{id}/analytics/insights/generate` | 生成模板优化建议 |
| GET | `/api/v1/projects/{id}/analytics/insights` | 优化建议列表 |

MVP 采用**手动录入**播放量/互动数据（不做非授权平台爬虫）。


```powershell
cd apps/api
alembic upgrade head
```

## Legacy CLI

早期粗剪 CLI 仍可用：

```powershell
python -m video_auto_editor run
```

Phase 5 将把 FFmpeg 渲染逻辑迁移到 Render Worker。

# 标签打印机行业智能短视频生产系统 — 架构总览

> 依据 `标签打印机行业智能短视频生产系统.docx` v1.0 整理

## 1. 系统目标

面向标签打印机品牌、代理商和跨境电商团队的**自动化短视频生产闭环**：

```
品牌资料 → 创建项目 → 热点搜索 → 结构分析 → 内容模式聚类
    → 原创脚本/模板 → 拍摄清单 → 素材上传/分析 → 自动匹配剪辑
    → 人工审核 → 多平台导出 → 数据回流 → 模板优化
```

**核心原则**：不复制热门视频，只提取结构（钩子、痛点、节奏、卖点顺序等），用企业自有素材生成原创内容。

## 2. 逻辑架构

```mermaid
flowchart TB
    subgraph Frontend["Web Frontend (Next.js)"]
        UI[项目步骤导航 / 审核 / 导出]
    end

    subgraph API["Backend API (FastAPI)"]
        GW[API Gateway / RBAC]
        BS[Brand Service]
        PS[Product Service]
        PRS[Project Service]
        TS[Trend Search Service]
        RA[Reference Analysis Service]
        SS[Script Service]
        TPL[Template Service]
        AS[Asset Service]
        TL[Timeline Service]
        RS[Render Service]
        RV[Review Service]
        AN[Analytics Service]
    end

    subgraph Workers["Job Queue (Celery)"]
        SW[Search Worker]
        AW[AI Worker]
        MW[Media Analysis Worker]
        TW[Transcription Worker]
        RW[Render Worker]
    end

    subgraph Data["数据层"]
        PG[(PostgreSQL + pgvector)]
        RD[(Redis)]
        S3[(S3 / MinIO)]
    end

    UI --> GW
    GW --> BS & PS & PRS & TS & RA & SS & TPL & AS & TL & RS & RV & AN
    PRS --> SW & AW & MW & TW & RW
    BS & PS & PRS --> PG
    AS & RS --> S3
    Workers --> RD & PG & S3
```

## 3. 物理目录（Monorepo）

```
label-video-factory/          # 仓库根目录
├── apps/
│   ├── web/                  # Next.js 前端
│   └── api/                  # FastAPI 后端
├── workers/
│   ├── trend-worker/
│   ├── ai-worker/
│   ├── media-worker/
│   └── render-worker/        # Phase 0 合并为单一 worker 示例
├── packages/
│   ├── shared-types/         # 跨端 TypeScript 类型
│   ├── ui/                   # shadcn/ui 组件
│   ├── config/               # 共享配置
│   ├── prompts/              # AI Prompt 版本化管理
│   └── media-schema/         # 时间轴/模板 Schema
├── infra/
│   └── docker/
├── docs/
│   ├── architecture/
│   └── api/
├── legacy/                   # 原 video_auto_editor CLI（保留）
├── docker-compose.yml
├── pnpm-workspace.yaml
├── turbo.json
├── SPEC.md
└── AGENTS.md
```

## 4. 核心数据流

| 阶段 | 输入 | 输出 |
|------|------|------|
| 热点搜索 | 关键词、平台、地区 | 参考视频列表 + trend_score |
| 结构分析 | 参考视频元数据/字幕 | hook、story_structure、shot_pacing |
| 模式聚类 | 30–60 条有效参考 | 3–5 个 content_pattern |
| 脚本生成 | 产品资料 + 模式 + 合规约束 | 校验通过的 script |
| 模板生成 | 脚本 + 平台预设 | 可执行 template (segments) |
| 素材匹配 | template + asset_segments | timeline |
| 渲染 | timeline + 品牌包装 | video_version (MP4/SRT/封面) |

## 5. 技术栈

| 层 | 选型 |
|----|------|
| Monorepo | pnpm + Turborepo |
| 前端 | Next.js, TypeScript, Tailwind, shadcn/ui, TanStack Query |
| 后端 | FastAPI, Pydantic, SQLAlchemy, Alembic |
| 数据 | PostgreSQL, Redis, MinIO (S3), pgvector |
| 任务 | Celery + Redis |
| 视频 | FFmpeg, FFprobe, OpenCV, PySceneDetect |
| AI | AIProvider 抽象（不绑定单一模型） |

## 6. 分阶段实施路线

| Phase | 名称 | 交付物 |
|-------|------|--------|
| **0** | 仓库与基础设施 | Monorepo, Docker Compose, 健康检查, CI | ✅ |
| **1** | 账户、品牌、产品与项目 | 认证, RBAC, 品牌/产品 CRUD, 项目步骤页 | ✅ |
| 2 | 热点搜索、TrendSource、评分 | ✅ |
| 3 | AI 脚本与模板、Prompt 注册表 | ✅ |
| 4 | 素材上传、S3、FFprobe | ✅ |
| 4 | 素材中心 | 上传, S3, FFprobe, 片段分析 | ✅ |
| 5 | 时间轴和渲染 | 匹配器, FFmpeg 渲染, 字幕/Logo | ✅ |
| 6 | 审核与导出 | 时间点评论, 版本管理, 多格式导出 | ✅ |
| 7 | 数据回流 | 发布记录, 表现分析, 模板优化 | ✅ |

## 7. MVP 范围边界

**必须完成**：TikTok + YouTube Shorts 模板、YouTube 搜索、人工参考链接、FFmpeg 竖屏导出、审核水印、脚本校验。

**不做**：非授权爬虫、自动 TikTok 发布、数字人、声音克隆、虚构产品视频、移动端 App。

## 8. 当前进度

- [x] 架构文档（本文件）
- [x] Phase 0：基础设施
- [x] Phase 1：认证、品牌、产品、项目
- [x] Phase 0–7：按 SPEC.md 逐步实施（MVP 闭环完成）

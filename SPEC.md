# 标签打印机行业智能短视频生产系统 — 技术规格

> 完整业务规格见仓库根目录 `标签打印机行业智能短视频生产系统.docx`  
> 架构总览见 `docs/architecture/OVERVIEW.md`

## 系统定位

面向标签打印机品牌的自动化短视频生产闭环：热点搜索 → 结构分析 → 原创脚本/模板 → 素材匹配剪辑 → 审核导出 → 数据回流。

## 技术栈（固定）

- Monorepo: pnpm + Turborepo
- 前端: Next.js, TypeScript, Tailwind, shadcn/ui
- 后端: FastAPI, SQLAlchemy, Alembic
- 数据: PostgreSQL, Redis, MinIO, pgvector
- 任务: Celery
- 视频: FFmpeg

## API 前缀

`/api/v1`（Phase 1 起）

## 分阶段交付

详见 `AGENTS.md` 与 `docs/architecture/OVERVIEW.md`。

## MVP 验收路径

创建品牌 → 产品 → 家庭收纳项目 → YouTube 搜索 → 生成脚本/模板 → 上传素材 → 渲染 9:16 审核视频 → 审核导出。

## 产品原则

1. 产品参数必须有来源，AI 不得编造
2. 热门内容只作结构参考
3. 使用企业自有素材
4. AI 输出必须 Schema 校验
5. 每次修改形成新版本
6. 组织数据严格隔离

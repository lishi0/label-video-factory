# Agent 工作规则

实施本仓库任何功能前，必须先阅读 **SPEC.md** 与本文件。

## 分阶段原则

1. 每次只完成 SPEC.md 中**一个明确 Phase**，不得提前实施下一阶段。
2. 开始编码前：检查现有实现 → 输出简短计划 → 列出主要变更文件 → 再执行。
3. 不得擅自更换 SPEC 中规定的技术栈。
4. 不得创建未要求的复杂抽象。

## 工程要求

- 数据库变更必须创建 Alembic migration。
- API 必须有请求和响应 Schema（OpenAPI）。
- 新功能必须带测试。
- 完成后运行 lint、typecheck、test。
- 更新 README 与相关文档。
- 不提交密钥或真实账号信息。
- TypeScript 不得用 `any` 绕过类型。

## Phase 对照

| Phase | 范围 |
|-------|------|
| 0 | Monorepo、Docker、健康检查、CI | ✅ |
| 1 | 认证、RBAC、品牌/产品/项目 | ✅ |
| 2 | 热点搜索、TrendSource、评分 | ✅ |
| 3 | AI 脚本与模板、Prompt 注册表 | ✅ |
| 4 | 素材上传、S3、FFprobe | ✅ |
| 5 | 时间轴、匹配、FFmpeg 渲染 | ✅ |
| 6 | 审核、导出、版本管理 | ✅ |
| 7 | 数据回流、表现分析 | ✅ |

## 遗留代码

`legacy/video_auto_editor/` 为早期 CLI 粗剪原型，Phase 5 渲染能力可复用其 FFmpeg 逻辑，但不得与 monorepo 业务 API 混写。

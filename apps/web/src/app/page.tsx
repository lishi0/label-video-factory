import Link from "next/link";

import { ApiStatus } from "@/components/api-status";
import { Button } from "@/components/ui/primitives";

const phases = [
  { id: 0, name: "仓库与基础设施", status: "已完成" },
  { id: 1, name: "账户、品牌、产品与项目", status: "已完成" },
  { id: 2, name: "热点搜索", status: "已完成" },
  { id: 3, name: "AI 脚本与模板", status: "已完成" },
  { id: 4, name: "素材中心", status: "已完成" },
  { id: 5, name: "时间轴和渲染", status: "已完成" },
  { id: 6, name: "审核与导出", status: "已完成" },
  { id: 7, name: "数据回流", status: "已完成" },
];

export default function HomePage() {
  return (
    <main className="min-h-screen">
      <div className="mx-auto max-w-4xl px-6 py-16">
        <header className="mb-10">
          <p className="text-sm font-medium text-primary">Label Video Factory</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight">
            标签打印机行业智能短视频生产系统
          </h1>
          <p className="mt-3 text-muted-foreground">
            MVP 全流程已就绪（热点搜索 → 脚本模板 → 素材剪辑 → 审核导出 → 数据回流）。本页显示 API 连接状态与实施路线图。
          </p>
        </header>

        <ApiStatus />

        <div className="mt-6 flex gap-3">
          <Link href="/login">
            <Button>登录 / 注册</Button>
          </Link>
          <Link href="/dashboard">
            <Button variant="outline">进入控制台</Button>
          </Link>
        </div>

        <section className="mt-10 rounded-lg border bg-card p-6 shadow-sm">
          <h2 className="text-lg font-semibold">实施路线图</h2>
          <ol className="mt-4 space-y-3">
            {phases.map((phase) => (
              <li
                key={phase.id}
                className="flex items-center justify-between rounded-md border px-4 py-3 text-sm"
              >
                <span>
                  <span className="font-mono text-muted-foreground">Phase {phase.id}</span>
                  <span className="ml-3">{phase.name}</span>
                </span>
                <span
                  className={
                    phase.status === "进行中"
                      ? "rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary"
                      : "rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground"
                  }
                >
                  {phase.status}
                </span>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </main>
  );
}

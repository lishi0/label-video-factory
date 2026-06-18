"use client";

import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import { Card } from "@/components/ui/primitives";

export default function DashboardPage() {
  return (
    <AppShell>
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <h2 className="font-semibold">品牌</h2>
          <p className="mt-2 text-sm text-muted-foreground">管理品牌资料、禁用词与合规声明。</p>
          <Link href="/brands" className="mt-4 inline-block text-sm text-primary">
            进入品牌中心 →
          </Link>
        </Card>
        <Card>
          <h2 className="font-semibold">产品</h2>
          <p className="mt-2 text-sm text-muted-foreground">录入产品型号、卖点与已批准声明。</p>
          <Link href="/products" className="mt-4 inline-block text-sm text-primary">
            进入产品库 →
          </Link>
        </Card>
        <Card>
          <h2 className="font-semibold">项目</h2>
          <p className="mt-2 text-sm text-muted-foreground">创建短视频项目并跟踪 11 步生产流程。</p>
          <Link href="/projects" className="mt-4 inline-block text-sm text-primary">
            进入项目列表 →
          </Link>
        </Card>
      </div>
    </AppShell>
  );
}

"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";

import type { ProjectStep } from "@lvf/shared-types";
import { cn } from "@/lib/utils";

export function ProjectStepsNav({ steps }: { steps: ProjectStep[] }) {
  const params = useParams<{ id: string }>();
  const pathname = usePathname();
  const projectId = params.id;

  return (
    <aside className="rounded-lg border bg-card p-4">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        项目步骤
      </p>
      <ol className="space-y-1">
        {steps.map((step) => {
          const href = `/projects/${projectId}/${step.key === "overview" ? "overview" : step.key}`;
          const active = pathname.includes(`/${step.key}`);
          return (
            <li key={step.step}>
              <Link
                href={href}
                className={cn(
                  "flex items-center justify-between rounded-md px-3 py-2 text-sm",
                  active && "bg-primary/10 text-primary",
                  !active && "hover:bg-muted",
                )}
              >
                <span>
                  <span className="mr-2 font-mono text-xs text-muted-foreground">{step.step}</span>
                  {step.label}
                </span>
                <span
                  className={cn(
                    "text-xs",
                    step.status === "completed" && "text-green-600",
                    step.status === "active" && "text-primary",
                    step.status === "pending" && "text-muted-foreground",
                  )}
                >
                  {step.status === "completed" ? "完成" : step.status === "active" ? "进行中" : "未开始"}
                </span>
              </Link>
              {step.blocked_reason && active && (
                <p className="px-3 pb-2 text-xs text-amber-700">{step.blocked_reason}</p>
              )}
            </li>
          );
        })}
      </ol>
      <p className="mt-4 text-xs text-muted-foreground">
        所有步骤均可随时进入，无需等待 Phase 解锁。状态仅表示推荐进度。
      </p>
    </aside>
  );
}

import type { HealthResponse, ReadyResponse } from "@lvf/shared-types";
import { cn } from "@/lib/utils";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

async function fetchJson<T>(path: string): Promise<{ ok: true; data: T } | { ok: false; error: string }> {
  try {
    const response = await fetch(`${API_URL}${path}`, { cache: "no-store" });
    if (!response.ok) {
      return { ok: false, error: `HTTP ${response.status}` };
    }
    return { ok: true, data: (await response.json()) as T };
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : "Unknown error" };
  }
}

function StatusBadge({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        ok ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800",
      )}
    >
      {label}
    </span>
  );
}

export async function ApiStatus() {
  const [health, ready] = await Promise.all([
    fetchJson<HealthResponse>("/health"),
    fetchJson<ReadyResponse>("/ready"),
  ]);

  const apiConnected = health.ok && health.data.status === "ok";

  return (
    <section className="rounded-lg border bg-card p-6 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">服务状态</h2>
        <StatusBadge ok={apiConnected} label={apiConnected ? "API 已连接" : "API 未连接"} />
      </div>

      <dl className="mt-4 grid gap-4 sm:grid-cols-2">
        <div className="rounded-md border p-4">
          <dt className="text-xs uppercase text-muted-foreground">/health</dt>
          <dd className="mt-1 font-mono text-sm">
            {health.ok ? JSON.stringify(health.data) : health.error}
          </dd>
        </div>
        <div className="rounded-md border p-4">
          <dt className="text-xs uppercase text-muted-foreground">/ready</dt>
          <dd className="mt-1 font-mono text-sm">
            {ready.ok ? JSON.stringify(ready.data) : ready.error}
          </dd>
        </div>
      </dl>

      <p className="mt-4 text-xs text-muted-foreground">API 地址：{API_URL}</p>
    </section>
  );
}

"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { clearToken, getToken } from "@/lib/api";
import type { MeResponse } from "@lvf/shared-types";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "仪表盘" },
  { href: "/brands", label: "品牌" },
  { href: "/products", label: "产品" },
  { href: "/projects", label: "项目" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    apiFetch<MeResponse>("/api/v1/auth/me")
      .then(setMe)
      .catch((err: Error) => {
        clearToken();
        setError(err.message);
        router.replace("/login");
      });
  }, [router]);

  if (!me) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-muted-foreground">
        {error ?? "加载中…"}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-muted/30">
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div>
            <p className="text-sm font-semibold">Label Video Factory</p>
            <p className="text-xs text-muted-foreground">
              {me.memberships[0]?.organization_name} · {me.user.full_name}
            </p>
          </div>
          <nav className="flex items-center gap-2">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm",
                  pathname.startsWith(item.href) ? "bg-primary/10 text-primary" : "hover:bg-muted",
                )}
              >
                {item.label}
              </Link>
            ))}
            <Button
              variant="outline"
              onClick={() => {
                clearToken();
                router.push("/login");
              }}
            >
              退出
            </Button>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch, setToken } from "@/lib/api";
import type { TokenResponse } from "@lvf/shared-types";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    const form = new FormData(event.currentTarget);

    try {
      const payload =
        mode === "login"
          ? {
              email: String(form.get("email")),
              password: String(form.get("password")),
            }
          : {
              email: String(form.get("email")),
              password: String(form.get("password")),
              full_name: String(form.get("full_name")),
              organization_name: String(form.get("organization_name")),
            };

      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const result = await apiFetch<TokenResponse>(path, {
        method: "POST",
        body: JSON.stringify(payload),
        auth: false,
      });
      setToken(result.access_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "请求失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/30 px-4">
      <Card className="w-full max-w-md">
        <h1 className="text-xl font-semibold">{mode === "login" ? "登录" : "注册组织"}</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          标签打印机行业智能短视频生产系统
        </p>

        <form className="mt-6 space-y-4" onSubmit={onSubmit}>
          {mode === "register" && (
            <>
              <div>
                <Label htmlFor="full_name">姓名</Label>
                <Input id="full_name" name="full_name" required className="mt-1" />
              </div>
              <div>
                <Label htmlFor="organization_name">组织名称</Label>
                <Input id="organization_name" name="organization_name" required className="mt-1" />
              </div>
            </>
          )}
          <div>
            <Label htmlFor="email">邮箱</Label>
            <Input id="email" name="email" type="email" required className="mt-1" />
          </div>
          <div>
            <Label htmlFor="password">密码</Label>
            <Input id="password" name="password" type="password" minLength={8} required className="mt-1" />
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
          <Button type="submit" disabled={loading} className="w-full">
            {loading ? "提交中…" : mode === "login" ? "登录" : "创建账户"}
          </Button>
        </form>

        <p className="mt-4 text-center text-sm">
          {mode === "login" ? "还没有账户？" : "已有账户？"}
          <button
            type="button"
            className="ml-1 text-primary underline"
            onClick={() => setMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? "注册" : "去登录"}
          </button>
        </p>
        <p className="mt-4 text-center text-xs text-muted-foreground">
          <Link href="/">返回首页</Link>
        </p>
      </Card>
    </div>
  );
}

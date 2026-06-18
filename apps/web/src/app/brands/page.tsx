"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Brand, Paginated } from "@lvf/shared-types";

export default function BrandsPage() {
  const [brands, setBrands] = useState<Brand[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  async function loadBrands() {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<Brand>>("/api/v1/brands");
      setBrands(data.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadBrands();
  }, []);

  async function onCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true);
    const form = new FormData(event.currentTarget);
    try {
      await apiFetch("/api/v1/brands", {
        method: "POST",
        body: JSON.stringify({
          brand_name: String(form.get("brand_name")),
          brand_code: String(form.get("brand_code") || undefined),
          primary_market: String(form.get("primary_market") || "US"),
          allowed_claims: String(form.get("allowed_claims") || "")
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      event.currentTarget.reset();
      await loadBrands();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "创建失败");
    } finally {
      setCreating(false);
    }
  }

  return (
    <AppShell>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <section>
          <h1 className="text-2xl font-semibold">品牌</h1>
          {loading && <p className="mt-4 text-sm text-muted-foreground">加载中…</p>}
          {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
          {!loading && brands.length === 0 && (
            <Card className="mt-4 text-sm text-muted-foreground">暂无品牌，请在右侧创建。</Card>
          )}
          <div className="mt-4 space-y-3">
            {brands.map((brand) => (
              <Card key={brand.id}>
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="font-medium">{brand.brand_name}</p>
                    <p className="text-xs text-muted-foreground">{brand.brand_code}</p>
                  </div>
                  <Link href={`/brands/${brand.id}`} className="text-sm text-primary">
                    编辑
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        </section>

        <Card>
          <h2 className="font-semibold">新建品牌</h2>
          <form className="mt-4 space-y-3" onSubmit={onCreate}>
            <div>
              <Label htmlFor="brand_name">品牌名称</Label>
              <Input id="brand_name" name="brand_name" required className="mt-1" />
            </div>
            <div>
              <Label htmlFor="brand_code">品牌代码</Label>
              <Input id="brand_code" name="brand_code" placeholder="NIIMBOT" className="mt-1" />
            </div>
            <div>
              <Label htmlFor="primary_market">主要市场</Label>
              <Input id="primary_market" name="primary_market" defaultValue="US" className="mt-1" />
            </div>
            <div>
              <Label htmlFor="allowed_claims">已批准声明（逗号分隔）</Label>
              <Input id="allowed_claims" name="allowed_claims" placeholder="手机编辑,无需墨水" className="mt-1" />
            </div>
            <Button type="submit" disabled={creating} className="w-full">
              {creating ? "创建中…" : "创建品牌"}
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}

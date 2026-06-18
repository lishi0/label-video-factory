"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card, Input, Label, Select } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Brand, Paginated, Product } from "@lvf/shared-types";

export default function ProductsPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  async function load() {
    setLoading(true);
    try {
      const [productData, brandData] = await Promise.all([
        apiFetch<Paginated<Product>>("/api/v1/products"),
        apiFetch<Paginated<Brand>>("/api/v1/brands"),
      ]);
      setProducts(productData.items);
      setBrands(brandData.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function onCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true);
    const form = new FormData(event.currentTarget);
    try {
      await apiFetch("/api/v1/products", {
        method: "POST",
        body: JSON.stringify({
          brand_id: String(form.get("brand_id")),
          model_name: String(form.get("model_name")),
          product_code: String(form.get("product_code") || undefined),
          product_category: String(form.get("product_category")),
          key_features: String(form.get("key_features") || "")
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      event.currentTarget.reset();
      await load();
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
          <h1 className="text-2xl font-semibold">产品</h1>
          {loading && <p className="mt-4 text-sm text-muted-foreground">加载中…</p>}
          {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
          {!loading && products.length === 0 && (
            <Card className="mt-4 text-sm text-muted-foreground">暂无产品。</Card>
          )}
          <div className="mt-4 space-y-3">
            {products.map((product) => (
              <Card key={product.id}>
                <div className="flex items-start justify-between">
                  <div>
                    <p className="font-medium">{product.model_name}</p>
                    <p className="text-xs text-muted-foreground">{product.product_code}</p>
                  </div>
                  <Link href={`/products/${product.id}`} className="text-sm text-primary">
                    编辑
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        </section>

        <Card>
          <h2 className="font-semibold">新建产品</h2>
          <form className="mt-4 space-y-3" onSubmit={onCreate}>
            <div>
              <Label htmlFor="brand_id">所属品牌</Label>
              <Select id="brand_id" name="brand_id" required className="mt-1" defaultValue="">
                <option value="" disabled>
                  选择品牌
                </option>
                {brands.map((brand) => (
                  <option key={brand.id} value={brand.id}>
                    {brand.brand_name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="model_name">型号</Label>
              <Input id="model_name" name="model_name" required className="mt-1" />
            </div>
            <div>
              <Label htmlFor="product_code">产品代码</Label>
              <Input id="product_code" name="product_code" placeholder="B21" className="mt-1" />
            </div>
            <div>
              <Label htmlFor="product_category">类别</Label>
              <Input id="product_category" name="product_category" required className="mt-1" />
            </div>
            <div>
              <Label htmlFor="key_features">核心功能（逗号分隔）</Label>
              <Input id="key_features" name="key_features" className="mt-1" />
            </div>
            <Button type="submit" disabled={creating || brands.length === 0} className="w-full">
              {creating ? "创建中…" : "创建产品"}
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card, Input, Label, Select } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Brand, Paginated, Product, Project } from "@lvf/shared-types";
import { CONTENT_TRACK_OPTIONS as TRACKS } from "@lvf/shared-types";

export default function NewProjectPage() {
  const router = useRouter();
  const [brands, setBrands] = useState<Brand[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    Promise.all([
      apiFetch<Paginated<Brand>>("/api/v1/brands"),
      apiFetch<Paginated<Product>>("/api/v1/products"),
    ])
      .then(([brandData, productData]) => {
        setBrands(brandData.items);
        setProducts(productData.items);
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "加载失败"));
  }, []);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    const form = new FormData(event.currentTarget);
    try {
      const project = await apiFetch<Project>("/api/v1/projects", {
        method: "POST",
        body: JSON.stringify({
          brand_id: String(form.get("brand_id")),
          product_id: String(form.get("product_id")),
          project_name: String(form.get("project_name")),
          content_track: String(form.get("content_track")),
          campaign_goal: "AWARENESS",
          target_market: String(form.get("target_market") || "US"),
          target_language: String(form.get("target_language") || "en"),
        }),
      });
      router.push(`/projects/${project.id}/overview`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "创建失败");
      setLoading(false);
    }
  }

  return (
    <AppShell>
      <Card className="max-w-2xl">
        <h1 className="text-2xl font-semibold">新建项目</h1>
        <form className="mt-6 space-y-4" onSubmit={onSubmit}>
          <div>
            <Label htmlFor="project_name">项目名称</Label>
            <Input id="project_name" name="project_name" required className="mt-1" />
          </div>
          <div>
            <Label htmlFor="brand_id">品牌</Label>
            <Select id="brand_id" name="brand_id" required className="mt-1" defaultValue="">
              <option value="" disabled>选择品牌</option>
              {brands.map((brand) => (
                <option key={brand.id} value={brand.id}>{brand.brand_name}</option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="product_id">产品</Label>
            <Select id="product_id" name="product_id" required className="mt-1" defaultValue="">
              <option value="" disabled>选择产品</option>
              {products.map((product) => (
                <option key={product.id} value={product.id}>{product.model_name}</option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="content_track">内容赛道</Label>
            <Select id="content_track" name="content_track" required className="mt-1" defaultValue="HOME_ORGANIZATION">
              {TRACKS.map((track) => (
                <option key={track.value} value={track.value}>{track.label}</option>
              ))}
            </Select>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <Label htmlFor="target_market">目标市场</Label>
              <Input id="target_market" name="target_market" defaultValue="US" className="mt-1" />
            </div>
            <div>
              <Label htmlFor="target_language">目标语言</Label>
              <Input id="target_language" name="target_language" defaultValue="en" className="mt-1" />
            </div>
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
          <Button type="submit" disabled={loading}>
            {loading ? "创建中…" : "创建项目"}
          </Button>
        </form>
      </Card>
    </AppShell>
  );
}

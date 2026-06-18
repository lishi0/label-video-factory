"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Product } from "@lvf/shared-types";

function joinList(values: string[]): string {
  return values.join(", ");
}

function splitList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function ProductDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [product, setProduct] = useState<Product | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [modelName, setModelName] = useState("");
  const [productCategory, setProductCategory] = useState("");
  const [keyFeatures, setKeyFeatures] = useState("");
  const [painPoints, setPainPoints] = useState("");
  const [scenarios, setScenarios] = useState("");

  useEffect(() => {
    apiFetch<Product>(`/api/v1/products/${params.id}`)
      .then((data) => {
        setProduct(data);
        setModelName(data.model_name);
        setProductCategory(data.product_category);
        setKeyFeatures(joinList(data.key_features));
        setPainPoints(joinList(data.customer_pain_points));
        setScenarios(joinList(data.target_scenarios));
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "加载失败"));
  }, [params.id]);

  async function handleSave(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await apiFetch<Product>(`/api/v1/products/${params.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          model_name: modelName.trim(),
          product_category: productCategory.trim(),
          key_features: splitList(keyFeatures),
          customer_pain_points: splitList(painPoints),
          target_scenarios: splitList(scenarios),
        }),
      });
      setProduct(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm("确定删除该产品？若仍有关联项目将无法删除。")) return;
    setDeleting(true);
    setError(null);
    try {
      await apiFetch(`/api/v1/products/${params.id}`, { method: "DELETE" });
      router.push("/products");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "删除失败");
      setDeleting(false);
    }
  }

  return (
    <AppShell>
      <div className="mb-4">
        <Link href="/products" className="text-sm text-primary">
          ← 返回产品列表
        </Link>
      </div>
      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}
      {!product && !error && <p className="text-sm text-muted-foreground">加载中…</p>}
      {product && (
        <div className="space-y-6">
          <Card>
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h1 className="text-2xl font-semibold">{product.model_name}</h1>
                <p className="text-sm text-muted-foreground">{product.product_code}</p>
              </div>
              <Button variant="outline" onClick={handleDelete} disabled={deleting}>
                {deleting ? "删除中…" : "删除产品"}
              </Button>
            </div>

            <form className="mt-6 space-y-4" onSubmit={handleSave}>
              <div>
                <Label htmlFor="model_name">型号</Label>
                <Input id="model_name" value={modelName} onChange={(e) => setModelName(e.target.value)} required className="mt-1" />
              </div>
              <div>
                <Label htmlFor="product_category">类别</Label>
                <Input id="product_category" value={productCategory} onChange={(e) => setProductCategory(e.target.value)} required className="mt-1" />
              </div>
              <div>
                <Label htmlFor="key_features">核心功能（逗号分隔）</Label>
                <Input id="key_features" value={keyFeatures} onChange={(e) => setKeyFeatures(e.target.value)} className="mt-1" />
              </div>
              <div>
                <Label htmlFor="pain_points">用户痛点（逗号分隔）</Label>
                <Input id="pain_points" value={painPoints} onChange={(e) => setPainPoints(e.target.value)} className="mt-1" />
              </div>
              <div>
                <Label htmlFor="scenarios">使用场景（逗号分隔）</Label>
                <Input id="scenarios" value={scenarios} onChange={(e) => setScenarios(e.target.value)} className="mt-1" />
              </div>
              <Button type="submit" disabled={saving}>
                {saving ? "保存中…" : "保存修改"}
              </Button>
            </form>
          </Card>

          <Card>
            <h2 className="font-semibold">产品声明</h2>
            <div className="mt-3 space-y-2 text-sm">
              {product.claims.length === 0 && <p className="text-muted-foreground">暂无声明</p>}
              {product.claims.map((claim) => (
                <p key={claim.id}>
                  [{claim.claim_type}] {claim.claim_text}
                  {claim.approved ? " ✓" : ""}
                </p>
              ))}
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}

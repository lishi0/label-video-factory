"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Brand } from "@lvf/shared-types";

function joinList(values: string[]): string {
  return values.join(", ");
}

function splitList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function BrandDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [brand, setBrand] = useState<Brand | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [brandName, setBrandName] = useState("");
  const [primaryMarket, setPrimaryMarket] = useState("");
  const [defaultLanguage, setDefaultLanguage] = useState("");
  const [allowedClaims, setAllowedClaims] = useState("");
  const [forbiddenWords, setForbiddenWords] = useState("");
  const [brandDescription, setBrandDescription] = useState("");

  useEffect(() => {
    apiFetch<Brand>(`/api/v1/brands/${params.id}`)
      .then((data) => {
        setBrand(data);
        setBrandName(data.brand_name);
        setPrimaryMarket(data.primary_market);
        setDefaultLanguage(data.default_language);
        setAllowedClaims(joinList(data.allowed_claims));
        setForbiddenWords(joinList(data.forbidden_words));
        setBrandDescription(data.brand_description ?? "");
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "加载失败"));
  }, [params.id]);

  async function handleSave(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await apiFetch<Brand>(`/api/v1/brands/${params.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          brand_name: brandName.trim(),
          primary_market: primaryMarket.trim(),
          default_language: defaultLanguage.trim(),
          allowed_claims: splitList(allowedClaims),
          forbidden_words: splitList(forbiddenWords),
          brand_description: brandDescription.trim() || null,
        }),
      });
      setBrand(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm("确定删除该品牌？若仍有关联产品将无法删除。")) return;
    setDeleting(true);
    setError(null);
    try {
      await apiFetch(`/api/v1/brands/${params.id}`, { method: "DELETE" });
      router.push("/brands");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "删除失败");
      setDeleting(false);
    }
  }

  return (
    <AppShell>
      <div className="mb-4">
        <Link href="/brands" className="text-sm text-primary">
          ← 返回品牌列表
        </Link>
      </div>
      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}
      {!brand && !error && <p className="text-sm text-muted-foreground">加载中…</p>}
      {brand && (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold">{brand.brand_name}</h1>
              <p className="mt-1 text-sm text-muted-foreground">{brand.brand_code}</p>
            </div>
            <Button variant="outline" onClick={handleDelete} disabled={deleting}>
              {deleting ? "删除中…" : "删除品牌"}
            </Button>
          </div>

          <form className="mt-6 space-y-4" onSubmit={handleSave}>
            <div>
              <Label htmlFor="brand_name">品牌名称</Label>
              <Input id="brand_name" value={brandName} onChange={(e) => setBrandName(e.target.value)} required className="mt-1" />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <Label htmlFor="primary_market">主要市场</Label>
                <Input id="primary_market" value={primaryMarket} onChange={(e) => setPrimaryMarket(e.target.value)} className="mt-1" />
              </div>
              <div>
                <Label htmlFor="default_language">默认语言</Label>
                <Input id="default_language" value={defaultLanguage} onChange={(e) => setDefaultLanguage(e.target.value)} className="mt-1" />
              </div>
            </div>
            <div>
              <Label htmlFor="allowed_claims">已批准声明（逗号分隔）</Label>
              <Input id="allowed_claims" value={allowedClaims} onChange={(e) => setAllowedClaims(e.target.value)} className="mt-1" />
            </div>
            <div>
              <Label htmlFor="forbidden_words">禁用词（逗号分隔）</Label>
              <Input id="forbidden_words" value={forbiddenWords} onChange={(e) => setForbiddenWords(e.target.value)} className="mt-1" />
            </div>
            <div>
              <Label htmlFor="brand_description">品牌描述</Label>
              <Input id="brand_description" value={brandDescription} onChange={(e) => setBrandDescription(e.target.value)} className="mt-1" />
            </div>
            <Button type="submit" disabled={saving}>
              {saving ? "保存中…" : "保存修改"}
            </Button>
          </form>
        </Card>
      )}
    </AppShell>
  );
}

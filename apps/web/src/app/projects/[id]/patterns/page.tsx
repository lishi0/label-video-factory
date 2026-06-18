"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { ContentPattern, Paginated } from "@lvf/shared-types";

export default function ProjectPatternsPage() {
  const params = useParams<{ id: string }>();
  const [patterns, setPatterns] = useState<ContentPattern[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<ContentPattern>>(`/api/v1/projects/${params.id}/patterns`);
      setPatterns(data.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleGenerate() {
    setGenerating(true);
    try {
      await apiFetch(`/api/v1/projects/${params.id}/patterns/generate`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "生成失败");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold">内容模式</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              从已选参考视频聚类生成 3–5 个热门内容模式。
            </p>
          </div>
          <Button onClick={handleGenerate} disabled={generating}>
            {generating ? "聚类中…" : "生成内容模式"}
          </Button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : patterns.length === 0 ? (
        <Card className="text-sm text-muted-foreground">请先在热点搜索页选择参考视频，再生成内容模式。</Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {patterns.map((pattern) => (
            <Card key={pattern.id}>
              <h3 className="font-semibold">{pattern.name}</h3>
              <p className="mt-1 text-xs text-muted-foreground">钩子类型：{pattern.hook_type}</p>
              <p className="mt-2 text-sm">结构：{pattern.story_structure.join(" → ")}</p>
              <p className="mt-2 text-xs">
                热度 {pattern.trend_score.toFixed(2)} · 品牌契合 {pattern.brand_fit_score.toFixed(2)} ·
                可执行性 {pattern.production_feasibility_score.toFixed(2)}
              </p>
              <p className="mt-2 text-xs text-muted-foreground">
                常见卖点：{pattern.common_selling_points.join("、")}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

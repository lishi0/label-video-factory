"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Paginated, Template } from "@lvf/shared-types";

export default function ProjectTemplatesPage() {
  const params = useParams<{ id: string }>();
  const [templates, setTemplates] = useState<Template[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<Template>>(`/api/v1/projects/${params.id}/templates`);
      setTemplates(data.items);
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
      await apiFetch(`/api/v1/projects/${params.id}/templates/generate`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "生成失败");
    } finally {
      setGenerating(false);
    }
  }

  async function handleApprove(templateId: string) {
    try {
      await apiFetch(`/api/v1/templates/${templateId}/approve`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "批准失败");
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold">剪辑模板</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              将已批准脚本转换为可执行的段落化剪辑模板。
            </p>
          </div>
          <Button onClick={handleGenerate} disabled={generating}>
            {generating ? "生成中…" : "生成模板"}
          </Button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : templates.length === 0 ? (
        <Card className="text-sm text-muted-foreground">请先批准脚本，再生成模板。</Card>
      ) : (
        <div className="space-y-4">
          {templates.map((template) => (
            <Card key={template.id}>
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-semibold">{template.name}</h3>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {template.template_code} · {template.platform} · {template.aspect_ratio} ·{" "}
                    {template.target_duration}s
                  </p>
                  <p className="mt-2 text-xs">状态：{template.status}</p>
                </div>
                {template.status !== "APPROVED" && (
                  <Button variant="outline" onClick={() => handleApprove(template.id)}>
                    批准模板
                  </Button>
                )}
              </div>
              <div className="mt-4 space-y-2 border-t pt-4">
                {template.segments.map((seg) => (
                  <div key={seg.id} className="rounded border px-3 py-2 text-sm">
                    <p className="font-mono text-xs text-muted-foreground">
                      {seg.id} · {seg.purpose} · {seg.duration}s
                    </p>
                    <p className="mt-1 text-xs">
                      素材标签：{(seg.asset_requirements?.tags ?? []).join(", ")}
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      字幕：{seg.subtitle?.text ?? "—"}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

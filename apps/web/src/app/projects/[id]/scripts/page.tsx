"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Paginated, Script } from "@lvf/shared-types";

export default function ProjectScriptsPage() {
  const params = useParams<{ id: string }>();
  const [scripts, setScripts] = useState<Script[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<Script>>(`/api/v1/projects/${params.id}/scripts`);
      setScripts(data.items);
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
      await apiFetch(`/api/v1/projects/${params.id}/scripts/generate`, {
        method: "POST",
        body: JSON.stringify({ count: 2 }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "生成失败");
    } finally {
      setGenerating(false);
    }
  }

  async function handleApprove(scriptId: string) {
    try {
      await apiFetch(`/api/v1/scripts/${scriptId}/approve`, { method: "POST" });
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
            <h2 className="text-lg font-semibold">原创脚本</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              基于内容模式生成脚本，并自动校验产品声明与禁用词。
            </p>
          </div>
          <Button onClick={handleGenerate} disabled={generating}>
            {generating ? "生成中…" : "生成脚本"}
          </Button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : scripts.length === 0 ? (
        <Card className="text-sm text-muted-foreground">请先生成内容模式，再生成脚本。</Card>
      ) : (
        <div className="space-y-4">
          {scripts.map((script) => (
            <Card key={script.id}>
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-semibold">{script.title}</h3>
                  <p className="mt-1 text-sm text-muted-foreground">{script.hook}</p>
                  <p className="mt-2 text-xs">
                    状态：{script.status} · 校验：{script.validation_passed ? "通过" : "未通过"} ·
                    时长 {script.duration}s
                  </p>
                  {!script.validation_passed && script.validation_errors.length > 0 && (
                    <ul className="mt-2 list-disc pl-5 text-xs text-red-600">
                      {script.validation_errors.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  )}
                </div>
                {script.validation_passed && script.status !== "APPROVED" && (
                  <Button variant="outline" onClick={() => handleApprove(script.id)}>
                    批准脚本
                  </Button>
                )}
              </div>
              <div className="mt-4 space-y-2 border-t pt-4">
                {script.segments.map((seg) => (
                  <div key={seg.id} className="rounded border px-3 py-2 text-sm">
                    <p className="font-mono text-xs text-muted-foreground">
                      {seg.start}s–{seg.end}s · {seg.purpose}
                    </p>
                    <p className="mt-1">{seg.voiceover}</p>
                    <p className="mt-1 text-xs text-muted-foreground">画面：{seg.visual_requirement}</p>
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

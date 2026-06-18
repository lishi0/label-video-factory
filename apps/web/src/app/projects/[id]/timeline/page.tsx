"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Timeline } from "@lvf/shared-types";

export default function ProjectTimelinePage() {
  const params = useParams<{ id: string }>();
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [rendering, setRendering] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Timeline>(`/api/v1/projects/${params.id}/timeline`);
      setTimeline(data);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setTimeline(null);
        setError(null);
      } else {
        setError(err instanceof ApiError ? err.message : "加载失败");
      }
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
      const data = await apiFetch<Timeline>(`/api/v1/projects/${params.id}/timeline/generate`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setTimeline(data);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "匹配失败");
    } finally {
      setGenerating(false);
    }
  }

  async function handleRender() {
    if (!timeline) return;
    setRendering(true);
    try {
      await apiFetch(`/api/v1/timelines/${timeline.id}/render`, { method: "POST" });
      setError(null);
      alert("渲染任务已完成，可在「导出」页下载视频。");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "渲染失败");
    } finally {
      setRendering(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">自动剪辑时间轴</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              将已批准模板与素材片段自动匹配，生成可渲染的时间轴。
            </p>
          </div>
          <div className="flex gap-2">
            <Button onClick={handleGenerate} disabled={generating}>
              {generating ? "匹配中…" : timeline ? "重新匹配" : "生成时间轴"}
            </Button>
            {timeline && (
              <Button variant="outline" onClick={handleRender} disabled={rendering}>
                {rendering ? "渲染中…" : "FFmpeg 渲染"}
              </Button>
            )}
          </div>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : !timeline ? (
        <Card className="text-sm text-muted-foreground">
          请先上传素材并批准模板，再生成时间轴。
        </Card>
      ) : (
        <div className="space-y-4">
          <Card>
            <p className="text-sm">
              版本 v{timeline.version} · 总时长 {timeline.total_duration.toFixed(1)}s · 平均匹配分{" "}
              {(timeline.average_match_score * 100).toFixed(0)}%
            </p>
            {timeline.warnings.length > 0 && (
              <p className="mt-2 text-xs text-amber-700">警告：{timeline.warnings.join(" · ")}</p>
            )}
          </Card>

          {timeline.segments.map((segment) => (
            <Card key={segment.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium">
                    #{segment.order + 1} {segment.purpose}
                  </p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    模板段 {segment.template_segment_id} · 输出 {segment.output_duration.toFixed(1)}s
                  </p>
                  {segment.subtitle_text && (
                    <p className="mt-1 text-sm">字幕：{segment.subtitle_text}</p>
                  )}
                  <p className="mt-1 text-xs text-muted-foreground">
                    素材 {segment.source_start.toFixed(1)}s – {segment.source_end.toFixed(1)}s ·{" "}
                    {segment.match_reason}
                  </p>
                </div>
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                  匹配 {(segment.match_score * 100).toFixed(0)}%
                </span>
              </div>
              {segment.warnings.length > 0 && (
                <p className="mt-2 text-xs text-amber-700">{segment.warnings.join(", ")}</p>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

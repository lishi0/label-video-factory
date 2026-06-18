"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { API_URL, ApiError, apiFetch, getToken } from "@/lib/api";
import type { Paginated, RenderJob } from "@lvf/shared-types";

function formatBytes(bytes: number | null): string {
  if (!bytes) return "—";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function ProjectRendersPage() {
  const params = useParams<{ id: string }>();
  const [jobs, setJobs] = useState<RenderJob[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<RenderJob>>(`/api/v1/projects/${params.id}/renders`);
      setJobs(data.items);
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

  async function handleDownload(jobId: string, filename: string) {
    try {
      const token = getToken();
      const response = await fetch(`${API_URL}/api/v1/renders/${jobId}/file`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "下载失败");
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">导出 / 渲染结果</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          查看 FFmpeg 渲染任务状态，下载 9:16 预览视频（含水印）。
        </p>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : jobs.length === 0 ? (
        <Card className="text-sm text-muted-foreground">
          暂无渲染记录。请先在「自动剪辑」页生成时间轴并执行渲染。
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium">{job.output_filename ?? "render.mp4"}</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {job.width}×{job.height} · {job.fps}fps · {formatBytes(job.file_size_bytes)}
                    {job.duration_seconds != null ? ` · ${job.duration_seconds.toFixed(1)}s` : ""}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {job.stage ?? "—"}
                    {job.watermark_applied ? " · 含水印" : ""}
                  </p>
                  {job.error_message && (
                    <p className="mt-2 text-sm text-red-600">{job.error_message}</p>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-muted px-2 py-0.5 text-xs">{job.status}</span>
                  {job.status === "SUCCEEDED" && (
                    <>
                      <Button
                        variant="outline"
                        onClick={() =>
                          void handleDownload(job.id, job.output_filename ?? "render.mp4")
                        }
                      >
                        下载 MP4
                      </Button>
                      <Button
                        onClick={async () => {
                          try {
                            await apiFetch(`/api/v1/renders/${job.id}/publish`, { method: "POST" });
                            setError(null);
                            alert("已发布为审核版本，请前往「审核」页。");
                          } catch (err) {
                            setError(err instanceof ApiError ? err.message : "发布失败");
                          }
                        }}
                      >
                        提交审核
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

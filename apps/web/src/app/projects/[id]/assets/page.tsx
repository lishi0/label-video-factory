"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch, apiUpload } from "@/lib/api";
import type { Asset, Paginated, ShotTask } from "@lvf/shared-types";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function ProjectAssetsPage() {
  const params = useParams<{ id: string }>();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [shotTasks, setShotTasks] = useState<ShotTask[]>([]);
  const [selectedShotTaskId, setSelectedShotTaskId] = useState("");
  const [tags, setTags] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [assetData, shotData] = await Promise.all([
        apiFetch<Paginated<Asset>>(`/api/v1/projects/${params.id}/assets`),
        apiFetch<Paginated<ShotTask>>(`/api/v1/projects/${params.id}/shot-list`),
      ]);
      setAssets(assetData.items);
      setShotTasks(shotData.items);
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

  async function handleUpload(file: File) {
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      if (selectedShotTaskId) formData.append("shot_task_id", selectedShotTaskId);
      if (tags.trim()) formData.append("tags", tags.trim());
      await apiUpload<Asset>(`/api/v1/projects/${params.id}/assets`, formData);
      setTags("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "上传失败");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleReanalyze(assetId: string) {
    try {
      await apiFetch(`/api/v1/assets/${assetId}/analyze`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "分析失败");
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">素材中心</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          上传项目视频/图片素材，系统自动 FFprobe 探测并切分可用片段。
        </p>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <label className="text-sm">
            <span className="mb-1 block text-muted-foreground">关联拍摄任务（可选）</span>
            <select
              className="w-full rounded-md border px-3 py-2 text-sm"
              value={selectedShotTaskId}
              onChange={(e) => setSelectedShotTaskId(e.target.value)}
            >
              <option value="">不关联</option>
              {shotTasks.map((task) => (
                <option key={task.id} value={task.id}>
                  {task.shot_type} — {task.description.slice(0, 40)}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="mb-1 block text-muted-foreground">手动标签（逗号分隔）</span>
            <input
              className="w-full rounded-md border px-3 py-2 text-sm"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="PRODUCT_HERO, PORTRAIT"
            />
          </label>
        </div>

        <div className="mt-4 flex items-center gap-3">
          <input
            ref={fileInputRef}
            type="file"
            accept="video/*,image/*"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void handleUpload(file);
            }}
          />
          <Button disabled={uploading} onClick={() => fileInputRef.current?.click()}>
            {uploading ? "上传中…" : "上传素材"}
          </Button>
          <span className="text-xs text-muted-foreground">支持 MP4 / MOV / WebM / JPG / PNG</span>
        </div>

        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : assets.length === 0 ? (
        <Card className="text-sm text-muted-foreground">暂无素材，请上传视频或图片文件。</Card>
      ) : (
        <div className="space-y-4">
          {assets.map((asset) => (
            <Card key={asset.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium">{asset.original_filename}</p>
                  <p className="mt-1 font-mono text-xs text-muted-foreground">{asset.asset_number}</p>
                  <p className="mt-2 text-sm text-muted-foreground">
                    {asset.asset_type} · {formatBytes(asset.file_size_bytes)}
                    {asset.duration_seconds != null ? ` · ${asset.duration_seconds.toFixed(1)}s` : ""}
                    {asset.width && asset.height ? ` · ${asset.width}×${asset.height}` : ""}
                    {asset.orientation ? ` · ${asset.orientation}` : ""}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    标签：{[...asset.manual_tags, ...asset.inferred_tags].join(", ") || "无"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-muted px-2 py-0.5 text-xs">{asset.status}</span>
                  {asset.status === "FAILED" && (
                    <Button variant="outline" onClick={() => void handleReanalyze(asset.id)}>
                      重新分析
                    </Button>
                  )}
                </div>
              </div>

              {asset.error_message && (
                <p className="mt-3 text-sm text-red-600">{asset.error_message}</p>
              )}

              {asset.segments.length > 0 && (
                <div className="mt-4 space-y-2">
                  <p className="text-sm font-medium">片段分析（{asset.segments.length}）</p>
                  {asset.segments.map((segment) => (
                    <div key={segment.id} className="rounded-md border px-3 py-2 text-sm">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span>
                          #{segment.order + 1} {segment.shot_type}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {segment.start.toFixed(1)}s – {segment.end.toFixed(1)}s · 质量{" "}
                          {(segment.quality_score * 100).toFixed(0)}%
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{segment.tags.join(", ")}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      <Card>
        <h3 className="font-semibold">下一步：自动剪辑</h3>
        <p className="mt-2 text-sm text-muted-foreground">
          素材上传完成后，进入「自动剪辑」生成时间轴并渲染预览视频。步骤 8–11 均已开放，无需等待。
        </p>
        <Link href={`/projects/${params.id}/timeline`} className="mt-4 inline-block">
          <Button variant="outline">进入自动剪辑</Button>
        </Link>
      </Card>
    </div>
  );
}

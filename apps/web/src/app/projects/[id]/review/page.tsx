"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card, Input, Label, Select, Textarea } from "@/components/ui/primitives";
import { API_URL, ApiError, apiFetch, getToken } from "@/lib/api";
import type { ExportPackage, Paginated, VideoVersion } from "@lvf/shared-types";

export default function ProjectReviewPage() {
  const params = useParams<{ id: string }>();
  const [versions, setVersions] = useState<VideoVersion[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [commentTime, setCommentTime] = useState("0");
  const [commentBody, setCommentBody] = useState("");
  const [commentSeverity, setCommentSeverity] = useState("INFO");
  const [rejectReason, setRejectReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<VideoVersion>>(
        `/api/v1/projects/${params.id}/video-versions`,
      );
      setVersions(data.items);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setVersions([]);
        setError(null);
      } else {
        setError(err instanceof ApiError ? err.message : "加载失败");
      }
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    if (versions.length > 0 && !selectedId) {
      setSelectedId(versions[0].id);
    }
  }, [versions, selectedId]);

  useEffect(() => {
    void load();
  }, [load]);

  const selected = versions.find((v) => v.id === selectedId) ?? versions[0] ?? null;

  async function runAction(path: string, method = "POST", body?: unknown) {
    setBusy(true);
    try {
      await apiFetch(path, {
        method,
        body: body ? JSON.stringify(body) : undefined,
      });
      await load();
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddComment() {
    if (!selected || !commentBody.trim()) return;
    await runAction(`/api/v1/video-versions/${selected.id}/comments`, "POST", {
      timestamp_seconds: Number(commentTime),
      body: commentBody.trim(),
      severity: commentSeverity,
    });
    setCommentBody("");
  }

  async function handleExport() {
    if (!selected) return;
    setBusy(true);
    try {
      const pkg = await apiFetch<ExportPackage>(`/api/v1/video-versions/${selected.id}/export`, {
        method: "POST",
      });
      await load();
      if (pkg.status === "SUCCEEDED") {
        const token = getToken();
        for (const format of ["MP4", "SRT", "METADATA_JSON"] as const) {
          const response = await fetch(
            `${API_URL}/api/v1/exports/${pkg.id}/download/${format}`,
            { headers: token ? { Authorization: `Bearer ${token}` } : {} },
          );
          if (!response.ok) continue;
          const blob = await response.blob();
          const url = URL.createObjectURL(blob);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = `${selected.version_code}.${format === "METADATA_JSON" ? "metadata.json" : format.toLowerCase()}`;
          anchor.click();
          URL.revokeObjectURL(url);
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "导出失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">审核与版本管理</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          对渲染预览视频进行时间点批注、审批，并导出 MP4 / SRT / 元数据包。
        </p>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : versions.length === 0 ? (
        <Card className="text-sm text-muted-foreground">
          暂无视频版本。请先在「导出」页完成渲染，再调用 API 发布版本（或从渲染记录发布）。
        </Card>
      ) : (
        <>
          <Card>
            <Label htmlFor="version-select">选择版本</Label>
            <Select
              id="version-select"
              className="mt-2"
              value={selected?.id ?? ""}
              onChange={(e) => setSelectedId(e.target.value)}
            >
              {versions.map((version) => (
                <option key={version.id} value={version.id}>
                  {version.version_code} · {version.status}
                </option>
              ))}
            </Select>

            {selected && (
              <div className="mt-4 space-y-2 text-sm">
                <p>
                  {selected.platform} · {selected.aspect_ratio} · {selected.duration_seconds?.toFixed(1) ?? "—"}s
                  {selected.has_watermark ? " · 含水印预览" : ""}
                </p>
                {selected.rejection_reason && (
                  <p className="text-red-600">驳回原因：{selected.rejection_reason}</p>
                )}
                <div className="flex flex-wrap gap-2 pt-2">
                  {selected.status === "DRAFT" || selected.status === "REJECTED" ? (
                    <Button
                      disabled={busy}
                      onClick={() =>
                        void runAction(`/api/v1/video-versions/${selected.id}/submit-review`)
                      }
                    >
                      提交审核
                    </Button>
                  ) : null}
                  {selected.status === "IN_REVIEW" ? (
                    <>
                      <Button
                        disabled={busy}
                        onClick={() =>
                          void runAction(`/api/v1/video-versions/${selected.id}/approve`)
                        }
                      >
                        批准
                      </Button>
                      <Button
                        variant="outline"
                        disabled={busy || !rejectReason.trim()}
                        onClick={() =>
                          void runAction(`/api/v1/video-versions/${selected.id}/reject`, "POST", {
                            reason: rejectReason.trim(),
                          })
                        }
                      >
                        驳回
                      </Button>
                    </>
                  ) : null}
                  {selected.status === "APPROVED" ? (
                    <Button disabled={busy} onClick={() => void handleExport()}>
                      多格式导出
                    </Button>
                  ) : null}
                </div>
                {selected.status === "IN_REVIEW" && (
                  <Textarea
                    className="mt-2"
                    placeholder="驳回原因（可选）"
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                  />
                )}
              </div>
            )}
          </Card>

          {selected && (
            <Card>
              <h3 className="font-medium">时间点评论</h3>
              <div className="mt-3 grid gap-3 md:grid-cols-3">
                <div>
                  <Label>时间（秒）</Label>
                  <Input
                    type="number"
                    min={0}
                    step={0.1}
                    value={commentTime}
                    onChange={(e) => setCommentTime(e.target.value)}
                  />
                </div>
                <div>
                  <Label>严重程度</Label>
                  <Select
                    value={commentSeverity}
                    onChange={(e) => setCommentSeverity(e.target.value)}
                  >
                    <option value="INFO">INFO</option>
                    <option value="CHANGE_REQUEST">CHANGE_REQUEST</option>
                    <option value="BLOCKER">BLOCKER</option>
                  </Select>
                </div>
                <div className="md:col-span-1">
                  <Label>评论</Label>
                  <Input
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    placeholder="例：2.5s 处字幕偏大"
                  />
                </div>
              </div>
              <Button className="mt-3" disabled={busy || !commentBody.trim()} onClick={() => void handleAddComment()}>
                添加评论
              </Button>

              <div className="mt-4 space-y-2">
                {selected.comments.length === 0 ? (
                  <p className="text-sm text-muted-foreground">暂无评论</p>
                ) : (
                  selected.comments.map((comment) => (
                    <div key={comment.id} className="rounded-md border px-3 py-2 text-sm">
                      <div className="flex justify-between gap-2">
                        <span>
                          {comment.timestamp_seconds.toFixed(1)}s · {comment.severity}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {comment.resolved ? "已解决" : "待处理"}
                        </span>
                      </div>
                      <p className="mt-1">{comment.body}</p>
                    </div>
                  ))
                )}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

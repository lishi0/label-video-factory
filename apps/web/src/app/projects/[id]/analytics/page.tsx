"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  AnalyticsSummary,
  Paginated,
  PublicationRecord,
  TemplateInsight,
  VideoVersion,
} from "@lvf/shared-types";

export default function ProjectAnalyticsPage() {
  const params = useParams<{ id: string }>();
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [publications, setPublications] = useState<PublicationRecord[]>([]);
  const [insights, setInsights] = useState<TemplateInsight[]>([]);
  const [versions, setVersions] = useState<VideoVersion[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [versionId, setVersionId] = useState("");
  const [platform, setPlatform] = useState("TIKTOK");
  const [publishedUrl, setPublishedUrl] = useState("");
  const [metricsViews, setMetricsViews] = useState("10000");
  const [metricsLikes, setMetricsLikes] = useState("150");
  const [metricsComments, setMetricsComments] = useState("30");
  const [metricsShares, setMetricsShares] = useState("20");
  const [metricsCompletion, setMetricsCompletion] = useState("0.42");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [summaryData, pubs, insightData, versionData] = await Promise.all([
        apiFetch<AnalyticsSummary>(`/api/v1/projects/${params.id}/analytics/summary`),
        apiFetch<Paginated<PublicationRecord>>(`/api/v1/projects/${params.id}/publications`),
        apiFetch<Paginated<TemplateInsight>>(`/api/v1/projects/${params.id}/analytics/insights`),
        apiFetch<Paginated<VideoVersion>>(`/api/v1/projects/${params.id}/video-versions`),
      ]);
      setSummary(summaryData);
      setPublications(pubs.items);
      setInsights(insightData.items);
      setVersions(versionData.items.filter((v) => v.status === "EXPORTED"));
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    if (versions.length > 0 && !versionId) {
      setVersionId(versions[0].id);
    }
  }, [versions, versionId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreatePublication() {
    if (!versionId || !publishedUrl.trim()) return;
    setBusy(true);
    try {
      await apiFetch(`/api/v1/projects/${params.id}/publications`, {
        method: "POST",
        body: JSON.stringify({
          video_version_id: versionId,
          platform,
          published_url: publishedUrl.trim(),
        }),
      });
      setPublishedUrl("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "登记发布失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleRecordMetrics(publicationId: string) {
    setBusy(true);
    try {
      await apiFetch(`/api/v1/publications/${publicationId}/metrics`, {
        method: "POST",
        body: JSON.stringify({
          views: Number(metricsViews),
          likes: Number(metricsLikes),
          comments: Number(metricsComments),
          shares: Number(metricsShares),
          completion_rate: Number(metricsCompletion),
        }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "录入指标失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerateInsights() {
    setBusy(true);
    try {
      await apiFetch(`/api/v1/projects/${params.id}/analytics/insights/generate`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "生成洞察失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">数据表现与模板优化</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          登记平台发布记录、录入表现数据，系统生成模板优化建议（MVP 支持手动录入）。
        </p>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : (
        <>
          {summary && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Card><p className="text-xs text-muted-foreground">发布数</p><p className="text-2xl font-semibold">{summary.publication_count}</p></Card>
              <Card><p className="text-xs text-muted-foreground">总播放</p><p className="text-2xl font-semibold">{summary.total_views.toLocaleString()}</p></Card>
              <Card><p className="text-xs text-muted-foreground">平均互动率</p><p className="text-2xl font-semibold">{(summary.avg_engagement_rate * 100).toFixed(2)}%</p></Card>
              <Card><p className="text-xs text-muted-foreground">平均完播率</p><p className="text-2xl font-semibold">{(summary.avg_completion_rate * 100).toFixed(1)}%</p></Card>
            </div>
          )}

          <Card>
            <h3 className="font-medium">登记发布</h3>
            <div className="mt-3 grid gap-3 md:grid-cols-3">
              <div>
                <Label>已导出版本</Label>
                <select
                  className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
                  value={versionId}
                  onChange={(e) => setVersionId(e.target.value)}
                >
                  <option value="">选择版本</option>
                  {versions.map((v) => (
                    <option key={v.id} value={v.id}>{v.version_code}</option>
                  ))}
                </select>
              </div>
              <div>
                <Label>平台</Label>
                <Input className="mt-1" value={platform} onChange={(e) => setPlatform(e.target.value)} />
              </div>
              <div>
                <Label>发布链接</Label>
                <Input
                  className="mt-1"
                  value={publishedUrl}
                  onChange={(e) => setPublishedUrl(e.target.value)}
                  placeholder="https://..."
                />
              </div>
            </div>
            <Button className="mt-3" disabled={busy || !versionId || !publishedUrl} onClick={() => void handleCreatePublication()}>
              登记发布
            </Button>
          </Card>

          <Card>
            <h3 className="font-medium">批量录入指标（用于最新发布）</h3>
            <div className="mt-3 grid gap-3 sm:grid-cols-5">
              <Input value={metricsViews} onChange={(e) => setMetricsViews(e.target.value)} placeholder="播放量" />
              <Input value={metricsLikes} onChange={(e) => setMetricsLikes(e.target.value)} placeholder="点赞" />
              <Input value={metricsComments} onChange={(e) => setMetricsComments(e.target.value)} placeholder="评论" />
              <Input value={metricsShares} onChange={(e) => setMetricsShares(e.target.value)} placeholder="分享" />
              <Input value={metricsCompletion} onChange={(e) => setMetricsCompletion(e.target.value)} placeholder="完播率 0-1" />
            </div>
            {publications[0] && (
              <Button className="mt-3" disabled={busy} onClick={() => void handleRecordMetrics(publications[0].id)}>
                更新「{publications[0].platform}」指标
              </Button>
            )}
          </Card>

          <Card>
            <div className="flex items-center justify-between gap-3">
              <h3 className="font-medium">模板优化洞察</h3>
              <Button disabled={busy || publications.length === 0} onClick={() => void handleGenerateInsights()}>
                生成建议
              </Button>
            </div>
            <div className="mt-4 space-y-3">
              {insights.length === 0 ? (
                <p className="text-sm text-muted-foreground">暂无洞察。请先登记发布并录入表现数据。</p>
              ) : (
                insights.map((insight) => (
                  <div key={insight.id} className="rounded-md border px-3 py-2 text-sm">
                    <div className="flex justify-between gap-2">
                      <span className="font-medium">{insight.title}</span>
                      <span className="text-xs text-muted-foreground">
                        置信度 {(insight.confidence_score * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="mt-1 text-muted-foreground">{insight.recommendation}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{insight.insight_type}</p>
                  </div>
                ))
              )}
            </div>
          </Card>

          {publications.length > 0 && (
            <Card>
              <h3 className="font-medium">发布记录</h3>
              <div className="mt-3 space-y-2">
                {publications.map((pub) => (
                  <div key={pub.id} className="rounded-md border px-3 py-2 text-sm">
                    <p className="font-medium">{pub.platform} · {pub.status}</p>
                    <a className="text-primary hover:underline" href={pub.published_url} target="_blank" rel="noreferrer">
                      {pub.published_url}
                    </a>
                    {pub.latest_metrics && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        播放 {pub.latest_metrics.views.toLocaleString()} · 互动 {(pub.latest_metrics.engagement_rate * 100).toFixed(2)}% · 完播 {(pub.latest_metrics.completion_rate * 100).toFixed(1)}%
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

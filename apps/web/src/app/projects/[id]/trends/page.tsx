"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button, Card, Input } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type {
  Keyword,
  Paginated,
  ReferenceVideo,
  TrendSearchJob,
} from "@lvf/shared-types";

export default function ProjectTrendsPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;

  const [keywords, setKeywords] = useState<Keyword[]>([]);
  const [videos, setVideos] = useState<ReferenceVideo[]>([]);
  const [job, setJob] = useState<TrendSearchJob | null>(null);
  const [manualUrl, setManualUrl] = useState("");
  const [newKeyword, setNewKeyword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [keywordData, videoData] = await Promise.all([
        apiFetch<Paginated<Keyword>>(`/api/v1/projects/${projectId}/keywords`),
        apiFetch<Paginated<ReferenceVideo>>(`/api/v1/projects/${projectId}/reference-videos`),
      ]);
      setKeywords(keywordData.items);
      setVideos(videoData.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleGenerateKeywords() {
    setError(null);
    try {
      await apiFetch(`/api/v1/projects/${projectId}/keywords/generate`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "生成关键词失败");
    }
  }

  async function handleAddKeyword() {
    if (!newKeyword.trim()) return;
    try {
      await apiFetch(`/api/v1/projects/${projectId}/keywords`, {
        method: "POST",
        body: JSON.stringify({ keyword: newKeyword.trim(), priority: 80 }),
      });
      setNewKeyword("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "添加关键词失败");
    }
  }

  async function handleSearch() {
    setSearching(true);
    setError(null);
    try {
      const result = await apiFetch<TrendSearchJob>(`/api/v1/projects/${projectId}/trend-search`, {
        method: "POST",
        body: JSON.stringify({
          platform: "YOUTUBE",
          idempotency_key: `search-${Date.now()}`,
        }),
      });
      setJob(result);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "搜索失败");
    } finally {
      setSearching(false);
    }
  }

  async function handleManualAdd() {
    if (!manualUrl.trim()) return;
    try {
      await apiFetch(`/api/v1/projects/${projectId}/reference-videos/manual`, {
        method: "POST",
        body: JSON.stringify({ source_url: manualUrl.trim() }),
      });
      setManualUrl("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "添加参考链接失败");
    }
  }

  async function updateVideoStatus(videoId: string, status: "SELECTED" | "EXCLUDED") {
    try {
      await apiFetch(`/api/v1/reference-videos/${videoId}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "更新状态失败");
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">热点搜索</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          生成行业关键词，搜索 YouTube 参考视频，并按热度与标签打印机相关度评分。
        </p>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
        {job && (
          <p className="mt-3 text-sm">
            最近搜索：{job.status} · 进度 {job.progress_percent}% · 新增 {job.result_count} 条
          </p>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">关键词</h3>
            <Button variant="outline" onClick={handleGenerateKeywords}>
              自动生成
            </Button>
          </div>
          <div className="mt-4 flex gap-2">
            <Input
              value={newKeyword}
              onChange={(e) => setNewKeyword(e.target.value)}
              placeholder="手动添加关键词"
            />
            <Button onClick={handleAddKeyword}>添加</Button>
          </div>
          {loading ? (
            <p className="mt-4 text-sm text-muted-foreground">加载中…</p>
          ) : keywords.length === 0 ? (
            <p className="mt-4 text-sm text-muted-foreground">暂无关键词，请先生成。</p>
          ) : (
            <ul className="mt-4 space-y-2 text-sm">
              {keywords.map((item) => (
                <li key={item.id} className="flex items-center justify-between rounded border px-3 py-2">
                  <span>{item.keyword}</span>
                  <span className="text-xs text-muted-foreground">优先级 {item.priority}</span>
                </li>
              ))}
            </ul>
          )}
          <Button className="mt-4" onClick={handleSearch} disabled={searching || keywords.length === 0}>
            {searching ? "搜索中…" : "搜索 YouTube 参考视频"}
          </Button>
        </Card>

        <Card>
          <h3 className="font-semibold">人工参考链接</h3>
          <div className="mt-4 flex gap-2">
            <Input
              value={manualUrl}
              onChange={(e) => setManualUrl(e.target.value)}
              placeholder="https://www.youtube.com/watch?v=..."
            />
            <Button variant="outline" onClick={handleManualAdd}>
              添加
            </Button>
          </div>
          <p className="mt-2 text-xs text-muted-foreground">
            未配置 YOUTUBE_API_KEY 时，系统使用内置演示数据完成搜索流程验证。
          </p>
        </Card>
      </div>

      <section>
        <h3 className="mb-3 font-semibold">参考视频</h3>
        {videos.length === 0 ? (
          <Card className="text-sm text-muted-foreground">暂无参考视频。</Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {videos.map((video) => (
              <Card key={video.id}>
                <div className="flex gap-3">
                  {video.thumbnail_url && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={video.thumbnail_url}
                      alt={video.title}
                      className="h-20 w-32 rounded object-cover"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <a
                      href={video.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="line-clamp-2 font-medium text-primary"
                    >
                      {video.title}
                    </a>
                    <p className="text-xs text-muted-foreground">{video.channel_name ?? "未知频道"}</p>
                    <p className="mt-1 text-xs">
                      热度 {video.trend_score.toFixed(2)} · 相关度 {video.relevance_score.toFixed(2)}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      播放 {video.view_count.toLocaleString()} · 点赞 {video.like_count.toLocaleString()}
                    </p>
                  </div>
                </div>
                <div className="mt-3 flex gap-2">
                  <Button
                    variant={video.status === "SELECTED" ? "default" : "outline"}
                    onClick={() => updateVideoStatus(video.id, "SELECTED")}
                  >
                    选为参考
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => updateVideoStatus(video.id, "EXCLUDED")}
                  >
                    排除
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>

      <Card>
        <h3 className="font-semibold">下一步：内容模式</h3>
        <p className="mt-2 text-sm text-muted-foreground">
          选好参考视频后，进入「内容模式」聚类分析爆款结构，为后续脚本和模板生成提供依据。
        </p>
        <Link href={`/projects/${projectId}/patterns`} className="mt-4 inline-block">
          <Button variant="outline">进入内容模式</Button>
        </Link>
      </Card>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, Card, Input, Label } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Project } from "@lvf/shared-types";

export default function ProjectOverviewPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const [projectName, setProjectName] = useState("");
  const [targetMarket, setTargetMarket] = useState("");
  const [targetLanguage, setTargetLanguage] = useState("");
  const [durationMin, setDurationMin] = useState("15");
  const [durationMax, setDurationMax] = useState("35");

  useEffect(() => {
    apiFetch<Project>(`/api/v1/projects/${params.id}`)
      .then((data) => {
        setProject(data);
        setProjectName(data.project_name);
        setTargetMarket(data.target_market);
        setTargetLanguage(data.target_language);
        setDurationMin(String(data.duration_min));
        setDurationMax(String(data.duration_max));
      })
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "加载失败"));
  }, [params.id]);

  async function handleSave(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await apiFetch<Project>(`/api/v1/projects/${params.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          project_name: projectName.trim(),
          target_market: targetMarket.trim(),
          target_language: targetLanguage.trim(),
          duration_min: Number(durationMin),
          duration_max: Number(durationMax),
        }),
      });
      setProject(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm("确定删除该项目？此操作不可恢复。")) return;
    setDeleting(true);
    try {
      await apiFetch(`/api/v1/projects/${params.id}`, { method: "DELETE" });
      router.push("/projects");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "删除失败");
      setDeleting(false);
    }
  }

  if (error && !project) return <p className="text-sm text-red-600">{error}</p>;
  if (!project) return <p className="text-sm text-muted-foreground">加载中…</p>;

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <h2 className="text-lg font-semibold">项目设置</h2>
          <Button variant="outline" onClick={handleDelete} disabled={deleting}>
            {deleting ? "删除中…" : "删除项目"}
          </Button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
        <dl className="mt-4 grid gap-3 text-sm md:grid-cols-2">
          <div><dt className="text-muted-foreground">项目编号</dt><dd className="font-mono">{project.project_number}</dd></div>
          <div><dt className="text-muted-foreground">状态</dt><dd>{project.status}</dd></div>
          <div><dt className="text-muted-foreground">内容赛道</dt><dd>{project.content_track}</dd></div>
          <div><dt className="text-muted-foreground">推广目标</dt><dd>{project.campaign_goal}</dd></div>
          <div><dt className="text-muted-foreground">平台</dt><dd>{project.platforms.join(", ")}</dd></div>
          <div><dt className="text-muted-foreground">当前进度</dt><dd>第 {project.current_step}/11 步</dd></div>
        </dl>

        <form className="mt-6 space-y-4 border-t pt-6" onSubmit={handleSave}>
          <div>
            <Label htmlFor="project_name">项目名称</Label>
            <Input id="project_name" value={projectName} onChange={(e) => setProjectName(e.target.value)} required className="mt-1" />
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <Label htmlFor="target_market">目标市场</Label>
              <Input id="target_market" value={targetMarket} onChange={(e) => setTargetMarket(e.target.value)} className="mt-1" />
            </div>
            <div>
              <Label htmlFor="target_language">目标语言</Label>
              <Input id="target_language" value={targetLanguage} onChange={(e) => setTargetLanguage(e.target.value)} className="mt-1" />
            </div>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <Label htmlFor="duration_min">最短时长（秒）</Label>
              <Input id="duration_min" type="number" min={5} max={120} value={durationMin} onChange={(e) => setDurationMin(e.target.value)} className="mt-1" />
            </div>
            <div>
              <Label htmlFor="duration_max">最长时长（秒）</Label>
              <Input id="duration_max" type="number" min={5} max={180} value={durationMax} onChange={(e) => setDurationMax(e.target.value)} className="mt-1" />
            </div>
          </div>
          <Button type="submit" disabled={saving}>
            {saving ? "保存中…" : "保存修改"}
          </Button>
        </form>
      </Card>

      <Card>
        <h3 className="font-semibold">下一步：热点搜索</h3>
        <p className="mt-2 text-sm text-muted-foreground">
          第二步在「热点搜索」里生成关键词、搜索 YouTube 参考视频，并挑选可参考的爆款内容。
          步骤 8–11（自动剪辑、审核、导出、数据表现）均已开放，可随时从左侧进入。
        </p>
        <Link href={`/projects/${params.id}/trends`} className="mt-4 inline-block">
          <Button>进入热点搜索</Button>
        </Link>
      </Card>
    </div>
  );
}

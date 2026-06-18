"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Button, Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Paginated, Project } from "@lvf/shared-types";

function activeStepLabel(project: Project): string {
  const active = project.steps.find((step) => step.status === "active");
  return active?.label ?? `步骤 ${project.current_step}`;
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<Project>>("/api/v1/projects");
      setProjects(data.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleDelete(project: Project) {
    if (!window.confirm(`确定删除项目「${project.project_name}」？此操作不可恢复。`)) return;
    setDeletingId(project.id);
    setError(null);
    try {
      await apiFetch(`/api/v1/projects/${project.id}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "删除失败");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">项目</h1>
        <Link href="/projects/new">
          <Button>新建项目</Button>
        </Link>
      </div>
      {loading && <p className="mt-4 text-sm text-muted-foreground">加载中…</p>}
      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
      {!loading && projects.length === 0 && (
        <Card className="mt-4 text-sm text-muted-foreground">暂无项目，点击「新建项目」开始。</Card>
      )}
      <div className="mt-4 space-y-3">
        {projects.map((project) => (
          <Card key={project.id}>
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="font-medium">{project.project_name}</p>
                <p className="text-xs text-muted-foreground">{project.project_number}</p>
                <p className="mt-2 text-xs text-muted-foreground">
                  状态 {project.status} · 当前 {activeStepLabel(project)} · 第 {project.current_step}/11 步
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link href={`/projects/${project.id}/overview`}>
                  <Button variant="outline">进入项目</Button>
                </Link>
                <Button
                  variant="ghost"
                  onClick={() => void handleDelete(project)}
                  disabled={deletingId === project.id}
                >
                  {deletingId === project.id ? "删除中…" : "删除"}
                </Button>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </AppShell>
  );
}

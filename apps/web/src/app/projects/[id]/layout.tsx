"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { ProjectStepsNav } from "@/components/project-steps-nav";
import { ApiError, apiFetch } from "@/lib/api";
import type { Project } from "@lvf/shared-types";

export default function ProjectLayout({ children }: { children: React.ReactNode }) {
  const params = useParams<{ id: string }>();
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Project>(`/api/v1/projects/${params.id}`)
      .then(setProject)
      .catch((err: Error) => setError(err instanceof ApiError ? err.message : "加载失败"));
  }, [params.id]);

  if (error) {
    return (
      <AppShell>
        <p className="text-sm text-red-600">{error}</p>
      </AppShell>
    );
  }

  if (!project) {
    return (
      <AppShell>
        <p className="text-sm text-muted-foreground">加载项目…</p>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="mb-6">
        <p className="text-xs text-muted-foreground">{project.project_number}</p>
        <h1 className="text-2xl font-semibold">{project.project_name}</h1>
      </div>
      <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
        <ProjectStepsNav steps={project.steps} />
        <div>{children}</div>
      </div>
    </AppShell>
  );
}

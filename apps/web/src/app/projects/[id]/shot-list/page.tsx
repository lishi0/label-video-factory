"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Card } from "@/components/ui/primitives";
import { ApiError, apiFetch } from "@/lib/api";
import type { Paginated, ShotTask } from "@lvf/shared-types";

export default function ProjectShotListPage() {
  const params = useParams<{ id: string }>();
  const [tasks, setTasks] = useState<ShotTask[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<Paginated<ShotTask>>(`/api/v1/projects/${params.id}/shot-list`);
      setTasks(data.items);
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

  return (
    <div className="space-y-6">
      <Card>
        <h2 className="text-lg font-semibold">拍摄清单</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          模板批准后自动生成标准镜头任务，供素材上传阶段对照拍摄。
        </p>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Card>

      {loading ? (
        <p className="text-sm text-muted-foreground">加载中…</p>
      ) : tasks.length === 0 ? (
        <Card className="text-sm text-muted-foreground">请先生成并批准模板，系统会自动创建拍摄任务。</Card>
      ) : (
        <div className="space-y-3">
          {tasks.map((task) => (
            <Card key={task.id}>
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="font-medium">{task.shot_type}</p>
                  <p className="mt-1 text-sm">{task.description}</p>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {task.orientation} · 至少 {task.minimum_duration}s · 建议 {task.preferred_duration}s ·
                    优先级 {task.priority}
                  </p>
                </div>
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs">{task.status}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

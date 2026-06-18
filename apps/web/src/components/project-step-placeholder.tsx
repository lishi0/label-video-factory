import { Card } from "@/components/ui/primitives";

export function ProjectStepPlaceholder({ title }: { title: string }) {
  return (
    <Card>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-3 text-sm text-muted-foreground">此步骤将在后续 Phase 中实现。</p>
    </Card>
  );
}

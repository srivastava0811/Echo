import { ExecutionDetailView } from "@/components/executions/execution-detail-view";

export default async function ExecutionDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ExecutionDetailView executionId={decodeURIComponent(id)} />;
}

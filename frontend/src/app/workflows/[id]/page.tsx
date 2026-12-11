import { WorkflowDetailView } from "@/components/workflows/workflow-detail-view";

export default async function WorkflowDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <WorkflowDetailView workflowId={decodeURIComponent(id)} />;
}

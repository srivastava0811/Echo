import { MonitorDetailView } from "@/components/monitoring/monitor-detail-view";

export default async function MonitorDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <MonitorDetailView monitorId={decodeURIComponent(id)} />;
}

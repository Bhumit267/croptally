import { notFound } from "next/navigation";
import Workspace from "../../components/workspace";
import { views, type View } from "../../components/views";

export default async function Page({ params }: { params: Promise<{ view?: string[] }> }) {
  const { view = [] } = await params;
  const current = view[0] ?? "overview";
  if (view.length > 1 || !views.includes(current as View)) notFound();
  return <Workspace view={current as View} />;
}

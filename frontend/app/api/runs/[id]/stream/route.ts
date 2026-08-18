import { NextRequest } from "next/server";
import { BACKEND_URL } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(req: NextRequest, { params }: { params: { id: string } }) {
  const r = await fetch(`${BACKEND_URL}/api/runs/${params.id}/stream`, {
    cache: "no-store",
    headers: { Accept: "text/event-stream" },
  });
  return new Response(r.body, {
    status: r.status,
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}

import { NextRequest, NextResponse } from "next/server";
import { BACKEND_URL } from "@/lib/types";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET(
  req: NextRequest,
  { params }: { params: { ticker: string; date: string } }
) {
  const baselines = req.nextUrl.searchParams.get("baselines") ?? "true";
  const r = await fetch(
    `${BACKEND_URL}/api/eval/${params.ticker}/${params.date}?baselines=${baselines}`,
    { cache: "no-store" }
  );
  return new NextResponse(await r.text(), {
    status: r.status,
    headers: { "Content-Type": "application/json" },
  });
}

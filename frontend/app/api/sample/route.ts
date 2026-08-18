import { NextRequest, NextResponse } from "next/server";
import { BACKEND_URL } from "@/lib/types";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const ticker = req.nextUrl.searchParams.get("ticker") || "";
  const qs = ticker ? `?ticker=${encodeURIComponent(ticker)}` : "";
  const r = await fetch(`${BACKEND_URL}/api/sample${qs}`, { cache: "no-store" });
  return new NextResponse(await r.text(), {
    status: r.status,
    headers: { "Content-Type": "application/json" },
  });
}

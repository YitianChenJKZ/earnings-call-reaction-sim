import { NextResponse } from "next/server";
import { BACKEND_URL } from "@/lib/types";

export const dynamic = "force-dynamic";

export async function GET() {
  const r = await fetch(`${BACKEND_URL}/api/tickers`, { cache: "no-store" });
  return new NextResponse(await r.text(), {
    status: r.status,
    headers: { "Content-Type": "application/json" },
  });
}

import { ImageResponse } from "next/og";
import { BACKEND_URL } from "@/lib/types";

export const runtime = "edge";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image({ params }: { params: { id: string } }) {
  let ticker = "TICKER";
  let status = "run";
  let n = 0;
  try {
    const r = await fetch(`${BACKEND_URL}/api/runs/${params.id}`, { cache: "no-store" });
    if (r.ok) {
      const data = await r.json();
      ticker = data.ticker || ticker;
      status = data.status || status;
      n = (data.analysts || []).length;
    }
  } catch {
    /* OG should still render */
  }
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          background: "#0B0E11",
          color: "#EDEAE3",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 72,
          fontFamily: "Georgia, serif",
        }}
      >
        <div style={{ display: "flex", color: "#F5A623", fontSize: 22, letterSpacing: 6 }}>
          REHEARSAL
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 84, fontStyle: "italic" }}>{ticker}</div>
          <div style={{ marginTop: 16, fontSize: 28, color: "#8B8E93" }}>
            {n} analyst personas · {status}
          </div>
        </div>
        <div style={{ display: "flex", color: "#F5A623", fontSize: 20 }}>
          Predicted questions, not a transcript
        </div>
      </div>
    ),
    size
  );
}

import { ImageResponse } from "next/og";
import { BACKEND_URL } from "@/lib/types";

export const runtime = "edge";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function Image({
  params,
}: {
  params: { ticker: string; date: string };
}) {
  let coverage = "—";
  let precision = "—";
  try {
    const r = await fetch(
      `${BACKEND_URL}/api/eval/${params.ticker}/${params.date}?baselines=false`,
      { cache: "no-store" }
    );
    if (r.ok) {
      const data = await r.json();
      coverage = `${Math.round((data.persona?.coverage || 0) * 100)}%`;
      precision = `${Math.round((data.persona?.precision || 0) * 100)}%`;
    }
  } catch {
    /* still render */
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
          REHEARSAL · EVAL
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 72, fontStyle: "italic" }}>
            {params.ticker.toUpperCase()} {params.date}
          </div>
          <div style={{ display: "flex", marginTop: 28, gap: 48 }}>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <div style={{ fontSize: 18, color: "#8B8E93", letterSpacing: 3 }}>COVERAGE</div>
              <div style={{ fontSize: 64, color: "#F5A623" }}>{coverage}</div>
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <div style={{ fontSize: 18, color: "#8B8E93", letterSpacing: 3 }}>PRECISION</div>
              <div style={{ fontSize: 64 }}>{precision}</div>
            </div>
          </div>
        </div>
        <div style={{ display: "flex", color: "#8B8E93", fontSize: 20 }}>
          Headline threshold 0.80 · post-cutoff calls only
        </div>
      </div>
    ),
    size
  );
}

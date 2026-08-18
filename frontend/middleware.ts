import { NextRequest, NextResponse } from "next/server";

const BACKEND = process.env.BACKEND_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export async function middleware(request: NextRequest) {
  const { pathname, searchParams } = request.nextUrl;

  if (pathname === "/access" && searchParams.get("code") && !searchParams.get("invalid")) {
    const code = searchParams.get("code")!;
    try {
      const r = await fetch(`${BACKEND}/api/access/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code }),
      });
      if (!r.ok) {
        const dest = request.nextUrl.clone();
        dest.search = "invalid=1";
        return NextResponse.redirect(dest);
      }
      const data = await r.json();
      const dest = request.nextUrl.clone();
      dest.pathname = "/";
      dest.search = "";
      const res = NextResponse.redirect(dest);
      res.cookies.set("rehearsal_access", data.token, {
        httpOnly: true,
        sameSite: "lax",
        path: "/",
        secure: process.env.NODE_ENV === "production",
        maxAge: 60 * 60 * 24 * 30,
      });
      return res;
    } catch {
      const dest = request.nextUrl.clone();
      dest.search = "invalid=1";
      return NextResponse.redirect(dest);
    }
  }

  if (pathname === "/api/runs" && request.method === "POST") {
    if (!request.cookies.get("rehearsal_access")) {
      return NextResponse.json(
        {
          detail: {
            code: "invite_required",
            error: "Invite required",
            detail: "Open /access?code=YOUR-CODE to start a run. Eval reports stay public.",
          },
        },
        { status: 401 }
      );
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/access", "/api/runs"],
};

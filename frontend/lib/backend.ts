import { cookies } from "next/headers";
import { BACKEND_URL } from "./types";

export { BACKEND_URL };

export function inviteHeaders(): HeadersInit {
  const token = cookies().get("rehearsal_access")?.value;
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["X-Invite-Token"] = token;
  return headers;
}

export async function backendFetch(path: string, init: RequestInit = {}) {
  const url = `${BACKEND_URL}${path}`;
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const token = cookies().get("rehearsal_access")?.value;
  if (token && !headers.has("X-Invite-Token")) {
    headers.set("X-Invite-Token", token);
  }
  return fetch(url, { ...init, headers, cache: "no-store" });
}

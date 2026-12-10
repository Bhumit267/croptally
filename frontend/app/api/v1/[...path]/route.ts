import type { NextRequest } from "next/server";

const allowed = new Set(["markets", "prices", "compare", "compare/options", "forecasts",
  "analytics", "account", "admin/health"]);

async function forward(request: NextRequest, { params }: { params: Promise<{path: string[]}> }) {
  const route = (await params).path.join("/");
  if (!allowed.has(route)) return Response.json({ detail: "Unknown resource" }, { status: 404 });
  const method = request.method;
  if (method !== (route === "compare" ? "POST" : "GET")) {
    return Response.json({ detail: "Method not allowed" }, { status: 405 });
  }
  const backend = process.env.CROPTALLY_API_URL ?? "http://127.0.0.1:8000";
  const headers = new Headers({ "content-type": "application/json" });
  const authorization = request.headers.get("authorization");
  if (authorization && (route === "account" || route.startsWith("admin/"))) {
    headers.set("authorization", authorization);
  }
  try {
    const publicRead = method === "GET" && route !== "account" && !route.startsWith("admin/");
    const result = await fetch(`${backend.replace(/\/$/, "")}/api/v1/${route}${request.nextUrl.search}`, {
      method, headers,
      ...(publicRead ? { next: { revalidate: 120 } } : { cache: "no-store" as const }),
      body: method === "POST" ? await request.text() : undefined,
      signal: AbortSignal.timeout(20_000),
    });
    if (!result.headers.get("content-type")?.includes("application/json")) {
      return Response.json({ detail: "The market service returned an unexpected response." }, { status: 502 });
    }
    return new Response(result.body, { status: result.status, headers: {
      "content-type": "application/json", "cache-control": "no-store",
    } });
  } catch {
    return Response.json({ detail: "The market service is temporarily unavailable. Try again shortly." }, { status: 503 });
  }
}

export { forward as GET, forward as POST };

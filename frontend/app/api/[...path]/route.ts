import { NextRequest } from "next/server";
export const dynamic = "force-dynamic";
const origin = process.env.BACKEND_URL || "http://127.0.0.1:8000";

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  if (path.some((p) => !/^[a-zA-Z0-9_.-]+$/.test(p) || p === "." || p === ".."))
    return Response.json({ detail: "Invalid API route." }, { status: 400 });
  if (request.method !== "GET") {
    const originHeader = request.headers.get("origin");
    if (
      request.headers.get("sec-fetch-site") === "cross-site" ||
      (originHeader &&
        new URL(originHeader).host !== request.headers.get("host"))
    )
      return Response.json(
        { detail: "Cross-site changes are blocked." },
        { status: 403 },
      );
    // Next gives bodiless requests an empty stream, so decide from headers.
    const length = request.headers.get("content-length");
    if (length || request.headers.get("transfer-encoding")) {
      if (!length || !/^\d+$/.test(length))
        return Response.json(
          { detail: "A content length is required." },
          { status: 411 },
        );
      if (Number(length) > 12 * 1024 * 1024 + 32768)
        return Response.json(
          { detail: "Upload exceeds 12 MiB." },
          { status: 413 },
        );
    }
  }
  const url = new URL("/api/" + path.map(encodeURIComponent).join("/"), origin);
  url.search = request.nextUrl.search;
  const headers = new Headers();
  for (const key of ["content-type", "cookie", "accept", "content-length"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }
  try {
    const options: RequestInit & { duplex?: "half" } = {
      method: request.method,
      headers,
      cache: "no-store",
      redirect: "manual",
    };
    if (request.headers.get("content-length") && request.body) {
      options.body = request.body;
      options.duplex = "half";
    }
    const response = await fetch(url, options);
    const outgoing = new Headers();
    for (const key of [
      "content-type",
      "content-disposition",
      "set-cookie",
      "content-security-policy",
    ]) {
      const value = response.headers.get(key);
      if (value) outgoing.set(key, value);
    }
    outgoing.set("cache-control", "no-store");
    outgoing.set("x-content-type-options", "nosniff");
    return new Response(response.body, {
      status: response.status,
      headers: outgoing,
    });
  } catch {
    return Response.json(
      {
        detail:
          "The local verification service is unavailable. Check the backend and retry.",
      },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };

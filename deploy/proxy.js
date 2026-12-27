// All traffic to the home service uses a private Workers VPC binding.
function error(status, detail) {
  return Response.json(
    { detail },
    { status, headers: { "Cache-Control": "no-store" } },
  );
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const { pathname, search } = url;
    if (!pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    const allowed = [
      [/^\/api\/admin\/session$/, ["GET", "POST", "DELETE"]],
      [/^\/api\/admin\/report$/, ["GET"]],
      [/^\/api\/stats$/, ["GET"]],
      [/^\/api\/visits$/, ["POST"]],
      [/^\/api\/session$/, ["GET", "POST", "DELETE"]],
      [/^\/api\/jobs$/, ["GET", "POST"]],
      [/^\/api\/jobs\/[0-9a-f]{32}$/, ["GET", "DELETE"]],
      [/^\/api\/jobs\/[0-9a-f]{32}\/file$/, ["GET", "HEAD"]],
    ];
    const { method, headers: h } = request;
    if (
      !allowed.some(
        ([re, methods]) => re.test(pathname) && methods.includes(method),
      ) ||
      search.length > 512
    )
      return error(404, "expired");
    if (
      h.get("Sec-Fetch-Site") === "cross-site" ||
      (h.has("Origin") && h.get("Origin") !== url.origin) ||
      (!["GET", "HEAD"].includes(method) && h.get("X-ReelRinse") !== "1")
    )
      return error(403, "origin");
    const admin = pathname.startsWith("/api/admin/");
    if (
      admin &&
      (h.get("X-ReelRinse") !== "1" ||
        (method !== "GET" && h.get("Origin") !== url.origin) ||
        (pathname.endsWith("/session") && search))
    )
      return error(403, "origin");
    if (pathname === "/api/visits") {
      if (h.get("Origin") !== url.origin) return error(403, "origin");
      if (Number(h.get("Content-Length")) > 0) return error(413, "size");
    }
    if (
      Number(h.get("Content-Length")) >
      (admin ? 1024 : pathname.endsWith("/session") ? 128 : 50000000)
    )
      return error(413, "size");
    if (
      pathname.startsWith("/api/jobs") &&
      !/(?:^|;\s*)__Host-reelrinse=[a-zA-Z0-9_-]{43}(?:;|$)/.test(
        h.get("cookie") || "",
      )
    )
      return error(401, "auth");
    const headers = new Headers();
    for (const name of [
      "cookie",
      "range",
      "content-type",
      "x-reelrinse",
      "x-rr-upload",
    ]) {
      if (h.has(name)) headers.set(name, h.get(name));
    }
    headers.set("X-RR-Client", h.get("CF-Connecting-IP") || "unknown");
    if (pathname === "/api/visits")
      headers.set("X-RR-Country", request.cf?.country || "XX");
    try {
      const res = await env.ORIGIN.fetch(
        new Request("http://localhost" + pathname + search, {
          method,
          headers,
          body:
            method === "POST" && pathname !== "/api/visits"
              ? request.body
              : null,
          redirect: "manual",
        }),
      );
      if (
        (res.status >= 500 && !(admin && res.status === 503)) ||
        (res.status >= 300 && res.status < 400)
      )
        return error(503, "offline");
      const reply = new Response(res.body, res);
      reply.headers.set("Cache-Control", "private, no-store");
      reply.headers.set("Cross-Origin-Resource-Policy", "same-origin");
      reply.headers.set("X-Content-Type-Options", "nosniff");
      return reply;
    } catch {
      return error(503, "offline");
    }
  },
};

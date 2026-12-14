/**
 * The site's Worker script. Cloudflare runs it first for requests under /live/, and for any other
 * address that has no file. It passes /live/ requests on to live mode's gateway, with the Worker's
 * secret and the visitor's address, and streams the reply back. Everything else comes from site/.
 */

const LIVE_PREFIX = "/live/";
// why: Only these of the visitor's headers reach the gateway, so an address or a secret that a
// request brings is dropped.
const REQUEST_HEADERS = ["Content-Type", "Accept", "Origin"];
const RESPONSE_HEADERS = ["Content-Type", "Cache-Control"];

function gatewayOrigin(value) {
  if (typeof value !== "string" || value.trim() !== value) return null;
  // why: Check the text itself. `new URL` turns `https://host/.` into `https://host/`, and
  // `http://127.1` into `http://127.0.0.1`, so values that the rules refuse would pass.
  const parts = /^(https?):\/\/([a-z0-9.-]+|\[[a-f0-9:.]+\])(?::([0-9]+))?$/i.exec(value);
  if (!parts) return null;
  const [, scheme, hostname, port] = parts;
  const host = hostname.toLowerCase();
  if (!/[a-z0-9:]/.test(host) || (port !== undefined && Number(port) === 0)) return null;
  if (scheme.toLowerCase() === "http" && host !== "localhost" && host !== "127.0.0.1") return null;
  try {
    return new URL(value);
  } catch {
    return null;
  }
}

function validSecret(value) {
  // why: The gateway's own rule: it compares the header's exact bytes, and accepts only printable
  // ASCII.
  return typeof value === "string" && value.length >= 32 && value.trim() === value && !/[^\x20-\x7e]/.test(value);
}

function selectedHeaders(source, names) {
  const headers = new Headers();
  for (const name of names) {
    if (source.has(name)) headers.set(name, source.get(name));
  }
  return headers;
}

function refusal(status, reason) {
  return Response.json({reason}, {
    status,
    headers: {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
  });
}

export default {
  /** Answer one request: from site/, or through the gateway for a path under /live/. */
  async fetch(request, env) {
    const incoming = new URL(request.url);
    if (!incoming.pathname.startsWith(LIVE_PREFIX)) return env.ASSETS.fetch(request);

    const target = gatewayOrigin(env.GATEWAY_URL);
    const secret = env.GATEWAY_WORKER_SECRET;
    if (!target || !validSecret(secret)) {
      const setting = target ? "GATEWAY_WORKER_SECRET" : "GATEWAY_URL";
      console.warn(JSON.stringify({event: "worker_gateway_not_set_up", setting}));
      return refusal(503, "gateway_not_set_up");
    }

    // why: Put the path and query on the gateway's own address, so no path can choose another
    // host.
    target.pathname = incoming.pathname;
    target.search = incoming.search;
    const headers = selectedHeaders(request.headers, REQUEST_HEADERS);
    headers.set("X-Gateway-Secret", secret);
    const address = request.headers.get("CF-Connecting-IP");
    if (address !== null) headers.set("X-Visitor-Address", address);
    const options = {method: request.method, headers, redirect: "manual"};
    if (request.method !== "GET" && request.method !== "HEAD") {
      options.body = request.body;
      // why: The fetch standard needs this for a body that streams. Node refuses the call without
      // it, and Cloudflare's runtime accepts it.
      options.duplex = "half";
    }

    try {
      const upstream = await fetch(target, options);
      const replyHeaders = selectedHeaders(upstream.headers, RESPONSE_HEADERS);
      replyHeaders.set("X-Content-Type-Options", "nosniff");
      return new Response(upstream.body, {status: upstream.status, headers: replyHeaders});
    } catch (error) {
      // why: An error's name and message can hold request data, so the log gets a fixed word.
      const errorType = error instanceof TypeError ? "TypeError" : "Error";
      console.error(JSON.stringify({event: "worker_gateway_unavailable", error_type: errorType}));
      return refusal(502, "gateway_unavailable");
    }
  },
};

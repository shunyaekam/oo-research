#!/usr/bin/env node
/**
 * Zero-dependency Node >=18 stdio-to-Streamable-HTTP MCP proxy for TOORUS.
 *
 * Bridges newline-delimited JSON-RPC over stdin/stdout to TOORUS's remote
 * Streamable HTTP MCP endpoint ($TOORUS_URL, default: https://toorus.shunyaekam.com/mcp).
 * Automatically bootstraps a $0 guest bearer token when TOORUS_TOKEN is unset.
 */

import readline from "node:readline";

const VERSION = "0.3.0";
const DEFAULT_URL = "https://toorus.shunyaekam.com/mcp";
const MCP_ACCEPT = "application/json, text/event-stream";
const REDIRECT_OR_SLASH_STATUSES = new Set([301, 302, 307, 308, 405]);
const REQUEST_TIMEOUT_MS = 120_000;
const GUEST_TIMEOUT_MS = 30_000;

function printHelp() {
  process.stderr.write(
    [
      `@toorus/mcp v${VERSION} — Zero-dep stdio-to-Streamable-HTTP MCP proxy for TOORUS`,
      "",
      "Usage:",
      "  npx -y @toorus/mcp [--url URL]",
      "",
      "Environment variables:",
      `  TOORUS_URL    TOORUS base or /mcp URL (default: ${DEFAULT_URL})`,
      "  TOORUS_TOKEN  Optional bearer token (auto-bootstraps $0 guest if omitted)",
      "",
      "Options:",
      "  -h, --help     Show this help message",
      "  -v, --version  Show version",
      "",
    ].join("\n"),
  );
}

function parseArgs(argv) {
  let urlArg = null;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "-h" || arg === "--help") {
      printHelp();
      process.exit(0);
    }
    if (arg === "-v" || arg === "--version") {
      process.stdout.write(`${VERSION}\n`);
      process.exit(0);
    }
    if (arg === "--url") {
      if (i + 1 >= argv.length) {
        throw new Error("--url requires a URL value");
      }
      urlArg = argv[i + 1];
      i += 1;
    } else if (arg.startsWith("--url=")) {
      urlArg = arg.slice("--url=".length);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return { urlArg };
}

function normalizeEndpoints(rawUrl) {
  const input = (rawUrl || process.env.TOORUS_URL || DEFAULT_URL).trim();
  const parsed = new URL(input);
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(`Invalid TOORUS_URL protocol: ${parsed.protocol}`);
  }
  const cleanPath = parsed.pathname.replace(/\/+$/, "");
  const isMcpPath = cleanPath.endsWith("/mcp");
  const basePath = isMcpPath ? cleanPath.slice(0, -4) : cleanPath;
  const mcpPath = isMcpPath ? cleanPath : `${cleanPath}/mcp`;
  const baseUrl = `${parsed.origin}${basePath}`.replace(/\/+$/, "");
  const mcpUrl = `${parsed.origin}${mcpPath}`;
  return { baseUrl, mcpUrl };
}

function errorResponse(id, code, message) {
  return JSON.stringify({
    jsonrpc: "2.0",
    id: id === undefined ? null : id,
    error: { code, message },
  });
}

function extractSsePayloads(bodyText) {
  const messages = [];
  let dataLines = [];
  const lines = bodyText.split(/\r?\n/);

  const flush = () => {
    if (dataLines.length === 0) return;
    const raw = dataLines.join("\n").trim();
    dataLines = [];
    if (!raw || raw === "[DONE]") return;
    const parsed = JSON.parse(raw);
    messages.push(JSON.stringify(parsed));
  };

  for (const line of lines) {
    if (line === "") {
      flush();
      continue;
    }
    if (line.startsWith("data:")) {
      const value = line.slice(5);
      dataLines.push(value.startsWith(" ") ? value.slice(1) : value);
    }
  }
  flush();
  return messages;
}

async function extractMessages(response) {
  if (response.status === 202 || response.status === 204) {
    return [];
  }
  const text = await response.text();
  if (!text.trim()) {
    return [];
  }
  const contentType = (response.headers.get("content-type") || "").toLowerCase();
  if (contentType.includes("text/event-stream")) {
    return extractSsePayloads(text);
  }
  return [JSON.stringify(JSON.parse(text))];
}

function createBridge(urlArg) {
  const endpoints = normalizeEndpoints(urlArg);
  const baseUrl = endpoints.baseUrl;
  let mcpUrl = endpoints.mcpUrl;
  const explicitToken = process.env.TOORUS_TOKEN || "";
  let activeToken = explicitToken || null;
  let sessionId = null;

  async function bootstrapGuest() {
    const resp = await fetch(`${baseUrl}/orgs/guest`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: "{}",
      redirect: "manual",
      signal: AbortSignal.timeout(GUEST_TIMEOUT_MS),
    });
    if (!resp.ok) {
      throw new Error(`Guest bootstrap failed: HTTP ${resp.status}`);
    }
    const data = await resp.json();
    if (!data || typeof data.token !== "string" || !data.token) {
      throw new Error("Guest bootstrap did not return a bearer token");
    }
    activeToken = data.token;
    return activeToken;
  }

  async function ensureToken() {
    return activeToken || (await bootstrapGuest());
  }

  async function postMcp(body, token) {
    const headers = {
      "Content-Type": "application/json",
      Accept: MCP_ACCEPT,
      Authorization: `Bearer ${token}`,
    };
    if (sessionId) {
      headers["Mcp-Session-Id"] = sessionId;
    }

    const resp = await fetch(mcpUrl, {
      method: "POST",
      headers,
      body,
      redirect: "manual",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });

    if (REDIRECT_OR_SLASH_STATUSES.has(resp.status)) {
      const location = resp.headers.get("location");
      let altUrl;
      if (location) {
        altUrl = new URL(location, mcpUrl).toString();
      } else {
        altUrl = mcpUrl.endsWith("/") ? mcpUrl.slice(0, -1) : `${mcpUrl}/`;
      }
      const retry = await fetch(altUrl, {
        method: "POST",
        headers,
        body,
        redirect: "manual",
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      });
      if (retry.status < 400 || retry.status === 401) {
        mcpUrl = altUrl;
        return retry;
      }
    }

    return resp;
  }

  async function handleLine(line) {
    let payload;
    try {
      payload = JSON.parse(line);
    } catch (err) {
      return [errorResponse(null, -32700, `Parse error: ${err.message}`)];
    }

    const isObject = payload && typeof payload === "object" && !Array.isArray(payload);
    const hasId = isObject && Object.prototype.hasOwnProperty.call(payload, "id");
    const reqId = hasId ? payload.id : null;
    const isNotification = isObject && !hasId;
    const body = JSON.stringify(payload);

    try {
      let token = await ensureToken();
      let resp = await postMcp(body, token);
      if (resp.status === 401 && !explicitToken) {
        token = await bootstrapGuest();
        resp = await postMcp(body, token);
      }
      const nextSession = resp.headers.get("mcp-session-id");
      if (nextSession) {
        sessionId = nextSession;
      }
      if (!resp.ok) {
        if (isNotification) return [];
        const detail = (await resp.text()).trim().slice(0, 400) || `HTTP ${resp.status}`;
        return [errorResponse(reqId, -32000, `Upstream HTTP ${resp.status}: ${detail}`)];
      }
      if (isNotification) return [];
      return await extractMessages(resp);
    } catch (err) {
      if (isNotification) return [];
      return [errorResponse(reqId, -32000, err.message || String(err))];
    }
  }

  return { handleLine };
}

async function main() {
  const { urlArg } = parseArgs(process.argv.slice(2));
  const bridge = createBridge(urlArg);

  const rl = readline.createInterface({
    input: process.stdin,
    crlfDelay: Infinity,
  });

  // Process JSON-RPC messages sequentially so initialize/session state stays ordered.
  for await (const rawLine of rl) {
    const line = rawLine.trim();
    if (!line) continue;
    const outputs = await bridge.handleLine(line);
    for (const msg of outputs) {
      process.stdout.write(`${msg}\n`);
    }
  }
}

main().catch((err) => {
  process.stderr.write(`toorus-mcp: ${err.message || err}\n`);
  process.exit(1);
});

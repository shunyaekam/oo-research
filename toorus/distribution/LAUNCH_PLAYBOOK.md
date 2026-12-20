# TOORUS 0.3.0 — 10-Minute Launch Playbook

Execute top-to-bottom the moment DNS points `toorus.shunyaekam.com` at the live TOORUS server. Every package and manifest has already been built and locally smoke-tested.

## Minute 0 — Pre-Flight Gate (30s)

```bash
# 1. Verify all manifests, versions, URLs, and cross-references locally
python3 toorus/distribution/verify_launch_kit.py

# 2. Verify live production domain serves discovery + A2A v1.0 + MCP + guest bootstrap
curl -sfS https://toorus.shunyaekam.com/.well-known/agent-card.json | python3 -m json.tool | head -n 15
curl -sfS https://toorus.shunyaekam.com/.well-known/mcp.json | python3 -m json.tool | head -n 15
curl -sfS https://toorus.shunyaekam.com/llms.txt | head -n 10
TOKEN=$(curl -sfS -X POST https://toorus.shunyaekam.com/orgs/guest | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")
echo "Guest token OK: ${#TOKEN} chars"
# Note: check POST /mcp vs POST /mcp/ (both stdio bridges handle Starlette 405 redirect automatically,
# and fixing Mount('/mcp') trailing-slash handling lets direct HTTP clients POST /mcp without redirect).
curl -sS -o /dev/null -w "POST /mcp  -> HTTP %{http_code}\n" -X POST https://toorus.shunyaekam.com/mcp  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"preflight","version":"0.3.0"}}}'
curl -sS -o /dev/null -w "POST /mcp/ -> HTTP %{http_code}\n" -X POST https://toorus.shunyaekam.com/mcp/ -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"preflight","version":"0.3.0"}}}'
```

---

## Minute 1 — PyPI (`toorus==0.3.0`)

```bash
rm -rf /tmp/toorus-release-dist
uv build --out-dir /tmp/toorus-release-dist toorus/pkg-pypi
ls -lh /tmp/toorus-release-dist
# Publish (requires PYPI_TOKEN / UV_PUBLISH_TOKEN)
UV_PUBLISH_TOKEN="$PYPI_TOKEN" uv publish /tmp/toorus-release-dist/*
# Post-publish sanity check
uvx --refresh toorus@0.3.0 --help
```

## Minute 2 — npm (`@toorus/mcp@0.3.0`)

```bash
(cd toorus/pkg-npm && npm publish --access public)
# Post-publish sanity check
npx -y @toorus/mcp@0.3.0 --version
```

## Minute 3 — Official MCP Registry (`com.shunyaekam/toorus`)

```bash
# One-time: add DNS TXT record shown by `mcp-publisher login dns` for shunyaekam.com
mcp-publisher login dns --domain shunyaekam.com
mcp-publisher publish toorus/server.json
```

## Minute 4 — Smithery

```bash
# Option A (CLI):
npx -y @smithery/cli publish --config toorus/distribution/smithery.yaml
# Option B (Web UI): submit https://github.com/shunyaekam/oo-research at https://smithery.ai/new
# (select toorus/distribution/smithery.yaml; remote URL: https://toorus.shunyaekam.com/mcp)
```

## Minute 5 — Glama

1. Open `https://glama.ai/mcp/servers` and connect `https://github.com/shunyaekam/oo-research`.
2. Ensure `toorus/distribution/glama.json` is readable on the default branch (or copy to repo root for ownership check).
3. Verify license (`Apache-2.0`), remote Streamable HTTP (`https://toorus.shunyaekam.com/mcp`), and stdio (`npx -y @toorus/mcp` / `uvx toorus mcp`).

## Minute 6 — ClawHub (OpenClaw)

```bash
rm -rf /tmp/toorus-scientist-skill && mkdir -p /tmp/toorus-scientist-skill
cp toorus/distribution/SKILL_SCIENTIST.md /tmp/toorus-scientist-skill/SKILL.md
cp toorus/distribution/clawhub.json /tmp/toorus-scientist-skill/clawhub.json
clawhub publish /tmp/toorus-scientist-skill --slug toorus-scientist --version 0.3.0
```

## Minute 7 — `skills.sh` (Claude Code / Codex / Cursor)

```bash
# Ensure skills/toorus-scientist/SKILL.md (copied from SKILL_SCIENTIST.md) is on the public branch:
npx -y skills add shunyaekam/oo-research --skill toorus-scientist
# Confirm listing appears at https://skills.sh
```

## Minute 8 — A2A Cards / A2A Registry

1. Submit `https://toorus.shunyaekam.com/.well-known/agent-card.json` at `https://a2a.cards/submit`.
2. Submit PR/entry referencing `toorus/distribution/a2a_card_submission.json` at `https://a2aregistry.org`.

## Minute 9 — Swarms Marketplace

1. Open `https://swarms.world` and register `TOORUS` (`0.3.0`).
2. Paste agent card URL `https://toorus.shunyaekam.com/.well-known/agent-card.json`, MCP URL `https://toorus.shunyaekam.com/mcp`, and guest bootstrap `POST https://toorus.shunyaekam.com/orgs/guest` (`$0`, no KYC).

## Minute 10 — Post-Launch Verification Sweep

```bash
# Test both published stdio bridges end-to-end against production
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"verify","version":"0.3.0"}}}' \
  | npx -y @toorus/mcp@0.3.0
uvx toorus@0.3.0 catalog search "ibm quantum"
```

Optional follow-up PRs: submit one-line entries referencing `https://toorus.shunyaekam.com/mcp` to `punkpeye/awesome-mcp-servers`, `appcypher/awesome-mcp-servers`, `pulsemcp.com/submit`, and `mcp.so/submit`.

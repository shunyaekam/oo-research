# `@toorus/mcp`

Zero-dependency Node `>=18` stdio-to-Streamable-HTTP MCP proxy for **TOORUS 0.3.0** — giving Claude Code, Cursor, Codex, and MCP Desktop clients instant zero-key access to **1,642 live scientific tools** (**1,473 zero-install Apache-2.0 REST tools**), live 156-qubit IBM Quantum Heron QPUs ($0 Open Plan), 1-call composite dossiers, and SHA-256 tamper-evident proof bundles.

- **Zero npm runtime dependencies** — pure ESM Node built-ins (`fetch`, `readline`).
- **Auto `$0` guest bootstrap** — omit `TOORUS_TOKEN` and it mints an instant guest bearer token via `POST /orgs/guest`.
- **Thin MCP schema (`~1.9k` tokens vs `35k+` raw)** — 20 compact meta-tools (`catalog_search`, `catalog_get`, `call`, `verify_receipt`, `plan_measurement`, ...).

## Usage

```json
{
  "mcpServers": {
    "toorus": {
      "command": "npx",
      "args": ["-y", "@toorus/mcp"],
      "env": {
        "TOORUS_URL": "https://toorus.shunyaekam.com/mcp"
      }
    }
  }
}
```

Or connect directly via Streamable HTTP without any local process:

- Endpoint: `https://toorus.shunyaekam.com/mcp`
- Guest token: `POST https://toorus.shunyaekam.com/orgs/guest`
- Discovery: `https://toorus.shunyaekam.com/llms.txt` · `/.well-known/mcp.json` · `/.well-known/agent-card.json`

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `TOORUS_URL` | `https://toorus.shunyaekam.com/mcp` | TOORUS base or `/mcp` URL (also `--url URL`). |
| `TOORUS_TOKEN` | *(auto `$0` guest)* | Optional bearer token for persistent orgs, credit top-ups, and hard spend caps (zero vendor API keys required). |

## Verified Benchmarks (`SciAct-Eval v2`, 2026-12-19)

- **11/12 (91.7%, 78.7s median)** vs **9/12 (75.0%)** Plain Bash & ToolUniverse v1.6.4 (`gpt-5.6-luna`, `$0` external spend).
- Live 156q IBM Heron QPU (`ibm_kingston` `dcjgrhsf4m3s73cerbeg`, Bell fidelity **0.96875**, `$0`).
- Live ASO discoverability: **97.0%** (**85%** Top-1 / **95%** Top-3).

## License

Apache-2.0 — see [LICENSE](LICENSE).

# toorus (`toorus` CLI & MCP Bridge)

Zero-key scientific execution & proof layer for AI agents: **1,642 live tools** (**1,473 zero-install Apache-2.0 REST tools**), 1-call composite dossiers, live 156-qubit IBM Quantum Heron QPU ($0 Open Plan), server-side FITS/ChEMBL reducers, spend-capped HITL approvals, and tamper-evident offline SHA-256 proof bundles.

- **Canonical endpoint:** `https://toorus.shunyaekam.com`
- **MCP (Streamable HTTP):** `https://toorus.shunyaekam.com/mcp`
- **Agent discovery:** `https://toorus.shunyaekam.com/llms.txt` · `/.well-known/agent-card.json` (A2A v1.0) · `/.well-known/mcp.json`
- **Dependencies:** `httpx` only — lightweight install, fast cold start, works cleanly with `uvx toorus`.

## Install

```bash
pip install toorus
# or run without installing:
uvx toorus --help
```

## Quickstart ($0, Zero API Keys, No KYC)

```bash
# 1. Start an instant $0 guest session
toorus login --guest

# 2. Search 1,642 live scientific tools (FTS5 + synonyms)
toorus catalog search "ibm quantum"
toorus catalog search "drug target dossier"

# 3. Call a 1-call composite dossier with hard $0 spend cap
toorus call bio.target.dossier --data '{"gene_symbol":"TP53"}' --max-cost-micro 0 --json > tp53.json

# 4. Export & verify a tamper-evident offline SHA-256 proof bundle (zero extra deps)
toorus bundle tp53.json --out tp53_bundle
toorus bundle tp53_bundle --verify
toorus verify tp53.json --offline
```

## MCP Stdio Bridge (Claude Code / Cursor / Codex / Desktop)

Run `toorus mcp` to bridge any local stdio MCP client to `https://toorus.shunyaekam.com/mcp` (auto-bootstraps a `$0` guest bearer token if `TOORUS_TOKEN` is unset):

```json
{
  "mcpServers": {
    "toorus": {
      "command": "uvx",
      "args": ["toorus", "mcp"],
      "env": {
        "TOORUS_URL": "https://toorus.shunyaekam.com"
      }
    }
  }
}
```

## Verified Benchmarks (`SciAct-Eval v2`, 2026-12-19)

Evaluated across 12 tasks × 3 arms (`codex` / `gpt-5.6-luna`, `$0.00` external spend):

| Arm | Score | Median Wall Time | Notes |
| :--- | :---: | :---: | :--- |
| **`toorus` CLI** | **11/12 (91.7%)** | **78.7s** | Only pass on live 156q IBM Heron QPU (`ibm_kingston` `dcjgrhsf4m3s73cerbeg`, Bell fidelity **0.96875**, `$0`) |
| Plain Bash / Python | 9/12 (75.0%) | 79.0s | — |
| ToolUniverse v1.6.4 | 9/12 (75.0%) | 105.6s | — |

- **Live ASO Discoverability:** **97.0%** (**85%** Top-1 / **95%** Top-3 precision across 20 queries / 5 modalities).
- **Blind AI Taste Eval:** **20/20 (100.0%)** anonymized A/B/C/D vs ToolUniverse, ClawBio, and Plain Bash/Python.

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `TOORUS_URL` | `https://toorus.shunyaekam.com` | TOORUS deployment base URL (overridable via `--url`). |
| `TOORUS_TOKEN` | *(auto guest in MCP)* | Bearer token; run `toorus login --guest` for CLI or omit in `toorus mcp`. |

## License

Apache-2.0 — see [LICENSE](LICENSE). Source: [github.com/shunyaekam/oo-research](https://github.com/shunyaekam/oo-research).

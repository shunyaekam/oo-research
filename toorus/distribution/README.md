# TOORUS 0.3.0 — Ready-to-Fire 9-Marketplace Launch Kit

Publish-ready, locally built & smoke-tested packages and spec-valid manifests for all 9 major agent discovery surfaces. **Nothing has been published to external registries yet** — follow [`LAUNCH_PLAYBOOK.md`](LAUNCH_PLAYBOOK.md) once `toorus.shunyaekam.com` is bound to ship everything in under 10 minutes.

## Local Package Artifacts

- **PyPI (`toorus==0.3.0`):** [`../pkg-pypi/`](../pkg-pypi/) — lightweight standalone CLI & MCP stdio bridge (`httpx` only, ~32 KB wheel).
- **npm (`@toorus/mcp@0.3.0`):** [`../pkg-npm/`](../pkg-npm/) — zero-dep Node `>=18` stdio-to-Streamable-HTTP MCP proxy (~8.2 KB tarball).
- **MCP Registry Manifest:** [`../server.json`](../server.json) — declares both `toorus` (PyPI / `uvx`) and `@toorus/mcp` (npm / `npx`) plus remote `streamable-http`.

## Verified Facts & Benchmarks Used Across All Manifests

- **Version:** `0.3.0`
- **Canonical Production Base URL:** `https://toorus.shunyaekam.com`
- **MCP (Streamable HTTP):** `https://toorus.shunyaekam.com/mcp`
- **A2A v1.0 Agent Card:** `https://toorus.shunyaekam.com/.well-known/agent-card.json` (verified live `protocolVersion: "1.0"`; fallback `/.well-known/agent.json`)
- **Live Catalog:** **1,642 live tools** (**1,636 free**, **1,473 zero-install Apache-2.0 REST tools**, **4 composite workflows**)
- **Live ASO Discoverability:** **97.0%** (**85%** Top-1 / **95%** Top-3 precision across 20 queries / 5 modalities)
- **SciAct-Eval v2 (12 tasks × 3 arms, 2026-12-19, `codex` / `gpt-5.6-luna`, `$0.00` external spend):**
  - `toorus_cli`: **11/12 (91.7%)** · median `78.72s` · `$1.7065`
  - `bash_python`: **9/12 (75.0%)** · median `79.00s` · `$1.3975`
  - `tooluniverse_deferred` (v1.6.4): **9/12 (75.0%)** · median `105.59s` · `$1.8108`
  - Live QPU (`T3.1`): `ibm_kingston` (156-qubit IBM Heron, job `dcjgrhsf4m3s73cerbeg`), Bell fidelity **0.96875**, `$0.00`
- **Blind AI Taste Eval (2026-12-19, anonymized A/B/C/D, `codex` / `gpt-5.6-luna`):**
  - **20/20 (100.0%)** vs Harvard ToolUniverse (`0`), ClawBio (`0`), Plain Bash/Python (`0`)

---

## 9-Marketplace Launch Matrix

| # | Marketplace / Surface | Manifest / Artifact | Publish Target |
| :-: | :--- | :--- | :--- |
| 1 | **PyPI** | [`../pkg-pypi/pyproject.toml`](../pkg-pypi/pyproject.toml) | `toorus==0.3.0` (`uv build` + `uv publish`) |
| 2 | **npm** | [`../pkg-npm/package.json`](../pkg-npm/package.json) | `@toorus/mcp@0.3.0` (`npm publish --access public`) |
| 3 | **Official MCP Registry** | [`../server.json`](../server.json) | `com.shunyaekam/toorus` (`mcp-publisher publish`) |
| 4 | **Smithery** | [`smithery.yaml`](smithery.yaml) | `https://smithery.ai/new` / `npx @smithery/cli publish` |
| 5 | **Glama** | [`glama.json`](glama.json) | `https://glama.ai/mcp/servers` |
| 6 | **ClawHub (OpenClaw)** | [`clawhub.json`](clawhub.json) + [`SKILL_SCIENTIST.md`](SKILL_SCIENTIST.md) | `clawhub publish` (`toorus-scientist`) |
| 7 | **skills.sh** | [`skills_sh.json`](skills_sh.json) + [`SKILL_SCIENTIST.md`](SKILL_SCIENTIST.md) | `npx skills add shunyaekam/oo-research --skill toorus-scientist` |
| 8 | **A2A Cards / Registry** | [`a2a_card_submission.json`](a2a_card_submission.json) | `https://a2a.cards/submit` / `a2aregistry.org` |
| 9 | **Swarms Marketplace** | [`a2a_card_submission.json`](a2a_card_submission.json) | `https://swarms.world` |

## Local Verification

```bash
python3 toorus/distribution/verify_launch_kit.py
```

## Notes on Consistency & Honesty

- All free archive endpoints require **$0 and zero API keys** via instant guest bearer token (`POST /orgs/guest`).
- Metered instruments, scarce slots, and physical lab RFQs enforce hard micro-USD caps (`X-Toorus-Route-Max-Cost`) and HITL approvals (`POST /approvals`).
- Proof receipts (`/r/<sha256>`, `POST /verify`, `toorus bundle --verify`) verify provenance, negative controls, and SHA-256 integrity — computational archive receipts do **not** replace wet-lab replication.

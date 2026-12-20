# TOORUS 0.3.0 — Oblivious-Agent Distribution Pack

Publish-ready, spec-valid manifests for all 9 major 2026 agent discovery surfaces. **None of these have been submitted to external registries yet** — use this checklist to publish cleanly in one pass.

## Verified Facts & Benchmarks Used Across All Manifests

- **Version:** `0.3.0` (matches [`../server.json`](../server.json), [`../llms.txt`](../llms.txt), [`../SKILL.md`](../SKILL.md))
- **Repository:** `https://github.com/shunyaekam/oo-research` (`subfolder: lab-network`)
- **Production API / MCP:** `https://api.research.shunyaekam.com` (`/mcp`, `/llms.txt`, `/.well-known/mcp.json`, `/.well-known/agent.json`)
- **SciAct-Eval v2 (12 tasks × 3 arms, 2026-12-19, `codex` / `gpt-5.6-luna`, `$0.00` external spend):**
  - `toorus_cli`: **11/12 (91.7%)** · median `78.72s` · `$1.7065` (n=10 non-timeout; pre-UX-fix: `10/12 = 83.3%`)
  - `bash_python`: **9/12 (75.0%)** · median `79.00s` · `$1.3975`
  - `tooluniverse_deferred` (v1.6.4): **9/12 (75.0%)** · median `105.59s` · `$1.8108`
  - Live QPU (`T3.1`): `ibm_kingston` (156-qubit IBM Heron, job `dcjgrhsf4m3s73cerbeg`), Bell fidelity **0.96875**, `$0.00`
- **Blind AI Taste Eval (2026-12-19, anonymized A/B/C/D, `codex` / `gpt-5.6-luna`):**
  - **20/20 (100.0%)** vs Harvard ToolUniverse (`0`), ClawBio (`0`), Plain Bash/Python (`0`)

> **Pre-flight note on A2A & live tunnel URLs:** Production manifests point to `https://api.research.shunyaekam.com`. Before submitting `a2a_card_submission.json`, verify that `GET https://api.research.shunyaekam.com/.well-known/agent-card.json` returns `200 OK` (the live server currently serves `/.well-known/agent.json`; add an alias route for `agent-card.json` or update the submission URL).

---

## 9-Marketplace Zero-Fluff Submission Checklist

| # | Marketplace / Surface | Manifest / Artifact | Pre-Submit Action | Submission Command / URL |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Official MCP Registry** | [`../server.json`](../server.json) | Ensure `toorus==0.3.0` is live on PyPI & DNS TXT verified for `com.shunyaekam` | `mcp-publisher login dns && mcp-publisher publish ../server.json` |
| 2 | **Smithery** | [`smithery.yaml`](smithery.yaml) | Confirm `smithery.yaml` is at repo root or pass config path for `lab-network` | Submit `https://github.com/shunyaekam/oo-research` at `https://smithery.ai/new` (or `npx @smithery/cli publish`) |
| 3 | **Glama** | [`glama.json`](glama.json) | Copy `glama.json` to repo root (or `lab-network/`) so Glama ownership check passes | Add GitHub repo at `https://glama.ai/mcp/servers` and verify license + `stdio` / `streamable-http` |
| 4 | **PulseMCP / mcp.so** | [`../server.json`](../server.json) | Confirm GitHub repo README mentions `uvx toorus` + `https://api.research.shunyaekam.com/mcp` | Submit URL at `https://www.pulsemcp.com/submit` and `https://mcp.so/submit` |
| 5 | **ClawHub (OpenClaw)** | [`clawhub.json`](clawhub.json) + [`SKILL_SCIENTIST.md`](SKILL_SCIENTIST.md) | Stage `SKILL_SCIENTIST.md` as `SKILL.md` in a clean release folder alongside `clawhub.json` | `clawhub publish ./toorus-scientist-skill --slug toorus-scientist --version 0.3.0` (at `https://clawhub.ai`) |
| 6 | **skills.sh (Claude Code / Codex)** | [`skills_sh.json`](skills_sh.json) + [`SKILL_SCIENTIST.md`](SKILL_SCIENTIST.md) | Expose `skills/toorus-scientist/SKILL.md` in `shunyaekam/oo-research` (public branch) | `npx skills add shunyaekam/oo-research --skill toorus-scientist` → verify index at `https://skills.sh` |
| 7 | **A2A Cards / A2A Registry** | [`a2a_card_submission.json`](a2a_card_submission.json) | Confirm `/.well-known/agent-card.json` resolves (alias to `/.well-known/agent.json`) | Submit card URL at `https://a2a.cards/submit` / A2A registry PR |
| 8 | **Swarms Marketplace** | [`a2a_card_submission.json`](a2a_card_submission.json) | Verify zero-key guest bootstrap works from external IP (`POST /orgs/guest`) | Register endpoint & agent card at `https://swarms.world` |
| 9 | **PyPI + Awesome-MCP / AI-Science Lists** | [`../server.json`](../server.json) + [`SKILL_SCIENTIST.md`](SKILL_SCIENTIST.md) | Keep `pyproject.toml` version `0.3.0` and `uvx toorus` smoke-tested | `twine upload dist/*` → PR one-line entry to `punkpeye/awesome-mcp-servers` & `appcypher/awesome-mcp-servers` |

## Local Validation Command

```bash
python3 - <<'EOF'
import json, pathlib, yaml
d = pathlib.Path("toorus/distribution")
for p in sorted(d.glob("*.json")):
    json.loads(p.read_text(encoding="utf-8"))
    print("JSON OK:", p.name)
for p in sorted(d.glob("*.yaml")):
    yaml.safe_load(p.read_text(encoding="utf-8"))
    print("YAML OK:", p.name)
EOF
```

## Notes on Consistency & Honesty

- All free archive endpoints require **$0 and zero API keys** via instant guest bearer token (`POST /orgs/guest`).
- Metered instruments, scarce slots, and physical lab RFQs enforce hard micro-USD caps (`X-Toorus-Route-Max-Cost`) and HITL approvals (`POST /approvals`).
- Proof receipts (`/r/<sha256>`, `POST /verify`, `toorus bundle`) verify provenance, negative controls, and SHA-256 integrity — **never** claim a computational archive receipt replaces wet-lab replication.

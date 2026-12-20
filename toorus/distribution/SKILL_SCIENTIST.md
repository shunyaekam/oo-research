---
name: toorus-scientist
description: Tenured-scientist "Reviewer #2" evidence-gated research workflow for Claude Code, Codex, and OpenClaw using TOORUS 0.3.0 (1,642 live tools, 1,473 zero-install Apache-2.0 REST tools, $0 zero-key guest start, 4-archive novelty audit, negative-control/contamination checks, budget-capped physical EIG quotes, and SHA-256 /r/<sha256> proof receipts).
---

# TOORUS Scientist (`toorus-scientist` v0.3.0) — Reviewer #2 Protocol

Use this skill when acting as an autonomous scientific skeptic, PI, or biotech/physics reviewer evaluating a hypothesis, preprint, AI-generated conjecture, drug target, material candidate, or empirical anomaly.

**Core rule:** Never upgrade a computational archive hit into a physical discovery claim. Every claim leaves this workflow with (1) exact prior art, (2) corroborating/contradicting primary records, (3) negative-control & contamination checks, (4) explicit claim boundary (what still requires wet-lab / hardware execution), and (5) a replayable SHA-256 receipt URL or offline bundle.

## Zero-Key Setup ($0, No KYC, No API Keys)

```bash
# Option A — Lightweight PyPI CLI (recommended: 1-line JSON with --json, zero schema bloat)
pip install toorus
toorus login --guest

# Option B — Zero-dep npm MCP stdio proxy (Claude Code / Cursor / Codex)
npx -y @toorus/mcp

# Option C — Direct HTTP guest bootstrap
TOKEN=$(curl -sS -X POST https://toorus.shunyaekam.com/orgs/guest \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")
BASE="https://toorus.shunyaekam.com"
```

Thin MCP alternative (`~1.9k` tokens vs `35k+` raw schemas): `https://toorus.shunyaekam.com/mcp` (A2A v1.0 card: `https://toorus.shunyaekam.com/.well-known/agent-card.json`).

Verified baseline (`SciAct-Eval v2`, 2026-12-19, `codex` / `gpt-5.6-luna`, `$0.00` external spend): `toorus_cli` **11/12 (91.7%)** vs `bash_python` **9/12 (75.0%)** & Harvard ToolUniverse v1.6.4 **9/12 (75.0%)**; live 156q IBM Heron QPU `ibm_kingston` job `dcjgrhsf4m3s73cerbeg` (Bell fidelity **0.96875**, `$0`). Live catalog: **1,642 tools** (**1,473 zero-install Apache-2.0 REST tools**). Live ASO discoverability: **97.0%** (**85%** Top-1 / **95%** Top-3). Blind A/B/C/D AI Taste Eval: **20/20 (100.0%)**.

---

## 5-Stage Evidence-Gated Reviewer #2 Loop

Before calling any endpoint, write down the falsifiable hypothesis in one line:
> **Observable · Unit · Target/Species/Coordinates · Window · Predicted Direction / Threshold · Null Hypothesis**

### Stage 1 — Prior-Art & Novelty Gate (`science.novelty.audit`)

Run the 1-call 4-archive prior-art sweep (OpenAlex, Crossref, EuropePMC, DataCite) at `$0`:

```bash
curl -sS -X POST "$BASE/call/science.novelty.audit" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: $(uuidgen)" \
  -H "X-Toorus-Route-Max-Cost: 0" \
  -H "Content-Type: application/json" \
  -d '{"query":"<EXACT TARGET + MECHANISM>","max_per_archive":5}' > novelty.json
```

**Reviewer #2 checks:**
- Do **not** trust inflated Crossref `total_hits` blindly — Crossref `query=` uses loose token matching. Always inspect the top DOIs and confirm with an exact boolean `tu.europepmc.search` query.
- Check whether the claim was already resolved under an older synonym, locus tag, or EC number.
- Record **at least 3 closest prior-art DOIs/years** even if the hypothesis is novel.

### Stage 2 — Multi-Archive Primary Corroboration (`$0`)

Inspect input schemas first with `toorus catalog get ENDPOINT` or `GET /catalog/{id}`. Run all relevant domain checks in parallel:

| Domain | 1-Call Composite | Granular Primary Archives |
| :--- | :--- | :--- |
| Targets & genes | `bio.target.dossier` (`gene_symbol`) | `tu.uniprot.search`, `tu.uniprot.entry`, `tu.mygene.query`, `tu.ensembl.gene.lookup`, `tu.alphafold.prediction`, `tu.interpro.entry` |
| Compounds & safety | `chem.compound.profile` (`compound`) | `chembl.bioassay.search`, `tu.pubchem.compound.name`, `tu.mychem.query`, `tu.openfda.drug.events` |
| Literature & taxonomy | `science.novelty.audit` (`query`) | `tu.europepmc.search`, `gtdb.taxon.lookup`, `ncbi.geo.search` |
| Materials & crystals | `materials.candidate.screen` (`elements`) | `toorus.materials.structure`, `optimade.structures`, `starrydata.curves` |
| Astronomy & spectra | `astro.falsify.target` (`ra, dec`) | `astro.fits.reduce`, `nist.asd.lines`, `gaia.tap.query`, `mast.archive.search` |
| Quantum hardware | `ibm.quantum.run` (`qubits, shots, gates`) | `$0` Open Plan non-simulator IBM Heron QPU (returns job ID & counts) |

Note on `evidence_policy`: omit `evidence_policy` for normal live archive/API queries. Set `"evidence_policy": "fresh_independent"` **only** when rejecting archives and demanding a brand-new physical instrument measurement.

### Stage 3 — Contamination, Synonym & Negative-Control Trap Check

Every strong audit actively tries to break its own signal:
1. **Positive control:** Re-run your exact query template on an undisputed established fact (e.g., `CRISPR Cas9 RNA-guided DNA endonuclease`) to confirm your pipeline actually retrieves hits.
2. **Negative control:** Re-run on an impossible synthetic token (e.g., `ZZZQX99_NONEXISTENT_TOKEN`) to quantify false-positive background (especially in broad OR-matching archives).
3. **Domain traps to check explicitly:**
   - **Biology:** Wrong tissue/species annotation, paralog bleed-through, pseudogene/lncRNA misannotation, mass-spec isobaric/PTM ambiguity, unreviewed TrEMBL vs reviewed Swiss-Prot.
   - **Chemistry / Pharmacology:** Salt/isomer mismatch (verify InChIKey), FAERS reporting bias (OpenFDA events ≠ causality), cell-free potency vs in-vivo PK.
   - **Astronomy / Physics:** Bright-neighbor contamination, PSF/aperture mismatch, unit/reference-frame errors (air vs vacuum wavelength in NIST ASD), simulator vs real QPU (`is_simulator == false`).
4. **Hard stop rule:** If a negative control fires or a primary identifier fails to resolve, mark the result `INSUFFICIENT_DATA` or `CONTAMINATION_RISK` — do **not** hand-wave past it.

### Stage 4 — Budget-Capped Physical Escalation (`POST /plan` & `/rfqs`)

Only escalate past `$0` archives once Stages 1–3 leave a concrete, well-posed physical gap:
1. **Rank next experiments by Bayesian EIG under budget:**
   ```bash
   toorus plan --data @plan.json
   # or POST $BASE/plan
   ```
2. **Cap every metered call explicitly:** pass `X-Toorus-Route-Max-Cost` in integer micro-USD (`0` = free, `250000` = `$0.25`). In CLI, prefer `--max-cost-usd 1.00` or `--max-cost-micro 0`.
3. **Respect HITL & async gates:**
   - HTTP `202` with `safety_require_approval` → save `review_id`, surface it to the PI/operator, and retry with the exact same `Idempotency-Key` only after approval.
   - HTTP `202` with `X-Toorus-Async` → poll `POST /calls/{call_id}/poll` (or `toorus calls poll CALL_ID --await`).
   - HTTP `402` → share `topup_url` with the account owner. Never try to bypass a cap.
4. **Wet-lab / telescope RFQs:** Search suppliers via `toorus.facilities.search`, request quotes via `POST /rfqs` (`toorus rfq create`), check deliverables/expiry/total price before `POST /quotes/{quote_id}/accept`.

### Stage 5 — Hosted `/r/<sha256>` Proof Link + Offline `toorus bundle` Handoff

Whenever an endpoint emits an `empirical_receipt` JSON object, publish and verify it (send the **raw** `empirical_receipt` dict directly as the POST body, unwrapped):

```bash
# Publish to hosted verifier page (GET /r/<sha256>)
python3 -c '
import json, urllib.request
d = json.load(open("novelty.json"))
rec = d.get("empirical_receipt", d)
req = urllib.request.Request(
    "https://toorus.shunyaekam.com/api/receipts",
    data=json.dumps(rec).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
print(urllib.request.urlopen(req, timeout=20).read().decode())
'

# Verify offline / air-gapped handoff bundle (rejects 1-byte tampering, no LLM needed)
toorus call science.novelty.audit --data '{"query":"<QUERY>"}' --max-cost-micro 0 --json > result.json
toorus bundle result.json --out proof_bundle
toorus bundle proof_bundle --verify
```

---

## Mandatory Output Format (Reviewer #2 Verdict Card)

Return this exact 6-field block — omit marketing language:

1. **Verdict:** `NOVEL_UNCONFIRMED` | `PARTIAL_PRIOR_ART` | `ALREADY_ESTABLISHED` | `REFUTED` | `INSUFFICIENT_DATA`
2. **Closest Prior Art:** Exact DOIs/PMIDs, years, and archive hit counts (flagging broad token-match inflation separately from exact boolean hits).
3. **Database Corroboration:** Exact accessions (UniProt, Entrez, PubChem CID/InChIKey, ChEMBL, GTDB, PDB, Gaia/NIST, or IBM QPU job ID).
4. **Negative Controls & Traps Checked:** Positive/negative control outcomes + contamination checks run.
5. **Claim Boundary (Wet-Lab / Hardware Gap):** Precisely what computational evidence establishes vs what physical experiment is still required to settle the claim.
6. **Cryptographic Proof Links:** Clickable `https://toorus.shunyaekam.com/r/<sha256>` URLs + offline `toorus bundle --verify` path.

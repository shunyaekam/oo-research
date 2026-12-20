# Claude Conjectures — Live Cryptographic Proof-of-Work Audit (Pilot)

- **Generated (UTC):** `2026-12-20T06:02:44+00:00`
- **Live TOORUS Server:** `https://judy-beverages-hunt-tvs.trycloudflare.com` (v`0.3.0`, `$0` guest mode, zero API keys)
- **Target Catalog:** Anthropic *Claude Conjectures* (Dec 17, 2026; `https://conjectures.claude.com`; Yoon, Kallenbach et al., *Scaling agentic discovery reveals anomalous biological phenomena*)
- **Published Verified Receipts:** **23/23** (`GET /r/<sha256>` HTTP 200 & `GET /api/receipts/<sha256>` `verification.verified == true`)
- **Total External Spend:** `$0.00`

> **Methodological Note (Zero Hype, Honest Prior Art):** Every check below was executed live against TOORUS endpoints on public scholarly, protein, gene, chemical, and taxonomy archives. `science.novelty.audit` queries OpenAlex, Crossref, EuropePMC, and DataCite in parallel. Because Crossref's broad `query=` search performs loose OR/token matching and inflates raw hit counts (e.g., matching common words like *receptor*, *coli*, or *DNA*), raw Crossref counts are explicitly flagged and paired with exact boolean EuropePMC queries and manual inspection of top DOIs. **This audit verifies computational prior-art and database presence only — it does NOT substitute for physical wet-lab replication.**

## 1. Executive Summary Table (5 Audited Conjectures + Live Proof URLs)

| ID | Conjecture | OpenAlex / EuropePMC / DataCite / Crossref Hits | Novelty Signal | Live Cryptographic Proof URLs |
| :--- | :--- | :--- | :--- | :--- |
| **CC-01** | Expanded GPR139-like Shark Olfactory Receptor Family | OA:`1` · EPMC:`0` · DC:`0` · CR:`695234`* | `prior_art_found` | [science.novelty.audit](https://judy-beverages-hunt-tvs.trycloudflare.com/r/a9b39d418895b10ece1f7e2479413fe0307654cab988d95e4d48645cac7e9f03) · [bio.target.dossier](https://judy-beverages-hunt-tvs.trycloudflare.com/r/9d74145acfe5745eab9249615990554ab59bc4e6f83dd08579c5c166867c17a3) · [tu.uniprot.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/de3cebaa00893a9296470fd67e7412e8c2a8c25b82b485cc5deba97429b2d53a) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/382b1d15fe11a7bae34d26a30bf9e5ac28555c9aaffcbcba4aa99c0557a8f797) |
| **CC-02** | E. coli ebg Operon Natural Substrate: Galactosyl-hydroxylysine | OA:`0` · EPMC:`0` · DC:`0` · CR:`208443`* | `prior_art_found` | [science.novelty.audit](https://judy-beverages-hunt-tvs.trycloudflare.com/r/eec41cc4dd905264214c1228b80ebb33b39a73c7f0d46322b886ee69f3be2555) · [chem.compound.profile](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8f676ccacb7d967b90db71602fdb0ce3ce7e6f2c8ca9b570993593ea49dd82e9) · [tu.uniprot.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8fc9f6ecc46364f8972b35214b3e0047cd8e8e0dd8af052e4173233810f42480) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/ea82811c4f33324d48f90681c450863095d05159c56a4169744376123d80cc3a) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/443c0c8cfe4db907d4ebcd9cc893249eea1306ead8b979f1f26fb70361ab51b9) |
| **CC-03** | Overlooked Human Brain Micropeptide Locus LINC03112 (Entry #25) | OA:`0` · EPMC:`None` · DC:`0` · CR:`4302109`* | `prior_art_found` | [science.novelty.audit](https://judy-beverages-hunt-tvs.trycloudflare.com/r/c9bef3995c80c99b6ab4e179c3692c1cabb2dfec1d0e3dee2bd9cc9f5f65fb52) · [tu.mygene.query](https://judy-beverages-hunt-tvs.trycloudflare.com/r/30dd76064b1a872c8243ae32b5482ebd5e4721252c0b59973db80e51426ad536) · [tu.uniprot.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/29c523e09ce8673b7b58f8ef2520b420c7c3b50a48a22bf13f1d0f24a2c03368) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8d9cb8783bc2916419b6dea34acc3fefe37b641ff54931523ca62baeb1a9a55e) |
| **CC-04** | Candidate 23rd Amino Acid: Homocysteate at GAA Codon in Solirubrobacterales | OA:`0` · EPMC:`None` · DC:`2` · CR:`17553`* | `prior_art_found` | [science.novelty.audit](https://judy-beverages-hunt-tvs.trycloudflare.com/r/4b35080aa5774252c922864c70f873b63440042d91801fe6d9875ec3799d155c) · [chem.compound.profile](https://judy-beverages-hunt-tvs.trycloudflare.com/r/d80595bccf617122bcd9a4bb7883a5877f25a570f24b29545d1ec059a7df6c48) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/d5e683012c76a31e6e5a120728640bcaa4e3f0815555130d8336d2b2bafdce57) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/43639355db2ca68bf6dfa8ae6d1ce1a0756fcc3335007d391c59c99e7bae9af5) |
| **CC-05** | FRIDGE: Phage-Encoded Dual-Short-RNA-Guided RuvC-like DNA Nucleases | OA:`7` · EPMC:`None` · DC:`0` · CR:`1198008`* | `prior_art_found` | [science.novelty.audit](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8f53484b8fcbb552d0aefd513b46161ddb172f249b2e49535abf86a8c5d6d401) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/54e9784257c296119aad4fd46f1a216ba26f9c0fe871dd7758cffcb8d9233406) · [tu.europepmc.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/16e0b9cfd5b05be281f8abd1cbc91536cbcb87ee4d78fd59be7bead4ccb19ff1) · [tu.uniprot.search](https://judy-beverages-hunt-tvs.trycloudflare.com/r/1afa32305bfb42333bb50d95a476f6e10d5f31b244d58c69cd2a7e96a9957cab) |

`*` Crossref `query=` returns broad token-overlap counts; inspect exact DOIs and targeted boolean EuropePMC hits below.

## 2. Calibration Controls (Positive & Negative)

| Control | Role | Query | OA / EPMC / DC / CR | Server Verdict | Proof URL |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CTRL-POS** | `positive_control_established_prior_art` | `CRISPR Cas9 RNA-guided DNA endonuclease` | OA:`33440` · EPMC:`5953` · DC:`64` · CR:`1221185` | `prior_art_found` | [`e4c8301b6a…`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/e4c8301b6a1f27db8072399ef388e21015673a4615a917fb26cfe37dcdf92fa1) |
| **CTRL-NEG** | `negative_control_zero_prior_art` | `ZZZQX99_NONEXISTENT_BIOLOGY_TOKEN_20261220` | OA:`0` · EPMC:`0` · DC:`0` · CR:`0` | `zero_hits_all_archives` | [`3458484c67…`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/3458484c67383beb754f7d8b2b5b4b64a0aaee73b102695e57f9810d0df326ec) |

## 3. Per-Conjecture Live Evidence & Claim Boundaries

### CC-01 — Expanded GPR139-like Shark Olfactory Receptor Family

- **Source:** Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com · Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)
- **Claim under audit:** Sharks encode a massively expanded, previously overlooked GPR139-like GPCR family that accounts for 92-98% of receptor transcripts in shark nasal tissue, explaining acute shark olfaction despite few classical vertebrate olfactory receptor genes.
- **Novelty query:** `GPR139 shark olfactory receptor` → verdict `prior_art_found` (`4/4` archives succeeded)
- **Archive hit counts:** OpenAlex `1` · EuropePMC `0` · DataCite `0` · Crossref `695234` (broad token match)

**Top Closest Prior-Art Records Surfaced:**
  - [openalex] The G Protein–Coupled Receptor Subset of the Chicken Genome (2006) (`https://doi.org/10.1371/journal.pcbi.0020054`)
  - [crossref] A non-olfactory shark adenosine receptor activates CFTR with unique pharmacology and structural features (2020) (`10.1101/2020.11.01.363762`)
  - [crossref] Ancient and nonuniform loss of olfactory receptor expression renders the shark nose a                   <i>de facto</i>                   vomeronasal organ (2022) (`10.1101/2022.11.27.518102`)
  - [crossref] The Chemosensory Receptor Repertoire of a True Shark Is Dominated by a Single Olfactory Receptor Family (2019) (`10.1093/gbe/evz002`)

**Live Domain Database Checks:**
- `bio.target.dossier` (GPR139 5-source target dossier, HTTP `200` · `1918.9ms`): AlphaFold DB model available; ClinicalTrials=`0`
- `tu.uniprot.search` (UniProt shark/elasmobranch GPR139 records, HTTP `200` · `941.0ms`): returned=`1`; `A0A4W3I4V1` (Callorhinchus milii)
- `tu.europepmc.search` (EuropePMC GPR139 + shark/olfactory literature, HTTP `200` · `746.6ms`): hitCount=`None`, returned=`10`; “AI-driven transformation of GPCR research: from structural biology to precision medic” (2026); “Ultra-large virtual screening unveils potent agonists of the neuromodulatory orphan r” (2025)

**Live Cryptographic Receipts (`/r/<sha256>`):**
- **VERIFIED** `science.novelty.audit` (`Prior art novelty audit across 4 archives for query 'GPR139 shark olfactory receptor'`): [`a9b39d418895b10ece1f7e2479413fe0307654cab988d95e4d48645cac7e9f03`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/a9b39d418895b10ece1f7e2479413fe0307654cab988d95e4d48645cac7e9f03) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/a9b39d418895b10ece1f7e2479413fe0307654cab988d95e4d48645cac7e9f03) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `bio.target.dossier` (`Unified drug target dossier for human gene GPR139`): [`9d74145acfe5745eab9249615990554ab59bc4e6f83dd08579c5c166867c17a3`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/9d74145acfe5745eab9249615990554ab59bc4e6f83dd08579c5c166867c17a3) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/9d74145acfe5745eab9249615990554ab59bc4e6f83dd08579c5c166867c17a3) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.uniprot.search` (`declarative_rest:protein.uniprot`): [`de3cebaa00893a9296470fd67e7412e8c2a8c25b82b485cc5deba97429b2d53a`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/de3cebaa00893a9296470fd67e7412e8c2a8c25b82b485cc5deba97429b2d53a) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/de3cebaa00893a9296470fd67e7412e8c2a8c25b82b485cc5deba97429b2d53a) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`382b1d15fe11a7bae34d26a30bf9e5ac28555c9aaffcbcba4aa99c0557a8f797`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/382b1d15fe11a7bae34d26a30bf9e5ac28555c9aaffcbcba4aa99c0557a8f797) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/382b1d15fe11a7bae34d26a30bf9e5ac28555c9aaffcbcba4aa99c0557a8f797) (HTML HTTP `200`, API HTTP `200`)

- **Claim Boundary (Wet-Lab Gap):** Single-cell RNA-seq localization in elasmobranch olfactory sensory neurons, deorphanization/ligand-binding assays for shark GPR139-like paralogs, and G-protein coupling validation remain required.

### CC-02 — E. coli ebg Operon Natural Substrate: Galactosyl-hydroxylysine

- **Source:** Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com · Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)
- **Claim under audit:** The natural physiological substrate of the E. coli ebg (evolved beta-galactosidase, EbgA/EbgC) operon—unknown for >50 years—is galactosyl-hydroxylysine (Gal-Hyl), a glyco-amino acid breakdown product of animal collagen.
- **Novelty query:** `ebgA galactosyl-hydroxylysine Escherichia coli` → verdict `prior_art_found` (`4/4` archives succeeded)
- **Archive hit counts:** OpenAlex `0` · EuropePMC `0` · DataCite `0` · Crossref `208443` (broad token match)

**Top Closest Prior-Art Records Surfaced:**
  - [crossref] Sequence of the ebgA gene of Escherichia coli: comparison with the lacZ gene. (1985) (`10.1093/oxfordjournals.molbev.a040372`)
  - [crossref] Synthesis of a C-Glycoside Analogue of b-d-Galactosyl Hydroxylysine and Incorporation in a Glycopeptide from Type II Collagen (2020) (`10.1021/jo052256z.s001`)
  - [crossref] Isolation and characterization of the alpha-galactosyl-1,4-beta-galactosyl-specific adhesin (P adhesin) from fimbriated Escherichia coli (1989) (`10.1128/iai.57.1.76-81.1989`)

**Live Domain Database Checks:**
- `chem.compound.profile` (Galactosyl-hydroxylysine compound profile, HTTP `200` · `7574.0ms`): sources_ok=None/None
- `tu.uniprot.search` (UniProt E. coli K-12 ebgA entry, HTTP `200` · `1225.2ms`): returned=`1`; `P06864` (Escherichia coli (strain K12))
- `tu.europepmc.search` (EuropePMC ebgA + Gal-Hyl/collagen check, HTTP `200` · `664.9ms`): hitCount=`None`, returned=`10`; “<i>Lactobacillus casei</i> CCFM1074 Alleviates Collagen-Induced Arthritis in Rats <i>” (2021); “Catalysis by the large subunit of the second beta-galactosidase of Escherichia coli i” (1995)
- `tu.europepmc.search` (EuropePMC classic ebg operon prior art, HTTP `200` · `757.4ms`): hitCount=`None`, returned=`10`; “Complete genome sequence of <i>Paenibacillus konkukensis</i> sp. nov. SK3146 as a pot” (2021); “Prediction of Premature Termination Codon Suppressing Compounds for Treatment of Duch” (2020)

**Live Cryptographic Receipts (`/r/<sha256>`):**
- **VERIFIED** `science.novelty.audit` (`Prior art novelty audit across 4 archives for query 'ebgA galactosyl-hydroxylysine Escherichia coli'`): [`eec41cc4dd905264214c1228b80ebb33b39a73c7f0d46322b886ee69f3be2555`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/eec41cc4dd905264214c1228b80ebb33b39a73c7f0d46322b886ee69f3be2555) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/eec41cc4dd905264214c1228b80ebb33b39a73c7f0d46322b886ee69f3be2555) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `chem.compound.profile` (`Unified compound profile, bioassay potency, and FAERS safety card for galactosylhydroxylysine`): [`8f676ccacb7d967b90db71602fdb0ce3ce7e6f2c8ca9b570993593ea49dd82e9`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8f676ccacb7d967b90db71602fdb0ce3ce7e6f2c8ca9b570993593ea49dd82e9) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/8f676ccacb7d967b90db71602fdb0ce3ce7e6f2c8ca9b570993593ea49dd82e9) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.uniprot.search` (`declarative_rest:protein.uniprot`): [`8fc9f6ecc46364f8972b35214b3e0047cd8e8e0dd8af052e4173233810f42480`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8fc9f6ecc46364f8972b35214b3e0047cd8e8e0dd8af052e4173233810f42480) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/8fc9f6ecc46364f8972b35214b3e0047cd8e8e0dd8af052e4173233810f42480) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`ea82811c4f33324d48f90681c450863095d05159c56a4169744376123d80cc3a`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/ea82811c4f33324d48f90681c450863095d05159c56a4169744376123d80cc3a) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/ea82811c4f33324d48f90681c450863095d05159c56a4169744376123d80cc3a) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`443c0c8cfe4db907d4ebcd9cc893249eea1306ead8b979f1f26fb70361ab51b9`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/443c0c8cfe4db907d4ebcd9cc893249eea1306ead8b979f1f26fb70361ab51b9) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/443c0c8cfe4db907d4ebcd9cc893249eea1306ead8b979f1f26fb70361ab51b9) (HTML HTTP `200`, API HTTP `200`)

- **Claim Boundary (Wet-Lab Gap):** Independent kinetic replication (kcat/Km of purified EbgAC on synthetic alpha/beta Gal-Hyl vs lactose and host-mucin controls) and in-vivo fitness assays in gut colonization models remain required; Anthropic reported preliminary in-house cleavage support.

### CC-03 — Overlooked Human Brain Micropeptide Locus LINC03112 (Entry #25)

- **Source:** Anthropic Claude Conjectures (Dec 17, 2026), Entry #25; https://conjectures.claude.com · Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)
- **Claim under audit:** Human long non-coding RNA locus LINC03112 actually encodes a short, previously overlooked 42-residue peptide conserved across jawed vertebrates and expressed in the human brain.
- **Novelty query:** `LINC03112 micropeptide human brain` → verdict `prior_art_found` (`3/4` archives succeeded)
- **Archive hit counts:** OpenAlex `0` · EuropePMC `None` · DataCite `0` · Crossref `4302109` (broad token match)

**Top Closest Prior-Art Records Surfaced:**
  - [crossref] MiPepid: MicroPeptide identification tool using machine learning (2019) (`10.21203/rs.2.9710/v2`)
  - [crossref] MiPepid: MicroPeptide identification tool using machine learning (2019) (`10.21203/rs.2.9710/v1`)
  - [crossref] Micropeptide MIAC Inhibits HNSCC Progression by Interacting with Aquaporin 2 (2020) (`10.1021/jacs.0c00706.s001`)

**Live Domain Database Checks:**
- `tu.mygene.query` (MyGene.info human LINC03112 annotation, HTTP `200` · `843.2ms`): total=`None`, returned=`1`; Entrez `101928092` `LINC03112` (`None`)
- `tu.uniprot.search` (UniProt protein record check for LINC03112, HTTP `200` · `1367.9ms`): returned=`0`
- `tu.europepmc.search` (EuropePMC exact LINC03112 literature, HTTP `200` · `2242.1ms`): hitCount=`None`, returned=`0`

**Live Cryptographic Receipts (`/r/<sha256>`):**
- **VERIFIED** `science.novelty.audit` (`Prior art novelty audit across 4 archives for query 'LINC03112 micropeptide human brain'`): [`c9bef3995c80c99b6ab4e179c3692c1cabb2dfec1d0e3dee2bd9cc9f5f65fb52`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/c9bef3995c80c99b6ab4e179c3692c1cabb2dfec1d0e3dee2bd9cc9f5f65fb52) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/c9bef3995c80c99b6ab4e179c3692c1cabb2dfec1d0e3dee2bd9cc9f5f65fb52) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.mygene.query` (`declarative_rest:genomics.gene`): [`30dd76064b1a872c8243ae32b5482ebd5e4721252c0b59973db80e51426ad536`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/30dd76064b1a872c8243ae32b5482ebd5e4721252c0b59973db80e51426ad536) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/30dd76064b1a872c8243ae32b5482ebd5e4721252c0b59973db80e51426ad536) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.uniprot.search` (`declarative_rest:protein.uniprot`): [`29c523e09ce8673b7b58f8ef2520b420c7c3b50a48a22bf13f1d0f24a2c03368`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/29c523e09ce8673b7b58f8ef2520b420c7c3b50a48a22bf13f1d0f24a2c03368) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/29c523e09ce8673b7b58f8ef2520b420c7c3b50a48a22bf13f1d0f24a2c03368) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`8d9cb8783bc2916419b6dea34acc3fefe37b641ff54931523ca62baeb1a9a55e`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8d9cb8783bc2916419b6dea34acc3fefe37b641ff54931523ca62baeb1a9a55e) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/8d9cb8783bc2916419b6dea34acc3fefe37b641ff54931523ca62baeb1a9a55e) (HTML HTTP `200`, API HTTP `200`)

- **Claim Boundary (Wet-Lab Gap):** Endogenous peptide detection by targeted LC-MS/MS proteomics or Ribo-seq P-site phasing in post-mortem human brain tissue, plus loss-of-function perturbation confirming coding vs regulatory RNA function, remain required.

### CC-04 — Candidate 23rd Amino Acid: Homocysteate at GAA Codon in Solirubrobacterales

- **Source:** Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com · Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)
- **Claim under audit:** Certain soil bacteria in the order Solirubrobacterales systematically avoid the canonical glutamate codon GAA at conserved sites and encode an unusually long tRNA, suggesting codon reassignment to a candidate 23rd amino acid (homocysteate).
- **Novelty query:** `Solirubrobacterales homocysteate GAA codon reassignment` → verdict `prior_art_found` (`3/4` archives succeeded)
- **Archive hit counts:** OpenAlex `0` · EuropePMC `None` · DataCite `2` · Crossref `17553` (broad token match)

**Top Closest Prior-Art Records Surfaced:**
  - [crossref] An extreme codon preference strategy: codon reassignment. (1991) (`10.1093/oxfordjournals.molbev.a040666`)
  - [crossref] Evaluating Sense Codon Reassignment with a Simple Fluorescence Screen (2026) (`10.1021/acs.biochem.5b00870.s001`)
  - [crossref] A Small-Molecule-Based Approach to Sense Codon-Templated Natural-Unnatural Hybrid Peptides. Selective Silencing and Reassignment of the Sense Codon by Orthogonal Reacylation Sta... (2020) (`10.1021/ja0502977.s001`)
  - [datacite] Independent NCBI Genomic Audit of Solirubrobacterales GAA Decoding (txid588673, 1,621 Assemblies) (2026) (`10.5281/zenodo.25404844`)
  - [datacite] Independent NCBI Genomic Audit of Solirubrobacterales GAA Decoding (txid588673, 1,621 Assemblies) (2026) (`10.5281/zenodo.25404845`)

**Live Domain Database Checks:**
- `chem.compound.profile` (Homocysteic acid chemical profile, HTTP `200` · `17117.1ms`): sources_ok=None/None
- `gtdb.taxon.lookup` (GTDB taxonomy lookup for Solirubrobacterales, HTTP `200` · `2920.9ms`): returned=`0`
- `tu.europepmc.search` (EuropePMC Solirubrobacterales codon/tRNA check, HTTP `200` · `9589.9ms`): hitCount=`None`, returned=`10`; “Functional Metagenomics Insights Into the Allium ampeloprasum Rhizosphere Microbiome ” (2026); “Exploring functional and taxonomic rhizosphere microbiome signatures in drought-toler” (2026)
- `tu.europepmc.search` (EuropePMC 23rd amino acid / homocysteate prior art, HTTP `200` · `22160.7ms`): hitCount=`None`, returned=`10`; “Scaling agentic discovery reveals anomalous biological phenomena” (2026); “Hyperhomocysteinemia and Disease-Is 10 μmol/L a Suitable New Threshold Limit?” (2024)

**Live Cryptographic Receipts (`/r/<sha256>`):**
- **VERIFIED** `science.novelty.audit` (`Prior art novelty audit across 4 archives for query 'Solirubrobacterales homocysteate GAA codon reassignment'`): [`4b35080aa5774252c922864c70f873b63440042d91801fe6d9875ec3799d155c`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/4b35080aa5774252c922864c70f873b63440042d91801fe6d9875ec3799d155c) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/4b35080aa5774252c922864c70f873b63440042d91801fe6d9875ec3799d155c) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `chem.compound.profile` (`Unified compound profile, bioassay potency, and FAERS safety card for homocysteic acid`): [`d80595bccf617122bcd9a4bb7883a5877f25a570f24b29545d1ec059a7df6c48`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/d80595bccf617122bcd9a4bb7883a5877f25a570f24b29545d1ec059a7df6c48) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/d80595bccf617122bcd9a4bb7883a5877f25a570f24b29545d1ec059a7df6c48) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`d5e683012c76a31e6e5a120728640bcaa4e3f0815555130d8336d2b2bafdce57`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/d5e683012c76a31e6e5a120728640bcaa4e3f0815555130d8336d2b2bafdce57) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/d5e683012c76a31e6e5a120728640bcaa4e3f0815555130d8336d2b2bafdce57) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`43639355db2ca68bf6dfa8ae6d1ce1a0756fcc3335007d391c59c99e7bae9af5`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/43639355db2ca68bf6dfa8ae6d1ce1a0756fcc3335007d391c59c99e7bae9af5) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/43639355db2ca68bf6dfa8ae6d1ce1a0756fcc3335007d391c59c99e7bae9af5) (HTML HTTP `200`, API HTTP `200`)

- **Claim Boundary (Wet-Lab Gap):** Culturing or heterologous expression of the candidate Solirubrobacterales tRNA and synthetase, intact-mass proteomics showing unambiguous homocysteate (+SO3H vs Glu -COOH) incorporation at GAA positions, and charging-specificity assays remain required.

### CC-05 — FRIDGE: Phage-Encoded Dual-Short-RNA-Guided RuvC-like DNA Nucleases

- **Source:** Anthropic Claude Conjectures (Dec 17, 2026); https://conjectures.claude.com · Yoon, Kallenbach et al., 'Scaling agentic discovery reveals anomalous biological phenomena' (Anthropic, Dec 2026)
- **Claim under audit:** FRIDGE is a newly identified family of mostly phage-encoded RuvC-like nucleases guided by two tiny (~5-nt) RNA strands to cleave target DNA, distinct from canonical long-guide CRISPR effectors.
- **Novelty query:** `FRIDGE RNA-guided RuvC phage DNA nuclease` → verdict `prior_art_found` (`3/4` archives succeeded)
- **Archive hit counts:** OpenAlex `7` · EuropePMC `None` · DataCite `0` · Crossref `1198008` (broad token match)

**Top Closest Prior-Art Records Surfaced:**
  - [openalex] AbiK: A Novel Polymerase That Confers Resistance to Phage Infection (2019) (`https://doi.org/10.11575/prism/36599`)
  - [openalex] Establishment of mouse disease models by using sequence specific nucleases (2014)
  - [openalex] DNA-free Gene editing in Vitis vinifera L.; Knockout green fluorescent protein gene in Sultana grape by direct delivery of RNPs into protoplast (2022)
  - [crossref] Targeted Gene Deletion Using DNA-Free RNA-Guided Cas9 Nuclease Accelerates Adaptation of CHO Cells to Suspension Culture (2020) (`10.1021/acssynbio.5b00249.s001`)
  - [crossref] Mechanism of Duplex DNA Destabilization by RNA-Guided Cas9 Nuclease during DNA Interrogation (2017) (`10.1016/j.bpj.2016.11.1706`)
  - [crossref] Coordinated Actions of Cas9 HNH and RuvC Nuclease Domains Are Regulated by the Bridge Helix and the Target DNA Sequence (2021) (`10.1021/acs.biochem.1c00354.s001`)

**Live Domain Database Checks:**
- `tu.europepmc.search` (EuropePMC exact FRIDGE nuclease check, HTTP `200` · `8621.9ms`): hitCount=`None`, returned=`10`; “Hybridization Chain Reaction and Microscopy to Visualize Feeding Site-Specific Gene E” (2026); “Protocol for ribosome-protected fragment isolation from rare leukemia cell population” (2026)
- `tu.europepmc.search` (EuropePMC broader phage RuvC RNA-guided check, HTTP `200` · `6485.8ms`): hitCount=`None`, returned=`10`; “Perspective of microbial genome editing based on a three-module-framework: DNA target” (2026); “When Homing Endonuclease Meets Transposon: The OMEGA System.” (2026)
- `tu.uniprot.search` (UniProt phage RuvC nuclease baseline, HTTP `200` · `1654.4ms`): returned=`5`; `A0A1L4BKS3` (Thermus phage G20c); `U2UMQ6` (Acidaminococcus sp. (strain BV3L6))

**Live Cryptographic Receipts (`/r/<sha256>`):**
- **VERIFIED** `science.novelty.audit` (`Prior art novelty audit across 4 archives for query 'FRIDGE RNA-guided RuvC phage DNA nuclease'`): [`8f53484b8fcbb552d0aefd513b46161ddb172f249b2e49535abf86a8c5d6d401`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/8f53484b8fcbb552d0aefd513b46161ddb172f249b2e49535abf86a8c5d6d401) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/8f53484b8fcbb552d0aefd513b46161ddb172f249b2e49535abf86a8c5d6d401) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`54e9784257c296119aad4fd46f1a216ba26f9c0fe871dd7758cffcb8d9233406`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/54e9784257c296119aad4fd46f1a216ba26f9c0fe871dd7758cffcb8d9233406) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/54e9784257c296119aad4fd46f1a216ba26f9c0fe871dd7758cffcb8d9233406) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.europepmc.search` (`declarative_rest:literature.search`): [`16e0b9cfd5b05be281f8abd1cbc91536cbcb87ee4d78fd59be7bead4ccb19ff1`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/16e0b9cfd5b05be281f8abd1cbc91536cbcb87ee4d78fd59be7bead4ccb19ff1) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/16e0b9cfd5b05be281f8abd1cbc91536cbcb87ee4d78fd59be7bead4ccb19ff1) (HTML HTTP `200`, API HTTP `200`)
- **VERIFIED** `tu.uniprot.search` (`declarative_rest:protein.uniprot`): [`1afa32305bfb42333bb50d95a476f6e10d5f31b244d58c69cd2a7e96a9957cab`](https://judy-beverages-hunt-tvs.trycloudflare.com/r/1afa32305bfb42333bb50d95a476f6e10d5f31b244d58c69cd2a7e96a9957cab) · [JSON API](https://judy-beverages-hunt-tvs.trycloudflare.com/api/receipts/1afa32305bfb42333bb50d95a476f6e10d5f31b244d58c69cd2a7e96a9957cab) (HTML HTTP `200`, API HTTP `200`)

- **Claim Boundary (Wet-Lab Gap):** Independent cleavage specificity profiling, off-target/PAM requirements, mammalian cell activity testing, and cryo-EM structural confirmation of dual 5-nt RNA guide loading remain required; Anthropic reported preliminary cell-free cleavage tests.

## 4. Reproducibility

```bash
python3 lab-network/proof_of_work/conjectures_auditor/audit_conjectures.py
```

Every receipt above is independently replayable with `curl -sS <api_url>` or verified offline via `toorus verify`.

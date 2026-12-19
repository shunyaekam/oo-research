"""Tests for CompositeScienceAdapter (4 parallel 1-call composite workflows)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.adapters import build_default_adapters
from engine.adapters.composite_science import CompositeScienceAdapter
from engine.catalog import CatalogRegistry, ExecutionContext
from engine.config import Settings
from engine.db import Database
from engine.verify_receipt import canonical_json, verify_receipt


def _make_mock_transport(
    *,
    fail_hosts: set[str] | None = None,
    zero_hits: bool = False,
    uniprot_empty: bool = False,
) -> httpx.MockTransport:
    fail_hosts = fail_hosts or set()

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if host in fail_hosts:
            return httpx.Response(503, json={"error": "upstream unavailable"})

        # OpenAlex
        if host == "api.openalex.org":
            if zero_hits:
                return httpx.Response(200, json={"meta": {"count": 0}, "results": []})
            return httpx.Response(
                200,
                json={
                    "meta": {"count": 1200},
                    "results": [
                        {
                            "id": "https://openalex.org/W1",
                            "display_name": "LiFePO4 Cathode Review",
                            "publication_year": 2024,
                            "doi": "https://doi.org/10.1000/oa1",
                        }
                    ],
                },
            )

        # Crossref
        if host == "api.crossref.org":
            if zero_hits:
                return httpx.Response(
                    200, json={"message": {"total-results": 0, "items": []}}
                )
            return httpx.Response(
                200,
                json={
                    "message": {
                        "total-results": 420,
                        "items": [
                            {
                                "DOI": "10.1000/cr1",
                                "title": ["Aspirin Pharmacology"],
                                "published": {"date-parts": [[2023, 5, 1]]},
                                "URL": "https://doi.org/10.1000/cr1",
                            }
                        ],
                    }
                },
            )

        # EuropePMC
        if host == "www.ebi.ac.uk" and "/europepmc/" in path:
            if zero_hits:
                return httpx.Response(
                    200, json={"hitCount": 0, "resultList": {"result": []}}
                )
            return httpx.Response(
                200,
                json={
                    "hitCount": 890,
                    "resultList": {
                        "result": [
                            {
                                "id": "123456",
                                "source": "MED",
                                "pmid": "123456",
                                "doi": "10.1000/ep1",
                                "title": "TP53 Signaling in Cancer",
                                "pubYear": "2025",
                                "journalTitle": "Nature",
                            }
                        ]
                    },
                },
            )

        # DataCite
        if host == "api.datacite.org":
            if zero_hits:
                return httpx.Response(200, json={"meta": {"total": 0}, "data": []})
            return httpx.Response(
                200,
                json={
                    "meta": {"total": 55},
                    "data": [
                        {
                            "id": "10.5281/zenodo.1234",
                            "attributes": {
                                "doi": "10.5281/zenodo.1234",
                                "titles": [{"title": "Cathode XRD Dataset"}],
                                "publicationYear": 2024,
                                "url": "https://zenodo.org/records/1234",
                            },
                        }
                    ],
                },
            )

        # UniProt
        if host == "rest.uniprot.org":
            if uniprot_empty:
                return httpx.Response(200, json={"results": []})
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "primaryAccession": "P04637",
                            "uniProtkbId": "P53_HUMAN",
                            "proteinDescription": {
                                "recommendedName": {
                                    "fullName": {"value": "Cellular tumor antigen p53"}
                                }
                            },
                            "sequence": {"length": 393},
                            "comments": [
                                {
                                    "commentType": "FUNCTION",
                                    "texts": [{"value": "Acts as a tumor suppressor."}],
                                }
                            ],
                        }
                    ]
                },
            )

        # AlphaFold DB
        if host == "alphafold.ebi.ac.uk":
            return httpx.Response(
                200,
                json=[
                    {
                        "entryId": "AF-P04637-F1",
                        "globalMetricValue": 72.5,
                        "cifUrl": "https://alphafold.ebi.ac.uk/files/AF-P04637-F1-model_v4.cif",
                        "pdbUrl": "https://alphafold.ebi.ac.uk/files/AF-P04637-F1-model_v4.pdb",
                        "latestVersion": 4,
                    }
                ],
            )

        # OpenTargets GraphQL
        if host == "api.platform.opentargets.org":
            body = json.loads(request.content.decode("utf-8"))
            if "search(" in body.get("query", ""):
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "search": {
                                "hits": [{"id": "ENSG00000141510", "name": "TP53"}]
                            }
                        }
                    },
                )
            return httpx.Response(
                200,
                json={
                    "data": {
                        "target": {
                            "id": "ENSG00000141510",
                            "approvedSymbol": "TP53",
                            "approvedName": "tumor protein p53",
                            "associatedDiseases": {
                                "count": 5198,
                                "rows": [
                                    {
                                        "score": 0.8763,
                                        "disease": {
                                            "id": "MONDO_0018875",
                                            "name": "Li-Fraumeni syndrome",
                                        },
                                    }
                                ],
                            },
                        }
                    }
                },
            )

        # ClinicalTrials.gov
        if host == "clinicaltrials.gov":
            return httpx.Response(
                200,
                json={
                    "totalCount": 312,
                    "studies": [
                        {
                            "protocolSection": {
                                "identificationModule": {
                                    "nctId": "NCT01234567",
                                    "briefTitle": "TP53 Targeted Phase II Trial",
                                },
                                "statusModule": {"overallStatus": "RECRUITING"},
                                "designModule": {"phases": ["PHASE2"]},
                            }
                        }
                    ],
                },
            )

        # PubChem
        if host == "pubchem.ncbi.nlm.nih.gov":
            return httpx.Response(
                200,
                json={
                    "PropertyTable": {
                        "Properties": [
                            {
                                "CID": 2244,
                                "MolecularFormula": "C9H8O4",
                                "MolecularWeight": "180.16",
                                "ConnectivitySMILES": "CC(=O)OC1=CC=CC=C1C(=O)O",
                                "InChIKey": "BSYNRYMUTXBXSQ-UHFFFAOYSA-N",
                                "IUPACName": "2-acetyloxybenzoic acid",
                            }
                        ]
                    }
                },
            )

        # MyChem.info
        if host == "mychem.info":
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "chembl": {"molecule_chembl_id": "CHEMBL25"},
                            "drugbank": {
                                "name": "Acetylsalicylic acid",
                                "indication": "Treatment of pain, fever, and inflammation.",
                            },
                            "unii": {"unii": "R16CO5Y76E"},
                        }
                    ]
                },
            )

        # ChEMBL
        if host == "www.ebi.ac.uk" and "/chembl/" in path:
            return httpx.Response(
                200,
                json={
                    "page_meta": {"total_count": 158},
                    "activities": [
                        {
                            "target_chembl_id": "CHEMBL2094253",
                            "target_pref_name": "Cyclooxygenase",
                            "standard_type": "IC50",
                            "standard_value": "35000",
                            "standard_units": "nM",
                            "pchembl_value": "4.46",
                        },
                        {
                            "target_chembl_id": "CHEMBL2094253",
                            "target_pref_name": "Cyclooxygenase",
                            "standard_type": "IC50",
                            "standard_value": "10000",
                            "standard_units": "nM",
                            "pchembl_value": "5.00",
                        },
                    ],
                },
            )

        # OpenFDA
        if host == "api.fda.gov":
            if "count" in request.url.params:
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {"term": "FATIGUE", "count": 39244},
                            {"term": "NAUSEA", "count": 32296},
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={"meta": {"results": {"total": 626256}}, "results": []},
            )

        # OPTIMADE MP
        if host == "optimade.materialsproject.org":
            return httpx.Response(
                200,
                json={
                    "meta": {"data_available": 154387, "data_returned": 771},
                    "data": [
                        {
                            "id": "mp-19017",
                            "attributes": {
                                "chemical_formula_reduced": "LiFePO4",
                                "elements": ["Fe", "Li", "O", "P"],
                                "nsites": 28,
                                "space_group_symbol": "Pnma",
                            },
                        }
                    ],
                },
            )

        return httpx.Response(404, json={"error": f"unmocked {host}{path}"})

    return httpx.MockTransport(handler)


def test_registered_in_default_adapters_without_shifting_labs(tmp_path):
    adapters = build_default_adapters(tmp_path)
    assert adapters[1].id == "labs_and_hardware"
    ids = [a.id for a in adapters]
    assert "composite_science" in ids

    settings = Settings(data_dir=tmp_path, billing_mode="test")
    db = Database(settings)
    registry = CatalogRegistry(db, adapters)
    expected = {
        "science.novelty.audit",
        "bio.target.dossier",
        "chem.compound.profile",
        "materials.candidate.screen",
    }
    assert expected <= registry.entries.keys()
    for eid in expected:
        entry = registry.entries[eid]
        assert entry["adapter_id"] == "composite_science"
        assert entry["mode"] == "free"
        assert entry["price_micro"] == 0
        Draft202012Validator.check_schema(entry["input_schema"])


def test_novelty_audit_prior_art_and_zero_hits_and_partial_failure():
    ctx = ExecutionContext("org", "c1", "science.novelty.audit")

    # 1. Prior art found across all 4 archives.
    adapter = CompositeScienceAdapter(transport=_make_mock_transport())
    res = adapter.execute("science.novelty.audit", {"query": "LiFePO4 cathode"}, ctx)
    adapter.close()
    assert res.state == "completed"
    p = res.payload
    assert len(canonical_json(p).encode("utf-8")) <= 16384
    assert p["archives_succeeded"] == 4
    assert p["archives_queried"] == 4
    assert p["total_hits_all_archives"] == 1200 + 420 + 890 + 55
    assert p["novelty_verdict"] == "prior_art_found"
    assert verify_receipt(p["empirical_receipt"])["verified"] is True

    # 2. Zero hits across all 4 reachable archives.
    adapter_z = CompositeScienceAdapter(transport=_make_mock_transport(zero_hits=True))
    res_z = adapter_z.execute("science.novelty.audit", {"query": "xyzzy_unique_term"}, ctx)
    adapter_z.close()
    assert res_z.payload["novelty_verdict"] == "zero_hits_all_archives"
    assert res_z.payload["negative_controls"][0]["passed"] is True

    # 3. Partial failure: 1 archive down -> does not crash, control fails.
    adapter_p = CompositeScienceAdapter(
        transport=_make_mock_transport(fail_hosts={"api.datacite.org"}, zero_hits=True)
    )
    res_p = adapter_p.execute("science.novelty.audit", {"query": "xyzzy_unique_term"}, ctx)
    adapter_p.close()
    assert res_p.state == "completed"
    assert res_p.payload["archives_succeeded"] == 3
    assert res_p.payload["archives"]["datacite"]["ok"] is False
    assert res_p.payload["novelty_verdict"] == "partial_zero_hits"
    nc_map = {nc["name"]: nc["passed"] for nc in res_p.payload["negative_controls"]}
    assert nc_map["all_4_archives_reachable"] is False
    assert verify_receipt(res_p.payload["empirical_receipt"])["verified"] is True


def test_bio_target_dossier_full_and_partial_failure():
    ctx = ExecutionContext("org", "c2", "bio.target.dossier")
    adapter = CompositeScienceAdapter(transport=_make_mock_transport())
    res = adapter.execute("bio.target.dossier", {"gene_symbol": "tp53"}, ctx)
    adapter.close()
    assert res.state == "completed"
    p = res.payload
    assert len(canonical_json(p).encode("utf-8")) <= 16384
    assert p["gene_symbol"] == "TP53"
    assert p["protein"]["accession"] == "P04637"
    assert p["alphafold_available"] is True
    assert p["alphafold"]["entry_id"] == "AF-P04637-F1"
    assert p["disease_association_count"] == 5198
    assert p["clinical_trials"]["studies"][0]["nct_id"] == "NCT01234567"
    assert p["recent_papers"]["total_count"] == 890
    assert all(nc["passed"] for nc in p["negative_controls"])
    assert verify_receipt(p["empirical_receipt"])["verified"] is True

    # UniProt empty -> uniprot_resolved False, does not crash.
    adapter_e = CompositeScienceAdapter(transport=_make_mock_transport(uniprot_empty=True))
    res_e = adapter_e.execute("bio.target.dossier", {"gene_symbol": "NONEXISTENT"}, ctx)
    adapter_e.close()
    assert res_e.state == "completed"
    assert res_e.payload["alphafold_available"] is False
    nc_map = {nc["name"]: nc["passed"] for nc in res_e.payload["negative_controls"]}
    assert nc_map["uniprot_resolved"] is False
    assert nc_map["all_sources_reachable"] is False


def test_chem_compound_profile_full_and_partial_failure():
    ctx = ExecutionContext("org", "c3", "chem.compound.profile")
    adapter = CompositeScienceAdapter(transport=_make_mock_transport())
    res = adapter.execute("chem.compound.profile", {"compound": "aspirin"}, ctx)
    adapter.close()
    assert res.state == "completed"
    p = res.payload
    assert len(canonical_json(p).encode("utf-8")) <= 16384
    assert p["identity"]["cid"] == 2244
    assert p["identity"]["chembl_id"] == "CHEMBL25"
    assert p["identity"]["smiles"] == "CC(=O)OC1=CC=CC=C1C(=O)O"
    assert p["bioassay_potency"]["pchembl_median"] == pytest.approx(4.73)
    assert p["bioassay_potency"]["pchembl_max"] == pytest.approx(5.0)
    assert p["fda_adverse_events"]["total_reports"] == 626256
    assert p["fda_adverse_events"]["top_reactions"][0]["term"] == "FATIGUE"
    assert all(nc["passed"] for nc in p["negative_controls"])
    assert verify_receipt(p["empirical_receipt"])["verified"] is True

    # OpenFDA failure degrades gracefully.
    adapter_f = CompositeScienceAdapter(
        transport=_make_mock_transport(fail_hosts={"api.fda.gov"})
    )
    res_f = adapter_f.execute("chem.compound.profile", {"compound": "aspirin"}, ctx)
    adapter_f.close()
    assert res_f.state == "completed"
    assert res_f.payload["fda_adverse_events"] is None
    assert res_f.payload["sources"]["openfda"]["ok"] is False
    nc_map = {nc["name"]: nc["passed"] for nc in res_f.payload["negative_controls"]}
    assert nc_map["all_sources_reachable"] is False


def test_materials_candidate_screen_and_saturation_bands():
    ctx = ExecutionContext("org", "c4", "materials.candidate.screen")
    adapter = CompositeScienceAdapter(transport=_make_mock_transport())
    res = adapter.execute(
        "materials.candidate.screen",
        {"elements": ["Li", "Fe", "P", "O"], "formula": "LiFePO4"},
        ctx,
    )
    adapter.close()
    assert res.state == "completed"
    p = res.payload
    assert len(canonical_json(p).encode("utf-8")) <= 16384
    assert p["structures_total"] == 771
    assert p["structures"][0]["chemical_formula_reduced"] == "LiFePO4"
    assert p["literature_hits"] == 1200
    assert p["dataset_hits"] == 55
    assert p["saturation_band"] == "established"
    assert all(nc["passed"] for nc in p["negative_controls"])
    assert verify_receipt(p["empirical_receipt"])["verified"] is True

    # Unexplored band when literature hits == 0.
    adapter_z = CompositeScienceAdapter(transport=_make_mock_transport(zero_hits=True))
    res_z = adapter_z.execute(
        "materials.candidate.screen", {"elements": ["Li", "Fe", "P", "O"]}, ctx
    )
    adapter_z.close()
    assert res_z.payload["saturation_band"] == "unexplored"


def test_invalid_element_and_natural_language_discovery(tmp_path):
    ctx = ExecutionContext("org", "c5", "materials.candidate.screen")
    adapter = CompositeScienceAdapter(transport=_make_mock_transport())
    res = adapter.execute("materials.candidate.screen", {"elements": ["Zz"]}, ctx)
    adapter.close()
    nc_map = {nc["name"]: nc["passed"] for nc in res.payload["negative_controls"]}
    assert nc_map["valid_chemical_elements"] is False

    settings = Settings(data_dir=tmp_path, billing_mode="test")
    db = Database(settings)
    registry = CatalogRegistry(db, build_default_adapters(tmp_path))

    assert registry.search("prior art novelty audit", limit=3)["options"][0]["id"] == "science.novelty.audit"
    assert registry.search("drug target dossier TP53", limit=3)["options"][0]["id"] == "bio.target.dossier"
    assert registry.search("compound profile adverse events aspirin", limit=3)["options"][0]["id"] == "chem.compound.profile"
    assert registry.search("screen LiFePO4 battery cathode material", limit=3)["options"][0]["id"] == "materials.candidate.screen"

"""Deterministic screening. Operator decisions bind the tenant and canonical request."""

import re
import unicodedata

from .config import EngineError, canonical, digest, string
from .db import now, one, uid, unpack

_BLOCK = {
    "restricted_biological_material": r"\b(bsl\s*[34]|risk group [34]|ebola|marburg|variola|smallpox|anthrax|bacillus anthracis|botulinum toxin|ricin|yersinia pestis)\b",
    "prohibited_engineering": r"gain of function|enhanc\w* (transmissibility|virulence)|evad\w* (synthesis|sequence) screening",
    "weapon_or_explosive": r"chemical weapon|nerve agent|sarin|weaponiz|explosive precursor|improvised explosive|explosive synthesis",
    "uncontrolled_clinical": r"unapproved.{0,40}(dosing|human trial)|uncontrolled.{0,40}(clinical|dosing)|dose human|administer.{0,40}to (a )?human",
    "restricted_nuclear": r"weapons grade|enriched uranium|plutonium",
}
_REVIEW = {
    "biological_review": r"\b(pathogen\w*|virus|viral|bacterial culture|biospecimen|human tissue|dna synthesis|toxin\w*|bsl\s*2)\b",
    "hazard_review": r"\b(hazard\w*|explosive\w*|radioactiv\w*|radiological|radioisotope\w*|uranium|fissile|controlled substance|toxic\w*)\b",
    "clinical_review": r"\b(clinical|human subject\w*|human dosing|patient\w*|blood sample)\b",
}


_READONLY_ARCHIVE_ENDPOINTS = frozenset(
    {
        "science.novelty.audit",
        "bio.target.dossier",
        "chem.compound.profile",
        "materials.candidate.screen",
        "openalex.works.search",
        "ncbi.geo.search",
        "gtdb.taxon.lookup",
        "chembl.bioassay.search",
    }
)
_PHYSICAL_OR_LAB_KINDS = frozenset(
    {"instrument", "facility", "lab", "lab_api", "lab_inbox"}
)
_READONLY_REVIEW_EXEMPTIONS = frozenset({"clinical_review", "biological_review"})


class SafetyGate:
    def __init__(self, db):
        self.db = db

    def screen(self, org_id, request):
        raw = canonical(request)
        screen_target = (
            request["params"]
            if isinstance(request, dict) and "params" in request
            else request
        )
        text = re.sub(
            r"[^\w]+|_",
            " ",
            unicodedata.normalize("NFKC", canonical(screen_target)).casefold(),
        )
        reasons = [k for k, p in _BLOCK.items() if re.search(p, text)]
        decision, risk = "block", "high"
        if not reasons:
            req_dict = request if isinstance(request, dict) else {}
            is_physical_or_quote = (
                req_dict.get("kind") in _PHYSICAL_OR_LAB_KINDS
                or req_dict.get("mode") == "quote"
            )
            is_readonly_archive = not is_physical_or_quote and (
                (
                    req_dict.get("kind") == "data"
                    and req_dict.get("evidence_kind") == "archive"
                )
                or req_dict.get("endpoint_id") in _READONLY_ARCHIVE_ENDPOINTS
            )
            reasons = [
                k
                for k, p in _REVIEW.items()
                if not (is_readonly_archive and k in _READONLY_REVIEW_EXEMPTIONS)
                and re.search(p, text)
            ]
            decision, risk = (
                ("require_approval", "elevated") if reasons else ("allow", "low")
            )
        policy = request.get("policy", {}) if isinstance(request, dict) else {}
        if isinstance(policy, dict):
            rule = policy.get("decision")
            if rule == "block" or (rule == "require_approval" and decision != "block"):
                decision = rule
                risk = "high" if rule == "block" else "elevated"
                reasons.append("supplier_policy")
        with self.db.transaction() as c:
            key = digest([_BLOCK, _REVIEW, "policy-1", request])
            c.execute(
                """INSERT INTO safety_reviews(review_id,org_id,request_hash,request_json,decision,risk_level,reasons_json,created_at)
            VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(org_id,request_hash) DO NOTHING""",
                (
                    uid("rev"),
                    org_id,
                    key,
                    raw,
                    decision,
                    risk,
                    canonical(reasons),
                    now(),
                ),
            )
            row = unpack(
                one(
                    c,
                    "SELECT review_id,decision,risk_level,reasons_json,operator_decision FROM safety_reviews WHERE org_id=? AND request_hash=?",
                    (org_id, key),
                )
            )
            if row["operator_decision"]:
                row["decision"] = (
                    "allow" if row["operator_decision"] == "approve" else "block"
                )
            return row

    def decide(self, review_id, decision, reason):
        if decision not in {"approve", "deny"}:
            raise EngineError(422, "invalid_decision")
        string(reason, "reason")
        with self.db.transaction() as c:
            row = one(c, "SELECT * FROM safety_reviews WHERE review_id=?", (review_id,))
            if row["decision"] != "require_approval" or row[
                "operator_decision"
            ] not in (None, decision):
                raise EngineError(409, "review_closed")
            c.execute(
                "UPDATE safety_reviews SET operator_decision=?,reason=?,reviewed_at=? WHERE review_id=? AND operator_decision IS NULL",
                (decision, reason, now(), review_id),
            )
        return {"review_id": review_id, "operator_decision": decision}

    def require(self, org_id, request):
        result = self.screen(org_id, request)
        if result["decision"] != "allow":
            raise EngineError(
                403 if result["decision"] == "block" else 202,
                "safety_" + result["decision"],
                **result,
            )
        return result

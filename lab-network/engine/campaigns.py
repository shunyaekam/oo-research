"""Persistent experimental designs, acquisition provenance and shared spending authority."""

from .config import EngineError, canonical, integer, string
from .db import one, uid, unpack
from .planner import plan_measurement, priors, update_posteriors


class Campaigns:
    def __init__(self, db):
        self.db = db

    def create_campaign(
        self,
        org_id,
        source_problem,
        hypotheses,
        measurements,
        budget_cap_micro,
        max_runs,
        stopping_rule=None,
        require_fresh_replicate=False,
        decision_utilities=None,
        prior_observations=None,
    ):
        p = priors(hypotheses)
        integer(budget_cap_micro, "budget_cap_micro")
        integer(max_runs, "max_runs", 1)
        rule = (
            stopping_rule
            if stopping_rule is not None
            else {"posterior_threshold": 0.95}
        )
        threshold = rule.get("posterior_threshold")
        if (
            set(rule) != {"posterior_threshold"}
            or type(threshold) not in (float, int)
            or not 0 < threshold <= 1
            or type(require_fresh_replicate) is not bool
        ):
            raise EngineError(422, "invalid_stopping_rule")
        if prior_observations is not None and (
            not isinstance(prior_observations, list)
            or not all(isinstance(o, dict) for o in prior_observations)
        ):
            raise EngineError(422, "invalid_prior_observations")
        plan_measurement(p, measurements, decision_utilities)
        config = {
            "source_problem": string(source_problem, "source_problem"),
            "measurements": measurements,
            "budget_cap_micro": budget_cap_micro,
            "max_runs": max_runs,
            "stopping_rule": rule,
            "require_fresh_replicate": require_fresh_replicate,
            "decision_utilities": decision_utilities,
            "prior_observations": prior_observations or [],
        }
        cid = uid("camp")
        with self.db.transaction() as c:
            c.execute(
                "INSERT INTO campaigns VALUES(?,?,?,?,0,?)",
                (
                    cid,
                    org_id,
                    canonical(config),
                    canonical(p),
                    "converged" if max(p.values()) >= threshold else "active",
                ),
            )
            return self.get(org_id, cid)

    def get(self, org_id, campaign_id):
        with self.db.read() as c:
            row = unpack(
                one(
                    c,
                    "SELECT * FROM campaigns WHERE org_id=? AND campaign_id=?",
                    (org_id, campaign_id),
                )
            )
            steps = [
                unpack(r)
                for r in c.execute(
                    "SELECT * FROM campaign_steps WHERE campaign_id=? ORDER BY step_id",
                    (campaign_id,),
                )
            ]
            commits = list(
                c.execute(
                    "SELECT * FROM campaign_commitments WHERE campaign_id=?",
                    (campaign_id,),
                )
            )
        config = row["config"]
        remaining = (
            config["budget_cap_micro"]
            - row["spent_micro"]
            - sum(r["amount_micro"] for r in commits)
        )
        eligible = [
            m
            for m in config["measurements"]
            if m.get("cost_micro") is not None
            and m["cost_micro"] <= remaining
            and (
                not config["require_fresh_replicate"]
                or m.get("evidence_kind")
                not in {"archive", "existing", "cache", "model", "simulation"}
            )
        ]
        plan = (
            plan_measurement(row["hypotheses"], eligible, config["decision_utilities"])
            if row["state"] == "active"
            and not commits
            and len(steps) < config["max_runs"]
            else {}
        )
        return {
            **row,
            "steps": steps,
            "remaining_micro": remaining,
            "next_measurement": plan.get("next_measurement"),
        }

    def reserve(self, org_id, campaign_id, ref, amount_micro):
        if not campaign_id:
            return
        with self.db.transaction() as c:
            row = unpack(
                one(
                    c,
                    "SELECT state,config_json,spent_micro FROM campaigns WHERE org_id=? AND campaign_id=?",
                    (org_id, campaign_id),
                )
            )
            config = row["config"]
            outstanding = c.execute(
                "SELECT 1 FROM campaign_commitments WHERE campaign_id=?", (campaign_id,)
            ).fetchone()
            completed = c.execute(
                "SELECT count(*) FROM campaign_steps WHERE campaign_id=?",
                (campaign_id,),
            ).fetchone()[0]
            if (
                row["state"] != "active"
                or outstanding
                or completed >= config["max_runs"]
                or integer(amount_micro, "amount_micro")
                > config["budget_cap_micro"] - row["spent_micro"]
            ):
                raise EngineError(409, "campaign_limit")
            c.execute(
                "INSERT INTO campaign_commitments VALUES(?,?,?)",
                (ref, campaign_id, amount_micro),
            )

    def advance_campaign(self, org_id, campaign_id, receipt_or_observation):
        r = receipt_or_observation
        with self.db.transaction() as c:
            info = self.get(org_id, campaign_id)
            config = info["config"]
            acq = string(r["acquisition_id"], "acquisition_id", 256)
            previous = c.execute(
                "SELECT receipt_json FROM campaign_steps WHERE campaign_id=? AND acquisition_id=?",
                (campaign_id, acq),
            ).fetchone()
            if previous:
                if previous[0] != canonical(r):
                    raise EngineError(409, "acquisition_reused")
                return info
            if info["state"] != "active":
                raise EngineError(409, "campaign_closed")
            if config["require_fresh_replicate"] and (
                r.get("fresh") is not True
                or r.get("cache_hit")
                or any(
                    o.get("acquisition_id") == acq for o in config["prior_observations"]
                )
            ):
                raise EngineError(409, "fresh_replicate_required")
            measurement = next(
                (m for m in config["measurements"] if m["id"] == r["measurement_id"]),
                None,
            )
            if not measurement or not measurement.get("likelihood_model"):
                raise EngineError(422, "unknown_measurement")
            if config["require_fresh_replicate"] and measurement.get(
                "evidence_kind"
            ) in {"archive", "existing", "cache", "model", "simulation"}:
                raise EngineError(409, "fresh_replicate_required")
            cost = integer(r["cost_micro"], "cost_micro")
            commitment = c.execute(
                "SELECT * FROM campaign_commitments WHERE ref=? AND campaign_id=?",
                (acq, campaign_id),
            ).fetchone()
            if acq.startswith("call_"):
                acquired = one(
                    c,
                    "SELECT state,charged_micro,cache_hit,json_extract(options_json,'$.evidence_kind') AS evidence_kind FROM calls WHERE org_id=? AND call_id=?",
                    (org_id, acq),
                )
                if (
                    acquired["state"] != "completed"
                    or acquired["charged_micro"] != cost
                ):
                    raise EngineError(409, "receipt_cost_mismatch")
                if acquired["evidence_kind"] == "validation":
                    raise EngineError(409, "acquisition_required")
                if config["require_fresh_replicate"] and (
                    acquired["cache_hit"]
                    or acquired["evidence_kind"]
                    in {"archive", "existing", "cache", "model", "simulation"}
                ):
                    raise EngineError(409, "fresh_replicate_required")
            elif acq.startswith("ord_"):
                acquired = one(
                    c,
                    "SELECT state,price_micro FROM orders WHERE org_id=? AND order_id=?",
                    (org_id, acq),
                )
                if acquired["state"] != "settled" or acquired["price_micro"] != cost:
                    raise EngineError(409, "receipt_cost_mismatch")
            if commitment:
                c.execute("DELETE FROM campaign_commitments WHERE ref=?", (acq,))
            elif c.execute(
                "SELECT 1 FROM campaign_commitments WHERE campaign_id=?", (campaign_id,)
            ).fetchone():
                raise EngineError(409, "campaign_pending_acquisition")
            if cost > info["remaining_micro"] + (
                commitment["amount_micro"] if commitment else 0
            ):
                raise EngineError(409, "campaign_budget")
            outstanding = c.execute(
                "SELECT count(*) FROM campaign_commitments WHERE campaign_id=?",
                (campaign_id,),
            ).fetchone()[0]
            runs = len(info["steps"]) + 1
            if runs + outstanding > config["max_runs"]:
                raise EngineError(409, "campaign_limit")
            decision = update_posteriors(
                info["hypotheses"],
                r["observation"],
                measurement["likelihood_model"],
                config["stopping_rule"]["posterior_threshold"],
            )
            spent = info["spent_micro"] + cost
            state = "active"
            if decision["stop"]:
                state = "converged"
            elif runs >= config["max_runs"]:
                state = "max_runs_reached"
            elif not any(
                m.get("cost_micro") is not None
                and m["cost_micro"] <= config["budget_cap_micro"] - spent
                for m in config["measurements"]
            ):
                state = "budget_exhausted"
            c.execute(
                "INSERT INTO campaign_steps(campaign_id,acquisition_id,receipt_json,decision_json) VALUES(?,?,?,?)",
                (campaign_id, acq, canonical(r), canonical(decision)),
            )
            c.execute(
                "UPDATE campaigns SET hypotheses_json=?,spent_micro=?,state=? WHERE campaign_id=?",
                (canonical(decision["posteriors"]), spent, state, campaign_id),
            )
            return self.get(org_id, campaign_id)

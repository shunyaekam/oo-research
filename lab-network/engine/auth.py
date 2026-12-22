"""Tenant identity, spending mandates and write-only provider credentials."""

import hashlib
import hmac
import json
import os
import re
import secrets
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import EngineError, canonical, integer, mailbox, string
from .db import now, one, uid


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class Principal:
    org_id: str
    token_id: str
    kind: str


class Auth:
    def __init__(self, db):
        self.db = db

    def _issue(self, c, org, kind, allowed=None, daily=None, per=None):
        raw = secrets.token_urlsafe(32)
        token_id = uid("tok")
        c.execute(
            "INSERT INTO tokens VALUES(?,?,?,?,?,?,?,NULL)",
            (
                token_id,
                org,
                _hash(raw),
                kind,
                canonical(allowed) if allowed is not None else None,
                daily,
                per,
            ),
        )
        return {"token": raw, "token_id": token_id, "kind": kind, "org_id": org}

    @staticmethod
    def _starter_credit_micro() -> int:
        raw = os.getenv("TOORUS_STARTER_CREDIT_MICRO")
        if raw is None or raw == "":
            return 0
        try:
            value = int(raw)
        except ValueError as exc:
            raise EngineError(
                422, "invalid_integer", field="TOORUS_STARTER_CREDIT_MICRO"
            ) from exc
        return integer(value, "TOORUS_STARTER_CREDIT_MICRO")

    @staticmethod
    def _default_daily_cap_micro() -> int:
        raw = os.getenv("TOORUS_DEFAULT_DAILY_CAP_MICRO")
        if raw is None or raw == "":
            return 5_000_000
        try:
            value = int(raw)
        except ValueError as exc:
            raise EngineError(
                422, "invalid_integer", field="TOORUS_DEFAULT_DAILY_CAP_MICRO"
            ) from exc
        return integer(value, "TOORUS_DEFAULT_DAILY_CAP_MICRO")

    def register(self, name, email=None, password=None):
        string(name, "name", 160)
        starter_credit = self._starter_credit_micro()
        default_cap = self._default_daily_cap_micro()
        salt = verifier = None
        if email is not None or password is not None:
            if (
                not re.fullmatch(r"[^@\s]+@[^@\s]+", string(email, "email", 254))
                or len(string(password, "password", 512)) < 12
            ):
                raise EngineError(422, "invalid_credentials")
            email = email.casefold()
            salt = os.urandom(16)
            verifier = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
        with self.db.transaction() as c:
            if (
                c.execute("SELECT count(*) FROM orgs").fetchone()[0]
                >= self.db.settings.self_serve_limit
            ):
                raise EngineError(429, "registration_limit")
            if (
                email
                and c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone()
            ):
                raise EngineError(409, "email_registered")
            org = uid("org")
            c.execute("INSERT INTO orgs VALUES(?,?,?)", (org, name, now()))
            c.execute(
                "INSERT INTO users VALUES(?,?,?,?,?)",
                (uid("user"), org, email, verifier, salt),
            )
            if self.db.settings.signup_credit_micro:
                from .ledger import Ledger

                Ledger(self.db).credit_deposit(
                    org, self.db.settings.signup_credit_micro, "signup"
                )
            if starter_credit:
                from .ledger import Ledger

                Ledger(self.db).credit_deposit(org, starter_credit, "starter_credit")
            issued = self._issue(c, org, "human", daily=default_cap)
            return {
                **issued,
                "starter_credit_micro": starter_credit,
                "default_daily_cap_micro": default_cap,
            }

    def guest(self, name="Guest Session"):
        string(name, "name", 160)
        starter_credit = self._starter_credit_micro()
        default_cap = self._default_daily_cap_micro()
        with self.db.transaction() as c:
            if (
                c.execute("SELECT count(*) FROM orgs").fetchone()[0]
                >= self.db.settings.self_serve_limit
            ):
                raise EngineError(429, "registration_limit")
            org = uid("org")
            c.execute("INSERT INTO orgs VALUES(?,?,?)", (org, name, now()))
            c.execute(
                "INSERT INTO users VALUES(?,?,?,?,?)",
                (uid("user"), org, None, None, None),
            )
            if starter_credit:
                from .ledger import Ledger

                Ledger(self.db).credit_deposit(org, starter_credit, "starter_credit")
            issued = self._issue(c, org, "human", daily=default_cap)
            return {
                **issued,
                "guest": True,
                "balance_micro": starter_credit,
                "starter_credit_micro": starter_credit,
                "default_daily_cap_micro": default_cap,
            }

    def login(self, email, password):
        with self.db.read() as c:
            row = c.execute(
                "SELECT * FROM users WHERE email=?",
                (string(email, "email", 254).casefold(),),
            ).fetchone()
        actual = hashlib.scrypt(
            string(password, "password", 512).encode(),
            salt=row["salt"] if row else bytes(16),
            n=2**14,
            r=8,
            p=1,
        )
        if not row or not hmac.compare_digest(actual, row["password"]):
            raise EngineError(401, "unauthorized")
        with self.db.transaction() as c:
            return self._issue(c, row["org_id"], "human")

    def authenticate(self, token):
        with self.db.read() as c:
            row = c.execute(
                "SELECT * FROM tokens WHERE token_sha256=? AND revoked_at IS NULL",
                (_hash(token or ""),),
            ).fetchone()
        if not row:
            raise EngineError(401, "unauthorized")
        return Principal(row["org_id"], row["token_id"], row["kind"])

    def mint_agent(
        self, org_id, allowed_tools, daily_cap_micro=None, per_order_cap_micro=None
    ):
        if not isinstance(allowed_tools, list) or not all(
            isinstance(x, str) and x for x in allowed_tools
        ):
            raise EngineError(422, "invalid_allowed_tools")
        if daily_cap_micro is None:
            daily_cap_micro = self._default_daily_cap_micro()
        for value in (daily_cap_micro, per_order_cap_micro):
            if value is not None:
                integer(value, "cap")
        with self.db.transaction() as c:
            return self._issue(
                c, org_id, "agent", allowed_tools, daily_cap_micro, per_order_cap_micro
            )

    def revoke(self, org_id, token_id):
        with self.db.transaction() as c:
            if not c.execute(
                "UPDATE tokens SET revoked_at=coalesce(revoked_at,?) WHERE org_id=? AND token_id=? AND kind='agent'",
                (now(), org_id, token_id),
            ).rowcount:
                raise EngineError(404, "not_found")
        return {"revoked": True}

    def rotate(self, org_id, token_id):
        with self.db.transaction() as c:
            row = one(
                c,
                "SELECT * FROM tokens WHERE token_id=? AND org_id=? AND revoked_at IS NULL",
                (token_id, org_id),
            )
            raw = secrets.token_urlsafe(32)
            c.execute(
                "UPDATE tokens SET token_sha256=? WHERE token_id=?",
                (_hash(raw), token_id),
            )
            return {
                "token": raw,
                "org_id": org_id,
                "token_id": token_id,
                "kind": row["kind"],
            }

    def supplier(self, token):
        with self.db.read() as c:
            row = c.execute(
                "SELECT supplier_id FROM suppliers WHERE token_sha256=? AND active=1",
                (_hash(token or ""),),
            ).fetchone()
        if not row:
            raise EngineError(401, "unauthorized")
        return row[0]

    def add_supplier(self, name, capabilities, stripe_account=None, email=None):
        if not isinstance(capabilities, list) or not all(
            isinstance(x, str) and x for x in capabilities
        ):
            raise EngineError(422, "invalid_capabilities")
        if stripe_account is not None and not re.fullmatch(
            "acct_[a-zA-Z0-9]+", stripe_account
        ):
            raise EngineError(422, "invalid_stripe_account")
        supplier, token = uid("sup"), secrets.token_urlsafe(32)
        with self.db.transaction() as c:
            c.execute(
                """INSERT INTO suppliers(supplier_id,name,token_sha256,stripe_account,capabilities_json,email)
                   VALUES(?,?,?,?,?,?)""",
                (
                    supplier,
                    string(name, "name", 160),
                    _hash(token),
                    stripe_account,
                    canonical(capabilities),
                    mailbox(email, "email") if email is not None else None,
                ),
            )
        return {"supplier_id": supplier, "token": token}

    def admin(self, token):
        key = self.db.settings.admin_token
        if not key or not hmac.compare_digest(key.encode(), (token or "").encode()):
            raise EngineError(401, "unauthorized")


def authorize(conn, org_id, token_id, tool, amount=0):
    """Call inside the reservation transaction. Pending commitments count across UTC midnight."""
    row = one(
        conn, "SELECT * FROM tokens WHERE org_id=? AND token_id=?", (org_id, token_id)
    )
    if row["revoked_at"] is not None:
        raise EngineError(403, "token_revoked")
    if row["kind"] == "human":
        return
    allowed = json.loads(row["allowed_tools_json"])
    if tool not in allowed and "*" not in allowed:
        raise EngineError(403, "tool_scope")
    if row["per_order_cap_micro"] is not None and amount > row["per_order_cap_micro"]:
        raise EngineError(403, "per_order_cap")
    if amount and row["daily_cap_micro"] is not None:
        used = conn.execute(
            """SELECT coalesce(sum(CASE WHEN kind='hold' THEN amount_micro WHEN kind='release' THEN -amount_micro
        WHEN kind='debit' AND created_at<? THEN -amount_micro ELSE 0 END),0) FROM ledger_entries WHERE token_id=?""",
            (now() // 86400 * 86400, token_id),
        ).fetchone()[0]
        if used + amount > row["daily_cap_micro"]:
            raise EngineError(403, "daily_cap")


class SecretVault:
    def __init__(self, db):
        self.db = db
        self._cipher = AESGCM(db.settings.key("vault-v1"))

    def put(self, org_id, name, value, kind="bearer"):
        if kind not in {"bearer", "env", "oauth", "secret_file"}:
            raise EngineError(422, "invalid_secret_kind")
        string(name, "name", 128)
        plaintext = string(value, "value", 65536).encode()
        with self.db.transaction() as c:
            row = c.execute(
                "SELECT secret_id FROM secrets WHERE org_id=? AND name=?",
                (org_id, name),
            ).fetchone()
            sid = row[0] if row else uid("sec")
            nonce = os.urandom(12)
            blob = nonce + self._cipher.encrypt(
                nonce, plaintext, canonical([org_id, sid, kind]).encode()
            )
            c.execute(
                "INSERT INTO secrets VALUES(?,?,?,?,?) ON CONFLICT(org_id,name) DO UPDATE SET ciphertext=excluded.ciphertext,kind=excluded.kind",
                (sid, org_id, name, kind, blob),
            )
        return {"secret_id": sid, "name": name, "kind": kind}

    def bind(self, org_id, endpoint_id, secret_id, target_endpoint_id=None):
        with self.db.transaction() as c:
            one(
                c,
                "SELECT secret_id FROM secrets WHERE secret_id=? AND org_id=?",
                (secret_id, org_id),
            )
            c.execute(
                "INSERT INTO org_tools VALUES(?,?,?,?) ON CONFLICT(org_id,endpoint_id) DO UPDATE SET secret_id=excluded.secret_id",
                (
                    uid("tool"),
                    org_id,
                    string(endpoint_id, "endpoint_id", 200),
                    secret_id,
                ),
            )
            binding = one(
                c,
                "SELECT * FROM org_tools WHERE org_id=? AND endpoint_id=?",
                (org_id, endpoint_id),
            )
            c.execute("DELETE FROM tool_aliases WHERE tool_id=?", (binding["tool_id"],))
            if target_endpoint_id is not None:
                c.execute(
                    "INSERT INTO tool_aliases VALUES(?,?,?,?)",
                    (org_id, endpoint_id, target_endpoint_id, binding["tool_id"]),
                )
                binding["target_endpoint_id"] = target_endpoint_id
            return binding

    def _resolve(self, org_id, endpoint_id):
        with self.db.read() as c:
            row = c.execute(
                """SELECT s.* FROM secrets s JOIN org_tools t USING(secret_id,org_id)
            WHERE t.org_id=? AND t.endpoint_id=?""",
                (org_id, endpoint_id),
            ).fetchone()
        if row:
            blob = row["ciphertext"]
            return self._cipher.decrypt(
                blob[:12],
                blob[12:],
                canonical([org_id, row["secret_id"], row["kind"]]).encode(),
            ).decode()

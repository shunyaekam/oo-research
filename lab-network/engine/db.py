"""One versioned SQLite database. Nested service operations share a writer transaction."""

import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import closing, contextmanager

from .config import EngineError

_SCHEMA = """
CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE orgs(org_id TEXT PRIMARY KEY,name TEXT NOT NULL,created_at INTEGER NOT NULL);
CREATE TABLE users(user_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,email TEXT UNIQUE,password BLOB,salt BLOB);
CREATE TABLE tokens(token_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,token_sha256 TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,allowed_tools_json TEXT,daily_cap_micro INTEGER,per_order_cap_micro INTEGER,revoked_at INTEGER);
CREATE TABLE secrets(secret_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,name TEXT NOT NULL,kind TEXT NOT NULL,ciphertext BLOB NOT NULL, UNIQUE(org_id,name));
CREATE TABLE org_tools(tool_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,endpoint_id TEXT NOT NULL,secret_id TEXT NOT NULL REFERENCES secrets ON DELETE CASCADE,UNIQUE(org_id,endpoint_id));
CREATE TABLE ledger_entries(entry_id INTEGER PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,kind TEXT NOT NULL,amount_micro INTEGER NOT NULL CHECK(typeof(amount_micro)='integer' AND amount_micro>=0),ref TEXT NOT NULL,token_id TEXT REFERENCES tokens,idempotency_key TEXT NOT NULL,created_at INTEGER NOT NULL, UNIQUE(org_id,idempotency_key));
CREATE INDEX ledger_ref ON ledger_entries(org_id,ref,kind);
CREATE INDEX ledger_token ON ledger_entries(token_id,created_at);
CREATE TABLE checkout(ref TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,amount_micro INTEGER NOT NULL,key TEXT NOT NULL,session TEXT UNIQUE,url TEXT,created_at INTEGER NOT NULL,UNIQUE(org_id,key));
CREATE TABLE stripe_events(event_id TEXT PRIMARY KEY,session TEXT NOT NULL);
CREATE TABLE suppliers(supplier_id TEXT PRIMARY KEY,name TEXT NOT NULL,token_sha256 TEXT NOT NULL UNIQUE,stripe_account TEXT,capabilities_json TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE payouts(ref TEXT PRIMARY KEY,supplier_id TEXT NOT NULL REFERENCES suppliers,amount_micro INTEGER NOT NULL,transfer TEXT,paid_micro INTEGER NOT NULL DEFAULT 0 CHECK(paid_micro BETWEEN 0 AND amount_micro),debit_id INTEGER NOT NULL UNIQUE REFERENCES ledger_entries);
CREATE TABLE payout_batches(batch_id TEXT PRIMARY KEY,supplier_id TEXT NOT NULL REFERENCES suppliers,destination TEXT NOT NULL,amount_micro INTEGER NOT NULL CHECK(amount_micro>0 AND amount_micro%10000=0),started_at INTEGER NOT NULL,transfer TEXT UNIQUE);
CREATE UNIQUE INDEX pending_supplier_batch ON payout_batches(supplier_id) WHERE transfer IS NULL;
CREATE TABLE payout_parts(batch_id TEXT NOT NULL REFERENCES payout_batches,ref TEXT NOT NULL REFERENCES payouts,amount_micro INTEGER NOT NULL CHECK(amount_micro>0),PRIMARY KEY(batch_id,ref));
CREATE TABLE safety_reviews(review_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,request_hash TEXT NOT NULL,request_json TEXT NOT NULL,decision TEXT NOT NULL,risk_level TEXT NOT NULL,reasons_json TEXT NOT NULL,operator_decision TEXT,reason TEXT,reviewed_at INTEGER,created_at INTEGER NOT NULL, UNIQUE(org_id,request_hash));
CREATE TABLE rfqs(rfq_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,supplier_id TEXT NOT NULL REFERENCES suppliers,request_json TEXT NOT NULL,request_hash TEXT NOT NULL,request_id TEXT NOT NULL,review_id TEXT NOT NULL REFERENCES safety_reviews);
CREATE INDEX rfq_siblings ON rfqs(request_id);
CREATE TABLE quotes(quote_id TEXT PRIMARY KEY,rfq_id TEXT NOT NULL REFERENCES rfqs,request_hash TEXT NOT NULL,price_micro INTEGER NOT NULL,payout_micro INTEGER NOT NULL,expires_at INTEGER NOT NULL,terms_json TEXT NOT NULL,deliverables_json TEXT GENERATED ALWAYS AS (json_extract(terms_json,'$.deliverables')),sample_policy TEXT GENERATED ALWAYS AS (json_extract(terms_json,'$.sample_policy')));
CREATE TABLE slots(slot_id TEXT PRIMARY KEY,supplier_id TEXT NOT NULL REFERENCES suppliers,reserve_micro INTEGER NOT NULL,closes_at INTEGER NOT NULL,terms_json TEXT NOT NULL,receipt_json TEXT);
CREATE TABLE orders(order_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,supplier_id TEXT NOT NULL REFERENCES suppliers,rfq_id TEXT UNIQUE REFERENCES rfqs,quote_id TEXT UNIQUE REFERENCES quotes,slot_id TEXT REFERENCES slots,hold_ref TEXT NOT NULL,price_micro INTEGER NOT NULL,payout_micro INTEGER NOT NULL,terms_json TEXT NOT NULL,state TEXT NOT NULL,artifact_sha256 TEXT,created_at INTEGER NOT NULL);
CREATE TABLE order_events(event_id INTEGER PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders,state TEXT NOT NULL,details_json TEXT NOT NULL,created_at INTEGER NOT NULL);
CREATE TABLE artifacts(order_id TEXT PRIMARY KEY REFERENCES orders,sha256 TEXT NOT NULL,filename TEXT NOT NULL,media_type TEXT NOT NULL,size_bytes INTEGER NOT NULL);
CREATE TABLE slot_bids(bid_id TEXT PRIMARY KEY,slot_id TEXT NOT NULL REFERENCES slots,org_id TEXT NOT NULL REFERENCES orgs,cap_micro INTEGER NOT NULL,group_key TEXT NOT NULL, UNIQUE(slot_id,org_id));
CREATE TABLE campaigns(campaign_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,config_json TEXT NOT NULL,hypotheses_json TEXT NOT NULL,spent_micro INTEGER NOT NULL,state TEXT NOT NULL);
CREATE TABLE campaign_commitments(ref TEXT PRIMARY KEY,campaign_id TEXT NOT NULL REFERENCES campaigns,amount_micro INTEGER NOT NULL);
CREATE TABLE campaign_steps(step_id INTEGER PRIMARY KEY,campaign_id TEXT NOT NULL REFERENCES campaigns,acquisition_id TEXT NOT NULL,receipt_json TEXT NOT NULL,decision_json TEXT NOT NULL, UNIQUE(campaign_id,acquisition_id));
CREATE TABLE catalog_entries(id TEXT PRIMARY KEY,provider TEXT NOT NULL,capability TEXT NOT NULL,kind TEXT NOT NULL,mode TEXT NOT NULL,price_micro INTEGER NOT NULL,entry_json TEXT NOT NULL,enabled INTEGER NOT NULL, price_unit TEXT GENERATED ALWAYS AS (json_extract(entry_json,'$.price_unit')),input_schema_json TEXT GENERATED ALWAYS AS (entry_json->'$.input_schema'),output_schema_json TEXT GENERATED ALWAYS AS (entry_json->'$.output_schema'),metadata_json TEXT GENERATED ALWAYS AS (entry_json->'$.metadata'),async_descriptor_json TEXT GENERATED ALWAYS AS (entry_json->'$.async_descriptor'),verified_at TEXT GENERATED ALWAYS AS (json_extract(entry_json,'$.verified_at')));
CREATE TABLE calls(call_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,token_id TEXT NOT NULL REFERENCES tokens,endpoint_id TEXT NOT NULL,idempotency_key TEXT NOT NULL,request_hash TEXT NOT NULL,state TEXT NOT NULL,served_by TEXT,served_via TEXT,reserved_micro INTEGER NOT NULL DEFAULT 0,charged_micro INTEGER NOT NULL DEFAULT 0,cache_hit INTEGER NOT NULL DEFAULT 0,result_json TEXT,artifact_sha256 TEXT,http_status INTEGER,provider_ref TEXT,options_json TEXT NOT NULL,created_at INTEGER NOT NULL,completed_at INTEGER,latency_ms INTEGER,UNIQUE(org_id,idempotency_key));
CREATE INDEX calls_endpoint ON calls(served_by,state);
CREATE TABLE call_intents(org_id TEXT NOT NULL REFERENCES orgs,key TEXT NOT NULL,request_hash TEXT NOT NULL,PRIMARY KEY(org_id,key));
CREATE TABLE evidence_cache(canonical_request_hash TEXT NOT NULL,org_id TEXT NOT NULL,source_call_id TEXT NOT NULL REFERENCES calls,opt_in_shared INTEGER NOT NULL,fetched_at INTEGER NOT NULL,ttl_seconds INTEGER NOT NULL,sha256 TEXT NOT NULL,payload_json TEXT NOT NULL, PRIMARY KEY(canonical_request_hash,org_id));
CREATE TABLE catalog_requests(request_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,query TEXT NOT NULL,details TEXT NOT NULL);
CREATE TABLE feedback_entries(feedback_id TEXT PRIMARY KEY,org_id TEXT NOT NULL REFERENCES orgs,category TEXT NOT NULL,message TEXT NOT NULL,call_ids TEXT NOT NULL);
CREATE TABLE call_reviews(call_id TEXT PRIMARY KEY REFERENCES calls,usefulness INTEGER NOT NULL,reason TEXT NOT NULL);
CREATE TABLE mutations(org_id TEXT NOT NULL,key TEXT NOT NULL,request_hash TEXT NOT NULL,result_json TEXT,PRIMARY KEY(org_id,key));
CREATE TABLE poll_leases(call_id TEXT PRIMARY KEY REFERENCES calls,lease TEXT NOT NULL,expires_at INTEGER NOT NULL);
CREATE TABLE call_reconciliations(reconciliation_id INTEGER PRIMARY KEY,call_id TEXT NOT NULL REFERENCES calls,reason TEXT NOT NULL,outcome TEXT NOT NULL,created_at INTEGER NOT NULL);
CREATE TABLE tool_aliases(org_id TEXT NOT NULL REFERENCES orgs,alias TEXT NOT NULL,target TEXT NOT NULL,tool_id TEXT NOT NULL UNIQUE REFERENCES org_tools ON DELETE CASCADE,PRIMARY KEY(org_id,alias));
CREATE TABLE adapter_attempts(attempt_id INTEGER PRIMARY KEY,endpoint_id TEXT NOT NULL,ok INTEGER NOT NULL,latency_ms INTEGER NOT NULL,completed_at INTEGER NOT NULL);
CREATE INDEX attempt_endpoint ON adapter_attempts(endpoint_id,attempt_id);
CREATE VIEW catalog_stats AS
WITH recent AS (
 SELECT *,row_number() OVER (PARTITION BY endpoint_id ORDER BY attempt_id DESC) AS recency FROM adapter_attempts
), ranked AS (
 SELECT *,row_number() OVER (PARTITION BY endpoint_id ORDER BY latency_ms) AS rank,
 count(*) OVER (PARTITION BY endpoint_id) AS n FROM recent WHERE recency<=1000
), stats AS (
 SELECT endpoint_id,count(*) AS calls_total,sum(ok) AS calls_ok,
 avg(CASE WHEN rank IN ((n+1)/2,(n+2)/2) THEN latency_ms END) AS median_ms,
 max(CASE WHEN ok THEN completed_at END) AS last_ok_unix FROM ranked GROUP BY endpoint_id
), votes AS (
 SELECT served_by,count(*) AS total_votes,sum(usefulness) AS useful_votes FROM call_reviews JOIN calls USING(call_id) GROUP BY served_by
)
SELECT e.id,coalesce(calls_total,0) AS calls_total,coalesce(calls_ok,0) AS calls_ok,median_ms,last_ok_unix,
coalesce(total_votes,0) AS total_votes,coalesce(useful_votes,0) AS useful_votes FROM catalog_entries e
LEFT JOIN stats ON e.id=stats.endpoint_id LEFT JOIN votes ON e.id=votes.served_by;
"""


def uid(prefix):
    return prefix + "_" + uuid.uuid4().hex


def now():
    return int(time.time())


def one(conn, sql, args=()):
    row = conn.execute(sql, args).fetchone()
    if row is None:
        raise EngineError(404, "not_found")
    return dict(row)


def unpack(row):
    return {
        k.removesuffix("_json"): json.loads(v)
        if k.endswith("_json") and v is not None
        else v
        for k, v in dict(row).items()
    }


class Database:
    def __init__(self, settings):
        self.settings = settings
        self.path = settings.data_dir / "toorus.sqlite"
        os.close(os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600))
        self.local = threading.local()
        with closing(self._connect()) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("BEGIN IMMEDIATE")
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in _SCHEMA.split(";"):
                    if statement.strip():
                        c.execute(statement)
                for table in ("ledger_entries", "order_events"):
                    for op in ("UPDATE", "DELETE"):
                        c.execute(
                            f"CREATE TRIGGER immutable_{table}_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'immutable audit entry'); END"
                        )
                c.execute(
                    "INSERT INTO settings VALUES('billing_mode',?)",
                    (settings.billing_mode,),
                )
            if version in (0, 1):
                c.execute("ALTER TABLE suppliers ADD COLUMN email TEXT")
                c.execute("""CREATE TABLE outbound_emails(
                    rfq_id TEXT PRIMARY KEY REFERENCES rfqs, email_json TEXT NOT NULL,
                    magic_link TEXT NOT NULL, delivery_status TEXT NOT NULL,
                    created_at INTEGER NOT NULL, attempted_at INTEGER, last_error TEXT)""")
                c.execute("PRAGMA user_version=2")
            elif version != 2:
                raise RuntimeError("Unsupported Toorus schema version")
            if (
                c.execute(
                    "SELECT value FROM settings WHERE key='billing_mode'"
                ).fetchone()[0]
                != settings.billing_mode
            ):
                raise ValueError(
                    "Use separate data directories for test and live funds"
                )
            c.commit()

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=20, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c

    @contextmanager
    def transaction(self):
        existing = getattr(self.local, "conn", None)
        if existing is not None:
            savepoint = uid("sp")
            marker = len(self.local.after_commit)
            existing.execute(f"SAVEPOINT {savepoint}")
            try:
                yield existing
            except BaseException:
                del self.local.after_commit[marker:]
                existing.execute(f"ROLLBACK TO {savepoint}")
                raise
            finally:
                existing.execute(f"RELEASE {savepoint}")
            return
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            self.local.conn = conn
            callbacks = self.local.after_commit = []
            try:
                yield conn
                conn.commit()
            finally:
                self.local.conn = None
                self.local.after_commit = None
        for callback in callbacks:
            callback()

    def after_commit(self, callback):
        """Schedule external I/O only if the enclosing mutation commits."""
        self.local.after_commit.append(callback)

    @contextmanager
    def read(self):
        active = getattr(self.local, "conn", None)
        if active is not None:
            yield active
        else:
            with closing(self._connect()) as conn:
                conn.execute("BEGIN")
                yield conn

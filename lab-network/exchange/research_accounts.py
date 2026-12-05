"""Persistent, opt-in buyer registration for one operator."""

import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse


class ResearchAccounts:
    def __init__(self, roster_path, limit, hourly_limit):
        if limit < 0 or hourly_limit < 1:
            raise ValueError("Use a nonnegative signup cap and a positive hourly cap")
        self.root = Path(roster_path).resolve().parent
        self.path = self.root / ".research-accounts.sqlite"
        self.limit = limit
        self.hourly_limit = hourly_limit
        # Keep already-issued accounts usable when an operator pauses new signups.
        if limit or self.path.exists():
            fd = os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600)
            os.close(fd)
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("""CREATE TABLE IF NOT EXISTS accounts(
                    digest TEXT PRIMARY KEY, buyer TEXT NOT NULL UNIQUE, created INTEGER NOT NULL)""")

    def lookup(self, digest):
        if not self.path.is_file():
            return None
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT buyer FROM accounts WHERE digest=?", (digest,)
            ).fetchone()
        return (str(self.root / (row[0] + ".sqlite")), 0) if row else None

    def register(self, digest):
        if not self.limit:
            return 403, {"error": "Account registration is closed."}
        now = int(time.time())
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.execute("BEGIN IMMEDIATE")
            with db:
                if db.execute(
                    "SELECT 1 FROM accounts WHERE digest=?", (digest,)
                ).fetchone():
                    return 200, {"registered": True}
                count, recent = db.execute(
                    "SELECT count(*), count(CASE WHEN created > ? THEN 1 END) FROM accounts",
                    (now - 3600,),
                ).fetchone()
                if count >= self.limit:
                    return 409, {
                        "error": "The operator's account limit has been reached."
                    }
                if recent >= self.hourly_limit:
                    return 429, {"error": "Account creation is busy. Try again later."}
                db.execute(
                    "INSERT INTO accounts VALUES(?,?,?)",
                    (digest, "research-" + secrets.token_hex(20), now),
                )
        return 201, {"registered": True}

    async def respond(self, scope, receive, send, transport, provisioned):
        request = Request(scope, receive)
        invalid = await transport.validate_request(
            request, is_post=request.method == "POST"
        )
        if invalid:
            return await invalid(scope, receive, send)
        if request.method == "GET":
            code, result = 200, {"self_service_enabled": bool(self.limit)}
        elif request.method == "POST":
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 256:
                    return await JSONResponse(
                        {"error": "Request too large."}, status_code=413
                    )(scope, receive, send)
                body.extend(chunk)
            try:
                data = json.loads(body)
                digest = data["token_sha256"]
                if (
                    set(data) != {"token_sha256"}
                    or not isinstance(digest, str)
                    or not re.fullmatch("[0-9a-f]{64}", digest)
                    or digest in provisioned
                ):
                    raise ValueError()
            except (ValueError, TypeError, KeyError):
                code, result = (
                    400,
                    {"error": "Provide one SHA-256 digest of a new buyer key."},
                )
            else:
                code, result = await run_in_threadpool(self.register, digest)
        else:
            code, result = 405, {"error": "Use GET or POST."}
        return await JSONResponse(
            result, status_code=code, headers={"Cache-Control": "no-store"}
        )(scope, receive, send)

"""Configuration and common wire-level validation."""

import hashlib
import json
import os
import re
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


class EngineError(ValueError):
    def __init__(self, status, code, message=None, **details):
        super().__init__(message or code)
        self.status = status
        self.body = {"error": code, "message": str(self), **details}


def integer(value, name, minimum=0, maximum=10**15):
    if type(value) is not int or not minimum <= value <= maximum:
        raise EngineError(
            422, "invalid_integer", field=name, minimum=minimum, maximum=maximum
        )
    return value


def string(value, name, limit=4096):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise EngineError(422, "invalid_string", field=name)
    return value


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    )


def mailbox(value, field_name):
    """Accept one bare mailbox, never a display name or an address list."""
    if not re.fullmatch(
        r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
        r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
        string(value, field_name, 254),
    ):
        raise EngineError(422, "invalid_email", field=field_name)
    return value


def validate_schema(schema):
    """Schemas may refer to local definitions. Validation must never fetch a URL."""
    from jsonschema import Draft202012Validator

    def visit(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"$ref", "$dynamicRef"} and (
                    not isinstance(value, str) or not value.startswith("#")
                ):
                    raise EngineError(422, "external_schema_reference")
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(schema)
    Draft202012Validator.check_schema(schema)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


@dataclass
class Settings:
    data_dir: Path = Path(".toorus")
    public_origin: str = "http://127.0.0.1:8080"
    billing_mode: str = "test"
    stripe_key: str = field(default="", repr=False)
    stripe_webhook_secret: str = field(default="", repr=False)
    master_key: str = field(default="", repr=False)
    admin_token: str = field(default="", repr=False)
    host: str = "127.0.0.1"
    port: int = 8080
    self_serve_limit: int = 10000
    signup_credit_micro: int = 0
    x402_topup_url: str = ""
    mpp_topup_url: str = ""
    resend_api_key: str = field(default="", repr=False)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = field(default="", repr=False)
    mail_from: str = "rfq@toorus.shunyaekam.com"

    @classmethod
    def from_env(cls):
        values = {}
        for name in cls.__dataclass_fields__:
            value = os.getenv("TOORUS_" + name.upper())
            if value is not None:
                values[name] = (
                    int(value)
                    if name
                    in {"port", "smtp_port", "self_serve_limit", "signup_credit_micro"}
                    else value
                )
        return cls(**values)

    def __post_init__(self):
        self.data_dir = Path(self.data_dir)
        self.public_origin = self.public_origin.rstrip("/")
        parts = urlsplit(self.public_origin)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.username
            or parts.password
            or parts.path
            or parts.query
            or parts.fragment
            or "*" in parts.netloc
        ):
            raise ValueError("Invalid public origin")
        for uri in (self.x402_topup_url, self.mpp_topup_url):
            if uri:
                remote = urlsplit(uri)
                if (
                    remote.scheme != "https"
                    or not remote.hostname
                    or remote.username
                    or remote.password
                    or remote.fragment
                ):
                    raise ValueError("Payment issuer must use an HTTPS URL")
        if self.billing_mode not in {"live", "test"}:
            raise ValueError("Unknown Stripe billing mode")
        production = (
            self.billing_mode == "live" or os.getenv("TOORUS_ENV") == "production"
        )
        if production and (len(self.master_key) < 32 or parts.scheme != "https"):
            raise ValueError(
                "Production requires HTTPS and a master key of at least 32 characters"
            )
        integer(self.self_serve_limit, "self_serve_limit")
        integer(self.signup_credit_micro, "signup_credit_micro")
        integer(self.port, "port", 1, 65535)
        integer(self.smtp_port, "smtp_port", 1, 65535)
        mailbox(self.mail_from, "mail_from")
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    def key(self, purpose):
        if self.master_key:
            material = self.master_key.encode()
        else:
            path = self.data_dir / ".master-key"
            if not path.exists():
                tmp = self.data_dir / (".key-" + secrets.token_hex(12))
                try:
                    with os.fdopen(
                        os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
                    ) as f:
                        f.write(secrets.token_bytes(32))
                        f.flush()
                        os.fsync(f.fileno())
                    try:
                        os.link(tmp, path)
                    except FileExistsError:
                        pass
                finally:
                    tmp.unlink(missing_ok=True)
            material = path.read_bytes()
            if len(material) != 32:
                raise ValueError("Invalid local master key")
        import hmac

        return hmac.digest(material, purpose.encode(), "sha256")

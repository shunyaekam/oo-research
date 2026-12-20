"""Online SQLite snapshot backup and verification for TOORUS published receipts.

Uses SQLite's online ``backup()`` API so backups are consistent even while the live
WAL-mode database serves concurrent reads and writes. Verifies ``PRAGMA integrity_check``,
``published_receipts`` row count, and SHA-256 checksum, writes an atomic JSON manifest,
and rotates the newest N snapshots (default: 14).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    encoded = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    try:
        tmp.write_text(encoded, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _count_receipts(conn: sqlite3.Connection, *, allow_missing_table: bool = False) -> int:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='published_receipts'"
    ).fetchone()
    if row is None:
        if allow_missing_table:
            return 0
        raise RuntimeError("Missing required table 'published_receipts' in database.")
    count_row = conn.execute("SELECT COUNT(*) FROM published_receipts").fetchone()
    return int(count_row[0]) if count_row else 0


def _default_db_path() -> Path:
    env_path = (os.getenv("TOORUS_DB_PATH") or "").strip()
    if env_path:
        return Path(env_path)
    for candidate in (Path("/data/toorus.sqlite"), Path("/data/toorus.db")):
        if candidate.exists():
            return candidate
    return Path("/data/toorus.sqlite")


def create_backup(
    db_path: Path | str,
    backup_dir: Path | str,
    *,
    keep: int = 14,
    allow_missing_table: bool = False,
) -> dict[str, Any]:
    """Snapshot ``db_path`` into ``backup_dir``, verify integrity, write manifest, and rotate."""
    if keep < 1:
        raise ValueError("keep must be >= 1")
    source_path = Path(db_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Source database not found: {source_path}")

    dest_dir = Path(backup_dir).expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    now_dt = datetime.now(timezone.utc)
    stamp = now_dt.strftime("%Y%m%dT%H%M%S%fZ")
    stem = f"toorus-receipts-{stamp}"
    final_db = dest_dir / f"{stem}.sqlite"
    temp_db = dest_dir / f".{stem}.sqlite.tmp.{os.getpid()}"
    manifest_path = dest_dir / f"{stem}.json"
    latest_manifest_path = dest_dir / "latest.json"

    src_uri = f"file:{source_path.as_posix()}?mode=ro"
    try:
        with closing(sqlite3.connect(src_uri, uri=True, timeout=30)) as src_conn:
            source_receipt_count = _count_receipts(
                src_conn, allow_missing_table=allow_missing_table
            )
            with closing(sqlite3.connect(temp_db, timeout=30)) as dst_conn:
                src_conn.backup(dst_conn)
                dst_conn.commit()
        os.replace(temp_db, final_db)
    finally:
        if temp_db.exists():
            temp_db.unlink(missing_ok=True)

    # Verify the completed snapshot independently in read-only mode.
    dst_uri = f"file:{final_db.as_posix()}?mode=ro"
    with closing(sqlite3.connect(dst_uri, uri=True, timeout=30)) as verify_conn:
        integrity_row = verify_conn.execute("PRAGMA integrity_check").fetchone()
        integrity_result = str(integrity_row[0]) if integrity_row else "unknown"
        if integrity_result != "ok":
            raise RuntimeError(f"Backup integrity check failed: {integrity_result}")
        backup_receipt_count = _count_receipts(
            verify_conn, allow_missing_table=allow_missing_table
        )
        version_row = verify_conn.execute("PRAGMA user_version").fetchone()
        user_version = int(version_row[0]) if version_row else 0

    if backup_receipt_count < source_receipt_count:
        raise RuntimeError(
            "Backup receipt count mismatch: "
            f"backup={backup_receipt_count} < source={source_receipt_count}"
        )

    sha256_hex = _sha256_file(final_db)
    size_bytes = final_db.stat().st_size

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "created_at": now_dt.isoformat().replace("+00:00", "Z"),
        "source_db": str(source_path),
        "backup_file": final_db.name,
        "backup_path": str(final_db),
        "manifest_file": manifest_path.name,
        "size_bytes": size_bytes,
        "sha256": sha256_hex,
        "integrity_check": integrity_result,
        "sqlite_user_version": user_version,
        "source_receipts_count": source_receipt_count,
        "published_receipts_count": backup_receipt_count,
    }
    _write_json_atomic(manifest_path, manifest)
    _write_json_atomic(latest_manifest_path, manifest)

    # Rotate snapshots, retaining only the newest `keep`.
    snapshots = sorted(
        dest_dir.glob("toorus-receipts-*.sqlite"),
        key=lambda p: p.name,
        reverse=True,
    )
    pruned: list[str] = []
    for stale in snapshots[keep:]:
        stale_manifest = stale.with_suffix(".json")
        stale.unlink(missing_ok=True)
        stale_manifest.unlink(missing_ok=True)
        pruned.append(stale.name)

    manifest["retained_count"] = min(len(snapshots), keep)
    manifest["pruned"] = pruned
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Snapshot and verify the TOORUS SQLite database and published_receipts table."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=_default_db_path(),
        help="Path to live TOORUS SQLite DB (default: TOORUS_DB_PATH or /data/toorus.sqlite).",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=Path(os.getenv("TOORUS_BACKUP_DIR", "/data/backups/receipts")),
        help="Directory to store rotated backups and manifests.",
    )
    parser.add_argument(
        "--keep",
        type=int,
        default=14,
        help="Number of recent snapshots to retain (default: 14).",
    )
    parser.add_argument(
        "--allow-missing-table",
        action="store_true",
        help="Allow backing up a DB that has not yet initialized published_receipts.",
    )
    args = parser.parse_args(argv)
    try:
        manifest = create_backup(
            args.db,
            args.backup_dir,
            keep=args.keep,
            allow_missing_table=args.allow_missing_table,
        )
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, **manifest}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

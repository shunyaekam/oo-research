#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python_bin="${PYTHON:-python3}"
"$python_bin" - <<'PY'
import hashlib
from pathlib import Path
expected = "49247696bab031b4e30283afee2462203346c5f51c418e8111a59431aed127f6"
assert hashlib.sha256(Path("bb72-source.json").read_bytes()).hexdigest() == expected
PY
"$python_bin" enumerate.py
"$python_bin" hitting.py

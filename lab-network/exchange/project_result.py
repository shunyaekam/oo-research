"""Isolated JSON-in/JSON-out QuickJS projection worker. No host callbacks."""
import json
import sys

import quickjs


def main():
    req = json.load(sys.stdin)
    ctx = quickjs.Context()
    ctx.set_memory_limit(16 * 1024 * 1024)
    ctx.set_max_stack_size(256 * 1024)
    ctx.set_time_limit(0.08)
    ctx.set("sourceJSON", json.dumps(req["data"], allow_nan=False))
    ctx.eval("'use strict'; const data = JSON.parse(sourceJSON);")
    result = ctx.eval("JSON.stringify((\n" + req["select"] + "\n))")
    if not isinstance(result, str) or len(result.encode()) > 8192:
        raise ValueError("Expected up to 8192 bytes of JSON output")
    json.loads(result)
    sys.stdout.write(result)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OverflowError, quickjs.JSException) as error:
        sys.exit("Projection failed: " + type(error).__name__)

"""Review discovery drift. Run --update only after reviewing changes."""
import argparse
import json
from registry import BR, BR_LABS, HERE, check, fetch, read_inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    check(json.loads((HERE / "catalog.json").read_text()))
    path = HERE / "instruments.json"
    old = json.loads(path.read_text())
    braket = fetch(BR)

    def read(url):
        return braket if url == BR else fetch(url)

    fresh = {k: read_inventory(k, read) for k in sorted(BR_LABS | {"lco"})}
    changed = False
    for key, record in fresh.items():
        before = {row["id"]: row for row in old.get(key, {}).get("instruments", [])}
        after = {row["id"]: row for row in record["instruments"]}
        differences = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        print(f"{key}: {len(after)} listings, differences: {differences}")
        changed |= bool(differences)
    if args.update:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(fresh, indent=2) + "\n")
        tmp.replace(path)
    elif changed:
        raise SystemExit("Source changed. Review listing differences before refreshing the snapshot.")


if __name__ == "__main__":
    main()

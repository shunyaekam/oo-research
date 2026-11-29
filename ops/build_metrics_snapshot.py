"""Build the Pages metrics fallback from already-fetched public Git refs."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile

if __package__:
    from .hosted_rates import hosted_rates
else:
    from hosted_rates import hosted_rates

ROOT = Path(__file__).resolve().parents[1]


def snapshot(repository, research="origin/research", main="origin/main"):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repository), *args], text=True)

    research = git("rev-parse", research).strip()
    main = git("rev-parse", main).strip()
    archive = subprocess.check_output(
        ["git", "-C", str(repository), "archive", research, "campaign/method-runs"]
    )
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as records:
        rates = hosted_rates(
            json.load(records.extractfile(record))
            for record in records
            if record.isfile() and record.name.endswith(".json")
        )
    return {
        "hosted_rates": rates,
        "research_revision": research,
        "research_updated_at": git("show", "-s", "--format=%cI", research).strip(),
        "methods": json.loads(git("show", f"{research}:campaign/method-summary.json")),
        "certificates": json.loads(git("show", f"{main}:certificates/index.json")),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=ROOT)
    parser.add_argument("--research", default="origin/research")
    parser.add_argument("--main", default="origin/main")
    options = parser.parse_args()
    output = snapshot(options.repository, options.research, options.main)
    # The public report also contains a separate board cohort. The graph uses
    # only its all-worker per-target totals and the lab's certificate register.
    output["methods"] = {"problems": output["methods"]["problems"]}
    (ROOT / "live/metrics-data.json").write_text(json.dumps(output, indent=2) + "\n")

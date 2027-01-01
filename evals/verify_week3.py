"""Verify a committed product snapshot offline using the current interpreter.

This exports git HEAD into a temporary directory; it does not install dependencies
or contact a model provider. The caller's checkout and saved reports stay intact.
"""

import argparse
from datetime import UTC, datetime
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("Output already exists; use a new path")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    state = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    report = {
        "version": 1, "status": "running", "commit": head,
        "verified_at": datetime.now(UTC).isoformat(),
        "working_tree_status": state.splitlines(),
        "verification_scope": "Committed HEAD exported via git archive; uncommitted files excluded",
        "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": sys.version, "platform": platform.platform(),
        "dependencies": {name: version(name) for name in ("openai", "pydantic", "scikit-learn", "numpy", "scipy")},
        "limitations": [
            "Existing interpreter and dependencies reused; no fresh dependency installation verified.",
            "Direct dependency pins only; transitive dependencies are not locked.",
            "Saved LLM evidence checked offline; no new provider requests or live repeatability claim.",
            "An archived source tree is tested using existing dependencies; a fresh installation is not verified.",
        ],
        "checks": [],
    }
    env = os.environ.copy()
    env.pop("OPENAI_API_KEY", None)
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x+", encoding="utf-8") as evidence:
        json.dump(report, evidence, indent=2)
        evidence.flush()
        try:
            with tempfile.TemporaryDirectory(prefix="week3-source-") as directory:
                temporary = Path(directory)
                archive = temporary / "source.tar"
                source = temporary / "source"
                source.mkdir()
                subprocess.run(["git", "archive", "--format=tar", "-o", str(archive), head], cwd=ROOT, check=True)
                with tarfile.open(archive) as handle:
                    handle.extractall(source, filter="data")

                def run(name, *arguments):
                    result = subprocess.run([sys.executable, *arguments], cwd=source,
                                            env=env, capture_output=True, text=True, timeout=120)
                    report["checks"].append({"name": name, "command": [sys.executable, *arguments],
                                             "exit_code": result.returncode,
                                             "stdout": result.stdout[-4000:], "stderr": result.stderr[-4000:]})
                    if result.returncode:
                        raise RuntimeError(f"Check failed: {name}")
                    return result

                run("full_suite", "-m", "unittest", "discover", "-s", "tests", "-q")
                generated = temporary / "generated"
                run("dataset_generation", "-m", "evals.generate_payment_issues", "--output-dir", str(generated))
                for relative in ("payment_issues.csv", "week3/row_splits.json", "week3/comparison_subset.json"):
                    assert (generated / relative).read_bytes() == (source / "data" / relative).read_bytes(), relative
                report["checks"].append({"name": "frozen_dataset_bytes", "matched_files": 3, "passed": True})

                classical_output = temporary / "classical.json"
                run("classical_rerun", "-m", "experiments.classical_classifier", "--output", str(classical_output))
                saved = json.loads((source / "evals/reports/week3-classical-01.json").read_text())
                actual = json.loads(classical_output.read_text())
                for scope in ("full_test", "comparison_subset"):
                    for key in ("predictions", "confusion_matrix", "accuracy", "macro_f1"):
                        assert saved[scope][key] == actual[scope][key], (scope, key)
                report["checks"].append({"name": "classical_predictions_and_metrics", "passed": True})

                comparison_output = temporary / "comparison.json"
                run("saved_comparison", "-m", "evals.compare_classifiers", "--output", str(comparison_output))
                saved_comparison = json.loads((source / "evals/reports/week3-comparison-01.json").read_text())
                actual_comparison = json.loads(comparison_output.read_text())
                for key in ("classical", "llm", "paired_predictions", "disagreements"):
                    assert saved_comparison[key] == actual_comparison[key], key
                report["checks"].append({"name": "comparison_metrics_reproduced", "passed": True})

                destination = temporary / "dry-run.json"
                result = run("collector_dry_run", "-m", "evals.collect_classification", "--output", str(destination))
                plan = json.loads(result.stdout)
                assert plan["requests"] == 0 and plan["planned_requests"] == 70
                assert not destination.exists() and not destination.with_suffix(".rows.jsonl").exists()
                report["checks"].append({"name": "zero_request_dry_run", "passed": True})
            report["status"] = "passed"
        except Exception as exc:
            report.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        evidence.seek(0)
        json.dump(report, evidence, indent=2, allow_nan=False)
        evidence.write("\n")
        evidence.truncate()
    print(f"{report['status']}: {head[:12]} — {args.output}")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

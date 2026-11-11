"""
Phase 8: Evals for a finished job.

Usage:
    python -m evals.run_evals <job_id> [--json]

Checks:
    1. Citation accuracy — every SHA / #number in history_md is verified against
       the real fetched history items.
    2. Quiz validity — 4 options, valid answer_index (0-3), ≥1 "why" question per day.
    3. Plan shape — exactly 7 days, each with ≥1 file and a non-empty exercise.
    4. Latency — seconds recorded in the job file.
    5. Guide completeness — architecture_md and history_md are non-empty.
"""
import json
import re
import sys
from pathlib import Path

try:
    from app.config import settings
    JOBS_DIR = settings.jobs_dir
except Exception:
    JOBS_DIR = Path("data/jobs")

SHA_RE = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
NUM_RE = re.compile(r"#(\d+)")
WHY_RE = re.compile(r"\bwhy\b", re.IGNORECASE)


def run_evals(job_id: str) -> dict:
    guide_path = JOBS_DIR / f"{job_id}.guide.json"
    history_path = JOBS_DIR / f"{job_id}.history.json"
    job_path = JOBS_DIR / f"{job_id}.json"

    for p in (guide_path, job_path):
        if not p.exists():
            raise FileNotFoundError(f"Required file not found: {p}")

    guide = json.loads(guide_path.read_text())
    job = json.loads(job_path.read_text())
    history = json.loads(history_path.read_text()) if history_path.exists() else []

    results: dict = {}

    # ------------------------------------------------------------------
    # 1. Citation accuracy
    # ------------------------------------------------------------------
    refs = {h["ref"] for h in history}
    hist_md = guide.get("history_md", "")
    shas = set(SHA_RE.findall(hist_md))
    nums = {f"#{n}" for n in NUM_RE.findall(hist_md)}
    valid_sha = {s for s in shas if any(r and (s.startswith(r) or r.startswith(s[:10])) for r in refs)}
    valid_num = nums & refs
    total_cites = len(shas) + len(nums)
    ok_cites = len(valid_sha) + len(valid_num)
    results["citations"] = {
        "total": total_cites,
        "verified": ok_cites,
        "accuracy_pct": round(100 * ok_cites / total_cites, 1) if total_cites else None,
        "unverified": sorted((shas - valid_sha) | (nums - valid_num)),
    }

    # ------------------------------------------------------------------
    # 2. Quiz validity
    # ------------------------------------------------------------------
    total_q = 0
    malformed_q = 0
    days_missing_why = []
    for day_data in guide["quiz"]["days"]:
        has_why = False
        for q in day_data["questions"]:
            total_q += 1
            opts = q.get("options", [])
            ai = q.get("answer_index", -1)
            if len(opts) != 4 or not (0 <= ai < len(opts)):
                malformed_q += 1
            if WHY_RE.search(q.get("question", "")):
                has_why = True
        if not has_why:
            days_missing_why.append(day_data["day"])
    results["quiz"] = {
        "total_questions": total_q,
        "malformed": malformed_q,
        "days_missing_why_question": days_missing_why,
    }

    # ------------------------------------------------------------------
    # 3. Plan shape
    # ------------------------------------------------------------------
    days = guide["plan"]["days"]
    days_no_files = [d["day"] for d in days if not d.get("files")]
    days_no_exercise = [d["day"] for d in days if not d.get("exercise", "").strip()]
    results["plan"] = {
        "num_days": len(days),
        "expected_days": 7,
        "days_without_files": days_no_files,
        "days_without_exercise": days_no_exercise,
    }

    # ------------------------------------------------------------------
    # 4. Latency
    # ------------------------------------------------------------------
    results["latency"] = {"seconds": job.get("seconds")}

    # ------------------------------------------------------------------
    # 5. Guide completeness
    # ------------------------------------------------------------------
    results["completeness"] = {
        "architecture_md_chars": len(guide.get("architecture_md", "")),
        "history_md_chars": len(guide.get("history_md", "")),
        "architecture_has_mermaid": "```mermaid" in guide.get("architecture_md", ""),
    }

    return results


def _print_results(results: dict) -> None:
    print("\n=== Codebase Onboarding Crew — Evals ===\n")

    c = results["citations"]
    if c["accuracy_pct"] is not None:
        print(f"Citations:    {c['verified']}/{c['total']} verified ({c['accuracy_pct']}%)")
    else:
        print("Citations:    no citations found in history_md")
    if c["unverified"]:
        print(f"  Unverified: {', '.join(c['unverified'][:10])}")

    q = results["quiz"]
    print(f"Quiz:         {q['total_questions']} questions, {q['malformed']} malformed")
    if q["days_missing_why_question"]:
        print(f"  Days missing 'why' question: {q['days_missing_why_question']}")

    p = results["plan"]
    status = "✓" if p["num_days"] == p["expected_days"] else "✗"
    print(f"Plan:         {status} {p['num_days']} days (expected {p['expected_days']})")
    if p["days_without_files"]:
        print(f"  Days without files: {p['days_without_files']}")
    if p["days_without_exercise"]:
        print(f"  Days without exercise: {p['days_without_exercise']}")

    lat = results["latency"]["seconds"]
    print(f"Latency:      {lat}s" if lat else "Latency:      not recorded")

    comp = results["completeness"]
    print(f"Architecture: {comp['architecture_md_chars']} chars, mermaid: {comp['architecture_has_mermaid']}")
    print(f"History:      {comp['history_md_chars']} chars")
    print()


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("Usage: python -m evals.run_evals <job_id> [--json]")
        sys.exit(0)

    job_id = args[0]
    as_json = "--json" in args

    try:
        results = run_evals(job_id)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if as_json:
        print(json.dumps(results, indent=2))
    else:
        _print_results(results)


if __name__ == "__main__":
    main()

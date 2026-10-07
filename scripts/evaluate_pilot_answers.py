"""Prepare and report assistant judgments separately from canonical human scoring.

This tool never calls a model or assigns scores. An evaluator fills the prepared
assessment document; report validates its binding before presenting the judgments.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

CRITERIA = ("correctness", "coverage", "grounding", "feasibility", "risk_awareness")
IDENTITY = "smc_ai_pilot_evaluation_v1"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect(bundle: Path) -> tuple[dict, dict, dict]:
    suite_bytes = (bundle / "suite.json").read_bytes()
    suite = json.loads(suite_bytes)
    tasks = {task["task_id"]: task for task in suite["tasks"]}
    if not tasks or len(tasks) != len(suite["tasks"]):
        raise ValueError("suite tasks must be nonempty and unique")
    cases, lineage, sources = {}, {}, {}
    coordinates = set()
    for sheet in sorted(bundle.glob("*/sheet.json")):
        data = sheet.read_bytes()
        document = json.loads(data)
        if document["suite_id"] != suite["suite_id"]:
            raise ValueError("sheet does not belong to suite")
        items = document["task_scoring_items"]
        if len(items) != len(tasks) or {i["trace_identity"]["task_id"] for i in items} != set(
            tasks
        ):
            raise ValueError("sheet must contain every suite task exactly once")
        relative = sheet.relative_to(bundle).as_posix()
        sources[relative] = sha(data)
        for item in items:
            task_id = item["trace_identity"]["task_id"]
            if item["trace_identity"]["run_id"] != document["run_id"] or any(
                item["task"][key] != tasks[task_id][key] for key in ("prompt", "repository_version")
            ):
                raise ValueError("sheet task does not match suite or run")
            coordinate = (document["baseline_identity"], document["run_id"], task_id)
            if coordinate in coordinates:
                raise ValueError("duplicate baseline/run/task coordinate")
            coordinates.add(coordinate)
            result = item["invocation_result"]
            outcome, text = result["outcome"], result.get("output_text")
            if (
                outcome not in ("succeeded", "failed")
                or (outcome == "succeeded" and (not isinstance(text, str) or not text.strip()))
                or (outcome == "failed" and text is not None)
            ):
                raise ValueError("invalid invocation outcome or answer")
            digest = sha(text.encode("utf-8")) if text is not None else None
            case_id = task_id + ":" + (digest or "missing")
            cases[case_id] = {
                "case_id": case_id,
                "task_id": task_id,
                "prompt": tasks[task_id]["prompt"],
                "repository_version": tasks[task_id]["repository_version"],
                "answer_sha256": digest,
                "output_text": text,
                "outcome": outcome,
            }
            lineage.setdefault(case_id, []).append(
                {"baseline": coordinate[0], "run_id": coordinate[1], "sheet": relative}
            )
    if not cases:
        raise ValueError("no scoring sheets found")
    binding = {"suite_sha256": sha(suite_bytes), "source_sheets": sources}
    return cases, lineage, binding


def write_new(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def prepare(bundle: Path, protocol: Path, output: Path) -> None:
    cases, lineage, binding = collect(bundle)
    protocol_bytes = protocol.read_bytes()
    binding["protocol_sha256"] = sha(protocol_bytes)
    output.mkdir()
    write_new(output / "packet.json", sorted(cases.values(), key=lambda case: case["case_id"]))
    write_new(output / "lineage.json", lineage)
    (output / "protocol.md").write_bytes(protocol_bytes)
    write_new(
        output / "assessment-template.json",
        {
            "format_identity": IDENTITY,
            "evaluation_kind": "ai_assessment",
            "binding": binding,
            "evaluator": None,
            "prior_exposure": None,
            "limitations": [],
            "evidence": {},
            "assessments": [
                {
                    "case_id": case_id,
                    "scores": None if case["outcome"] == "failed" else dict.fromkeys(CRITERIA),
                    "rationale": {},
                    "confidence": None,
                    "evidence_ids": [],
                    "corrections": [],
                }
                for case_id, case in sorted(cases.items())
            ],
        },
    )


def validate(bundle: Path, protocol: Path, assessment: dict) -> tuple[dict, dict]:
    cases, lineage, binding = collect(bundle)
    binding["protocol_sha256"] = sha(protocol.read_bytes())
    if (
        assessment.get("format_identity") != IDENTITY
        or assessment.get("evaluation_kind") != "ai_assessment"
        or assessment.get("binding") != binding
    ):
        raise ValueError("assessment identity or frozen source binding differs")
    for key in ("evaluator", "prior_exposure"):
        if not isinstance(assessment.get(key), str) or not assessment[key].strip():
            raise ValueError("evaluator and prior exposure must be explicit")
    if not assessment.get("limitations") or not assessment.get("evidence"):
        raise ValueError("limitations and evidence are required")
    items = assessment["assessments"]
    if len(items) != len(cases) or {item["case_id"] for item in items} != set(cases):
        raise ValueError("assessments must cover every distinct task answer exactly once")
    for item in items:
        scores = item["scores"]
        missing = cases[item["case_id"]]["outcome"] == "failed"
        if missing:
            if scores is not None:
                raise ValueError("missing answers must remain unscored")
        elif (
            not isinstance(scores, dict)
            or set(scores) != set(CRITERIA)
            or any(type(score) is not int or not 0 <= score <= 4 for score in scores.values())
        ):
            raise ValueError("scores must contain five strict integers from 0 through 4")
        if item["confidence"] not in ("high", "medium", "low"):
            raise ValueError("confidence is required")
        if not missing and (
            set(item["rationale"]) != set(CRITERIA)
            or any(
                not isinstance(value, str) or not value.strip()
                for value in item["rationale"].values()
            )
        ):
            raise ValueError("each criterion requires a rationale")
        if not item["evidence_ids"] or any(
            key not in assessment["evidence"] for key in item["evidence_ids"]
        ):
            raise ValueError("every judgment requires known evidence references")
        answer = cases[item["case_id"]]["output_text"] or ""
        if any(
            not isinstance(quote, str) or not quote or quote not in answer
            for quote in item.get("answer_quotes", [])
        ):
            raise ValueError("answer quotes must occur verbatim in the assessed answer")
    return cases, lineage


def report(bundle: Path, protocol: Path, assessment_path: Path, output: Path) -> None:
    assessment_bytes = assessment_path.read_bytes()
    assessment = json.loads(assessment_bytes)
    cases, lineage = validate(bundle, protocol, assessment)
    rows = []
    for item in assessment["assessments"]:
        scores = item["scores"]
        rows.append(
            {
                "case_id": item["case_id"],
                "task_id": cases[item["case_id"]]["task_id"],
                "scores": scores,
                "total": sum(scores.values()) if scores is not None else None,
                "maximum": 20 if scores is not None else None,
                "confidence": item["confidence"],
                "occurrences": lineage[item["case_id"]],
            }
        )
    write_new(
        output,
        {
            "format_identity": IDENTITY,
            "evaluation_kind": "ai_assessment",
            "assessment_sha256": sha(assessment_bytes),
            "binding": assessment["binding"],
            "evaluator": assessment["evaluator"],
            "prior_exposure": assessment["prior_exposure"],
            "limitations": assessment["limitations"],
            "attempts": sum(len(row["occurrences"]) for row in rows),
            "distinct_answers": sum(row["scores"] is not None for row in rows),
            "missing_attempts": sum(
                len(row["occurrences"]) for row in rows if row["scores"] is None
            ),
            "results": rows,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "report"):
        command = commands.add_parser(name)
        command.add_argument("bundle", type=Path)
        command.add_argument("protocol", type=Path)
        if name == "report":
            command.add_argument("assessment", type=Path)
        command.add_argument("output", type=Path, help="New output; existing paths are refused")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.bundle, args.protocol, args.output)
    else:
        report(args.bundle, args.protocol, args.assessment, args.output)


if __name__ == "__main__":
    main()

"""Export an offline human review page from pilot sheets, without assigning scores."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path


def answer_flags(result: dict, finish_reason: str | None) -> list[str]:
    flags = []
    if result["outcome"] != "succeeded":
        flags.append("invocation_failed")
    text = result.get("output_text")
    if not text:
        flags.append("answer_missing")
    if text and "<tool_call>" in text:
        flags.append("tool_call_markup_present")
    if finish_reason == "length":
        flags.append("generation_length_limit")
    return flags


def render_review(rows: list[dict]) -> str:
    cards = []
    for row in rows:
        label = html.escape(f"{row['task_id']} | {row['baseline']} | {row['run_id']}")
        answer = row["output_text"]
        rendered_answer = html.escape(answer) if answer is not None else "Odgovor nije sačuvan."
        cards.append(
            f"<details><summary>{label}</summary>"
            f"<p>Tehničke oznake: {html.escape(', '.join(row['flags']) or 'nema')}</p>"
            f"<h2>Zadatak</h2><p>{html.escape(row['prompt'])}</p>"
            f"<h2>Odgovor modela</h2><pre>{rendered_answer}</pre>"
            "<h2>Pitanja za čoveka</h2><ol>"
            "<li>Da li odgovor rešava konkretan zadatak?</li>"
            "<li>Koje tvrdnje i navedeni fajlovi su tačni, a koji nisu?</li>"
            "<li>Da li koristi postojeće obrasce i poštuje pravila projekta?</li>"
            "<li>Da li su koraci i testovi izvodljivi; šta treba ispraviti?</li>"
            "<li>Da li prepoznaje rizike i nedostajuće dokaze?</li>"
            "<li>Koliko aktivnog vremena treba da ga pretvoriš u prihvatljiv plan? "
            "Ako nisi merio ili ne poznaješ oblast, ostavi prazno.</li></ol>"
            f"<p>Scoring sheet: {html.escape(row['sheet'])}; "
            f"revizija: {html.escape(row['repository_version'])}</p></details>"
        )
    return (
        '<!doctype html><html lang="sr"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Solar pilot — ljudski pregled</title><style>"
        "body{font:17px/1.55 system-ui;margin:2rem auto;padding:0 1rem;max-width:1000px;"
        "color:#202124;background:#fafafa}details{background:white;border:1px solid #bbb;"
        "padding:1rem;margin:1rem 0}summary{cursor:pointer;font-weight:600}"
        "summary:focus-visible{outline:3px solid #145dcc}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.6 monospace}"
        "h2{font-size:1.15rem}</style><h1>Solar pilot — ljudski pregled</h1>"
        "<p>Zadaci i C izbor fajlova su asistentski pripremljeni. Ljudsko prihvatanje "
        "i ocene još nedostaju. Otvori jedan odgovor i proveri ga prema kodu.</p>"
        "<p>Oznake su automatska opažanja, ne ocene kvaliteta. HTTP uspeh ne znači "
        "ispravan odgovor. Tekst poziva alata nije izvršen. Pregled nije slep: "
        "baseline je vidljiv. Scoring sheet-ovi ostaju nepromenjeni.</p>"
        "<p>U odgovarajućem sheet.json čovek popunjava šest ocena 0–4: 0 netačno/nedostaje, "
        "1 velike greške, 2 znatna dorada, 3 mala dorada, 4 tačno i potkrepljeno. "
        "Beleške i vreme idu u human-notes.json; neocenjeno ostaje null.</p>"
        + "".join(cards)
        + "</html>"
    )


def export_review(bundle: Path, output: Path) -> None:
    rows = []
    for sheet in sorted(bundle.glob("*/sheet.json")):
        document = json.loads(sheet.read_bytes())
        metrics = json.loads((sheet.parent / "metrics.json").read_bytes())["report"]
        if any(
            document[key] != metrics[key] for key in ("baseline_identity", "run_id", "suite_id")
        ):
            raise ValueError("sheet and metrics identify different runs")
        task_metrics = {item["task_id"]: item for item in metrics["tasks"]}
        identities = [item["trace_identity"] for item in document["task_scoring_items"]]
        if (
            len(task_metrics) != len(identities)
            or {identity["task_id"] for identity in identities} != set(task_metrics)
            or any(identity["run_id"] != document["run_id"] for identity in identities)
        ):
            raise ValueError("sheet and metrics identify different tasks")
        for item in document["task_scoring_items"]:
            task_id = item["trace_identity"]["task_id"]
            result = item["invocation_result"]
            metric = task_metrics[task_id]
            termination = metric.get("termination", {})
            text = result.get("output_text")
            rows.append(
                {
                    "baseline": document["baseline_identity"],
                    "run_id": document["run_id"],
                    "task_id": task_id,
                    "repository_version": item["task"]["repository_version"],
                    "prompt": item["task"]["prompt"],
                    "output_text": text,
                    "answer_sha256": hashlib.sha256(text.encode()).hexdigest()
                    if text is not None
                    else None,
                    "flags": answer_flags(result, termination.get("finish_reason")),
                    "sheet": sheet.relative_to(bundle).as_posix(),
                }
            )
    if not rows:
        raise ValueError("no exported scoring sheets found")
    output.mkdir()
    (output / "index.html").write_text(render_review(rows), encoding="utf-8")
    (output / "answers.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    notes = [
        {
            "baseline": row["baseline"],
            "run_id": row["run_id"],
            "task_id": row["task_id"],
            "reviewer": None,
            "notes": None,
            "correction_active_seconds": None,
            "context_labeling_unit": None,
            "irrelevant_context_measurement": None,
        }
        for row in rows
    ]
    (output / "human-notes.json").write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path, help="New directory; existing outputs are refused")
    args = parser.parse_args()
    export_review(args.bundle, args.output)


if __name__ == "__main__":
    main()

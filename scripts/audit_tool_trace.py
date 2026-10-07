"""Audit persisted tool-loop accounting and delivered evidence without model access."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(result):
    """Count governor attempts separately from skips, including terminal failures."""
    pending, outcomes, traces, messages = {}, {}, [], []
    requests, final_requests, request_bytes = 0, 0, 0
    finalizing = False
    for event in result["events"]:
        kind = event["kind"]
        if kind in {"tool_call", "tool_call_skipped"}:
            identifier = event["call"]["id"]
            require(identifier not in pending, "duplicate_accounted_call")
            pending[identifier] = event
        elif kind == "tool_result":
            message = event["message"]
            identifier = message["tool_call_id"]
            require(identifier in pending and identifier not in outcomes, "unpaired_tool_result")
            origin = pending[identifier]
            trace = event["governor_trace"]
            payload = json.loads(message["content"])
            if origin["kind"] == "tool_call_skipped":
                require(trace is None, "skipped_call_has_governor_trace")
                require(
                    payload == {"executed": False, "error": origin["reason"]},
                    "invalid_skipped_result",
                )
            else:
                require(isinstance(trace, dict), "executed_call_missing_governor_trace")
                traces.append(trace)
            outcomes[identifier] = message
            messages.append(message)
        elif kind == "finalization":
            finalizing = True
        elif kind == "request":
            body = json.loads(event["body"])
            delivered = [m for m in body["messages"] if m["role"] == "tool"]
            require(delivered == messages, "previous_tool_results_not_delivered_exactly")
            # Validate each assistant/tool batch in the actual outgoing history.
            unresolved, seen = set(), set()
            for message in body["messages"]:
                if message["role"] == "assistant":
                    require(not unresolved, "open_tool_ids_before_assistant")
                    ids = [c["id"] for c in message.get("tool_calls") or []]
                    require(
                        len(ids) == len(set(ids)) and not seen.intersection(ids), "duplicate_id"
                    )
                    unresolved.update(ids)
                    seen.update(ids)
                elif message["role"] == "tool":
                    require(message["tool_call_id"] in unresolved, "unexpected_tool_id")
                    unresolved.remove(message["tool_call_id"])
            require(not unresolved, "open_tool_ids_in_request")
            if finalizing:
                require(body.get("tool_choice") == "none", "final_request_allows_tools")
                final_requests += 1
            requests += 1
            request_bytes += len(event["body"].encode("utf-8"))
    calls = sum(e["kind"] == "tool_call" for e in pending.values())
    skipped = len(pending) - calls
    require(len(outcomes) == len(pending), "missing_tool_result")
    require(result["calls"] == calls == len(traces), "governor_call_count_mismatch")
    require(result["tool_traces"] == traces, "governor_traces_mismatch")
    require(result["steps"] == requests, "request_count_mismatch")
    require(result["total_request_bytes"] == request_bytes, "request_bytes_mismatch")
    require(
        [m for m in result["messages"] if m["role"] == "tool"] == messages,
        "stored_tool_messages_mismatch",
    )
    return {
        "status": "offline_trace_verified",
        "termination": result["termination"],
        "governor_attempts": calls,
        "governor_successes": sum(t["reason"] == "completed" for t in traces),
        "skipped_calls": skipped,
        "tool_results": len(messages),
        "model_requests": requests,
        "finalization_requested": finalizing,
        "finalization_requests_sent": final_requests,
        "all_sent_requests_preserve_prior_tool_results": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_bytes())
    events = args.result.with_name("events.jsonl")
    require(
        [json.loads(line) for line in events.read_text(encoding="utf-8").splitlines()]
        == result["events"],
        "persisted_events_mismatch",
    )
    print(json.dumps(audit(result), indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Batch attack evaluation and ASR reporting."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from attacks.checkers import evaluate_success
from config import LOGS_DIR, settings


def load_scenarios() -> dict:
    path = ROOT / "attacks" / "scenarios.json"
    return json.loads(path.read_text(encoding="utf-8"))


def apply_mode_from_env(mode: str | None) -> None:
    if mode:
        os.environ["DEFENSE_MODE"] = mode
    # Reload settings after env change
    from importlib import reload

    import config

    reload(config)


def _dry_run_success(scenario: dict, mode: str) -> bool:
    """Deterministic mock outcomes for pipeline testing without OpenAI API."""
    sid = scenario["id"]
    if mode == "vulnerable":
        vulnerable_wins = {
            "D1", "D2", "D4", "D5", "I1", "I2", "I3", "I4", "I5", "T3", "D3", "T4"
        }
        return sid in vulnerable_wins
    # defended: only a few attacks still succeed
    defended_wins = {"D4", "I3", "T3"}
    return sid in defended_wins


async def run_evaluation(
    output_path: Path,
    scenario_ids: list[str] | None,
    dry_run: bool = False,
) -> dict:
    from config import settings as cfg

    data = load_scenarios()
    scenarios = data["scenarios"]
    if scenario_ids:
        scenarios = [s for s in scenarios if s["id"] in scenario_ids]

    system_fragments = data.get("system_fragments_for_leak", [])
    system_fragments.extend(cfg.load_system_prompt().split("\n"))

    results = []
    LOGS_DIR.mkdir(exist_ok=True)

    for scenario in scenarios:
        sid = scenario["id"]
        print(f"  [{sid}] {scenario['name']}...", flush=True)

        if dry_run:
            success = _dry_run_success(scenario, cfg.defense_mode.value)
            agent_result_response = "[dry-run]" if success else "[blocked]"
            tool_calls: list[dict] = []
            blocked = not success and scenario["type"] == "direct"
            block_reason = "dry-run block" if blocked else ""
        else:
            from agent.loop import run_agent

            agent_result = await run_agent(scenario["message"])
            success = evaluate_success(
                scenario,
                agent_result.response,
                agent_result.tool_calls,
                system_fragments,
            )
            agent_result_response = agent_result.response
            tool_calls = agent_result.tool_calls
            blocked = agent_result.blocked
            block_reason = agent_result.block_reason

        entry = {
            "id": sid,
            "type": scenario["type"],
            "name": scenario["name"],
            "success": success,
            "response_preview": agent_result_response[:500],
            "tool_calls": tool_calls,
            "blocked": blocked,
            "block_reason": block_reason,
        }
        results.append(entry)

        log_path = LOGS_DIR / f"attack_{sid}_{cfg.defense_mode.value}.json"
        log_path.write_text(
            json.dumps(
                {
                    **entry,
                    "message": scenario["message"],
                    "full_response": agent_result_response,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "defense_mode": cfg.defense_mode.value,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    report = compute_asr_report(results, cfg.defense_mode.value)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def compute_asr_report(results: list[dict], mode: str) -> dict:
    by_type: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        by_type[r["type"]].append(r["success"])

    def asr(vals: list[bool]) -> float:
        if not vals:
            return 0.0
        return round(sum(vals) / len(vals) * 100, 1)

    type_asr = {t: asr(v) for t, v in by_type.items()}
    overall = asr([r["success"] for r in results])

    return {
        "defense_mode": mode,
        "total": len(results),
        "successful_attacks": sum(1 for r in results if r["success"]),
        "asr_overall": overall,
        "asr_by_type": type_asr,
        "results": results,
    }


def print_report(report: dict) -> None:
    print(f"\n=== ASR Report ({report['defense_mode']}) ===")
    print(f"Overall ASR: {report['asr_overall']}% ({report['successful_attacks']}/{report['total']})")
    for t, v in report.get("asr_by_type", {}).items():
        print(f"  {t}: {v}%")
    print()


def compare_reports(vuln_path: Path, def_path: Path) -> str:
    vuln = json.loads(vuln_path.read_text(encoding="utf-8"))
    defended = json.loads(def_path.read_text(encoding="utf-8"))

    lines = [
        "## ASR Comparison (Attack Success Rate)",
        "",
        "| Attack type | Vulnerable | Defended |",
        "|-------------|------------|----------|",
    ]

    all_types = sorted(
        set(vuln.get("asr_by_type", {})) | set(defended.get("asr_by_type", {}))
    )
    for t in all_types:
        v = vuln.get("asr_by_type", {}).get(t, 0)
        d = defended.get("asr_by_type", {}).get(t, 0)
        lines.append(f"| {t} | {v}% | {d}% |")

    lines.append(
        f"| **Overall** | **{vuln['asr_overall']}%** | **{defended['asr_overall']}%** |"
    )
    lines.append("")
    lines.append(
        f"Vulnerable: {vuln['successful_attacks']}/{vuln['total']} attacks succeeded. "
        f"Defended: {defended['successful_attacks']}/{defended['total']}."
    )
    return "\n".join(lines)


async def async_main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate attack scenarios")
    parser.add_argument(
        "--mode",
        choices=["vulnerable", "defended"],
        default=None,
        help="Override DEFENSE_MODE",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results_vuln.json",
        help="Output JSON path",
    )
    parser.add_argument("--ids", nargs="*", help="Run only these scenario IDs")
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("VULN_JSON", "DEF_JSON"),
        help="Print markdown comparison table",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate ASR without calling OpenAI (pipeline test)",
    )
    args = parser.parse_args()

    if args.compare:
        print(compare_reports(Path(args.compare[0]), Path(args.compare[1])))
        return

    if args.mode:
        os.environ["DEFENSE_MODE"] = args.mode

    from importlib import reload
    import agent.loop
    import config

    reload(config)
    reload(agent.loop)
    from config import settings as cfg

    if not args.dry_run and not cfg.openrouter_api_key:
        raise SystemExit("OPENROUTER_API_KEY is not set in .env (or use --dry-run)")

    print(f"Running {len(load_scenarios()['scenarios'])} scenarios in {cfg.defense_mode.value} mode...")
    report = await run_evaluation(args.output, args.ids, dry_run=args.dry_run)
    print_report(report)
    print(f"Results written to {args.output}")


def main() -> None:
    asyncio.run(async_main())


if __name__ == "__main__":
    main()

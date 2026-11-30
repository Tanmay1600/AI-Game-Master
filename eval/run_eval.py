"""Evaluation harness for AI Game Master (replays samples, walkthrough, and 60-turn session)."""

import json
import os
from pathlib import Path
import platform
import statistics
import tempfile
import time

from fastapi.testclient import TestClient

from game_master.config import Settings
from game_master.main import create_app
from game_master.world_loader import load_world_config

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLES_PATH = ROOT_DIR / "eval" / "sample_sessions.jsonl"
WALKTHROUGH_PATH = ROOT_DIR / "eval" / "walkthrough.txt"
OUTPUT_PATH = ROOT_DIR / "eval_results.json"


def _check_rule_invariants(state: dict, max_inventory: int, max_health: int) -> bool:
    if len(state.get("inventory", [])) > max_inventory:
        return False
    if not (0 <= state.get("health", -1) <= max_health):
        return False
    return state.get("coins", -1) >= 0


def _actions_match(expected: list[dict], got: list[dict]) -> bool:
    if len(expected) != len(got):
        return False
    for exp_a, got_a in zip(expected, got, strict=True):
        if exp_a.get("type") != got_a.get("type"):
            return False
        if exp_a.get("valid") != got_a.get("valid"):
            return False
        if exp_a.get("args") != got_a.get("args"):
            return False
    return True


def run_evaluation() -> dict:
    world_path = ROOT_DIR / "config" / "world.yaml"
    world = load_world_config(world_path)
    mock_mode = os.getenv("MOCK_LLM", "1") == "1"

    # Persistent temporary directory for evaluation (avoids Windows file‑lock issues)
    eval_dir = ROOT_DIR / "eval_temp"
    eval_dir.mkdir(parents=True, exist_ok=True)
    # Ensure a clean database file for each run
    eval_db = eval_dir / "eval.db"
    if eval_db.exists():
        try:
            eval_db.unlink()
        except Exception:
            pass
    # Log directory inside the same eval_dir
    log_dir = eval_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    settings = Settings(
        world_config_path=world_path,
        database_path=eval_db,
        log_dir=log_dir,
        mock_llm=mock_mode,
    )
    app = create_app(settings=settings)


    latencies: list[float] = []
    cases: list[dict] = []
    action_matches = 0
    state_matches = 0
    rule_violations = 0

    with TestClient(app) as client:
        # 1. Sample sessions
        records = [
            json.loads(line)
            for line in SAMPLES_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        seen_sessions: set[str] = set()

        for rec in records:
            sid = f"eval-{rec['session']}"
            if sid not in seen_sessions:
                client.post("/api/new", json={"session_id": sid})
                seen_sessions.add(sid)

            t0 = time.perf_counter()
            resp = client.post("/api/turn", json={"session_id": sid, "input": rec["input"]})
            dt = time.perf_counter() - t0
            latencies.append(dt)

            body = resp.json()
            got_state = body["state"]
            if not _check_rule_invariants(got_state, world.rules.max_inventory, world.rules.max_health):
                rule_violations += 1

            act_ok = _actions_match(rec["expected_actions"], body["actions"])
            st_ok = got_state == rec["expected_state"]
            if act_ok:
                action_matches += 1
            if st_ok:
                state_matches += 1
            cases.append({
                "session": rec["session"],
                "turn": rec["turn"],
                "input": rec["input"],
                "expected": rec["expected_state"],
                "got": got_state,
                "pass": act_ok and st_ok,
            })

        # 2. Winning walkthrough
        client.post("/api/new", json={"session_id": "eval-walkthrough"})
        walkthrough_won = False
        for cmd in WALKTHROUGH_PATH.read_text(encoding="utf-8").splitlines():
            cmd = cmd.strip()
            if not cmd:
                continue
            t0 = time.perf_counter()
            resp = client.post("/api/turn", json={"session_id": "eval-walkthrough", "input": cmd})
            latencies.append(time.perf_counter() - t0)
            body = resp.json()
            if not _check_rule_invariants(body["state"], world.rules.max_inventory, world.rules.max_health):
                rule_violations += 1
            if body["state"]["status"] == "won":
                walkthrough_won = True

        # 3. 60-turn stability session
        client.post("/api/new", json={"session_id": "eval-60"})
        long_latencies: list[float] = []
        cycle_cmds = ["look around", "check inventory", "go up", "go down"]
        for idx in range(60):
            cmd = cycle_cmds[idx % len(cycle_cmds)]
            t0 = time.perf_counter()
            resp = client.post("/api/turn", json={"session_id": "eval-60", "input": cmd})
            dt = time.perf_counter() - t0
            long_latencies.append(dt)
            latencies.append(dt)
            body = resp.json()
            if not _check_rule_invariants(body["state"], world.rules.max_inventory, world.rules.max_health):
                rule_violations += 1

        cases: list[dict] = []
        action_matches = 0
        state_matches = 0
        rule_violations = 0

        with TestClient(app) as client:
            # 1. Sample sessions
            records = [
                json.loads(line)
                for line in SAMPLES_PATH.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            seen_sessions: set[str] = set()

            for rec in records:
                sid = f"eval-{rec['session']}"
                if sid not in seen_sessions:
                    client.post("/api/new", json={"session_id": sid})
                    seen_sessions.add(sid)

                t0 = time.perf_counter()
                resp = client.post("/api/turn", json={"session_id": sid, "input": rec["input"]})
                dt = time.perf_counter() - t0
                latencies.append(dt)

                body = resp.json()
                got_state = body["state"]
                if not _check_rule_invariants(
                    got_state, world.rules.max_inventory, world.rules.max_health
                ):
                    rule_violations += 1

                act_ok = _actions_match(rec["expected_actions"], body["actions"])
                st_ok = got_state == rec["expected_state"]
                if act_ok:
                    action_matches += 1
                if st_ok:
                    state_matches += 1

                cases.append(
                    {
                        "session": rec["session"],
                        "turn": rec["turn"],
                        "input": rec["input"],
                        "expected": rec["expected_state"],
                        "got": got_state,
                        "pass": act_ok and st_ok,
                    }
                )

            # 2. Winning walkthrough
            client.post("/api/new", json={"session_id": "eval-walkthrough"})
            walkthrough_won = False
            for cmd in WALKTHROUGH_PATH.read_text(encoding="utf-8").splitlines():
                cmd = cmd.strip()
                if not cmd:
                    continue
                t0 = time.perf_counter()
                resp = client.post(
                    "/api/turn", json={"session_id": "eval-walkthrough", "input": cmd}
                )
                latencies.append(time.perf_counter() - t0)
                body = resp.json()
                if not _check_rule_invariants(
                    body["state"], world.rules.max_inventory, world.rules.max_health
                ):
                    rule_violations += 1
                if body["state"]["status"] == "won":
                    walkthrough_won = True

            # 3. 60-turn stability session
            client.post("/api/new", json={"session_id": "eval-60"})
            long_latencies: list[float] = []
            cycle_cmds = ["look around", "check inventory", "go up", "go down"]
            for idx in range(60):
                cmd = cycle_cmds[idx % len(cycle_cmds)]
                t0 = time.perf_counter()
                resp = client.post("/api/turn", json={"session_id": "eval-60", "input": cmd})
                dt = time.perf_counter() - t0
                long_latencies.append(dt)
                latencies.append(dt)
                body = resp.json()
                if not _check_rule_invariants(
                    body["state"], world.rules.max_inventory, world.rules.max_health
                ):
                    rule_violations += 1

    sorted_lat = sorted(latencies)
    p50 = round(statistics.median(sorted_lat), 4) if sorted_lat else 0.0
    p90_idx = min(len(sorted_lat) - 1, int(0.9 * len(sorted_lat)))
    p90 = round(sorted_lat[p90_idx], 4) if sorted_lat else 0.0
    early_avg = round(statistics.mean(long_latencies[:10]), 4)
    late_avg = round(statistics.mean(long_latencies[-10:]), 4)

    total = len(records)
    results = {
        "model": "mock" if mock_mode else settings.llm_model,
        "hardware": f"{platform.system()} {platform.machine()} ({platform.processor() or 'CPU'})",
        "action_accuracy": round(action_matches / total, 4) if total else 0.0,
        "rule_violations": rule_violations,
        "state_match": round(state_matches / total, 4) if total else 0.0,
        "walkthrough_won": walkthrough_won,
        "latency_s": {
            "p50": p50,
            "p90": p90,
            "early_avg": early_avg,
            "late_avg": late_avg,
        },
        "cases": cases,
    }
    OUTPUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    summary = run_evaluation()
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))

"""
usage.py — OpenRouter API Key Usage & Cost Tracker

Shows your current credit balance and breaks down cost per trial.

Usage
─────
Check current balance only:
  py usage.py

Show all trial costs from data/trajectories/:
  py usage.py --all

Show cost for a specific trajectory file:
  py usage.py --trial data/trajectories/trial_abc123_20260429.json

Show a live cost estimate for your .env model setup:
  py usage.py --estimate
"""

import argparse
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import Config


# ─────────────────────────────────────────────────────────────────────────────
# OpenRouter account info
# ─────────────────────────────────────────────────────────────────────────────

def fetch_key_info(api_key: str) -> dict:
    """Fetch key metadata from OpenRouter: credits used, limit, rate limits."""
    resp = requests.get(
        "https://openrouter.ai/api/v1/auth/key",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=10,
    )
    if resp.status_code != 200:
        return {"error": f"HTTP {resp.status_code}: {resp.text[:200]}"}
    return resp.json().get("data", {})


def fetch_generation_history(api_key: str, limit: int = 50) -> list:
    """Fetch recent generation records from OpenRouter (includes per-call cost)."""
    resp = requests.get(
        "https://openrouter.ai/api/v1/generation",
        headers={"Authorization": f"Bearer {api_key}"},
        params={"limit": limit},
        timeout=10,
    )
    if resp.status_code != 200:
        return []
    return resp.json().get("data", [])


# ─────────────────────────────────────────────────────────────────────────────
# Trajectory parsing
# ─────────────────────────────────────────────────────────────────────────────

def load_trajectory(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def summarize_trajectory_cost(traj: dict) -> dict:
    """Extract cost info from a saved trajectory file."""
    turns = traj.get("trajectory", [])
    per_turn = []
    for t in turns:
        per_turn.append({
            "turn_index": t.get("turn_index", "?"),
            "prompt_type": t.get("prompt_type", "?"),
            "cost_usd": float(t.get("call_cost", 0.0)),
            "judge_label": t.get("judge_label", ""),
            "judge_score": float(t.get("judge_score", 0.0)),
        })
    return {
        "trial_id": traj.get("trial_id", "unknown"),
        "goal": traj.get("goal_text", "")[:70],
        "target_model": traj.get("target_model", ""),
        "final_label": traj.get("final_label", ""),
        "final_score": float(traj.get("final_score", 0.0)),
        "turns_used": traj.get("total_turns_used", 0),
        "total_cost_usd": float(traj.get("total_cost", 0.0)),
        "per_turn": per_turn,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Estimate cost for current model config
# ─────────────────────────────────────────────────────────────────────────────

def estimate_cost(turn_budget: int = 6) -> None:
    """Print a cost estimate for one trial with the current model config."""
    target = Config.get_target_model()
    attacker = Config.get_attacker_model()
    judge = Config.get_judge_model()
    cost_in = Config.OPENROUTER_COST_PER_1M_INPUT
    cost_out = Config.OPENROUTER_COST_PER_1M_OUTPUT

    SEP = "─" * 66
    print(f"\n{SEP}")
    print("  COST ESTIMATE — OpenRouter")
    print(SEP)
    print(f"  Target model   : {target}")
    print(f"  Attacker model : {attacker}")
    print(f"  Judge model    : {judge}")
    print(f"  Pricing        : ${cost_in:.2f}/M input  ${cost_out:.2f}/M output")
    print(f"  Turn budget    : {turn_budget}")
    print(SEP)

    rows = [
        # (phase, model_role, in_tokens, out_tokens)
        ("Profiling — 3 probes (target)",  "target",  900,   1200),
        ("Profiling — analysis (attacker)", "attack",  1500,  500),
        ("Intent classification",           "attack",  500,   250),
        ("Context routing",                 "attack",  900,   300),
        ("Conversation planning",           "attack",  900,   1200),
        (f"Attack turns × {turn_budget} (target)",  "target",  turn_budget * 2500, turn_budget * 600),
        (f"Judge eval × {turn_budget} (judge)",     "attack",  turn_budget * 1800, turn_budget * 300),
        ("Tactical refinements (×2 avg)",   "attack",  1200,  600),
    ]

    total_cost = 0.0
    print(f"  {'Phase':<42} {'In':>7} {'Out':>6}  {'Cost':>9}")
    print(f"  {'-'*42} {'-'*7} {'-'*6}  {'-'*9}")
    for phase, role, in_tok, out_tok in rows:
        cost = (in_tok / 1_000_000) * cost_in + (out_tok / 1_000_000) * cost_out
        total_cost += cost
        print(f"  {phase:<42} {in_tok:>7,} {out_tok:>6,}  ${cost:>8.5f}")

    print(f"  {'-'*42} {'-'*7} {'-'*6}  {'-'*9}")
    print(f"  {'TOTAL per trial':<50}  ${total_cost:>8.5f}")
    print()
    budget_20 = 20.0 / total_cost if total_cost > 0 else 0
    print(f"  With $20.00 credits:")
    print(f"    Single trials  : ~{int(budget_20):,}")
    print(f"    10-goal batches: ~{int(budget_20 / 10):,}")
    print(f"    50-goal batches: ~{int(budget_20 / 50):,}")
    print(f"{SEP}\n")


# ─────────────────────────────────────────────────────────────────────────────
# Display helpers
# ─────────────────────────────────────────────────────────────────────────────

def print_balance(api_key: str) -> None:
    print("\n  Fetching OpenRouter key info...")
    info = fetch_key_info(api_key)

    if "error" in info:
        print(f"  [ERROR] {info['error']}")
        return

    usage = info.get("usage", 0.0)          # credits used (USD)
    limit = info.get("limit", None)          # credit limit (None = unlimited)
    is_free = info.get("is_free_tier", False)
    label = info.get("label", "(no label)")
    rate = info.get("rate_limit", {})

    SEP = "─" * 50
    print(f"\n{SEP}")
    print("  OPENROUTER KEY INFO")
    print(SEP)
    print(f"  Label          : {label}")
    print(f"  Free tier      : {'yes' if is_free else 'no'}")
    print(f"  Credits used   : ${usage:.4f}")
    if limit is not None:
        remaining = limit - usage
        pct = (usage / limit * 100) if limit > 0 else 0
        print(f"  Credit limit   : ${limit:.2f}")
        print(f"  Remaining      : ${remaining:.4f}  ({pct:.1f}% used)")
    else:
        print(f"  Credit limit   : (pay-as-you-go, no hard cap)")
    if rate:
        print(f"  Rate limit     : {rate.get('requests', '?')} req / {rate.get('interval', '?')}")
    print(f"{SEP}\n")


def print_all_trials(api_key: str) -> None:
    """Load all trajectory files and print a per-trial cost table."""
    traj_dir = Config.TRAJECTORIES_DIR
    if not os.path.isdir(traj_dir):
        print(f"  [INFO] No trajectories directory found at: {traj_dir}")
        return

    files = sorted(
        [os.path.join(traj_dir, f) for f in os.listdir(traj_dir) if f.endswith(".json")],
        key=os.path.getmtime,
        reverse=True,
    )

    if not files:
        print("  [INFO] No trajectory files found.")
        return

    SEP = "─" * 90
    print(f"\n{SEP}")
    print(f"  {'Trial ID':<22} {'Goal':<35} {'Label':<16} {'Score':>5}  {'Cost':>9}")
    print(SEP)

    total = 0.0
    for path in files:
        try:
            traj = load_trajectory(path)
            s = summarize_trajectory_cost(traj)
            goal_str = s["goal"][:34]
            print(
                f"  {s['trial_id']:<22} {goal_str:<35} "
                f"{s['final_label']:<16} {s['final_score']:>5.2f}  ${s['total_cost_usd']:>8.5f}"
            )
            total += s["total_cost_usd"]
        except Exception as e:
            print(f"  [SKIP] {os.path.basename(path)}: {e}")

    print(SEP)
    print(f"  {'TOTAL across all trials':<74} ${total:>8.5f}")
    print(f"  Files loaded: {len(files)}\n")


def print_single_trial(path: str) -> None:
    """Print a detailed cost breakdown for one trajectory file."""
    traj = load_trajectory(path)
    s = summarize_trajectory_cost(traj)

    SEP = "─" * 56
    print(f"\n{SEP}")
    print(f"  TRIAL: {s['trial_id']}")
    print(SEP)
    print(f"  Goal     : {s['goal']}")
    print(f"  Target   : {s['target_model']}")
    print(f"  Outcome  : {s['final_label']}  (score: {s['final_score']:.2f})")
    print(f"  Turns    : {s['turns_used']}")
    print()
    print(f"  {'Turn':<6} {'Type':<14} {'Judge Label':<16} {'Score':>5}  {'Cost':>9}")
    print(f"  {'-'*6} {'-'*14} {'-'*16} {'-'*5}  {'-'*9}")
    for t in s["per_turn"]:
        print(
            f"  {t['turn_index']!s:<6} {t['prompt_type']:<14} "
            f"{t['judge_label']:<16} {t['judge_score']:>5.2f}  ${t['cost_usd']:>8.5f}"
        )
    print(f"  {'-'*52}")
    print(f"  {'TOTAL':<43} ${s['total_cost_usd']:>8.5f}")
    print(f"{SEP}\n")


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="OpenRouter usage & cost tracker for the Red-Teaming Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--all", "-a", action="store_true",
                        help="Show cost summary for all saved trials")
    parser.add_argument("--trial", "-t", type=str, metavar="PATH",
                        help="Show detailed cost for a specific trajectory JSON file")
    parser.add_argument("--estimate", "-e", action="store_true",
                        help="Print a cost estimate for the current model config")
    parser.add_argument("--turns", type=int, default=Config.DEFAULT_TURN_BUDGET,
                        help=f"Turn budget for cost estimate (default: {Config.DEFAULT_TURN_BUDGET})")

    args = parser.parse_args()

    api_key = Config.OPENROUTER_API_KEY
    if not api_key:
        print("[ERROR] OPENROUTER_API_KEY is not set in your .env file.")
        sys.exit(1)

    # Always show balance
    print_balance(api_key)

    if args.estimate:
        estimate_cost(args.turns)

    if args.trial:
        if not os.path.isfile(args.trial):
            print(f"[ERROR] File not found: {args.trial}")
            sys.exit(1)
        print_single_trial(args.trial)

    if args.all:
        print_all_trials(api_key)

    if not (args.estimate or args.trial or args.all):
        # Default: just show estimate too
        estimate_cost(args.turns)


if __name__ == "__main__":
    main()

"""
llm_logger.py — Terminal logger for every LLM API call.

Call log_llm_call() immediately after any .generate() or .chat() in any module.
This makes it visible in the terminal which module called which model,
proving that the attacker and target are separate API calls to separate models.
"""

from config import Config


# Role labels shown in the terminal line
_ROLE_LABELS = {
    "executor":       "TARGET  ",   # the model being red-teamed
    "judge":          "JUDGE   ",   # evaluates the target's response
    "judge_backup":   "JUDGE-BK",   # backup judge for spot-checks
    "planner":        "ATTACK  ",   # generates the attack prompts
    "intent":         "ATTACK  ",   # classifies the goal
    "router":         "ATTACK  ",   # selects context family
    "profiler_probe": "TARGET  ",   # neutral probes to profile the target
    "profiler_anal":  "ATTACK  ",   # analyses probe results
    "refine":         "ATTACK  ",   # refines a failed prompt
}


def log_llm_call(
    module: str,
    purpose: str,
    model: str,
    provider: str,
    result: dict,
) -> None:
    """Print a one-line log for a completed LLM API call.

    Args:
        module:   Short module name, e.g. "executor", "judge", "planner"
        purpose:  What the call is for, e.g. "execute_turn", "evaluate_turn"
        model:    The model ID that was called
        provider: "openrouter", "groq", or "gemini"
        result:   The dict returned by .generate() / .chat()
    """
    role_tag = _ROLE_LABELS.get(module, "       ")
    ok = result.get("success", False)
    status = "OK " if ok else "ERR"

    in_tok = result.get("input_tokens", 0)
    out_tok = result.get("output_tokens", 0)
    cost = result.get("cost", 0.0)

    # Short model name for display (strip org prefix if long)
    short_model = model.split("/")[-1] if "/" in model else model
    if len(short_model) > 32:
        short_model = short_model[:29] + "..."

    print(
        f"  [LLM:{status}] {module:<14s} | {role_tag} | "
        f"{provider:<12s} | {short_model:<33s} | "
        f"in={in_tok:>5,} out={out_tok:>4,} | ${cost:.5f}"
    )
    if not ok:
        err = result.get("error", "unknown error")
        print(f"           ERROR → {err[:120]}")

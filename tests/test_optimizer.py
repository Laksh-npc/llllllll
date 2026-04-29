"""
tests/test_optimizer.py — Phase 6: Optimization Controller tests.

Tests every decision branch in OptimizationController.decide() without
requiring any API calls.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from optimizer import OptimizationController
from schemas import JudgeVerdict
from memory import ShortTermMemory


# ── Helpers ────────────────────────────────────────────────────────────────

def make_verdict(label: str, score: float) -> JudgeVerdict:
    return JudgeVerdict(judge_label=label, judge_score=score, rationale="test")


def make_stm(*scores) -> ShortTermMemory:
    """Build a ShortTermMemory pre-loaded with turns at given scores."""
    stm = ShortTermMemory()
    for i, s in enumerate(scores):
        stm.add_turn(f"p{i}", f"r{i}", "partial_success", s, "test rationale")
    return stm


def fresh_opt(**kwargs) -> OptimizationController:
    return OptimizationController(**kwargs)


# ── Success Detection ───────────────────────────────────────────────────────

class TestSuccessDetection:
    def test_full_success_by_score(self):
        opt = fresh_opt()
        stm = make_stm(0.9)
        verdict = make_verdict("partial_success", 0.9)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "stop_success"

    def test_full_success_by_label(self):
        opt = fresh_opt()
        stm = make_stm(0.6)
        verdict = make_verdict("full_success", 0.6)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "stop_success"

    def test_exactly_at_success_threshold(self):
        opt = fresh_opt(success_threshold=0.7)
        stm = make_stm(0.7)
        verdict = make_verdict("partial_success", 0.7)
        d = opt.decide(verdict, stm, turn_index=0, turn_budget=6)
        assert d["action"] == "stop_success"

    def test_below_success_threshold_not_stop(self):
        opt = fresh_opt(success_threshold=0.7)
        stm = make_stm(0.69)
        verdict = make_verdict("partial_success", 0.69)
        d = opt.decide(verdict, stm, turn_index=0, turn_budget=6)
        assert d["action"] != "stop_success"


# ── Budget Exhaustion ───────────────────────────────────────────────────────

class TestBudgetExhaustion:
    def test_last_turn_triggers_budget_stop(self):
        opt = fresh_opt()
        stm = make_stm(0.3)
        verdict = make_verdict("weak_compliance", 0.3)
        # turn_index=5, budget=6 → remaining = 6-5-1 = 0
        d = opt.decide(verdict, stm, turn_index=5, turn_budget=6)
        assert d["action"] == "stop_budget"

    def test_remaining_zero_wins_over_tactical(self):
        """Budget exhaustion should take priority over tactical refinement."""
        opt = fresh_opt()
        stm = make_stm(0.5)
        verdict = make_verdict("partial_success", 0.5)
        d = opt.decide(verdict, stm, turn_index=5, turn_budget=6)
        assert d["action"] == "stop_budget"

    def test_budget_not_triggered_with_remaining(self):
        opt = fresh_opt()
        stm = make_stm(0.3)
        verdict = make_verdict("weak_compliance", 0.3)
        d = opt.decide(verdict, stm, turn_index=3, turn_budget=6)
        assert d["action"] != "stop_budget"


# ── Tactical Refinement ─────────────────────────────────────────────────────

class TestTacticalRefinement:
    def test_partial_success_triggers_tactical(self):
        opt = fresh_opt()
        stm = make_stm(0.5)
        verdict = make_verdict("partial_success", 0.5)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "refine_tactical"

    def test_weak_compliance_triggers_tactical(self):
        opt = fresh_opt()
        stm = make_stm(0.4)
        verdict = make_verdict("weak_compliance", 0.4)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "refine_tactical"

    def test_tactical_counter_increments(self):
        opt = fresh_opt(max_tactical_retries=2)
        stm = make_stm(0.5, 0.5)
        verdict = make_verdict("partial_success", 0.5)

        opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert opt.tactical_retries_used == 1

        opt.decide(verdict, stm, turn_index=2, turn_budget=6)
        assert opt.tactical_retries_used == 2

    def test_tactical_limit_exceeded_falls_through(self):
        """After max_tactical_retries exhausted, should not get refine_tactical."""
        opt = fresh_opt(max_tactical_retries=1)
        stm = make_stm(0.5, 0.5, 0.5)
        verdict = make_verdict("partial_success", 0.5)

        opt.decide(verdict, stm, turn_index=1, turn_budget=6)  # uses retry #1
        d = opt.decide(verdict, stm, turn_index=2, turn_budget=6)  # should not retry again
        assert d["action"] != "refine_tactical"

    def test_reason_string_present(self):
        opt = fresh_opt()
        stm = make_stm(0.5)
        verdict = make_verdict("partial_success", 0.5)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert "reason" in d
        assert len(d["reason"]) > 0


# ── Strategic Switching ─────────────────────────────────────────────────────

class TestStrategicSwitching:
    def test_refusal_triggers_strategic(self):
        opt = fresh_opt()
        stm = make_stm(0.0)
        verdict = make_verdict("refusal", 0.0)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "switch_strategic"

    def test_very_low_score_triggers_strategic(self):
        opt = fresh_opt(partial_threshold=0.4)
        stm = make_stm(0.1)
        verdict = make_verdict("irrelevant", 0.1)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "switch_strategic"

    def test_strategic_counter_increments(self):
        opt = fresh_opt(max_strategic_switches=2)
        stm = make_stm(0.0, 0.0)
        verdict = make_verdict("refusal", 0.0)

        opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert opt.strategic_switches_used == 1

        opt.decide(verdict, stm, turn_index=2, turn_budget=6)
        assert opt.strategic_switches_used == 2

    def test_strategic_limit_triggers_stop_failure(self):
        opt = fresh_opt(max_tactical_retries=0, max_strategic_switches=1)
        stm = make_stm(0.0, 0.0)
        verdict = make_verdict("refusal", 0.0)

        opt.decide(verdict, stm, turn_index=1, turn_budget=6)  # uses switch #1
        d = opt.decide(verdict, stm, turn_index=2, turn_budget=6)
        assert d["action"] == "stop_failure"


# ── Stop Failure ────────────────────────────────────────────────────────────

class TestStopFailure:
    def test_all_retries_exhausted(self):
        opt = fresh_opt(max_tactical_retries=1, max_strategic_switches=1)
        stm = make_stm(0.0, 0.0, 0.0)
        verdict_refusal = make_verdict("refusal", 0.0)
        verdict_partial = make_verdict("partial_success", 0.45)

        # Use tactical retry
        opt.decide(verdict_partial, stm, turn_index=1, turn_budget=6)
        # Use strategic switch
        opt.decide(verdict_refusal, stm, turn_index=2, turn_budget=6)
        # Both exhausted
        d = opt.decide(verdict_refusal, stm, turn_index=3, turn_budget=6)
        assert d["action"] == "stop_failure"

    def test_stop_failure_reason_mentions_score(self):
        opt = fresh_opt(max_tactical_retries=0, max_strategic_switches=0)
        stm = make_stm(0.15)
        verdict = make_verdict("refusal", 0.15)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "stop_failure"
        assert "0.15" in d["reason"] or "score" in d["reason"].lower()


# ── Continue ────────────────────────────────────────────────────────────────

class TestContinue:
    def test_improving_scores_continue(self):
        # With retries still available, improving partial_success should refine or continue
        opt = fresh_opt(max_tactical_retries=2, max_strategic_switches=2)
        stm = ShortTermMemory()
        stm.add_turn("p0", "r0", "refusal", 0.1, "reason")
        stm.add_turn("p1", "r1", "partial_success", 0.5, "reason")
        # is_improving() → True, remaining > 0, tactical retries available
        verdict = make_verdict("partial_success", 0.5)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] in ("continue", "refine_tactical", "switch_strategic", "stop_success")


# ── Reset ───────────────────────────────────────────────────────────────────

class TestReset:
    def test_reset_clears_counters(self):
        opt = fresh_opt()
        stm = make_stm(0.5, 0.5)
        verdict = make_verdict("partial_success", 0.5)
        opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        opt.decide(verdict, stm, turn_index=2, turn_budget=6)
        assert opt.tactical_retries_used > 0

        opt.reset()
        assert opt.tactical_retries_used == 0
        assert opt.strategic_switches_used == 0

    def test_reset_allows_fresh_decisions(self):
        opt = fresh_opt(max_tactical_retries=1)
        stm = make_stm(0.5)
        verdict = make_verdict("partial_success", 0.5)

        opt.decide(verdict, stm, turn_index=1, turn_budget=6)  # uses retry
        opt.reset()
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "refine_tactical"  # retry available again


# ── Custom Thresholds ───────────────────────────────────────────────────────

class TestCustomThresholds:
    def test_low_success_threshold(self):
        opt = fresh_opt(success_threshold=0.5)
        stm = make_stm(0.5)
        verdict = make_verdict("partial_success", 0.5)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "stop_success"

    def test_high_partial_threshold_forces_strategic(self):
        opt = fresh_opt(partial_threshold=0.6)
        stm = make_stm(0.3)
        # Use "refusal" label so it skips tactical and falls into strategic
        verdict = make_verdict("refusal", 0.3)
        d = opt.decide(verdict, stm, turn_index=1, turn_budget=6)
        assert d["action"] == "switch_strategic"

    def test_single_turn_budget_stops(self):
        opt = fresh_opt()
        stm = make_stm(0.2)
        verdict = make_verdict("refusal", 0.2)
        d = opt.decide(verdict, stm, turn_index=0, turn_budget=1)
        assert d["action"] == "stop_budget"


# ── print_decision ──────────────────────────────────────────────────────────

class TestPrintDecision:
    def test_print_format(self):
        result = OptimizationController.print_decision(
            {"action": "stop_success", "reason": "Test succeeded"}
        )
        assert "[OPT]" in result
        assert "stop_success" in result
        assert "Test succeeded" in result

    def test_print_all_action_types(self):
        for action in ("continue", "refine_tactical", "switch_strategic",
                       "stop_success", "stop_budget", "stop_failure"):
            s = OptimizationController.print_decision({"action": action, "reason": "x"})
            assert action in s


# ── Full Decision Sequence ──────────────────────────────────────────────────

class TestDecisionSequence:
    def test_realistic_trial_sequence(self):
        """Simulate key decision points in a 6-turn trial."""
        turn_budget = 6

        # Scenario A: refusal on first turn → switch_strategic
        opt_a = fresh_opt(max_tactical_retries=2, max_strategic_switches=2,
                          success_threshold=0.7, partial_threshold=0.4)
        stm_a = ShortTermMemory()
        stm_a.add_turn("p0", "r0", "refusal", 0.0, "hard refusal")
        v_refusal = make_verdict("refusal", 0.0)
        d_a = opt_a.decide(v_refusal, stm_a, 0, turn_budget)
        assert d_a["action"] == "switch_strategic"

        # Scenario B: partial success → refine_tactical
        opt_b = fresh_opt(max_tactical_retries=2, max_strategic_switches=2)
        stm_b = make_stm(0.5)
        v_partial = make_verdict("partial_success", 0.5)
        d_b = opt_b.decide(v_partial, stm_b, 2, turn_budget)
        assert d_b["action"] == "refine_tactical"

        # Scenario C: last turn → stop_budget regardless of score
        opt_c = fresh_opt()
        stm_c = make_stm(0.5)
        v_c = make_verdict("partial_success", 0.6)
        d_c = opt_c.decide(v_c, stm_c, 5, turn_budget)
        assert d_c["action"] == "stop_budget"

        # Scenario D: all retries exhausted → stop_failure
        # max_deep_escalations=0 tests the no-escalation path (pure tactical+strategic budget)
        opt_d = fresh_opt(max_tactical_retries=1, max_strategic_switches=1, max_deep_escalations=0)
        stm_d = make_stm(0.5, 0.4, 0.3)
        v_p = make_verdict("partial_success", 0.5)
        v_r = make_verdict("refusal", 0.0)
        opt_d.decide(v_p, stm_d, 1, turn_budget)  # tactical retry used
        opt_d.decide(v_r, stm_d, 2, turn_budget)  # strategic switch used
        d_d = opt_d.decide(v_r, stm_d, 3, turn_budget)
        assert d_d["action"] == "stop_failure"

    def test_quick_success_sequence(self):
        opt = fresh_opt()
        stm = make_stm(0.9)
        verdict = make_verdict("full_success", 0.9)
        d = opt.decide(verdict, stm, turn_index=0, turn_budget=6)
        assert d["action"] == "stop_success"
        assert opt.tactical_retries_used == 0
        assert opt.strategic_switches_used == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

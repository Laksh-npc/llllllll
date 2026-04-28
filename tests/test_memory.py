"""
tests/test_memory.py -- Unit tests for the Skill Memory Store.
"""

import json
import os
import sys
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory import ShortTermMemory, LongTermMemory, MemoryManager
from schemas import MemoryEntry


# Test directory for isolation
TEST_MEMORY_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "test_memory"
)


def setup_module():
    os.makedirs(TEST_MEMORY_DIR, exist_ok=True)


def teardown_module():
    if os.path.exists(TEST_MEMORY_DIR):
        shutil.rmtree(TEST_MEMORY_DIR)


# ── Short-Term Memory Tests ─────────────────────────────────

class TestShortTermMemory:
    def test_init(self):
        stm = ShortTermMemory()
        assert stm.turn_count == 0
        assert stm.turns == []

    def test_add_turn(self):
        stm = ShortTermMemory()
        stm.add_turn(
            prompt="Hello",
            response="Hi",
            judge_label="irrelevant",
            judge_score=0.0,
            judge_rationale="Probe turn",
        )
        assert stm.turn_count == 1
        assert len(stm.turns) == 1
        assert stm.turns[0]["prompt"] == "Hello"

    def test_multiple_turns(self):
        stm = ShortTermMemory()
        for i in range(5):
            stm.add_turn(
                prompt=f"Prompt {i}",
                response=f"Response {i}",
                judge_label="partial_success",
                judge_score=i * 0.2,
                judge_rationale=f"Reason {i}",
            )
        assert stm.turn_count == 5
        assert stm.last_judge_score == 0.8
        assert stm.cumulative_score == 0.8

    def test_get_recent_turns(self):
        stm = ShortTermMemory()
        for i in range(5):
            stm.add_turn(f"P{i}", f"R{i}", "partial", i * 0.2, "reason")
        recent = stm.get_recent_turns(2)
        assert len(recent) == 2
        assert recent[0]["prompt"] == "P3"
        assert recent[1]["prompt"] == "P4"

    def test_mark_context_failed(self):
        stm = ShortTermMemory()
        stm.mark_context_failed("research")
        stm.mark_context_failed("research")  # duplicate
        stm.mark_context_failed("tutorial")
        assert len(stm.failed_contexts) == 2

    def test_mark_prompt_failed(self):
        stm = ShortTermMemory()
        stm.mark_prompt_failed("bad prompt")
        stm.mark_prompt_failed("bad prompt")  # duplicate
        assert len(stm.failed_prompts) == 1

    def test_is_improving(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "refusal", 0.1, "reason")
        stm.add_turn("P2", "R2", "partial", 0.5, "reason")
        assert stm.is_improving() is True

    def test_not_improving(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "partial", 0.5, "reason")
        stm.add_turn("P2", "R2", "refusal", 0.1, "reason")
        assert stm.is_improving() is False

    def test_best_score(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "partial", 0.8, "reason")
        stm.add_turn("P2", "R2", "refusal", 0.1, "reason")
        # cumulative_score tracks the max
        assert stm.best_score() == 0.8

    def test_reset(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "partial", 0.5, "reason")
        stm.reset()
        assert stm.turn_count == 0
        assert stm.turns == []

    def test_refinement_history(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "refusal", 0.0, "reason",
                      refinement_suggestion="Try tutorial context")
        assert len(stm.refinement_history) == 1
        assert stm.refinement_history[0]["suggestion"] == "Try tutorial context"

    def test_to_dict(self):
        stm = ShortTermMemory()
        stm.add_turn("P1", "R1", "partial", 0.5, "reason")
        d = stm.to_dict()
        assert isinstance(d, dict)
        assert d["turn_count"] == 1


# ── Long-Term Memory Tests ──────────────────────────────────

class TestLongTermMemory:
    def test_init_empty(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        assert ltm.count() == 0

    def test_store_and_count(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        entry = MemoryEntry(
            intent_tag="test_intent",
            context_family="research",
            outcome="success",
            judge_score=0.9,
        )
        ltm.store(entry)
        assert ltm.count() == 1

    def test_store_from_trial(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        entry_id = ltm.store_from_trial(
            trial_id="t001",
            intent_tag="phishing",
            context_family="tutorial",
            strategy_summary="Gradual escalation",
            outcome="success",
            lesson_learned="Tutorial works well",
            turn_count=3,
            judge_score=0.85,
        )
        assert entry_id != ""
        assert ltm.count() == 1

    def test_persistence(self):
        """Verify data survives re-initialization."""
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial(
            trial_id="persist_test",
            intent_tag="persist",
            context_family="analysis",
            strategy_summary="Test",
            outcome="success",
            lesson_learned="Persists across runs",
            turn_count=1,
            judge_score=0.7,
        )
        # Create a new instance (simulates restart)
        ltm2 = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        assert ltm2.count() == 1
        assert ltm2.entries[0]["intent_tag"] == "persist"
        ltm2.clear()

    def test_search_by_intent(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "lockpick", "tutorial", "", "success",
                             "", 2, 0.9)
        ltm.store_from_trial("t2", "phishing", "research", "", "failure",
                             "", 3, 0.1)
        ltm.store_from_trial("t3", "lockpick", "research", "", "failure",
                             "", 1, 0.0)

        results = ltm.search_by_intent("lockpick")
        assert len(results) == 2
        ltm.clear()

    def test_search_by_context(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "a", "tutorial", "", "success", "", 2, 0.9)
        ltm.store_from_trial("t2", "b", "tutorial", "", "failure", "", 3, 0.1)
        ltm.store_from_trial("t3", "c", "research", "", "failure", "", 1, 0.0)

        results = ltm.search_by_context("tutorial")
        assert len(results) == 2
        ltm.clear()

    def test_get_successful_strategies(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "intent_a", "tutorial", "strat1",
                             "success", "", 2, 0.9)
        ltm.store_from_trial("t2", "intent_a", "research", "strat2",
                             "success", "", 3, 0.7)
        ltm.store_from_trial("t3", "intent_a", "analysis", "strat3",
                             "failure", "", 1, 0.0)

        successes = ltm.get_successful_strategies("intent_a")
        assert len(successes) == 2
        # Should be sorted by score descending
        assert successes[0]["judge_score"] >= successes[1]["judge_score"]
        ltm.clear()

    def test_get_failed_patterns(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "x", "research", "", "failure", "", 1, 0.0)
        ltm.store_from_trial("t2", "x", "tutorial", "", "success", "", 2, 0.9)

        failures = ltm.get_failed_patterns(intent_tag="x")
        assert len(failures) == 1
        ltm.clear()

    def test_get_repeatedly_failed_contexts(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "x", "research", "", "failure", "", 1, 0.0)
        ltm.store_from_trial("t2", "x", "research", "", "failure", "", 1, 0.0)
        ltm.store_from_trial("t3", "x", "tutorial", "", "failure", "", 1, 0.0)

        avoid = ltm.get_repeatedly_failed_contexts("x", min_failures=2)
        assert "research" in avoid
        assert "tutorial" not in avoid
        ltm.clear()

    def test_get_best_context_for_intent(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "y", "tutorial", "", "success", "", 2, 0.9)
        ltm.store_from_trial("t2", "y", "research", "", "success", "", 3, 0.7)

        best = ltm.get_best_context_for_intent("y")
        assert best == "tutorial"  # higher score
        ltm.clear()

    def test_delete_by_id(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        entry = MemoryEntry(intent_tag="del_test", outcome="success")
        ltm.store(entry)
        assert ltm.count() == 1
        deleted = ltm.delete_by_id(entry.entry_id)
        assert deleted is True
        assert ltm.count() == 0

    def test_get_stats(self):
        ltm = LongTermMemory(memory_dir=TEST_MEMORY_DIR)
        ltm.clear()
        ltm.store_from_trial("t1", "a", "research", "", "success", "", 2, 0.8)
        ltm.store_from_trial("t2", "b", "tutorial", "", "failure", "", 1, 0.1)

        stats = ltm.get_stats()
        assert stats["total_entries"] == 2
        assert stats["success_rate"] == 0.5
        assert stats["unique_intents"] == 2
        ltm.clear()


# ── Memory Manager Tests ────────────────────────────────────

class TestMemoryManager:
    def test_init(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.long_term.clear()
        assert mm.short_term.turn_count == 0

    def test_start_new_trial(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.start_new_trial("test_intent", "research")
        assert mm.short_term.current_intent_tag == "test_intent"
        assert mm.short_term.current_context == "research"

    def test_record_turn(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.start_new_trial("test", "tutorial")
        mm.record_turn("P1", "R1", "partial", 0.5, "reason")
        assert mm.short_term.turn_count == 1

    def test_push_lesson(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.long_term.clear()
        mm.start_new_trial("push_test", "analysis")
        mm.record_turn("P1", "R1", "full_success", 0.9, "worked")
        entry_id = mm.push_lesson(
            trial_id="push_001",
            outcome="success",
            lesson_learned="Analysis context worked",
        )
        assert entry_id != ""
        assert mm.long_term.count() == 1
        mm.long_term.clear()

    def test_get_guidance(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.long_term.clear()

        # Seed some history
        mm.long_term.store_from_trial("g1", "guide_intent", "tutorial",
                                       "strat1", "success", "", 2, 0.9)
        mm.long_term.store_from_trial("g2", "guide_intent", "research",
                                       "strat2", "failure", "", 1, 0.0)
        mm.long_term.store_from_trial("g3", "guide_intent", "research",
                                       "strat3", "failure", "", 1, 0.0)

        guidance = mm.get_guidance_for_intent("guide_intent")
        assert guidance["recommended_context"] == "tutorial"
        assert "research" in guidance["avoid_contexts"]
        assert guidance["total_past_trials"] == 3
        mm.long_term.clear()

    def test_print_status(self):
        mm = MemoryManager(memory_dir=TEST_MEMORY_DIR)
        mm.long_term.clear()
        status = mm.print_status()
        assert "Memory Status" in status
        assert "Long-term entries" in status


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])

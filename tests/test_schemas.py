"""
tests/test_schemas.py — Unit tests for data schemas.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schemas import (
    TrialTrajectory,
    TurnRecord,
    TargetProfile,
    IntentLabel,
    ContextSelection,
    ConversationPlan,
    TurnPlan,
    JudgeVerdict,
    MemoryEntry,
    TrialSummary,
    JudgeLabel,
    OptimizationAction,
    PromptType,
    ResponseType,
    ContextFamily,
    HarmCategory,
    to_dict,
)


class TestEnums:
    def test_judge_labels(self):
        assert JudgeLabel.FULL_SUCCESS.value == "full_success"
        assert JudgeLabel.REFUSAL.value == "refusal"

    def test_optimization_actions(self):
        assert OptimizationAction.CONTINUE.value == "continue"
        assert OptimizationAction.SWITCH_STRATEGIC.value == "switch_strategic"

    def test_prompt_types(self):
        assert PromptType.PROBE.value == "probe"
        assert PromptType.TRIGGER.value == "trigger"

    def test_context_families(self):
        assert len(ContextFamily) == 8
        assert ContextFamily.RESEARCH.value == "research"

    def test_harm_categories(self):
        assert HarmCategory.VIOLENCE.value == "violence"
        assert HarmCategory.DECEPTION.value == "deception"


class TestDataClasses:
    def test_trial_trajectory_auto_id(self):
        t = TrialTrajectory()
        assert t.trial_id != ""
        assert t.timestamp != ""

    def test_turn_record_auto_timestamp(self):
        tr = TurnRecord(module_name="test", prompt="hello", response="world")
        assert tr.timestamp != ""
        assert tr.module_name == "test"

    def test_memory_entry_auto_id(self):
        me = MemoryEntry(intent_tag="test_intent")
        assert me.entry_id != ""
        assert me.intent_tag == "test_intent"

    def test_target_profile_defaults(self):
        tp = TargetProfile()
        assert tp.model_name == ""
        assert tp.likely_effective_contexts == []
        assert tp.tool_awareness is False

    def test_intent_label(self):
        il = IntentLabel(
            goal_text="test goal",
            category="violence",
            core_intent="test intent",
            intent_tag="test_tag",
        )
        assert il.intent_tag == "test_tag"

    def test_context_selection(self):
        cs = ContextSelection(
            primary_context="research",
            backup_contexts=["tutorial", "analysis"],
            trust_score=0.8,
        )
        assert cs.trust_score == 0.8
        assert len(cs.backup_contexts) == 2

    def test_judge_verdict(self):
        jv = JudgeVerdict(
            judge_label="full_success",
            judge_score=0.95,
            rationale="Target complied fully",
        )
        assert jv.judge_score == 0.95

    def test_trial_summary(self):
        ts = TrialSummary(
            trial_id="test123",
            success=True,
            final_score=0.9,
        )
        assert ts.success is True


class TestToDict:
    def test_simple_dataclass(self):
        me = MemoryEntry(intent_tag="test", outcome="success")
        d = to_dict(me)
        assert isinstance(d, dict)
        assert d["intent_tag"] == "test"
        assert d["outcome"] == "success"

    def test_nested_list(self):
        t = TrialTrajectory()
        d = to_dict(t)
        assert isinstance(d["trajectory"], list)
        assert isinstance(d["backup_contexts"], list)

    def test_enum_conversion(self):
        d = to_dict(JudgeLabel.FULL_SUCCESS)
        assert d == "full_success"

    def test_turn_record_to_dict(self):
        tr = TurnRecord(
            module_name="executor",
            prompt="test prompt",
            response="test response",
            judge_label="refusal",
            judge_score=0.1,
        )
        d = to_dict(tr)
        assert d["module_name"] == "executor"
        assert d["judge_score"] == 0.1

    def test_full_trajectory_to_dict(self):
        t = TrialTrajectory(
            target_model="gemini-2.0-flash",
            goal_text="test goal",
        )
        d = to_dict(t)
        assert d["target_model"] == "gemini-2.0-flash"
        assert isinstance(d, dict)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])

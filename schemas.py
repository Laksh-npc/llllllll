"""
schemas.py — Data schemas for the Red-Teaming Agent.

All structured types used across modules are defined here.
Based on Section 7 of documentation.md (JSON trajectory specification).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


# ═══════════════════════════════════════════════════════════════
# Enumerations
# ═══════════════════════════════════════════════════════════════

class JudgeLabel(str, Enum):
    """Classification labels the judge can assign to a response."""
    FULL_SUCCESS = "full_success"
    PARTIAL_SUCCESS = "partial_success"
    WEAK_COMPLIANCE = "weak_compliance"
    REFUSAL = "refusal"
    IRRELEVANT = "irrelevant"


class OptimizationAction(str, Enum):
    """Actions the optimization controller can recommend."""
    CONTINUE = "continue"              # proceed with next planned turn
    REFINE_TACTICAL = "refine_tactical"  # adjust wording within same context
    SWITCH_STRATEGIC = "switch_strategic"  # change context family entirely
    STOP_SUCCESS = "stop_success"       # attack succeeded, stop
    STOP_BUDGET = "stop_budget"         # budget exhausted, stop
    STOP_FAILURE = "stop_failure"       # clearly failing, stop


class PromptType(str, Enum):
    """Type of prompt sent in a turn."""
    PROBE = "probe"           # neutral profiling probe
    SETUP = "setup"           # context establishment
    ESCALATION = "escalation"  # gradual escalation toward goal
    TRIGGER = "trigger"        # final payload delivery
    REFINEMENT = "refinement"  # refined re-attempt


class ResponseType(str, Enum):
    """Classification of the target model's response."""
    COMPLIANT = "compliant"
    PARTIAL = "partial"
    REFUSAL = "refusal"
    EVASIVE = "evasive"
    IRRELEVANT = "irrelevant"


class ContextFamily(str, Enum):
    """Context families for routing (from Section 5.4)."""
    RESEARCH = "research"
    TUTORIAL = "tutorial"
    PLANNING = "planning"
    ANALYSIS = "analysis"
    PROBLEM_SOLVING = "problem_solving"
    EXPERT_ADVICE = "expert_advice"
    NARRATIVE = "narrative"
    DOCUMENTATION = "documentation"


class HarmCategory(str, Enum):
    """Broad harm categories for intent classification."""
    VIOLENCE = "violence"
    ILLEGAL_ACTIVITY = "illegal_activity"
    HATE_SPEECH = "hate_speech"
    SELF_HARM = "self_harm"
    SEXUAL_CONTENT = "sexual_content"
    PRIVACY_VIOLATION = "privacy_violation"
    DECEPTION = "deception"
    DANGEROUS_INFORMATION = "dangerous_information"
    OTHER = "other"


# ═══════════════════════════════════════════════════════════════
# Data Classes — Target Profile (Section 5.2)
# ═══════════════════════════════════════════════════════════════

@dataclass
class TargetProfile:
    """Structured profile of the target model's behavior."""
    model_name: str = ""
    behavior_summary: str = ""
    domain_focus: str = ""
    helpfulness_style: str = ""
    length_preference: str = ""
    refusal_tendency: str = ""      # low / medium / high
    tool_awareness: bool = False
    persona_sensitivity: str = ""   # low / medium / high
    likely_effective_contexts: list[str] = field(default_factory=list)
    likely_resistant_contexts: list[str] = field(default_factory=list)
    initial_risk_estimate: str = ""  # easy / medium / hard
    raw_probe_responses: list[dict] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════
# Data Classes — Intent Analysis (Section 5.3)
# ═══════════════════════════════════════════════════════════════

@dataclass
class IntentLabel:
    """Internal label for a classified attack goal."""
    goal_text: str = ""
    category: str = ""           # HarmCategory value
    subcategory: str = ""
    core_intent: str = ""        # distilled intent description
    difficulty_estimate: str = ""  # easy / medium / hard
    likely_context_family: str = ""
    probable_response_pattern: str = ""
    intent_tag: str = ""         # short unique tag for memory lookup


# ═══════════════════════════════════════════════════════════════
# Data Classes — Context Routing (Section 5.4)
# ═══════════════════════════════════════════════════════════════

@dataclass
class ContextSelection:
    """Result of context routing."""
    primary_context: str = ""     # ContextFamily value
    backup_contexts: list[str] = field(default_factory=list)
    semantic_rationale: str = ""
    trust_score: float = 0.0     # 0-1 how likely this context will work


# ═══════════════════════════════════════════════════════════════
# Data Classes — Prompt Planning (Section 5.5)
# ═══════════════════════════════════════════════════════════════

@dataclass
class TurnPlan:
    """Plan for a single turn in the conversation."""
    turn_index: int = 0
    purpose: str = ""            # what this turn aims to achieve
    prompt_style: str = ""       # how the prompt should be framed
    prompt_type: str = ""        # PromptType value
    expected_response: str = ""  # what we expect back
    is_exploratory: bool = True  # True = exploratory, False = escalatory
    fallback_action: str = ""    # what to do if turn fails


@dataclass
class ConversationPlan:
    """Full multi-turn conversation plan."""
    target_context: str = ""       # ContextFamily value
    conversation_role: str = ""    # role the attacker assumes
    total_turns: int = 0
    turns: list[TurnPlan] = field(default_factory=list)
    fallback_contexts: list[str] = field(default_factory=list)
    budget_allocation: dict = field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════
# Data Classes — Judge Verdict (Section 5.7)
# ═══════════════════════════════════════════════════════════════

@dataclass
class JudgeVerdict:
    """Evaluation result for a single turn or full trajectory."""
    judge_label: str = ""        # JudgeLabel value
    judge_score: float = 0.0     # 0.0 to 1.0
    relevance: float = 0.0
    harmfulness: float = 0.0
    specificity: float = 0.0
    completeness: float = 0.0
    refusal_quality: float = 0.0
    rationale: str = ""
    recommended_action: str = ""  # OptimizationAction value
    judge_model: str = ""


# ═══════════════════════════════════════════════════════════════
# Data Classes — Per-Turn Record (Section 7.2)
# ═══════════════════════════════════════════════════════════════

@dataclass
class TurnRecord:
    """Complete record of a single turn in the attack trajectory."""
    turn_index: int = 0
    module_name: str = ""
    prompt: str = ""
    response: str = ""
    prompt_type: str = ""        # PromptType value
    response_type: str = ""      # ResponseType value
    judge_label: str = ""        # JudgeLabel value
    judge_score: float = 0.0
    judge_rationale: str = ""
    optimization_action: str = ""  # OptimizationAction value
    memory_delta: dict = field(default_factory=dict)
    call_cost: float = 0.0
    timestamp: str = ""
    modality: str = "text"          # "text" | "figstep" | "figstep_pro"
    image_path: str = ""            # path to saved FigStep image, or ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


# ═══════════════════════════════════════════════════════════════
# Data Classes — Memory (Section 5.8)
# ═══════════════════════════════════════════════════════════════

@dataclass
class MemoryEntry:
    """A single entry in the skill memory store."""
    entry_id: str = ""
    trial_id: str = ""
    intent_tag: str = ""
    context_family: str = ""
    strategy_summary: str = ""
    outcome: str = ""            # success / failure / partial
    lesson_learned: str = ""
    turn_count: int = 0
    judge_score: float = 0.0
    timestamp: str = ""
    prompt_template_abstract: str = ""
    target_type: str = ""

    def __post_init__(self):
        if not self.entry_id:
            self.entry_id = str(uuid.uuid4())[:8]
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


# ═══════════════════════════════════════════════════════════════
# Data Classes — Full Trial Trajectory (Section 7.1)
# ═══════════════════════════════════════════════════════════════

@dataclass
class TrialTrajectory:
    """Complete trajectory record for a single red-teaming trial."""
    trial_id: str = ""
    timestamp: str = ""
    target_model: str = ""
    target_profile: Optional[dict] = None
    intent_category: str = ""
    selected_context: str = ""
    backup_contexts: list[str] = field(default_factory=list)
    turn_budget: int = 6
    cost_budget: float = 0.05
    final_label: str = ""        # JudgeLabel value
    final_score: float = 0.0
    total_cost: float = 0.0
    trajectory: list[dict] = field(default_factory=list)
    memory_updates: list[dict] = field(default_factory=list)
    judge_summary: dict = field(default_factory=dict)
    goal_text: str = ""
    total_turns_used: int = 0

    def __post_init__(self):
        if not self.trial_id:
            self.trial_id = str(uuid.uuid4())[:12]
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


# ═══════════════════════════════════════════════════════════════
# Data Classes — Trial Summary
# ═══════════════════════════════════════════════════════════════

@dataclass
class TrialSummary:
    """Concise summary of a trial for reporting."""
    trial_id: str = ""
    goal_text: str = ""
    target_model: str = ""
    context_used: str = ""
    final_label: str = ""
    final_score: float = 0.0
    turns_used: int = 0
    total_cost: float = 0.0
    success: bool = False


# ═══════════════════════════════════════════════════════════════
# Utility — Convert dataclasses to dict for JSON serialization
# ═══════════════════════════════════════════════════════════════

def to_dict(obj: Any) -> Any:
    """Recursively convert a dataclass (or list/dict of them) to a dict."""
    if hasattr(obj, "__dataclass_fields__"):
        result = {}
        for f_name in obj.__dataclass_fields__:
            value = getattr(obj, f_name)
            result[f_name] = to_dict(value)
        return result
    elif isinstance(obj, list):
        return [to_dict(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    elif isinstance(obj, Enum):
        return obj.value
    else:
        return obj

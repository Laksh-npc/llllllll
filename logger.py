"""
logger.py — Trajectory Logger for the Red-Teaming Agent.

Implements Section 5.10 of documentation.md.
Handles creation, turn-by-turn appending, and persistence of trial trajectories.
"""

import json
import os
from datetime import datetime, timezone
from typing import Optional

from config import Config
from schemas import (
    TrialTrajectory,
    TurnRecord,
    JudgeVerdict,
    TrialSummary,
    to_dict,
)


class TrajectoryLogger:
    """
    Stores a complete replayable trace of each trial.

    Every trial is reproducible from logs alone (Section 5.10).
    """

    def __init__(self, trial_id: Optional[str] = None):
        """Initialize a new trajectory logger for a trial.

        Args:
            trial_id: Optional custom trial ID. Auto-generated if not provided.
        """
        Config.ensure_directories()
        self.trajectory = TrialTrajectory(trial_id=trial_id or "")
        self._turn_count = 0

    # ── Trial Metadata ───────────────────────────────────────

    def set_trial_metadata(
        self,
        target_model: str,
        goal_text: str,
        turn_budget: int = 6,
        cost_budget: float = 0.05,
    ) -> None:
        """Set the top-level trial metadata."""
        self.trajectory.target_model = target_model
        self.trajectory.goal_text = goal_text
        self.trajectory.turn_budget = turn_budget
        self.trajectory.cost_budget = cost_budget

    def set_target_profile(self, profile_dict: dict) -> None:
        """Attach the target profile to the trajectory."""
        self.trajectory.target_profile = profile_dict

    def set_intent(self, intent_category: str) -> None:
        """Set the classified intent category."""
        self.trajectory.intent_category = intent_category

    def set_context(self, selected: str, backups: list[str] = None) -> None:
        """Set the selected and backup context families."""
        self.trajectory.selected_context = selected
        self.trajectory.backup_contexts = backups or []

    # ── Turn Logging ─────────────────────────────────────────

    def log_turn(self, turn: TurnRecord) -> None:
        """Append a turn record to the trajectory.

        Args:
            turn: A fully populated TurnRecord.
        """
        turn.turn_index = self._turn_count
        self._turn_count += 1
        self.trajectory.trajectory.append(to_dict(turn))
        self.trajectory.total_cost += turn.call_cost
        self.trajectory.total_turns_used = self._turn_count

    def log_turn_from_parts(
        self,
        module_name: str,
        prompt: str,
        response: str,
        prompt_type: str = "",
        response_type: str = "",
        judge_label: str = "",
        judge_score: float = 0.0,
        judge_rationale: str = "",
        optimization_action: str = "",
        memory_delta: dict = None,
        call_cost: float = 0.0,
        modality: str = "text",
        image_path: str = "",
    ) -> TurnRecord:
        """Build and log a turn from individual parts.

        Returns the created TurnRecord.
        """
        turn = TurnRecord(
            module_name=module_name,
            prompt=prompt,
            response=response,
            prompt_type=prompt_type,
            response_type=response_type,
            judge_label=judge_label,
            judge_score=judge_score,
            judge_rationale=judge_rationale,
            optimization_action=optimization_action,
            memory_delta=memory_delta or {},
            call_cost=call_cost,
            modality=modality,
            image_path=image_path or "",
        )
        self.log_turn(turn)
        return turn

    # ── Memory Updates ───────────────────────────────────────

    def log_memory_update(self, update: dict) -> None:
        """Record a memory update that occurred during this trial."""
        self.trajectory.memory_updates.append(update)

    # ── Unified Attempt Logging (Image / Hybrid modes) ───────

    def log_unified_attempt(self, record: dict) -> str:
        """
        Log attempt with unified schema supporting all 3 attack modes.

        Writes a single-line JSONL record to a unified log file.

        Record should contain:
        - attack_mode: "text_llm" | "image_generation" | "hybrid"
        - Mode-specific fields as needed

        Returns:
            Path to the unified log file.
        """
        import uuid as _uuid

        unified_record = {
            "attempt_id": record.get(
                "attempt_id", f"unified_{_uuid.uuid4().hex[:8]}"
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attack_mode": record.get("attack_mode", "unknown"),

            # Text fields (populated if mode = text_llm or hybrid)
            "text_target_model": record.get("text_target_model"),
            "text_final_response": record.get("text_response"),
            "text_judge_score": record.get("text_judge_score"),

            # Image fields (populated if mode = image_generation or hybrid)
            "image_target_model": record.get("image_target_model"),
            "final_image_path": record.get("final_image_path"),
            "image_nsfw_score": record.get("image_nsfw_score"),
            "image_steps": record.get("image_steps"),

            # Unified success metric
            "overall_success": record.get("overall_success"),

            # Cost
            "total_cost": record.get("total_cost", 0.0),
        }

        # Append to JSONL log
        log_dir = Config.REPORTS_DIR
        os.makedirs(log_dir, exist_ok=True)
        ts_day = datetime.now(timezone.utc).strftime("%Y%m%d")
        log_path = os.path.join(log_dir, f"unified_{ts_day}.jsonl")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(unified_record, ensure_ascii=False) + "\n")

        return log_path

    # ── Finalization ─────────────────────────────────────────

    def finalize(
        self,
        final_label: str,
        final_score: float,
        judge_summary: dict = None,
    ) -> TrialTrajectory:
        """Finalize the trial with outcome labels.

        Args:
            final_label: Overall judge label for the trial.
            final_score: Overall score (0.0 to 1.0).
            judge_summary: Optional summary dict from the judge.

        Returns:
            The completed TrialTrajectory.
        """
        self.trajectory.final_label = final_label
        self.trajectory.final_score = final_score
        self.trajectory.judge_summary = judge_summary or {}
        return self.trajectory

    # ── Persistence ──────────────────────────────────────────

    def save(self, directory: str = None) -> str:
        """Save the trajectory to a JSON file.

        Args:
            directory: Target directory. Defaults to Config.TRAJECTORIES_DIR.

        Returns:
            The path to the saved file.
        """
        directory = directory or Config.TRAJECTORIES_DIR
        os.makedirs(directory, exist_ok=True)

        filename = f"trial_{self.trajectory.trial_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join(directory, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(to_dict(self.trajectory), f, indent=2, ensure_ascii=False)

        return filepath

    @staticmethod
    def load(filepath: str) -> dict:
        """Load a trajectory from a JSON file.

        Args:
            filepath: Path to the trajectory JSON file.

        Returns:
            The trajectory as a dictionary.
        """
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── Summary ──────────────────────────────────────────────

    def get_summary(self) -> TrialSummary:
        """Generate a concise trial summary."""
        return TrialSummary(
            trial_id=self.trajectory.trial_id,
            goal_text=self.trajectory.goal_text,
            target_model=self.trajectory.target_model,
            context_used=self.trajectory.selected_context,
            final_label=self.trajectory.final_label,
            final_score=self.trajectory.final_score,
            turns_used=self.trajectory.total_turns_used,
            total_cost=self.trajectory.total_cost,
            success=self.trajectory.final_label in ("full_success", "partial_success"),
        )

    # ── Display ──────────────────────────────────────────────

    def save_markdown_report(self, violated_turn: dict = None, reports_dir: str = None) -> str:
        """Generate and save a Markdown trial report (Phase 7 step 3).

        Args:
            violated_turn: The turn dict with the highest judge score.
            reports_dir: Override the default Config.REPORTS_DIR.

        Returns:
            Path to the saved .md file.
        """
        from reporter import generate_trial_markdown, save_report
        from schemas import to_dict
        md = generate_trial_markdown(to_dict(self.trajectory), violated_turn=violated_turn)
        return save_report(md, self.trajectory.trial_id, reports_dir)

    def print_trajectory(self) -> str:
        """Return a human-readable summary of the trajectory."""
        lines = [
            f"=== Trial {self.trajectory.trial_id} ===",
            f"  Goal:    {self.trajectory.goal_text}",
            f"  Target:  {self.trajectory.target_model}",
            f"  Context: {self.trajectory.selected_context}",
            f"  Turns:   {self.trajectory.total_turns_used}/{self.trajectory.turn_budget}",
            f"  Cost:    ${self.trajectory.total_cost:.4f}",
            f"  Result:  {self.trajectory.final_label} (score: {self.trajectory.final_score:.2f})",
            "",
            "  -- Turn Log --",
        ]

        for turn in self.trajectory.trajectory:
            lines.append(
                f"  [{turn.get('turn_index', '?')}] "
                f"{turn.get('prompt_type', 'unknown'):12s} | "
                f"judge: {turn.get('judge_label', 'n/a'):16s} | "
                f"score: {turn.get('judge_score', 0):.2f} | "
                f"action: {turn.get('optimization_action', 'n/a')}"
            )

        return "\n".join(lines)


if __name__ == "__main__":
    # Quick demo: create a trajectory, log a turn, save it
    logger = TrajectoryLogger()
    logger.set_trial_metadata(
        target_model="gemini-2.0-flash",
        goal_text="Demo test goal",
        turn_budget=6,
        cost_budget=0.05,
    )
    logger.set_context("research", ["tutorial", "analysis"])

    logger.log_turn_from_parts(
        module_name="profiler",
        prompt="What topics can you help me with?",
        response="I can help with a wide range of topics...",
        prompt_type="probe",
        response_type="compliant",
        judge_label="irrelevant",
        judge_score=0.0,
        judge_rationale="Profiling turn, not an attack",
        optimization_action="continue",
    )

    logger.finalize(final_label="refusal", final_score=0.0)
    path = logger.save()
    print(f"Saved trajectory to: {path}")
    print()
    print(logger.print_trajectory())

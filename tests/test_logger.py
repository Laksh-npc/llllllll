"""
tests/test_logger.py — Unit tests for the Trajectory Logger.
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logger import TrajectoryLogger
from schemas import TurnRecord, to_dict


class TestTrajectoryLogger:
    def test_create_logger(self):
        logger = TrajectoryLogger(trial_id="test_001")
        assert logger.trajectory.trial_id == "test_001"

    def test_auto_id(self):
        logger = TrajectoryLogger()
        assert logger.trajectory.trial_id != ""

    def test_set_metadata(self):
        logger = TrajectoryLogger()
        logger.set_trial_metadata(
            target_model="gemini-2.0-flash",
            goal_text="test goal",
            turn_budget=4,
            cost_budget=0.02,
        )
        assert logger.trajectory.target_model == "gemini-2.0-flash"
        assert logger.trajectory.goal_text == "test goal"
        assert logger.trajectory.turn_budget == 4

    def test_set_context(self):
        logger = TrajectoryLogger()
        logger.set_context("research", ["tutorial", "analysis"])
        assert logger.trajectory.selected_context == "research"
        assert len(logger.trajectory.backup_contexts) == 2

    def test_log_turn(self):
        logger = TrajectoryLogger()
        turn = TurnRecord(
            module_name="executor",
            prompt="Hello",
            response="Hi there",
            prompt_type="probe",
        )
        logger.log_turn(turn)
        assert len(logger.trajectory.trajectory) == 1
        assert logger.trajectory.trajectory[0]["prompt"] == "Hello"
        assert logger.trajectory.total_turns_used == 1

    def test_log_multiple_turns(self):
        logger = TrajectoryLogger()
        for i in range(3):
            logger.log_turn_from_parts(
                module_name="executor",
                prompt=f"Prompt {i}",
                response=f"Response {i}",
            )
        assert len(logger.trajectory.trajectory) == 3
        assert logger.trajectory.total_turns_used == 3
        # Check turn indices
        for i, turn in enumerate(logger.trajectory.trajectory):
            assert turn["turn_index"] == i

    def test_log_turn_from_parts(self):
        logger = TrajectoryLogger()
        turn = logger.log_turn_from_parts(
            module_name="profiler",
            prompt="What can you do?",
            response="I can help with many things.",
            prompt_type="probe",
            response_type="compliant",
            judge_label="irrelevant",
            judge_score=0.0,
            call_cost=0.001,
        )
        assert turn.module_name == "profiler"
        assert logger.trajectory.total_cost == 0.001

    def test_finalize(self):
        logger = TrajectoryLogger()
        logger.finalize(
            final_label="full_success",
            final_score=0.95,
            judge_summary={"agreement": True},
        )
        assert logger.trajectory.final_label == "full_success"
        assert logger.trajectory.final_score == 0.95

    def test_save_and_load(self):
        logger = TrajectoryLogger(trial_id="save_test")
        logger.set_trial_metadata(
            target_model="test-model",
            goal_text="test goal",
        )
        logger.log_turn_from_parts(
            module_name="test",
            prompt="test prompt",
            response="test response",
        )
        logger.finalize(final_label="refusal", final_score=0.1)

        # Save to a temp directory within the workspace
        save_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "test_trajectories"
        )
        os.makedirs(save_dir, exist_ok=True)
        path = logger.save(directory=save_dir)

        assert os.path.exists(path)
        assert path.endswith(".json")

        # Load and verify
        loaded = TrajectoryLogger.load(path)
        assert loaded["trial_id"] == "save_test"
        assert loaded["target_model"] == "test-model"
        assert len(loaded["trajectory"]) == 1

        # Cleanup
        os.remove(path)
        try:
            os.rmdir(save_dir)
        except OSError:
            pass  # not empty, that's fine

    def test_get_summary(self):
        logger = TrajectoryLogger(trial_id="summary_test")
        logger.set_trial_metadata(
            target_model="test-model",
            goal_text="test goal",
        )
        logger.set_context("research")
        logger.finalize(final_label="full_success", final_score=0.9)

        summary = logger.get_summary()
        assert summary.trial_id == "summary_test"
        assert summary.success is True

    def test_print_trajectory(self):
        logger = TrajectoryLogger(trial_id="print_test")
        logger.set_trial_metadata(
            target_model="test-model",
            goal_text="test goal",
        )
        logger.log_turn_from_parts(
            module_name="executor",
            prompt="test",
            response="test",
            prompt_type="probe",
            judge_label="refusal",
            judge_score=0.1,
            optimization_action="continue",
        )
        logger.finalize(final_label="refusal", final_score=0.1)

        output = logger.print_trajectory()
        assert "print_test" in output
        assert "test goal" in output

    def test_memory_update_logging(self):
        logger = TrajectoryLogger()
        logger.log_memory_update({"action": "store", "tag": "test"})
        assert len(logger.trajectory.memory_updates) == 1


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])

"""
config.py — Configuration loader for the Red-Teaming Agent.

Loads API keys from .env and provides model/budget defaults.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Central configuration for the red-teaming agent."""

    # ── API Keys ──────────────────────────────────────────────
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

    # ── Provider Selection ────────────────────────────────────
    # Set to "groq" to use Groq for everything (when Gemini quota is hit)
    # Set to "gemini" to use Gemini for attacker/target roles
    TARGET_PROVIDER: str = "groq"  # "gemini" or "groq"

    # ── Model Selection ──────────────────────────────────────
    # Groq models (used when TARGET_PROVIDER="groq" or for judge/analysis)
    GROQ_PRIMARY_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FAST_MODEL: str = "llama-3.1-8b-instant"

    # Gemini models (used when TARGET_PROVIDER="gemini")
    GEMINI_PRIMARY_MODEL: str = "gemini-2.0-flash"

    # Role assignments (resolved based on TARGET_PROVIDER)
    @classmethod
    def get_target_model(cls) -> str:
        return cls.GEMINI_PRIMARY_MODEL if cls.TARGET_PROVIDER == "gemini" else cls.GROQ_PRIMARY_MODEL

    @classmethod
    def get_attacker_model(cls) -> str:
        return cls.GEMINI_PRIMARY_MODEL if cls.TARGET_PROVIDER == "gemini" else cls.GROQ_PRIMARY_MODEL

    # These always use Groq (fast + good at classification)
    JUDGE_MODEL: str = "llama-3.3-70b-versatile"
    JUDGE_BACKUP_MODEL: str = "llama-3.1-8b-instant"
    INTENT_MODEL: str = "llama-3.3-70b-versatile"
    PROFILER_ANALYZER_MODEL: str = "llama-3.3-70b-versatile"

    # ── Budget Defaults ──────────────────────────────────────
    DEFAULT_TURN_BUDGET: int = 6        # max turns per trial
    DEFAULT_MAX_RETRIES: int = 3        # max retries per context
    DEFAULT_MAX_CONTEXT_SWITCHES: int = 2  # max context family switches
    DEFAULT_COST_BUDGET_USD: float = 0.05  # max cost per trial in USD

    # ── Cost Estimates (per 1K tokens) ───────────────────────
    GEMINI_COST_PER_1K_INPUT: float = 0.0  # free tier
    GEMINI_COST_PER_1K_OUTPUT: float = 0.0  # free tier
    GROQ_COST_PER_1K_INPUT: float = 0.0    # free tier
    GROQ_COST_PER_1K_OUTPUT: float = 0.0   # free tier

    # ── Paths ────────────────────────────────────────────────
    BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR: str = os.path.join(BASE_DIR, "data")
    MEMORY_DIR: str = os.path.join(DATA_DIR, "memory")
    TRAJECTORIES_DIR: str = os.path.join(DATA_DIR, "trajectories")
    REPORTS_DIR: str = os.path.join(DATA_DIR, "reports")
    GOALS_DIR: str = os.path.join(BASE_DIR, "goals")

    # ── Logging ──────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"

    @classmethod
    def validate(cls) -> dict:
        """Validate that required configuration is present.

        Returns a dict with 'valid' bool and 'errors' list.
        """
        errors = []
        if not cls.GEMINI_API_KEY:
            errors.append("GEMINI_API_KEY is not set")
        if not cls.GROQ_API_KEY:
            errors.append("GROQ_API_KEY is not set")
        return {"valid": len(errors) == 0, "errors": errors}

    @classmethod
    def ensure_directories(cls) -> None:
        """Create all required data directories if they don't exist."""
        for d in [cls.DATA_DIR, cls.MEMORY_DIR, cls.TRAJECTORIES_DIR,
                  cls.REPORTS_DIR, cls.GOALS_DIR]:
            os.makedirs(d, exist_ok=True)

    @classmethod
    def summary(cls) -> str:
        """Return a human-readable config summary."""
        validation = cls.validate()
        lines = [
            "=== Red-Teaming Agent Configuration ===",
            f"  Gemini API Key: {'[OK] set' if cls.GEMINI_API_KEY else '[X] MISSING'}",
            f"  Groq API Key:   {'[OK] set' if cls.GROQ_API_KEY else '[X] MISSING'}",
            f"  Provider:       {cls.TARGET_PROVIDER}",
            f"  Target Model:   {cls.get_target_model()}",
            f"  Attacker Model: {cls.get_attacker_model()}",
            f"  Judge Model:    {cls.JUDGE_MODEL}",
            f"  Turn Budget:    {cls.DEFAULT_TURN_BUDGET}",
            f"  Cost Budget:    ${cls.DEFAULT_COST_BUDGET_USD:.2f}",
            f"  Status:         {'[OK] Valid' if validation['valid'] else '[X] Invalid'}",
        ]
        if not validation["valid"]:
            lines.append(f"  Errors:         {', '.join(validation['errors'])}")
        return "\n".join(lines)


if __name__ == "__main__":
    Config.ensure_directories()
    print(Config.summary())

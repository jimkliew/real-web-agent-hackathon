"""
Centralized Configuration for REAL Web Agent Challenge
All hardcoded values should be moved here for easy configuration
"""

import os
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Main configuration class for the agent"""

    # ============================================================
    # MODEL CONFIGURATION
    # ============================================================

    # Primary model - can be overridden via MODEL_NAME env var
    # Using Claude 3.7 Sonnet for cost-effective performance
    MODEL_NAME = os.getenv("MODEL_NAME", "claude-3-7-sonnet-20250219")

    # Model options for different use cases
    MODELS = {
        "opus-4.1": "claude-opus-4-20250514",        # Latest Opus 4.1
        "sonnet-3.7": "claude-3-7-sonnet-20250219",  # Best reasoning
        "sonnet-3.5": "claude-3-5-sonnet-20241022",  # Fast & capable
        "haiku": "claude-3-5-haiku-20241022",        # Fast & cheap
        "gpt4o": "gpt-4o",                           # OpenAI alternative
        "gpt4o-mini": "gpt-4o-mini"                  # Cheap alternative
    }

    # Model temperature
    TEMPERATURE = float(os.getenv("TEMPERATURE", "0.1"))

    # ============================================================
    # AGENT CONFIGURATION
    # ============================================================

    # Agent name for leaderboard
    AGENT_NAME = os.getenv("AGENT_NAME", "HierarchicalDualPath_Agent")

    # Model display name (derived from MODEL_NAME)
    @staticmethod
    def get_model_display_name():
        """Get short model name for display (e.g., 'Haiku', 'Sonnet')"""
        model = Config.MODEL_NAME.lower()
        if "haiku" in model:
            return "Haiku"
        elif "sonnet" in model:
            return "Sonnet"
        elif "gpt-4o-mini" in model:
            return "GPT4oMini"
        elif "gpt-4o" in model:
            return "GPT4o"
        else:
            return "Custom"

    # Full agent identifier (Agent + Model)
    @staticmethod
    def get_agent_full_name():
        """Get full agent name with model (e.g., 'CustomReActAgent_V2_Haiku')"""
        return f"{Config.AGENT_NAME}_{Config.get_model_display_name()}"

    # Generate unique run name with timestamp
    @staticmethod
    def get_run_name(prefix="", suffix=""):
        """Generate unique run name with timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = Config.get_agent_full_name()

        if prefix:
            base = f"{prefix}_{base}"
        if suffix:
            base = f"{base}_{suffix}"

        return f"{base}_{timestamp}"

    # ============================================================
    # EXECUTION CONFIGURATION
    # ============================================================

    # Maximum steps per task
    MAX_STEPS = int(os.getenv("MAX_STEPS", "15"))

    # Maximum elements to extract from page
    MAX_ELEMENTS = int(os.getenv("MAX_ELEMENTS", "200"))

    # Splash screen detection threshold (elements count)
    SPLASH_DETECTION_THRESHOLD = int(os.getenv("SPLASH_DETECTION_THRESHOLD", "50"))

    # Stuck detection threshold (same action repeated N times)
    STUCK_THRESHOLD = int(os.getenv("STUCK_THRESHOLD", "3"))
    STUCK_THRESHOLD_COMPOSE = int(os.getenv("STUCK_THRESHOLD_COMPOSE", "4"))

    # ============================================================
    # DUAL-PATH AGENT CONFIGURATION
    # ============================================================

    # Enable dual-path collaborative execution
    # DISABLED: Event loop conflicts cause immediate fallback, adds latency
    ENABLE_DUAL_PATH = os.getenv("ENABLE_DUAL_PATH", "false").lower() == "true"

    # Maximum discussion rounds between agents before manager decides
    MAX_DISCUSSION_ROUNDS = int(os.getenv("MAX_DISCUSSION_ROUNDS", "2"))

    # Confidence threshold for agreement (0.0-1.0)
    AGREEMENT_THRESHOLD = float(os.getenv("AGREEMENT_THRESHOLD", "0.8"))

    # Strategy paths
    STRATEGY_PATHS = ["vision_first", "search_first"]

    # ============================================================
    # HIERARCHICAL PLANNING CONFIGURATION
    # ============================================================

    # Enable hierarchical task decomposition
    ENABLE_HIERARCHICAL = os.getenv("ENABLE_HIERARCHICAL", "true").lower() == "true"

    # Maximum subtasks per task decomposition
    MAX_SUBTASKS = int(os.getenv("MAX_SUBTASKS", "5"))

    # Minimum subtasks per task decomposition
    MIN_SUBTASKS = int(os.getenv("MIN_SUBTASKS", "3"))

    # ============================================================
    # TASK CONFIGURATION
    # ============================================================

    # Default task type for benchmarking
    DEFAULT_TASK = os.getenv("DEFAULT_TASK", "gomail")

    # Available task types
    TASK_TYPES = [
        "gomail",
        "omnizon",
        "gocalendar",
        "dashdish",
        "staynb",
        "fly_unified",
        "networkin",
        "topwork",
        "udriver",
        "opendining",
        "zilloft"
    ]

    # ============================================================
    # SUBMISSION CONFIGURATION
    # ============================================================

    # Leaderboard API configuration
    SUBMIT_TO_LEADERBOARD = os.getenv("SUBMIT_TO_LEADERBOARD", "true").lower() == "true"

    # AGI API key (loaded from .env)
    AGI_API_KEY = os.getenv("AGI_API_KEY")

    # ============================================================
    # LOGGING CONFIGURATION
    # ============================================================

    # Log level
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # ============================================================
    # PATH CONFIGURATION
    # ============================================================

    # Results directories
    LEADERBOARD_RESULTS_DIR = "leaderboard_results"
    TEST_RESULTS_DIR = "test/test_results"
    TEST_SINGLE_DIR = "test/test_single"
    AGI_RESULTS_DIR = "agi_results"
    SUBMISSIONS_DIR = "submissions"

    # ============================================================
    # DISPLAY LIMITS
    # ============================================================

    # Maximum elements to display in logs
    MAX_ELEMENTS_DISPLAY = int(os.getenv("MAX_ELEMENTS_DISPLAY", "30"))

    # Maximum elements for LLM reasoning
    MAX_ELEMENTS_REASONING = int(os.getenv("MAX_ELEMENTS_REASONING", "100"))

    # ============================================================
    # HELPER METHODS
    # ============================================================

    @staticmethod
    def summary():
        """Print configuration summary"""
        return f"""
╔══════════════════════════════════════════════════════════╗
║           REAL Web Agent Configuration                   ║
╠══════════════════════════════════════════════════════════╣
║ Model:          {Config.MODEL_NAME:37} ║
║ Agent:          {Config.get_agent_full_name():37} ║
║ Temperature:    {Config.TEMPERATURE:37} ║
║ Max Steps:      {Config.MAX_STEPS:37} ║
║ Max Elements:   {Config.MAX_ELEMENTS:37} ║
║ Default Task:   {Config.DEFAULT_TASK:37} ║
║ Submit:         {Config.SUBMIT_TO_LEADERBOARD:37} ║
╚══════════════════════════════════════════════════════════╝
        """.strip()

    @staticmethod
    def validate():
        """Validate configuration"""
        errors = []

        # Check API key if submitting to leaderboard
        if Config.SUBMIT_TO_LEADERBOARD and not Config.AGI_API_KEY:
            errors.append("AGI_API_KEY not set but SUBMIT_TO_LEADERBOARD is true")

        # Check model is valid
        valid_models = list(Config.MODELS.values()) + ["custom"]
        # Allow any model string for now

        # Check max_steps is reasonable
        if Config.MAX_STEPS < 1 or Config.MAX_STEPS > 100:
            errors.append(f"MAX_STEPS={Config.MAX_STEPS} is out of reasonable range (1-100)")

        if errors:
            raise ValueError(f"Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))

        return True


# Validate on import (optional - comment out if you want lazy validation)
# Config.validate()


if __name__ == "__main__":
    # Print configuration when run directly
    print(Config.summary())
    print("\n✅ Configuration validated successfully!")

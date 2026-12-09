#!/usr/bin/env python3
"""
Leaderboard Submission Script
Submits our agent to the AGI leaderboard to get a baseline score
"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent))

from agisdk.REAL.harness import harness

from agent.utils.agi_integration_v2 import CustomAgentArgs
from agent.utils.score_tracker import record_submission
from config import Config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    # Check API keys
    anthropic_key = os.getenv('ANTHROPIC_API_KEY')
    agi_key = os.getenv('AGI_API_KEY')

    if not anthropic_key:
        logger.error("ANTHROPIC_API_KEY not found in .env!")
        return

    if not agi_key:
        logger.error("AGI_API_KEY not found in .env!")
        logger.info("Please add your AGI API key to .env file:")
        logger.info("AGI_API_KEY=your_api_key_here")
        return

    # Print configuration
    logger.info("\n" + "="*60)
    logger.info("AGI LEADERBOARD SUBMISSION")
    logger.info("="*60)
    logger.info(f"Agent: {Config.get_agent_full_name()}")
    logger.info(f"Model: {Config.MODEL_NAME}")
    logger.info(f"Max Steps: {Config.MAX_STEPS}")
    logger.info(f"Task: {Config.DEFAULT_TASK}")
    logger.info("="*60 + "\n")

    # Create custom agent args - Uses Config defaults
    agent_args = CustomAgentArgs(
        anthropic_api_key=anthropic_key
        # agent_name and model_name will default from Config
    )

    # Generate unique run name with timestamp
    run_name = Config.get_run_name(suffix="Leaderboard")

    # Create harness with leaderboard submission enabled
    h = harness(
        agentargs=agent_args,
        task_type=Config.DEFAULT_TASK,
        headless=True,  # Run headless for faster execution
        max_steps=Config.MAX_STEPS,
        results_dir=f"./{Config.LEADERBOARD_RESULTS_DIR}",
        leaderboard=Config.SUBMIT_TO_LEADERBOARD,
        api_key=agi_key,
        run_name=run_name,
        model_id_name=Config.get_agent_full_name(),
        use_cache=False,  # Don't use cache for leaderboard submission
        sample_tasks=1  # Run each task once
    )

    # Run the task
    logger.info("Starting leaderboard submission...\n")
    logger.info("This will:")
    logger.info("  1. Run the agent on the task")
    logger.info("  2. Submit results to AGI leaderboard")
    logger.info("  3. Return your score and ranking\n")

    results = h.run()

    # Print results
    print("\n" + "="*60)
    print("LEADERBOARD SUBMISSION RESULTS")
    print("="*60)

    successful_count = 0
    for task_name, task_result in results.items():
        print(f"\nTask: {task_name}")

        # Extract metrics
        reward = task_result.get('cum_reward', 0)
        steps = task_result.get('n_steps', 0)
        success = reward > 0

        if success:
            successful_count += 1

        print(f"Success: {'✅ YES' if success else '❌ NO'}")
        print(f"Reward: {reward}")
        print(f"Steps taken: {steps}")

    # Calculate success rate
    total_tasks = len(results)
    success_rate = (successful_count / total_tasks * 100) if total_tasks > 0 else 0

    print("\n" + "="*60)
    print(f"📊 OVERALL: {successful_count}/{total_tasks} = {success_rate:.1f}%")
    print("="*60)

    # Record the score
    score = record_submission(
        results,
        run_name=run_name,
        notes=f"{Config.MODEL_NAME} - {Config.DEFAULT_TASK} tasks - Max steps: {Config.MAX_STEPS}"
    )

    print("\n✅ Results submitted to leaderboard!")
    print("Check your ranking at: https://agi.ai/leaderboard")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Run agent on AGI benchmark using proper AGI SDK harness
"""

import os
import sys
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))

from agent.utils.agi_integration import CustomAgent, CustomAgentArgs
from agisdk.REAL.browsergym.experiments import EnvArgs, ExpArgs


def main():
    parser = argparse.ArgumentParser(description='Run AGI Benchmark')
    parser.add_argument('--task', help='Single task to run')
    parser.add_argument('--model', default='gpt-4o-mini', help='Model to use')
    parser.add_argument('--max-steps', type=int, default=30, help='Max steps')
    parser.add_argument('--headless', action='store_true', default=True)
    parser.add_argument('--visible', action='store_true', help='Show browser')

    args = parser.parse_args()

    # Check API key
    if not os.getenv('ANTHROPIC_API_KEY'):
        logger.error("ANTHROPIC_API_KEY not found in environment!")
        return

    # Determine headless mode
    headless = not args.visible

    # Set up agent args
    agent_args = CustomAgentArgs(
        agent_name="CustomReActAgent",
        model_name=args.model,
        openai_api_key=os.getenv('ANTHROPIC_API_KEY')
    )

    # Set up environment args
    env_args = EnvArgs(
        task_name=args.task or "omnizon.search_product",
        headless=headless,
        max_steps=args.max_steps
    )

    # Set up experiment
    exp_args = ExpArgs(
        agent_args=agent_args,
        env_args=env_args
    )

    # Results directory
    results_dir = Path("./agi_results")
    results_dir.mkdir(exist_ok=True)

    logger.info(f"Running task: {env_args.task_name}")
    logger.info(f"Model: {args.model}")
    logger.info(f"Max steps: {args.max_steps}")
    logger.info(f"Headless: {headless}")

    try:
        # Prepare experiment
        exp_args.prepare(str(results_dir))

        # Run the experiment
        logger.info("Running experiment...")
        exp_args.run()

        logger.info(f"✅ Experiment complete! Results in: {exp_args.exp_dir}")

        # Try to read results
        summary_path = Path(exp_args.exp_dir) / "summary_info.json"
        if summary_path.exists():
            import json
            with open(summary_path) as f:
                summary = json.load(f)

            logger.info("\nResults:")
            logger.info(f"  Success: {summary.get('cum_reward', 0) > 0}")
            logger.info(f"  Reward: {summary.get('cum_reward', 0)}")
            logger.info(f"  Steps: {summary.get('n_steps', 0)}")

    except Exception as e:
        logger.error(f"Error running experiment: {e}", exc_info=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Main runner script for the web agent
Phase 1: Basic ReAct agent with AGI SDK integration
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from agent.core.base_agent import BaseAgent
from agent.utils.agi_wrapper import AGIWrapper

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('agent.log')
    ]
)
logger = logging.getLogger(__name__)


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Web Agent - Phase 1')
    parser.add_argument(
        '--task',
        help='Single task to run (e.g., omnizon.search_product)'
    )
    parser.add_argument(
        '--benchmark',
        action='store_true',
        help='Run benchmark on multiple tasks'
    )
    parser.add_argument(
        '--model',
        default='gpt-4o-mini',
        help='OpenAI model to use (default: gpt-4o-mini)'
    )
    parser.add_argument(
        '--max-steps',
        type=int,
        default=30,
        help='Maximum steps per task (default: 30)'
    )
    parser.add_argument(
        '--headless',
        action='store_true',
        default=True,
        help='Run browser in headless mode (default: True)'
    )
    parser.add_argument(
        '--visible',
        action='store_true',
        help='Run browser in visible mode (for debugging)'
    )

    args = parser.parse_args()

    # Check API key
    if not os.getenv('OPENAI_API_KEY'):
        logger.error("OPENAI_API_KEY not found in environment")
        logger.error("Please set it in .env file or environment")
        return

    # Determine headless mode
    headless = not args.visible

    # Create agent
    logger.info(f"Initializing agent with model: {args.model}")
    agent = BaseAgent(
        model=args.model,
        max_steps=args.max_steps
    )

    # Create AGI wrapper
    agi_wrapper = AGIWrapper(
        agent=agent,
        model_name=args.model,
        headless=headless,
        max_steps=args.max_steps
    )

    # Run task(s)
    if args.task:
        # Single task
        logger.info(f"Running single task: {args.task}")
        result = await agi_wrapper.run_task(args.task)

        # Print result
        print("\n" + "="*50)
        print("TASK RESULT")
        print("="*50)
        print(f"Task: {result['task_name']}")
        print(f"Success: {result.get('agi_success', False)}")
        print(f"Steps: {result.get('steps_taken', 0)}")
        print(f"Time: {result.get('elapsed_seconds', 0):.1f}s")

        if 'error' in result:
            print(f"Error: {result['error']}")

        # Print action history
        agent_result = result.get('agent_result', {})
        action_history = agent_result.get('action_history', [])
        if action_history:
            print("\nAction History:")
            for action in action_history:
                step = action.get('step', '?')
                thought = action.get('thought', '')[:60]
                action_type = action.get('action', {}).get('type', 'unknown')
                success = "✓" if action.get('result', {}).get('success') else "✗"
                print(f"  {step}. {success} {action_type} - {thought}")

    elif args.benchmark:
        # Multiple tasks
        logger.info("Running benchmark")

        # Define benchmark tasks
        benchmark_tasks = [
            'omnizon.search_product',
            'gomail.send_email',
            'gocalendar.create_event',
        ]

        result = await agi_wrapper.run_benchmark(benchmark_tasks)

        # Results are logged by the wrapper
        print(f"\n✅ Benchmark complete! Success rate: {result['success_rate']:.1%}")

    else:
        parser.print_help()
        print("\nExamples:")
        print("  python run_agent.py --task omnizon.search_product")
        print("  python run_agent.py --benchmark")
        print("  python run_agent.py --task gomail.send_email --visible --model gpt-4o")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)

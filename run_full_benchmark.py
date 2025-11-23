#!/usr/bin/env python3
"""
Run full REAL benchmark across all 112 tasks
Estimates 3-6 hours depending on agent performance
"""

import os
import sys
import argparse
from datetime import datetime
from config import Config

# Import AGI SDK
try:
    from agisdk.REAL.harness import harness
except ImportError:
    from agisdk.REAL.browsergym.experiments import harness

from agent.utils.agi_integration_v2 import CustomAgentArgs


def run_full_benchmark(
    results_dir: str = "./leaderboard_results",
    max_steps: int = 25,
    headless: bool = True,
    workers: int = 1,
    test_mode: bool = False
):
    """
    Run the full REAL benchmark (112 tasks)

    Args:
        results_dir: Directory to save results
        max_steps: Max steps per task
        headless: Run browser in headless mode
        workers: Number of parallel workers (1-4 recommended)
        test_mode: If True, only run 11 tasks (one per website)
    """

    print("="*70)
    print("REAL BENCHMARK - Full Evaluation")
    print("="*70)
    print(f"Agent: {Config.get_agent_full_name()}")
    print(f"Model: {Config.MODEL_NAME}")
    print(f"Max steps per task: {max_steps}")
    print(f"Parallel workers: {workers}")
    print(f"Results directory: {results_dir}")
    print("="*70)

    # Task selection
    if test_mode:
        # Quick test: one task per website (must use v1. prefix)
        tasks = "v1.gomail-1,v1.omnizon-1,v1.dashdish-1,v1.gocalendar-1,v1.staynb-1,v1.fly_unified-1,v1.networkin-1,v1.topwork-1,v1.udriver-1,v1.opendining-1,v1.zilloft-1"
        print("\n🧪 TEST MODE: Running 11 tasks (1 per website)")
        estimated_time = "20-30 minutes"
    else:
        # Full benchmark
        tasks = "all"
        print("\n🏆 FULL BENCHMARK: Running all 112 tasks")
        if workers == 1:
            estimated_time = "3-6 hours"
        else:
            estimated_time = f"{3//workers}-{6//workers} hours (with {workers} workers)"

    print(f"⏱️ Estimated time: {estimated_time}")
    print("="*70)

    # Create results directory
    os.makedirs(results_dir, exist_ok=True)

    # Create agent args
    agent_args = CustomAgentArgs(
        agent_name=Config.get_agent_full_name(),
        model_name=Config.MODEL_NAME,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
    )

    # Run benchmark
    print("\n🚀 Starting benchmark...")
    print("You can monitor progress in the results directory")
    print("="*70 + "\n")

    try:
        h = harness(
            agentargs=agent_args,
            task_name=tasks,
            max_steps=max_steps,
            results_dir=results_dir,
            headless=headless
        )

        results = h.run()

        # Display results
        print("\n" + "="*70)
        print("📊 BENCHMARK RESULTS")
        print("="*70)

        if isinstance(results, dict):
            success_rate = results.get('success_rate', 0.0)
            avg_time = results.get('avg_time', 0.0)
            total_tasks = results.get('total_tasks', 0)
            successful = int(success_rate * total_tasks)

            print(f"✅ Success rate: {success_rate*100:.1f}% ({successful}/{total_tasks})")
            print(f"⏱️ Average time: {avg_time:.1f}s per task")
            print(f"📁 Results saved to: {results_dir}")

            # Compare to SOTA
            sota = 49.1  # Current best (WebRL)
            if success_rate * 100 > sota:
                improvement = success_rate * 100 - sota
                print(f"\n🏆 BEATS STATE-OF-THE-ART by {improvement:.1f} points!")
                print(f"   (Your {success_rate*100:.1f}% vs SOTA {sota}%)")
            else:
                gap = sota - success_rate * 100
                print(f"\n📈 Gap to state-of-the-art: {gap:.1f} points")
                print(f"   (Your {success_rate*100:.1f}% vs SOTA {sota}%)")

        print("="*70)

        return results

    except KeyboardInterrupt:
        print("\n\n⚠️ Benchmark interrupted by user")
        print("Partial results saved to:", results_dir)
        return None

    except Exception as e:
        print(f"\n❌ Benchmark failed: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Run full REAL benchmark evaluation"
    )

    parser.add_argument(
        '--test',
        action='store_true',
        help='Test mode: run only 11 tasks (one per website)'
    )

    parser.add_argument(
        '--workers',
        type=int,
        default=1,
        help='Number of parallel workers (1-4 recommended)'
    )

    parser.add_argument(
        '--max-steps',
        type=int,
        default=25,
        help='Maximum steps per task'
    )

    parser.add_argument(
        '--results-dir',
        type=str,
        default='./leaderboard_results',
        help='Directory to save results'
    )

    parser.add_argument(
        '--visible',
        action='store_true',
        help='Run browser in visible mode (not headless)'
    )

    args = parser.parse_args()

    results = run_full_benchmark(
        results_dir=args.results_dir,
        max_steps=args.max_steps,
        headless=not args.visible,
        workers=args.workers,
        test_mode=args.test
    )

    sys.exit(0 if results else 1)


if __name__ == "__main__":
    main()

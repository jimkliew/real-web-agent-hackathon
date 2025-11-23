#!/usr/bin/env python3
"""
Phase 1: Quick validation - run one task from each of the 11 websites SEQUENTIALLY
Runs one task at a time to avoid rate limit issues
"""

import os
from datetime import datetime
from config import Config
import time

# Import harness
try:
    from agisdk.REAL.harness import harness
except ImportError:
    from agisdk.REAL.browsergym.experiments import harness

from agent.utils.agi_integration_v2 import CustomAgentArgs

# Phase 1 tasks - one from each website
PHASE1_TASKS = [
    "v1.gomail-1",
    "v1.omnizon-1",
    "v1.dashdish-1",
    "v1.gocalendar-1",
    "v1.staynb-1",
    "v1.fly-unified-1",
    "v1.networkin-1",
    "v1.topwork-1",
    "v1.udriver-1",
    "v1.opendining-1",
    "v1.zilloft-1"
]


def run_single_task(task_id: str, results_dir: str):
    """
    Run a single task sequentially

    Args:
        task_id: Task to run (e.g., 'v1.gomail-1')
        results_dir: Directory to save results

    Returns:
        dict: Result info with success, elapsed time, etc.
    """
    print(f"\n{'='*70}")
    print(f"Running: {task_id}")
    print(f"{'='*70}")

    try:
        # Create agent args
        agent_args = CustomAgentArgs(
            agent_name=Config.get_agent_full_name(),
            model_name=Config.MODEL_NAME,
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
        )

        # Run task
        h = harness(
            agentargs=agent_args,
            task_name=task_id,
            max_steps=Config.MAX_STEPS,
            results_dir=results_dir,
            headless=True
        )

        start_time = time.time()
        results = h.run()
        elapsed = time.time() - start_time

        # Check success
        success = False
        if isinstance(results, dict):
            success_rate = results.get('success_rate', 0.0)
            success = success_rate > 0

        status = "✅ PASS" if success else "❌ FAIL"
        print(f"\n{status} - {task_id} (took {elapsed:.1f}s)")

        return {
            'task_id': task_id,
            'success': success,
            'elapsed': elapsed,
            'results': results
        }

    except Exception as e:
        print(f"\n❌ ERROR - {task_id}: {e}")
        return {
            'task_id': task_id,
            'success': False,
            'elapsed': 0,
            'error': str(e)
        }


def main():
    print("="*70)
    print("PHASE 1: Quick Validation (SEQUENTIAL)")
    print("="*70)
    print(f"Agent: {Config.get_agent_full_name()}")
    print(f"Model: {Config.MODEL_NAME}")
    print(f"Tasks: {len(PHASE1_TASKS)}")
    print(f"Mode: Sequential (one at a time)")
    print(f"Estimated time: 15-25 minutes")
    print("="*70)

    results_dir = "./phase1_results_sequential"
    os.makedirs(results_dir, exist_ok=True)

    # Run tasks sequentially
    task_results = {}
    start_time = time.time()

    for idx, task_id in enumerate(PHASE1_TASKS, 1):
        print(f"\n[Task {idx}/{len(PHASE1_TASKS)}]")
        result = run_single_task(task_id, results_dir)
        task_results[task_id] = result

        # Small delay between tasks to be safe
        if idx < len(PHASE1_TASKS):
            print("\n⏳ Waiting 5 seconds before next task...")
            time.sleep(5)

    total_elapsed = time.time() - start_time

    # Final summary
    successes = [tid for tid, res in task_results.items() if res.get('success', False)]
    failures = [tid for tid, res in task_results.items() if not res.get('success', False)]

    total = len(PHASE1_TASKS)
    success_count = len(successes)
    fail_count = len(failures)
    success_rate = (success_count / total) * 100 if total > 0 else 0

    print(f"\n{'='*70}")
    print("PHASE 1 RESULTS SUMMARY")
    print(f"{'='*70}")
    print(f"Total tasks: {total}")
    print(f"✅ Passed: {success_count}")
    print(f"❌ Failed: {fail_count}")
    print(f"📊 Success rate: {success_rate:.1f}%")
    print(f"⏱️  Total time: {total_elapsed:.1f}s ({total_elapsed/60:.1f} minutes)")
    print()

    if successes:
        print("✅ Successful tasks:")
        for task in successes:
            elapsed = task_results[task].get('elapsed', 0)
            print(f"   - {task} ({elapsed:.1f}s)")

    if failures:
        print()
        print("❌ Failed tasks:")
        for task in failures:
            if 'error' in task_results[task]:
                error_msg = task_results[task]['error']
                print(f"   - {task} (error: {error_msg[:50]}...)")
            else:
                print(f"   - {task}")

    print(f"\n📁 Results saved to: {results_dir}")
    print(f"{'='*70}")

    return success_count, fail_count


if __name__ == "__main__":
    success, fail = main()
    exit(0 if fail == 0 else 1)

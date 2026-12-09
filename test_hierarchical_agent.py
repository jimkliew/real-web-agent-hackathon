#!/usr/bin/env python3
"""
Test single task with hierarchical planner
Uses agi_integration_v2.py which has the hierarchical planner
"""

import os
import sys
import time

from config import Config

# Import harness
try:
    from agisdk.REAL.harness import harness
except ImportError:
    from agisdk.REAL.browsergym.experiments import harness

# Use the V2 integration with hierarchical planner
from agent.utils.agi_integration_v2 import CustomAgentArgs


def run_single_task_hierarchical(task_id: str):
    """Run a single task with hierarchical planner"""

    print(f"\n{'='*70}")
    print(f"🧪 TESTING HIERARCHICAL PLANNER: {task_id}")
    print(f"{'='*70}")
    print(f"Agent: {Config.get_agent_full_name()}")
    print(f"Model: {Config.MODEL_NAME}")
    print(f"Max Steps: {Config.MAX_STEPS}")
    print(f"Hierarchical Planning: {Config.ENABLE_HIERARCHICAL}")
    print("Using: agi_integration_v2.py (with hierarchical planner)")
    print(f"{'='*70}\n")

    try:
        # Create agent args
        agent_args = CustomAgentArgs(
            agent_name=Config.get_agent_full_name(),
            model_name=Config.MODEL_NAME,
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
        )

        # Run task
        results_dir = "./test_hierarchical_results"
        os.makedirs(results_dir, exist_ok=True)

        h = harness(
            agentargs=agent_args,
            task_name=task_id,
            max_steps=Config.MAX_STEPS,
            results_dir=results_dir,
            headless=False  # Changed to False to see browser in action
        )

        start_time = time.time()
        results = h.run()
        elapsed = time.time() - start_time

        # Check success
        success = False
        reward = 0.0
        if isinstance(results, dict):
            success_rate = results.get('success_rate', 0.0)
            success = success_rate > 0
            reward = results.get('cum_reward', 0.0)

        status = "✅ PASS" if success else "❌ FAIL"

        print(f"\n{'='*70}")
        print(f"TEST RESULT: {status}")
        print(f"{'='*70}")
        print(f"Task: {task_id}")
        print(f"Success: {success}")
        print(f"Reward: {reward}")
        print(f"Time: {elapsed:.1f}s")
        print(f"Results dir: {results_dir}")
        print(f"{'='*70}\n")

        return success

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Default to gomail-1 task
    task_id = sys.argv[1] if len(sys.argv) > 1 else "v1.gomail-1"

    success = run_single_task_hierarchical(task_id)
    sys.exit(0 if success else 1)

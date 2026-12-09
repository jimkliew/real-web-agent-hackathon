#!/usr/bin/env python3
"""
Quick test of SimpleWinningAgent integration
"""

import os
import sys

from config import Config

# Import harness
try:
    from agisdk.REAL.harness import harness
except ImportError:
    from agisdk.REAL.browsergym.experiments import harness

from agent.utils.agi_integration_v2 import CustomAgentArgs


def test_simple_agent():
    """Test the simple winning agent on a single task"""

    print("="*70)
    print("TESTING SIMPLE WINNING AGENT")
    print("="*70)
    print(f"Model: {Config.MODEL_NAME}")
    print(f"Max Steps: {Config.MAX_STEPS}")
    print("="*70)

    # Create agent args
    agent_args = CustomAgentArgs(
        agent_name="SimpleWinningAgent_Test",
        model_name=Config.MODEL_NAME,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY")
    )

    # Test on omnizon-1 (simple search task)
    task_id = "v1.omnizon-1"

    print(f"\n🧪 Testing on: {task_id}")
    print("Expected: Search for a product and display results")
    print()

    try:
        h = harness(
            agentargs=agent_args,
            task_name=task_id,
            max_steps=Config.MAX_STEPS,
            results_dir="./test_simple_results",
            headless=True
        )

        results = h.run()

        # Check success
        success = False
        if isinstance(results, dict):
            success_rate = results.get('success_rate', 0.0)
            success = success_rate > 0

        status = "✅ PASS" if success else "❌ FAIL"
        print(f"\n{status} - {task_id}")
        print(f"Results: {results}")

        return success

    except Exception as e:
        print(f"\n❌ ERROR - {task_id}: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_simple_agent()
    sys.exit(0 if success else 1)

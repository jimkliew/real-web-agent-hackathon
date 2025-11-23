"""
AGI SDK Wrapper
Integrates our agent with the AGI benchmark harness
"""

from typing import Dict, Any, Optional
import logging
from agisdk import AGIHarness

logger = logging.getLogger(__name__)


class AGIWrapper:
    """
    Wrapper to run our agent with AGI SDK benchmark
    """

    def __init__(
        self,
        agent,
        model_name: str = "gpt-4o-mini",
        headless: bool = True,
        max_steps: int = 50
    ):
        """
        Initialize AGI wrapper

        Args:
            agent: Our BaseAgent instance
            model_name: Model name for AGI leaderboard
            headless: Run browser in headless mode
            max_steps: Maximum steps allowed
        """
        self.agent = agent
        self.model_name = model_name
        self.headless = headless
        self.max_steps = max_steps

    async def run_task(self, task_name: str) -> Dict[str, Any]:
        """
        Run a single task from AGI benchmark

        Args:
            task_name: Task identifier (e.g., 'omnizon.search_product')

        Returns:
            Dict with task results
        """
        logger.info(f"Running AGI task: {task_name}")

        # Create AGI harness
        harness = AGIHarness(
            model=self.model_name,
            task=task_name,
            headless=self.headless,
            max_steps=self.max_steps
        )

        try:
            async with harness:
                # Get task details
                task_goal = harness.task.goal
                logger.info(f"Task goal: {task_goal}")

                # Get browser page from harness
                page = harness.browser

                # Run our agent
                result = await self.agent.execute_task(task_goal, page)

                # Determine if AGI considers this successful
                # AGI SDK typically evaluates based on final state
                agi_success = result.get('success', False)

                return {
                    'task_name': task_name,
                    'agi_success': agi_success,
                    'agent_result': result,
                    'steps_taken': result.get('steps_taken', 0),
                    'elapsed_seconds': result.get('elapsed_seconds', 0)
                }

        except Exception as e:
            logger.error(f"Error running task {task_name}: {e}")
            return {
                'task_name': task_name,
                'agi_success': False,
                'error': str(e)
            }

    async def run_benchmark(self, task_names: Optional[list] = None) -> Dict[str, Any]:
        """
        Run multiple benchmark tasks

        Args:
            task_names: List of task names to run, or None for all

        Returns:
            Dict with aggregate results
        """
        if task_names is None:
            # Default test tasks
            task_names = [
                'omnizon.search_product',
                'gomail.send_email',
                'gocalendar.create_event'
            ]

        results = []
        successes = 0

        for task_name in task_names:
            logger.info(f"\n{'='*50}")
            logger.info(f"Task: {task_name}")
            logger.info(f"{'='*50}")

            result = await self.run_task(task_name)
            results.append(result)

            if result.get('agi_success'):
                successes += 1

            # Print summary
            status = "✓ SUCCESS" if result.get('agi_success') else "✗ FAILED"
            steps = result.get('steps_taken', 0)
            elapsed = result.get('elapsed_seconds', 0)
            logger.info(f"{status} - {steps} steps in {elapsed:.1f}s")

        # Calculate metrics
        success_rate = successes / len(task_names) if task_names else 0
        avg_steps = sum(r.get('steps_taken', 0) for r in results) / len(results) if results else 0
        avg_time = sum(r.get('elapsed_seconds', 0) for r in results) / len(results) if results else 0

        summary = {
            'total_tasks': len(task_names),
            'successes': successes,
            'failures': len(task_names) - successes,
            'success_rate': success_rate,
            'avg_steps': avg_steps,
            'avg_time_seconds': avg_time,
            'detailed_results': results
        }

        # Print summary
        logger.info(f"\n{'='*50}")
        logger.info(f"BENCHMARK SUMMARY")
        logger.info(f"{'='*50}")
        logger.info(f"Success Rate: {success_rate:.1%}")
        logger.info(f"Successes: {successes}/{len(task_names)}")
        logger.info(f"Avg Steps: {avg_steps:.1f}")
        logger.info(f"Avg Time: {avg_time:.1f}s")
        logger.info(f"{'='*50}")

        return summary

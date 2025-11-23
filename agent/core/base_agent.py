"""
Base Agent - Orchestrates the entire agent execution
Combines perception, reasoning, and action execution
"""

from typing import Dict, List, Any, Optional
import asyncio
import logging
from datetime import datetime

from config import Config
from agent.perception.accessibility_tree import AccessibilityTreeParser
from agent.actions.action_executor import ActionExecutor
from agent.core.react_agent import ReActAgent

logger = logging.getLogger(__name__)


class BaseAgent:
    """
    Main agent that orchestrates:
    1. Perception (DOM parsing)
    2. Reasoning (ReAct agent)
    3. Action execution
    4. Error recovery
    """

    def __init__(
        self,
        model: str = None,
        max_steps: int = None,
        max_retries: int = 3
    ):
        """
        Initialize base agent

        Args:
            model: LLM model to use (defaults to Config.MODEL_NAME)
            max_steps: Maximum steps before giving up (defaults to Config.MAX_STEPS)
            max_retries: Retry attempts per action
        """
        self.model = model or Config.MODEL_NAME
        self.max_steps = max_steps or Config.MAX_STEPS
        self.max_retries = max_retries

        # Components
        self.parser = AccessibilityTreeParser()
        self.react_agent = ReActAgent(model=model)

        # State tracking
        self.action_history = []
        self.step_count = 0

    async def execute_task(self, goal: str, page) -> Dict[str, Any]:
        """
        Execute a task on the given page

        Args:
            goal: Task goal description
            page: Playwright page object

        Returns:
            Dict with execution results
        """
        logger.info(f"Starting task: {goal}")
        start_time = datetime.now()

        # Initialize action executor with page
        executor = ActionExecutor(page, max_retries=self.max_retries)

        self.action_history = []
        self.step_count = 0

        # Main execution loop
        while self.step_count < self.max_steps:
            self.step_count += 1
            logger.info(f"Step {self.step_count}/{self.max_steps}")

            try:
                # 1. PERCEIVE: Get current page state
                current_state = await self._perceive(page)

                # 2. CHECK: Verify if already complete
                if self.step_count > 2:  # Check after a few actions
                    verification = self.react_agent.verify_completion(
                        goal, current_state, self.action_history
                    )
                    if verification.get('completed') and verification.get('confidence', 0) > 0.8:
                        logger.info(f"Task verified complete: {verification.get('reasoning')}")
                        return self._build_result(
                            success=True,
                            message="Task completed successfully",
                            details=verification,
                            start_time=start_time
                        )

                # 3. DETECT: Check for stuck state
                if self._is_stuck():
                    logger.warning("Agent appears stuck, attempting recovery")
                    recovery_action = self._get_recovery_action(current_state)
                    if recovery_action:
                        action_plan = {
                            'thought': 'Attempting recovery from stuck state',
                            'action': recovery_action,
                            'confidence': 0.5
                        }
                    else:
                        return self._build_result(
                            success=False,
                            message="Agent stuck, unable to proceed",
                            start_time=start_time
                        )
                else:
                    # 4. REASON: Decide next action
                    action_plan = self.react_agent.plan_next_action(
                        goal=goal,
                        current_state=current_state,
                        action_history=self.action_history,
                        available_elements=current_state.get('elements', [])
                    )

                # 5. ACT: Execute action
                action = action_plan.get('action', {})
                action_type = action.get('type')

                # Check for stop action
                if action_type == 'stop':
                    return self._build_result(
                        success=True,
                        message="Agent signaled completion",
                        details=action_plan,
                        start_time=start_time
                    )

                # Execute action
                result = await executor.execute(
                    action,
                    element_map=current_state.get('element_map', {})
                )

                # Record action
                self.action_history.append({
                    'step': self.step_count,
                    'thought': action_plan.get('thought', ''),
                    'action': action,
                    'result': result,
                    'confidence': action_plan.get('confidence', 0.0),
                    'url': current_state.get('url', '')
                })

                # Wait for page to stabilize
                await asyncio.sleep(1)

                # Check if action failed critically
                if not result.get('success') and action_plan.get('confidence', 0) > 0.8:
                    logger.warning(f"High-confidence action failed: {result.get('error')}")

            except Exception as e:
                logger.error(f"Error in step {self.step_count}: {e}")
                self.action_history.append({
                    'step': self.step_count,
                    'error': str(e)
                })

        # Max steps reached
        return self._build_result(
            success=False,
            message=f"Max steps ({self.max_steps}) reached without completion",
            start_time=start_time
        )

    async def _perceive(self, page) -> Dict[str, Any]:
        """Get current page state"""
        try:
            # Get HTML
            html = await page.content()
            url = page.url

            # Parse into accessibility tree
            parsed = self.parser.parse(html, url)

            return parsed

        except Exception as e:
            logger.error(f"Error perceiving page: {e}")
            return {
                'url': page.url,
                'elements': [],
                'text_content': '',
                'element_map': {}
            }

    def _is_stuck(self) -> bool:
        """
        Detect if agent is stuck in a loop
        Checks last 3 actions for repetition
        """
        if len(self.action_history) < 3:
            return False

        last_3 = self.action_history[-3:]

        # Check if same action repeated
        action_types = [a.get('action', {}).get('type') for a in last_3]
        if len(set(action_types)) == 1 and action_types[0] != 'scroll':
            # Same action 3 times (except scroll which is ok to repeat)
            logger.warning(f"Stuck: Same action repeated 3 times: {action_types[0]}")
            return True

        # Check for oscillation (A -> B -> A pattern)
        if len(self.action_history) >= 4:
            last_4_urls = [a.get('url', '') for a in self.action_history[-4:]]
            if last_4_urls[0] == last_4_urls[2] and last_4_urls[1] == last_4_urls[3]:
                logger.warning(f"Stuck: Oscillating between pages")
                return True

        return False

    def _get_recovery_action(self, current_state: Dict) -> Optional[Dict]:
        """
        Generate recovery action when stuck
        """
        # Try scrolling to reveal new elements
        if self.action_history and self.action_history[-1].get('action', {}).get('type') != 'scroll':
            return {'type': 'scroll', 'direction': 'down', 'amount': 500}

        # Try going back
        if len([a for a in self.action_history if a.get('action', {}).get('type') == 'go_back']) < 2:
            return {'type': 'go_back'}

        return None

    def _build_result(
        self,
        success: bool,
        message: str,
        details: Dict = None,
        start_time: datetime = None
    ) -> Dict[str, Any]:
        """Build final result dictionary"""
        result = {
            'success': success,
            'message': message,
            'steps_taken': self.step_count,
            'action_history': self.action_history
        }

        if details:
            result['details'] = details

        if start_time:
            elapsed = (datetime.now() - start_time).total_seconds()
            result['elapsed_seconds'] = elapsed

        return result

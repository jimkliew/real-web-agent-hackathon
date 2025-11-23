"""
Task Handler Manager
Coordinates task-specific handlers for optimized task execution
"""
import logging
from typing import Dict, List, Optional

from .task3_compose import ComposeEmailHandler
from .task4_count_starred import CountStarredHandler
from .task5_schedule import ScheduleEmailHandler
from .task6_search_status import SearchStatusHandler
from .task7_delete import DeleteEmailHandler
from .task8_clear_spam import ClearSpamHandler

logger = logging.getLogger(__name__)


class TaskHandlerManager:
    """
    Manages task-specific handlers and routes tasks to appropriate handlers
    Falls back to ReAct agent if no handler matches
    """

    def __init__(self):
        # Initialize all handlers
        # Order matters:
        # - ScheduleEmailHandler before ComposeEmailHandler (schedule is more specific)
        # - DeleteEmailHandler before ClearSpamHandler (specific before bulk)
        self.handlers = [
            ScheduleEmailHandler(),  # Task 5: Schedule email send
            ComposeEmailHandler(),   # Task 3: Compose email
            CountStarredHandler(),   # Task 4: Count starred
            SearchStatusHandler(),   # Task 6: Search email status
            DeleteEmailHandler(),    # Task 7: Delete specific email
            ClearSpamHandler(),      # Task 8: Bulk delete by sender
        ]

        logger.info(f"Initialized TaskHandlerManager with {len(self.handlers)} handlers")

    def get_action(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """
        Try to handle task with specialized handler
        Returns action dict if handler takes over, None if falling back to ReAct

        Args:
            goal: Task goal string
            elements: Available interactive elements
            current_state: Current page state

        Returns:
            Action dict or None (fall back to ReAct)
        """

        # Try each handler
        for handler in self.handlers:
            if handler.can_handle(goal):
                logger.info(f"✓ Task matched to handler: {handler.name}")

                try:
                    action = handler.execute(goal, elements, current_state)

                    if action:
                        logger.info(f"→ Handler action: {action.get('type', 'unknown')}")
                        return action
                    else:
                        logger.info(f"→ Handler returned None, continuing...")
                        # Handler wants to wait or observe, return None to let agent cycle

                except Exception as e:
                    logger.error(f"✗ Handler {handler.name} failed: {e}")
                    # Fall through to next handler or ReAct

        # No handler matched or all failed
        logger.info("✗ No handler matched, falling back to ReAct agent")
        return None

    def reset_handlers(self):
        """Reset all handler states (useful for new tasks)"""
        for handler in self.handlers:
            # Reinitialize to reset state
            handler.__init__()

        logger.info("Reset all handler states")

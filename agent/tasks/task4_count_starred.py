"""
Task 4 Handler: Count Starred Emails
Robust implementation for counting emails in specific categories
"""
import logging
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class CountStarredHandler(BaseTaskHandler):
    """
    Handles counting emails in categories (Starred, Sent, etc.)
    Pattern: "How many emails are in the X category?"
    """

    def __init__(self):
        super().__init__()
        self.state = 'navigate'  # States: navigate, count, report
        self.category = ''
        self.prev_element_count = 0
        self.counted = False

    def can_handle(self, goal: str) -> bool:
        """Detect count category tasks"""
        goal_lower = goal.lower()
        return ('how many' in goal_lower or 'count' in goal_lower) and \
               any(cat in goal_lower for cat in ['starred', 'sent', 'draft', 'trash', 'spam'])

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute count workflow"""

        # Parse goal to extract category
        if not self.category:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}", f"Category={self.category}")

        if self.state == 'navigate':
            return self._navigate_to_category(elements)

        elif self.state == 'count':
            return self._count_and_report(elements)

        return None

    def _parse_goal(self, goal: str):
        """Extract category from goal"""
        goal_lower = goal.lower()

        # Extract category name
        for cat in ['starred', 'sent', 'drafts', 'trash', 'spam', 'inbox']:
            if cat in goal_lower:
                self.category = cat.capitalize()
                break

        self.log_action("PARSED", f"Category={self.category}")

    def _navigate_to_category(self, elements: List[Dict]) -> Optional[Dict]:
        """Navigate to the target category"""

        # Find category menu item
        category_elem = None

        # Strategy 1: Exact match
        for elem in elements:
            if elem.get('role') == 'menuitem':
                name = elem.get('name', '').lower()
                if self.category.lower() in name:
                    category_elem = elem
                    break

        # Strategy 2: Partial match in any element
        if not category_elem:
            category_elem = self.find_element_by_text(elements, self.category)

        if category_elem:
            self.log_action("FOUND", f"{self.category} menu item: {category_elem['id']}")

            # Check if we've already clicked this (detect if state changed)
            current_count = len(elements)
            if self.detect_state_change(self.prev_element_count, current_count, threshold=5):
                # State changed, we're likely in the category now
                self.log_action("NAVIGATED", f"State changed, moving to count")
                self.state = 'count'
                return None  # Let count happen next cycle
            else:
                # Click to navigate
                self.prev_element_count = current_count
                return {
                    'type': 'click',
                    'element_id': category_elem['id']
                }

        self.log_action("NOT_FOUND", f"{self.category} menu item not found")
        return None

    def _count_and_report(self, elements: List[Dict]) -> Optional[Dict]:
        """Count emails and report the answer"""

        # Count email listitems
        count = self.count_email_listitems(elements)

        self.log_action("COUNTED", f"Found {count} emails in {self.category}")

        # Report the answer
        message = f"There are {count} emails in the {self.category} category"

        self.state = 'navigate'  # Reset for potential next task
        self.counted = True

        return {
            'type': 'send_msg_to_user',
            'message': message
        }

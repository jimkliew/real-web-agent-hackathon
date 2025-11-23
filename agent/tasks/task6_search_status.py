"""
Task 6 Handler: Search and Check Read Status
Finds emails by subject and reports their read/unread status
"""
import logging
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class SearchStatusHandler(BaseTaskHandler):
    """
    Handles finding emails and checking their status
    Pattern: "Find the email with subject X and tell me if it is read/unread"
    """

    def __init__(self):
        super().__init__()
        self.state = 'search'  # States: search, check_status, report
        self.search_subject = ''
        self.found_email = None

    def can_handle(self, goal: str) -> bool:
        """Detect search and status check tasks"""
        goal_lower = goal.lower()
        return ('find' in goal_lower or 'search' in goal_lower) and \
               ('read' in goal_lower or 'unread' in goal_lower)

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute search and status check workflow"""

        if not self.search_subject:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}", f"Searching for: {self.search_subject[:40]}...")

        if self.state == 'search':
            return self._search_for_email(elements)

        elif self.state == 'check_status':
            return self._check_read_status(elements)

        return None

    def _parse_goal(self, goal: str):
        """Extract search subject from goal"""
        import re

        # Extract subject from quotes
        match = re.search(r'subject\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if match:
            self.search_subject = match.group(1)
        else:
            # Try to extract from "Find the email" pattern
            match = re.search(r'email\s+(?:with\s+subject\s+)?["\']?([^"\']+)["\']?', goal, re.IGNORECASE)
            if match:
                self.search_subject = match.group(1)

        self.log_action("PARSED", f"Search subject: {self.search_subject}")

    def _search_for_email(self, elements: List[Dict]) -> Optional[Dict]:
        """Search for email in visible list"""

        # Strategy 1: Scan visible emails first
        for elem in elements:
            if elem.get('role') == 'listitem':
                name = elem.get('name', '')
                if self.search_subject.lower() in name.lower():
                    self.log_action("FOUND", f"Email in visible list: {elem['id']}")
                    self.found_email = elem
                    self.state = 'check_status'
                    return None  # Move to check status

        # Strategy 2: Use search box if email not visible
        search_box = self.find_element_by_pattern(elements, r'search', )
        if search_box:
            self.log_action("SEARCHING", f"Using search box: {search_box['id']}")
            return {
                'type': 'fill',
                'element_id': search_box['id'],
                'value': self.search_subject
            }

        # Strategy 3: Scroll to find more emails
        self.log_action("SCROLLING", "Email not found, scrolling down")
        return {'type': 'scroll', 'direction': 'down', 'amount': 500}

    def _check_read_status(self, elements: List[Dict]) -> Optional[Dict]:
        """Check if email is read or unread"""

        if not self.found_email:
            # Re-find the email in current elements
            for elem in elements:
                if elem.get('role') == 'listitem':
                    name = elem.get('name', '')
                    if self.search_subject.lower() in name.lower():
                        self.found_email = elem
                        break

        if not self.found_email:
            self.log_action("ERROR", "Lost track of email")
            self.state = 'search'
            return None

        # Determine read status from element attributes
        email_info = self.extract_email_info(self.found_email.get('name', ''))
        is_read = email_info.get('read', False)

        # Check aria-label for read/unread indicator
        name = self.found_email.get('name', '').lower()
        if 'unread' in name:
            is_read = False
        elif 'read' in name:
            is_read = True

        status = "read" if is_read else "unread"
        message = f"The email '{self.search_subject}' is marked as {status}"

        self.log_action("REPORTING", message)
        self.state = 'search'  # Reset for next task

        return {
            'type': 'send_msg_to_user',
            'message': message
        }

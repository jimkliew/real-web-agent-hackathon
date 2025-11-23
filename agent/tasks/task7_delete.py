"""
Task 7 Handler: Delete Specific Email
Deletes a specific email identified by subject line
"""
import logging
import re
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class DeleteEmailHandler(BaseTaskHandler):
    """
    Handles deleting a specific email by subject
    Pattern: "Delete the email with subject X" or "Remove email titled Y"
    Different from Task 8 (bulk delete by sender)
    """

    def __init__(self):
        super().__init__()
        self.state = 'search_email'  # States: search_email, select_email, delete
        self.target_subject = ''
        self.found_email = None
        self.search_filled = False

    def can_handle(self, goal: str) -> bool:
        """Detect delete specific email tasks"""
        goal_lower = goal.lower()

        # Match specific delete (not bulk delete)
        is_delete = ('delete' in goal_lower or 'remove' in goal_lower)
        has_subject = ('subject' in goal_lower or 'titled' in goal_lower or 'the email' in goal_lower)
        is_specific = ('the email' in goal_lower or 'this email' in goal_lower)

        # NOT bulk delete
        not_bulk = not ('all emails' in goal_lower or 'clear all' in goal_lower or
                       'emails from' in goal_lower)

        return is_delete and (has_subject or is_specific) and not_bulk

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute delete email workflow"""

        if not self.target_subject:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}", f"Target subject={self.target_subject}")

        if self.state == 'search_email':
            return self._search_for_email(elements)

        elif self.state == 'select_email':
            return self._select_email(elements)

        elif self.state == 'delete':
            return self._delete_email(elements)

        return None

    def _parse_goal(self, goal: str):
        """Extract target subject from goal"""

        # Strategy 1: Extract subject in quotes (handle escaped quotes)
        # Match both "text" and "text with \'escaped\' quotes"
        match = re.search(r'subject\s+["\'](.+?)["\']', goal, re.IGNORECASE)
        if match:
            # Unescape any escaped quotes
            self.target_subject = match.group(1).replace("\\'", "'").replace('\\"', '"')
            self.log_action("PARSED", f"Subject (quoted): {self.target_subject}")
            return

        # Strategy 2: Extract "titled X" pattern
        match = re.search(r'titled\s+["\'](.+?)["\']', goal, re.IGNORECASE)
        if match:
            self.target_subject = match.group(1).replace("\\'", "'").replace('\\"', '"')
            self.log_action("PARSED", f"Subject (titled): {self.target_subject}")
            return

        # Strategy 3: Extract unquoted subject after "subject"
        match = re.search(r'subject\s+(.+?)(?:\s+from|\s+to|$)', goal, re.IGNORECASE)
        if match:
            self.target_subject = match.group(1).strip()
            self.log_action("PARSED", f"Subject (unquoted): {self.target_subject}")
            return

        self.log_action("PARSE_FAILED", f"Could not extract subject from: {goal}")

    def _search_for_email(self, elements: List[Dict]) -> Optional[Dict]:
        """Search for the email with target subject"""

        if not self.target_subject:
            self.log_action("ERROR", "No target subject to search for")
            return None

        # Strategy 1: Look for email in visible list (partial match for truncated subjects)
        for elem in elements:
            if elem.get('role') == 'listitem':
                name = elem.get('name', '')
                # Check if subject matches (check both directions for partial match)
                # Handle truncated display by checking significant words
                significant_words = [word for word in self.target_subject.lower().split() if len(word) > 3]
                if significant_words and all(word in name.lower() for word in significant_words[:3]):
                    self.log_action("FOUND", f"Email in list: {elem['id']} - {name}")
                    self.found_email = elem
                    self.state = 'select_email'
                    return None  # Move to next state

        # Strategy 2: Use search box (look for textbox, not button)
        if not self.search_filled:
            # Look for search textbox specifically
            search_box = None
            for elem in elements:
                if elem.get('role') in ['textbox', 'searchbox']:
                    name = elem.get('name', '').lower()
                    if 'search' in name or 'mail' in name:
                        search_box = elem
                        break

            if search_box:
                self.log_action("SEARCHING", f"Using search box {search_box['id']} for: {self.target_subject}")
                self.search_filled = True
                return {
                    'type': 'fill',
                    'element_id': search_box['id'],
                    'text': self.target_subject
                }

        # Strategy 3: Scroll to find more emails
        self.log_action("SCROLLING", "Looking for more emails")
        return {'type': 'scroll', 'direction': 'down', 'amount': 300}

    def _select_email(self, elements: List[Dict]) -> Optional[Dict]:
        """Select the found email"""

        if not self.found_email:
            # Re-search
            self.state = 'search_email'
            return self._search_for_email(elements)

        # Click the email to select it
        self.log_action("SELECTING", f"Clicking email {self.found_email['id']}")
        self.state = 'delete'
        return {
            'type': 'click',
            'element_id': self.found_email['id']
        }

    def _delete_email(self, elements: List[Dict]) -> Optional[Dict]:
        """Delete the selected email"""

        # Strategy 1: Look for "Delete" button
        delete_btn = self.find_button(elements, 'Delete')
        if delete_btn:
            self.log_action("DELETING", f"Clicking delete button")
            self.state = 'search_email'  # Reset for next task
            return {
                'type': 'click',
                'element_id': delete_btn['id']
            }

        # Strategy 2: Look for "Move to trash" button
        trash_btn = self.find_button(elements, 'Move to trash')
        if trash_btn:
            self.log_action("DELETING", f"Clicking trash button")
            self.state = 'search_email'
            return {
                'type': 'click',
                'element_id': trash_btn['id']
            }

        # Strategy 3: Look for trash icon button
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '').lower()
                if 'trash' in name or 'delete' in name:
                    self.log_action("DELETING", f"Found delete-like button: {elem['id']}")
                    self.state = 'search_email'
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        self.log_action("NOT_FOUND", "Delete button not found")
        return None

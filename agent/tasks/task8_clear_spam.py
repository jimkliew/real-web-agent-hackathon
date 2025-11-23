"""
Task 8 Handler: Clear emails from specific sender
Deletes or moves to trash emails from a given sender
"""
import logging
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class ClearSpamHandler(BaseTaskHandler):
    """
    Handles clearing/deleting emails from specific senders
    Pattern: "Clear all emails from X to trash" or "Delete emails from Y"
    """

    def __init__(self):
        super().__init__()
        self.state = 'find_sender'  # States: find_sender, wait_search, select, delete
        self.sender = ''
        self.emails_to_delete = []
        self.search_attempted = False

    def can_handle(self, goal: str) -> bool:
        """Detect bulk delete by sender tasks (NOT single email delete)"""
        goal_lower = goal.lower()

        # Check for bulk delete keywords
        is_bulk = ('clear all' in goal_lower or 'delete all' in goal_lower or
                  'remove all' in goal_lower or 'clear emails' in goal_lower)

        # Check for sender specification
        has_sender = ('from' in goal_lower and 'sender' not in goal_lower) or 'emails from' in goal_lower

        # NOT single email delete
        not_single = not ('the email' in goal_lower or 'this email' in goal_lower or
                         'subject' in goal_lower or 'titled' in goal_lower)

        return (is_bulk and has_sender) or \
               ('trash' in goal_lower and 'emails from' in goal_lower and not_single)

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute delete workflow"""

        if not self.sender:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}", f"Sender={self.sender}, search_attempted={self.search_attempted}")

        if self.state == 'find_sender':
            return self._find_sender_emails(elements)

        elif self.state == 'wait_search':
            return self._wait_for_search_results(elements)

        elif self.state == 'select':
            return self._select_emails(elements)

        elif self.state == 'delete':
            return self._delete_selected(elements)

        return None

    def _parse_goal(self, goal: str):
        """Extract sender from goal"""
        import re

        # Extract sender name (typically in quotes or after "from")
        match = re.search(r'from\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if match:
            self.sender = match.group(1)
        else:
            # Try without quotes
            match = re.search(r'from\s+(\w+)', goal, re.IGNORECASE)
            if match:
                self.sender = match.group(1)

        self.log_action("PARSED", f"Sender: {self.sender}")

    def _find_sender_emails(self, elements: List[Dict]) -> Optional[Dict]:
        """Find all emails from the specified sender"""

        # Scan for emails from sender
        self.emails_to_delete = []

        for elem in elements:
            if elem.get('role') == 'listitem':
                name = elem.get('name', '')
                # Check if email is from the sender
                if f"Email from {self.sender}" in name:
                    self.emails_to_delete.append(elem)

        if self.emails_to_delete:
            self.log_action("FOUND", f"{len(self.emails_to_delete)} emails from {self.sender}")
            self.state = 'select'
            return None  # Move to selection

        # Try using search - look for search textbox specifically
        search_box = None
        for elem in elements:
            if elem.get('role') in ['textbox', 'searchbox']:
                name = elem.get('name', '').lower()
                if 'search' in name or 'mail' in name:
                    search_box = elem
                    break

        if search_box:
            self.log_action("SEARCHING", f"Using search textbox ID {search_box['id']} for: from:{self.sender}")
            self.search_attempted = True
            self.state = 'wait_search'  # Wait for search results
            return {
                'type': 'fill',
                'element_id': search_box['id'],
                'text': f"from:{self.sender}"
            }

        self.log_action("NOT_FOUND", f"No emails from {self.sender} and no search box")
        return None

    def _wait_for_search_results(self, elements: List[Dict]) -> Optional[Dict]:
        """Wait for search results and then look for emails"""

        # After search, look for emails from sender
        self.emails_to_delete = []

        for elem in elements:
            if elem.get('role') == 'listitem':
                name = elem.get('name', '')
                # Check if email is from the sender
                if f"Email from {self.sender}" in name:
                    self.emails_to_delete.append(elem)

        if self.emails_to_delete:
            self.log_action("FOUND_AFTER_SEARCH", f"{len(self.emails_to_delete)} emails from {self.sender}")
            self.state = 'select'
            return None  # Move to selection

        # No results found - submit search (press Enter)
        self.log_action("SUBMITTING_SEARCH", "Pressing Enter to submit search")
        self.state = 'find_sender'  # Try again after search completes
        return {
            'type': 'keyboard',
            'text': 'Enter'
        }

    def _select_emails(self, elements: List[Dict]) -> Optional[Dict]:
        """Select emails to delete (click checkboxes)"""

        if not self.emails_to_delete:
            # Re-scan in case elements changed
            return self._find_sender_emails(elements)

        self.log_action("SELECTING", f"Need to select {len(self.emails_to_delete)} emails")

        # Strategy 1: Look for "Select all" checkbox
        # GoMail typically has a select all checkbox at the top
        for elem in elements:
            if elem.get('role') == 'checkbox':
                name = elem.get('name', '').lower()
                if 'select all' in name or 'select' in name:
                    self.log_action("SELECT_ALL", f"Clicking select-all checkbox: {elem.get('name')}")
                    self.state = 'delete'
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        # Strategy 2: Find checkbox near first email
        # Look at elements around the first email ID
        first_email = self.emails_to_delete[0]
        first_email_id = int(first_email['id'])

        # Check elements with IDs nearby (typically checkbox is ID-1 or ID-2 before email)
        for elem in elements:
            if elem.get('role') == 'checkbox':
                elem_id = int(elem['id'])
                # Check if checkbox is within 10 IDs of the email
                if abs(elem_id - first_email_id) <= 10:
                    self.log_action("SELECTING", f"Clicking checkbox ID {elem_id} near email ID {first_email_id}")
                    self.state = 'delete'
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        # Strategy 3: Click the email itself to select it
        self.log_action("CLICKING_EMAIL", f"Clicking email {first_email['id']} to select")
        self.state = 'delete'
        return {
            'type': 'click',
            'element_id': first_email['id']
        }

    def _delete_selected(self, elements: List[Dict]) -> Optional[Dict]:
        """Delete the selected emails"""

        # Find delete/trash button
        delete_btn = self.find_button(elements, 'Delete')
        if not delete_btn:
            delete_btn = self.find_button(elements, 'Trash')
        if not delete_btn:
            delete_btn = self.find_button(elements, 'Move to trash')

        if delete_btn:
            self.log_action("DELETING", f"Clicking delete button")
            self.state = 'find_sender'  # Reset for next task
            return {
                'type': 'click',
                'element_id': delete_btn['id']
            }

        # Look for trash icon button
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '').lower()
                if 'trash' in name or 'delete' in name:
                    self.log_action("DELETING", "Found delete button")
                    self.state = 'find_sender'
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        self.log_action("NOT_FOUND", "Delete button not found")
        return None

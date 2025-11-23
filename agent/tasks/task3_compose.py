"""
Task 3 Handler: Compose Email
Robust implementation for composing emails with proper element detection
"""
import logging
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class ComposeEmailHandler(BaseTaskHandler):
    """
    Handles email composition tasks
    Pattern: "Compose a new email to X with subject Y and body Z"
    """

    def __init__(self):
        super().__init__()
        self.state = 'find_compose'  # States: find_compose, fill_to, fill_subject, fill_body, send
        self.recipient = ''
        self.subject = ''
        self.body = ''
        self.scroll_attempts = 0
        self.max_scroll_attempts = 3

    def can_handle(self, goal: str) -> bool:
        """Detect compose email tasks"""
        goal_lower = goal.lower()
        return ('compose' in goal_lower or 'new email' in goal_lower) and 'subject' in goal_lower

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute compose email workflow"""

        # Parse goal to extract recipient, subject, body
        if not self.recipient:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}", f"Recipient={self.recipient}, Subject={self.subject[:20]}...")

        # State machine execution
        if self.state == 'find_compose':
            return self._find_and_click_compose(elements)

        elif self.state == 'fill_to':
            return self._fill_recipient_field(elements)

        elif self.state == 'fill_subject':
            return self._fill_subject_field(elements)

        elif self.state == 'fill_body':
            return self._fill_body_field(elements)

        elif self.state == 'send':
            return self._click_send_button(elements)

        return None  # Fall back to ReAct

    def _parse_goal(self, goal: str):
        """Extract recipient, subject, body from goal text"""
        import re

        # Extract recipient (email address)
        email_match = re.search(r'[\w\.-]+@[\w\.-]+', goal)
        if email_match:
            self.recipient = email_match.group(0)

        # Extract subject (text in quotes or after "subject")
        subject_match = re.search(r'subject\s+"([^"]+)"', goal, re.IGNORECASE)
        if not subject_match:
            subject_match = re.search(r'subject\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if subject_match:
            self.subject = subject_match.group(1)

        # Extract body (text in quotes or after "body")
        body_match = re.search(r'body\s+"([^"]+)"', goal, re.IGNORECASE)
        if not body_match:
            body_match = re.search(r'body\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if body_match:
            self.body = body_match.group(1)

        self.log_action("PARSED", f"To={self.recipient}, Subj={self.subject}, Body={self.body[:30]}...")

    def _find_and_click_compose(self, elements: List[Dict]) -> Optional[Dict]:
        """Find and click the compose button"""

        # Strategy 1: Look for labeled compose button
        compose_btn = self.find_button(elements, 'Compose')
        if compose_btn:
            self.log_action("FOUND", f"Compose button: {compose_btn['id']}")
            self.state = 'fill_to'  # Move to next state
            return {
                'type': 'click',
                'element_id': compose_btn['id']
            }

        # Strategy 2: Look for compose-related buttons with context checking
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '').lower()
                # Check for compose-related keywords
                if any(word in name for word in ['compose', 'new email', 'new message', 'write email']):
                    # Exclude label-related buttons
                    if 'label' not in name:
                        self.log_action("FOUND", f"Compose button: {elem['id']} ({name})")
                        self.state = 'fill_to'
                        return {
                            'type': 'click',
                            'element_id': elem['id']
                        }

        # Strategy 3: Look for generic "New" or "Write" buttons as fallback
        # Only use if they don't contain exclusion keywords
        for btn_text in ['New', 'Write']:
            btn = self.find_button(elements, btn_text)
            if btn:
                # Double-check it's not a label button
                btn_name = btn.get('name', '').lower()
                if 'label' not in btn_name and 'folder' not in btn_name and 'category' not in btn_name:
                    self.log_action("FOUND", f"{btn_text} button: {btn['id']}")
                    self.state = 'fill_to'
                    self.scroll_attempts = 0
                    return {
                        'type': 'click',
                        'element_id': btn['id']
                    }

        # Strategy 4: Look for any button with "+" or similar compose indicators
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '')
                # Look for buttons with + or create/write indicators
                if name in ['+', '✏️', '✉️'] or 'create' in name.lower() or 'write' in name.lower():
                    self.log_action("FOUND", f"Create button: {elem['id']}")
                    self.state = 'fill_to'
                    self.scroll_attempts = 0
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        # Check scroll attempts
        self.scroll_attempts += 1
        if self.scroll_attempts >= self.max_scroll_attempts:
            self.log_action("FALLBACK", f"Max scroll attempts ({self.max_scroll_attempts}) reached, falling back to LLM")
            self.scroll_attempts = 0
            return None  # Fall back to LLM

        self.log_action("NOT_FOUND", f"Compose button not found (attempt {self.scroll_attempts}/{self.max_scroll_attempts})")
        return {'type': 'scroll', 'direction': 'up', 'amount': 300}

    def _fill_recipient_field(self, elements: List[Dict]) -> Optional[Dict]:
        """Fill the To/Recipient field"""

        # Look for "To" field
        to_field = self.find_input_field(elements, 'To')
        if not to_field:
            to_field = self.find_input_field(elements, 'Recipient')

        if to_field:
            self.log_action("FILLING", f"To field with {self.recipient}")
            self.state = 'fill_subject'  # Move to next state
            return {
                'type': 'fill',
                'element_id': to_field['id'],
                'value': self.recipient
            }

        # If To field not found, compose dialog may not be open yet
        self.log_action("WAITING", "To field not visible, waiting for compose dialog")
        if self.retry_count < 2:
            self.retry_count += 1
            return None  # Wait one more cycle
        else:
            # Give up on this approach
            self.retry_count = 0
            self.state = 'find_compose'  # Go back
            return None

    def _fill_subject_field(self, elements: List[Dict]) -> Optional[Dict]:
        """Fill the Subject field"""

        subject_field = self.find_input_field(elements, 'Subject')
        if subject_field:
            self.log_action("FILLING", f"Subject field with '{self.subject}'")
            self.state = 'fill_body'  # Move to next state
            return {
                'type': 'fill',
                'element_id': subject_field['id'],
                'value': self.subject
            }

        self.log_action("NOT_FOUND", "Subject field not found")
        return None

    def _fill_body_field(self, elements: List[Dict]) -> Optional[Dict]:
        """Fill the email body field"""

        # Look for body/message field (typically textarea or contenteditable)
        for elem in elements:
            if elem.get('role') in ['textbox', 'textarea']:
                name = elem.get('name', '').lower()
                if any(word in name for word in ['body', 'message', 'compose', 'email body']):
                    self.log_action("FILLING", f"Body field with message")
                    self.state = 'send'  # Move to next state
                    return {
                        'type': 'fill',
                        'element_id': elem['id'],
                        'value': self.body
                    }

        # If no explicit body field, try any large textbox
        textboxes = [e for e in elements if e.get('role') == 'textbox']
        if len(textboxes) >= 3:  # Assuming 3rd textbox is body (after To and Subject)
            self.log_action("FILLING", "Using 3rd textbox as body field")
            self.state = 'send'
            return {
                'type': 'fill',
                'element_id': textboxes[2]['id'],
                'value': self.body
            }

        self.log_action("NOT_FOUND", "Body field not found")
        return None

    def _click_send_button(self, elements: List[Dict]) -> Optional[Dict]:
        """Click the Send button"""

        send_btn = self.find_button(elements, 'Send')
        if send_btn:
            self.log_action("CLICKING", "Send button")
            # Reset state for potential next email
            self.state = 'find_compose'
            return {
                'type': 'click',
                'element_id': send_btn['id']
            }

        self.log_action("NOT_FOUND", "Send button not found")
        return None

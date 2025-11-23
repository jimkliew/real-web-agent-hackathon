"""
Base Task Handler - Abstract interface for task-specific handlers
Provides common utilities and patterns for robust task execution
"""
import logging
import re
from typing import Dict, List, Optional, Tuple
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseTaskHandler(ABC):
    """
    Abstract base class for task-specific handlers
    Each handler implements optimized logic for a specific task pattern
    """

    def __init__(self):
        self.name = self.__class__.__name__
        self.max_retries = 3
        self.retry_count = 0

    @abstractmethod
    def can_handle(self, goal: str) -> bool:
        """
        Determine if this handler can handle the given goal

        Args:
            goal: The task goal string

        Returns:
            True if this handler should be used for this task
        """
        pass

    @abstractmethod
    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """
        Execute the task using specialized logic

        Args:
            goal: The task goal string
            elements: Available interactive elements
            current_state: Current page state (url, text, etc.)

        Returns:
            Action dict if handler wants to take action, None if falling back to ReAct
        """
        pass

    # Utility methods

    def find_element_by_text(self, elements: List[Dict], text: str,
                            case_sensitive: bool = False) -> Optional[Dict]:
        """Find element containing specific text"""
        search_text = text if case_sensitive else text.lower()

        for elem in elements:
            elem_name = elem.get('name', '')
            elem_text = elem_name if case_sensitive else elem_name.lower()

            if search_text in elem_text:
                return elem
        return None

    def find_element_by_pattern(self, elements: List[Dict], pattern: str) -> Optional[Dict]:
        """Find element matching regex pattern"""
        for elem in elements:
            if re.search(pattern, elem.get('name', ''), re.IGNORECASE):
                return elem
        return None

    def find_elements_by_role(self, elements: List[Dict], role: str) -> List[Dict]:
        """Find all elements with specific role"""
        return [e for e in elements if e.get('role', '').lower() == role.lower()]

    def find_input_field(self, elements: List[Dict], label_text: str) -> Optional[Dict]:
        """Find input field by label or placeholder"""
        # Try exact label match
        for elem in elements:
            if elem.get('role') in ['textbox', 'searchbox']:
                name = elem.get('name', '').lower()
                if label_text.lower() in name:
                    return elem
        return None

    def find_button(self, elements: List[Dict], button_text: str) -> Optional[Dict]:
        """Find button by text or aria-label"""
        return self.find_element_by_text(elements, button_text)

    def count_email_listitems(self, elements: List[Dict]) -> int:
        """Count email list items (excluding menu items)"""
        count = 0
        for elem in elements:
            if elem.get('role') == 'listitem':
                name = elem.get('name', '')
                # Email listitems typically start with "Email from"
                if name.startswith('Email from'):
                    count += 1
        return count

    def extract_email_info(self, listitem_name: str) -> Dict[str, str]:
        """
        Parse email listitem name to extract sender, subject, etc.
        Format: "Email from [sender], [subject]"
        """
        info = {'sender': '', 'subject': '', 'read': False}

        # Parse "Email from X, Subject, read/unread"
        match = re.match(r'Email from ([^,]+),\s*(.+?)(?:,\s*(read|unread))?$', listitem_name)
        if match:
            info['sender'] = match.group(1).strip()
            info['subject'] = match.group(2).strip()
            if match.group(3):
                info['read'] = match.group(3) == 'read'

        return info

    def detect_state_change(self, old_count: int, new_count: int, threshold: int = 10) -> bool:
        """Detect if a significant state change occurred"""
        return abs(new_count - old_count) >= threshold

    def should_retry(self) -> bool:
        """Check if we should retry the action"""
        return self.retry_count < self.max_retries

    def log_action(self, action_type: str, details: str):
        """Log handler action"""
        logger.info(f"[{self.name}] {action_type}: {details}")

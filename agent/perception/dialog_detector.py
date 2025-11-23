"""
Dialog and Modal Detection
Detects when agent is trapped in dialogs/modals and provides escape actions
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class DialogDetector:
    """
    Detects dialog modals and provides escape strategies

    Common dialog patterns:
    - role="dialog"
    - Low element count (20-40 elements)
    - Close/Cancel/X buttons visible
    - Overlay/backdrop elements
    """

    def __init__(self):
        self.dialog_keywords = [
            'close', 'cancel', 'dismiss', 'x', '×', 'esc',
            'no thanks', 'not now', 'skip', 'later'
        ]

    def detect_dialog(self, elements: List[Dict], element_count: int) -> Optional[Dict]:
        """
        Detect if currently in a dialog modal

        Args:
            elements: List of interactive elements
            element_count: Total number of elements on page

        Returns:
            Dialog info dict if detected, None otherwise
        """

        # Check for dialog role
        dialog_elements = [
            el for el in elements
            if el.get('role') == 'dialog' or
               'dialog' in el.get('tag', '').lower() or
               'modal' in el.get('text', '').lower()
        ]

        if dialog_elements:
            logger.info(f"🚨 Dialog detected: {len(dialog_elements)} dialog elements found")

            # Find close button
            close_button = self.find_close_button(elements)

            return {
                'detected': True,
                'dialog_elements': dialog_elements,
                'close_button': close_button,
                'element_count': element_count,
                'reason': 'Dialog role detected'
            }

        # Check for suspiciously low element count
        if 20 < element_count < 50:
            logger.info(f"⚠️  Suspicious element count: {element_count} (checking for hidden dialog)")

            # Look for overlay/backdrop
            overlay = [
                el for el in elements
                if 'overlay' in el.get('text', '').lower() or
                   'backdrop' in el.get('text', '').lower() or
                   'mask' in el.get('text', '').lower()
            ]

            if overlay:
                close_button = self.find_close_button(elements)

                return {
                    'detected': True,
                    'dialog_elements': overlay,
                    'close_button': close_button,
                    'element_count': element_count,
                    'reason': 'Low element count + overlay detected'
                }

        return None

    def find_close_button(self, elements: List[Dict]) -> Optional[Dict]:
        """
        Find close/cancel/dismiss button in elements

        Priority:
        1. Button with 'close' in text/aria-label
        2. Button with 'cancel' in text
        3. Button with 'X' or '×' text
        4. Any button with close-like text
        """

        close_buttons = []

        for element in elements:
            if element.get('tag') not in ['button', 'a'] and element.get('role') not in ['button', 'link']:
                continue

            text = (element.get('text', '') or '').lower()
            aria_label = (element.get('aria_label', '') or '').lower()
            combined_text = f"{text} {aria_label}"

            # Check for close keywords
            for keyword in self.dialog_keywords:
                if keyword in combined_text:
                    priority = self._get_close_button_priority(keyword)
                    close_buttons.append((priority, element))
                    break

        if close_buttons:
            # Return highest priority close button
            close_buttons.sort(key=lambda x: x[0])
            chosen_button = close_buttons[0][1]

            logger.info(f"✅ Found close button: ID={chosen_button.get('id')}, Text='{chosen_button.get('text', '')[:30]}'")
            return chosen_button

        logger.warning("⚠️  No close button found in dialog")
        return None

    def _get_close_button_priority(self, keyword: str) -> int:
        """Get priority for close button keywords (lower = higher priority)"""

        priority_map = {
            'close': 1,
            'cancel': 2,
            'x': 3,
            '×': 3,
            'dismiss': 4,
            'esc': 5,
            'no thanks': 6,
            'not now': 7,
            'skip': 8,
            'later': 9
        }

        return priority_map.get(keyword, 10)

    def get_escape_action(self, dialog_info: Dict) -> Optional[Dict]:
        """
        Get action to escape from dialog

        Args:
            dialog_info: Dialog detection result

        Returns:
            Action dict to execute (click close button)
        """

        if not dialog_info or not dialog_info.get('detected'):
            return None

        close_button = dialog_info.get('close_button')

        if close_button:
            return {
                'type': 'click',
                'target': close_button.get('id'),
                'reasoning': f"Escaping dialog by clicking close button (ID: {close_button.get('id')})",
                'confidence': 0.9
            }

        # Fallback: try pressing Escape key
        logger.warning("⚠️  No close button found, trying Escape key")
        return {
            'type': 'keyboard',
            'key': 'Escape',
            'reasoning': 'Escaping dialog with Escape key (no close button found)',
            'confidence': 0.5
        }

    def should_escape_dialog(
        self,
        dialog_info: Dict,
        current_goal: str,
        consecutive_dialog_detections: int = 0
    ) -> bool:
        """
        Decide if we should escape this dialog

        Args:
            dialog_info: Dialog detection result
            current_goal: Current task goal
            consecutive_dialog_detections: How many times we've detected this dialog

        Returns:
            True if should escape, False if dialog is relevant to task
        """

        if not dialog_info or not dialog_info.get('detected'):
            return False

        # If we've seen this dialog multiple times, definitely escape
        if consecutive_dialog_detections >= 2:
            logger.info(f"🚨 Dialog seen {consecutive_dialog_detections} times - escaping!")
            return True

        # Check if dialog is relevant to current goal
        dialog_text = ' '.join([
            el.get('text', '')
            for el in dialog_info.get('dialog_elements', [])
        ]).lower()

        goal_lower = current_goal.lower()

        # If dialog mentions key terms from goal, might be relevant
        goal_keywords = goal_lower.split()[:5]  # First 5 words of goal
        relevant_keywords = [kw for kw in goal_keywords if len(kw) > 3]

        if any(keyword in dialog_text for keyword in relevant_keywords):
            logger.info(f"ℹ️  Dialog might be relevant to goal (contains keywords)")
            return False

        # Common dialogs to always escape
        escape_patterns = [
            'create label', 'new label', 'edit label',
            'cookie', 'gdpr', 'privacy policy',
            'newsletter', 'subscribe', 'notification',
            'advertisement', 'upgrade', 'premium'
        ]

        if any(pattern in dialog_text for pattern in escape_patterns):
            logger.info(f"🚫 Dialog is off-task (matches escape pattern) - escaping!")
            return True

        # Default: escape dialogs with low element counts
        if dialog_info.get('element_count', 100) < 35:
            logger.info(f"🚫 Dialog has low element count ({dialog_info.get('element_count')}) - likely not main UI")
            return True

        return False

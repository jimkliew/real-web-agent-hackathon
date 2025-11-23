"""
Action Mapper - Converts agent actions to browsergym format
Maps internal action representations to browsergym action strings
"""

from typing import Dict, List, Optional
import logging
import re

logger = logging.getLogger(__name__)


class ActionMapper:
    """
    Maps agent actions to browsergym action strings with proper element selection

    BrowserGym action format reference:
    - click("element_bid")  or  click("text to match")
    - fill("element_bid", "text")  or  fill("text to match", "text")
    - scroll(direction="down"|"up")
    - go_back()
    - send_msg_to_user("message")
    - noop()

    Key insight: browsergym accepts either:
    1. BID (browsergym_id) - most reliable
    2. Text content to match - fuzzy match
    """

    def __init__(self):
        """Initialize action mapper"""
        self.element_cache: Dict[str, Dict] = {}

    def update_element_cache(self, elements: List[Dict]) -> None:
        """
        Update cache of available elements

        Args:
            elements: List of element dictionaries with 'id', 'role', 'name', etc.
        """
        self.element_cache = {elem['id']: elem for elem in elements}
        logger.debug(f"Updated element cache with {len(self.element_cache)} elements")

    def map_to_browsergym(self, action: Dict) -> str:
        """
        Convert agent action to browsergym action string

        Args:
            action: Action dictionary with 'type' and action-specific parameters

        Returns:
            BrowserGym-compatible action string

        Examples:
            >>> mapper.map_to_browsergym({'type': 'click', 'element_id': 'elem_5'})
            'click("123")'  # where 123 is the BID

            >>> mapper.map_to_browsergym({'type': 'type', 'element_id': 'elem_0', 'text': 'hello'})
            'fill("456", "hello")'
        """
        if not isinstance(action, dict):
            logger.warning(f"Invalid action type: {type(action)}")
            return 'noop()'

        action_type = action.get('type', '').lower()

        try:
            if action_type == 'click':
                return self._map_click(action)
            elif action_type in ('type', 'fill'):
                return self._map_fill(action)
            elif action_type == 'scroll':
                return self._map_scroll(action)
            elif action_type == 'keyboard':
                return self._map_keyboard(action)
            elif action_type == 'go_back':
                return 'go_back()'
            elif action_type == 'send_msg_to_user':
                return self._map_send_msg(action)
            elif action_type == 'stop':
                # Stop is equivalent to sending completion message
                return 'send_msg_to_user("Task completed")'
            else:
                logger.warning(f"Unknown action type: {action_type}")
                return 'noop()'

        except Exception as e:
            logger.error(f"Error mapping action {action_type}: {e}", exc_info=True)
            return 'noop()'

    def _map_click(self, action: Dict) -> str:
        """
        Map click action

        Args:
            action: {'type': 'click', 'element_id': 'BID'}

        Returns:
            'click("BID")' where BID is the browsergym_id
        """
        element_id = action.get('element_id')

        if not element_id:
            logger.warning("Click action missing element_id")
            return 'noop()'

        # Look up element in cache
        element = self.element_cache.get(element_id)

        if not element:
            logger.warning(f"Element {element_id} not found in cache")
            return 'noop()'

        # Get BID (browsergym_id) - this is what browsergym expects
        bid = element.get('id')
        if not bid:
            logger.warning(f"Element {element_id} has no BID")
            return 'noop()'

        # BrowserGym's click() expects the BID directly
        return f'click("{bid}")'

    def _map_fill(self, action: Dict) -> str:
        """
        Map fill/type action

        Args:
            action: {'type': 'type', 'element_id': 'BID', 'text': 'value'}

        Returns:
            'fill("BID", "value")' where BID is the browsergym_id
        """
        element_id = action.get('element_id')
        text_to_type = action.get('text', '')

        if not element_id:
            logger.warning("Fill action missing element_id")
            return 'noop()'

        if not text_to_type:
            logger.warning("Fill action missing text")
            return 'noop()'

        # Look up element
        element = self.element_cache.get(element_id)
        if not element:
            logger.warning(f"Element {element_id} not found in cache")
            return 'noop()'

        # Get BID (browsergym_id)
        bid = element.get('id')
        if not bid:
            logger.warning(f"Element {element_id} has no BID")
            return 'noop()'

        # Escape text value
        safe_text = self._escape_string(text_to_type)

        # BrowserGym's fill() expects the BID directly
        return f'fill("{bid}", "{safe_text}")'

    def _map_scroll(self, action: Dict) -> str:
        """
        Map scroll action

        Args:
            action: {'type': 'scroll', 'direction': 'down'|'up', 'amount': 500}

        Returns:
            'scroll(delta_x, delta_y)' where delta_y is positive for down, negative for up
        """
        # BrowserGym scroll(delta_x, delta_y) requires two arguments
        # delta_x: horizontal scroll (0 for vertical-only)
        # delta_y: vertical scroll (positive=down, negative=up)

        direction = action.get('direction', 'down')
        amount = action.get('amount', 500)  # Default 500 pixels

        # Calculate deltas
        delta_x = 0  # No horizontal scrolling
        delta_y = amount if direction == 'down' else -amount

        return f'scroll({delta_x}, {delta_y})'

    def _map_keyboard(self, action: Dict) -> str:
        """
        Map keyboard action (press key)

        Args:
            action: {'type': 'keyboard', 'key': 'Enter'|'Escape'|'Tab'|etc}

        Returns:
            'press("key")' where key is the key name
        """
        key = action.get('key', 'Enter')

        # Normalize key names
        key_mapping = {
            'enter': 'Enter',
            'return': 'Enter',
            'esc': 'Escape',
            'escape': 'Escape',
            'tab': 'Tab',
            'space': ' ',
            'spacebar': ' ',
            'backspace': 'Backspace',
            'delete': 'Delete',
            'arrowup': 'ArrowUp',
            'arrowdown': 'ArrowDown',
            'arrowleft': 'ArrowLeft',
            'arrowright': 'ArrowRight'
        }

        # Normalize key name
        key_normalized = key_mapping.get(key.lower(), key)

        # BrowserGym's keyboard action format
        return f'press("{key_normalized}")'

    def _map_send_msg(self, action: Dict) -> str:
        """
        Map send_msg_to_user action

        Args:
            action: {'type': 'send_msg_to_user', 'message': 'text'}

        Returns:
            'send_msg_to_user("message")'
        """
        message = action.get('message', 'No message provided')
        safe_message = self._escape_string(message[:500])  # Limit message length
        return f'send_msg_to_user("{safe_message}")'

    def _escape_string(self, text: str) -> str:
        """
        Escape a string for safe use in browsergym action

        Args:
            text: String to escape

        Returns:
            Escaped string safe for embedding in action string
        """
        if not isinstance(text, str):
            text = str(text)

        # Escape backslashes first
        text = text.replace('\\', '\\\\')

        # Escape quotes
        text = text.replace('"', '\\"')

        # Remove newlines and tabs
        text = text.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')

        # Collapse multiple spaces
        text = re.sub(r'\s+', ' ', text)

        # Strip
        text = text.strip()

        return text

    def get_element_by_text(self, text: str, role: Optional[str] = None) -> Optional[Dict]:
        """
        Find an element by its text content

        Args:
            text: Text to search for
            role: Optional role filter (e.g., 'button', 'link')

        Returns:
            Element dictionary or None
        """
        text_lower = text.lower()

        for elem in self.element_cache.values():
            # Check name
            name = elem.get('name', '').lower()
            if text_lower in name:
                if role is None or elem.get('role', '').lower() == role.lower():
                    return elem

            # Check text field
            elem_text = elem.get('text', '').lower()
            if text_lower in elem_text:
                if role is None or elem.get('role', '').lower() == role.lower():
                    return elem

        return None

    def get_elements_by_role(self, role: str) -> List[Dict]:
        """
        Get all elements of a specific role

        Args:
            role: Role to filter by (e.g., 'button', 'textbox')

        Returns:
            List of matching elements
        """
        role_lower = role.lower()
        return [
            elem for elem in self.element_cache.values()
            if elem.get('role', '').lower() == role_lower
        ]

    def clear_cache(self) -> None:
        """Clear the element cache"""
        self.element_cache = {}
        logger.debug("Cleared element cache")

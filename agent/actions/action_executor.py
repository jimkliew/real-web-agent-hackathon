"""
Action Executor
Implements 5 core actions: click, type, scroll, go_back, send_msg
"""

from typing import Dict, Any, Optional
import asyncio
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ActionType(Enum):
    """Available action types"""
    CLICK = "click"
    TYPE = "type"
    SCROLL = "scroll"
    GO_BACK = "go_back"
    SEND_MSG = "send_msg_to_user"
    STOP = "stop"


class ActionExecutor:
    """
    Executes actions on the browser using Playwright
    Includes retry logic and error handling
    """

    def __init__(self, page, max_retries: int = 3, timeout: int = 10000):
        """
        Args:
            page: Playwright page object
            max_retries: Maximum retry attempts per action
            timeout: Timeout in milliseconds
        """
        self.page = page
        self.max_retries = max_retries
        self.timeout = timeout

    async def execute(self, action: Dict[str, Any], element_map: Dict = None) -> Dict[str, Any]:
        """
        Execute an action with retry logic

        Args:
            action: Dict with 'type' and action-specific parameters
            element_map: Map of element IDs to elements (from accessibility tree)

        Returns:
            Dict with 'success', 'message', and optional 'error'
        """
        action_type = action.get('type', '').lower()

        # Retry loop
        for attempt in range(self.max_retries):
            try:
                if action_type == ActionType.CLICK.value:
                    result = await self._execute_click(action, element_map)
                elif action_type == ActionType.TYPE.value:
                    result = await self._execute_type(action, element_map)
                elif action_type == ActionType.SCROLL.value:
                    result = await self._execute_scroll(action)
                elif action_type == ActionType.GO_BACK.value:
                    result = await self._execute_go_back()
                elif action_type == ActionType.SEND_MSG.value:
                    result = await self._execute_send_msg(action)
                elif action_type == ActionType.STOP.value:
                    result = {'success': True, 'message': 'Task completed'}
                else:
                    result = {
                        'success': False,
                        'error': f'Unknown action type: {action_type}'
                    }

                # If successful, return immediately
                if result.get('success'):
                    return result

                # If failed and not last attempt, retry
                if attempt < self.max_retries - 1:
                    logger.warning(f"Action failed (attempt {attempt + 1}/{self.max_retries}): {result.get('error')}")
                    await asyncio.sleep(1)  # Wait before retry
                    continue

                # Last attempt failed
                return result

            except Exception as e:
                error_msg = f"Error executing {action_type}: {str(e)}"
                logger.error(error_msg)

                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
                    continue

                return {'success': False, 'error': error_msg}

        return {'success': False, 'error': 'Max retries exceeded'}

    async def _execute_click(self, action: Dict, element_map: Dict) -> Dict:
        """Execute click action"""
        element_id = action.get('element_id')

        if not element_id:
            return {'success': False, 'error': 'No element_id provided'}

        # Try to find element by ID first
        if element_map and element_id in element_map:
            element_info = element_map[element_id]

            # Try different selectors
            selectors = self._build_selectors(element_info)

            for selector in selectors:
                try:
                    await self.page.click(selector, timeout=self.timeout)
                    return {
                        'success': True,
                        'message': f'Clicked element {element_id}'
                    }
                except Exception as e:
                    continue

            return {
                'success': False,
                'error': f'Could not find element {element_id} to click'
            }

        return {'success': False, 'error': f'Element {element_id} not in map'}

    async def _execute_type(self, action: Dict, element_map: Dict) -> Dict:
        """Execute type action"""
        element_id = action.get('element_id')
        text = action.get('text', '')

        if not element_id:
            return {'success': False, 'error': 'No element_id provided'}

        if not text:
            return {'success': False, 'error': 'No text provided'}

        if element_map and element_id in element_map:
            element_info = element_map[element_id]
            selectors = self._build_selectors(element_info)

            for selector in selectors:
                try:
                    # Clear first, then type
                    await self.page.fill(selector, '', timeout=self.timeout)
                    await self.page.type(selector, text, timeout=self.timeout)
                    return {
                        'success': True,
                        'message': f'Typed "{text}" into element {element_id}'
                    }
                except Exception as e:
                    continue

            return {
                'success': False,
                'error': f'Could not find element {element_id} to type into'
            }

        return {'success': False, 'error': f'Element {element_id} not in map'}

    async def _execute_scroll(self, action: Dict) -> Dict:
        """Execute scroll action"""
        direction = action.get('direction', 'down')
        amount = action.get('amount', 500)

        try:
            if direction == 'down':
                await self.page.evaluate(f'window.scrollBy(0, {amount})')
            elif direction == 'up':
                await self.page.evaluate(f'window.scrollBy(0, -{amount})')
            else:
                return {'success': False, 'error': f'Unknown scroll direction: {direction}'}

            # Wait for any dynamic content to load
            # Longer wait for splash screens (detected by low scroll amounts or early steps)
            await asyncio.sleep(2.5)

            return {
                'success': True,
                'message': f'Scrolled {direction} by {amount}px'
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}

    async def _execute_go_back(self) -> Dict:
        """Execute go back action"""
        try:
            await self.page.go_back(timeout=self.timeout)
            await asyncio.sleep(1)  # Wait for page load
            return {'success': True, 'message': 'Navigated back'}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    async def _execute_send_msg(self, action: Dict) -> Dict:
        """Execute send message action"""
        message = action.get('message', '')
        return {
            'success': True,
            'message': f'Message to user: {message}',
            'user_message': message
        }

    def _build_selectors(self, element_info: Dict) -> list:
        """
        Build multiple selector strategies for finding element
        Returns list of selectors to try in order
        """
        selectors = []
        attrs = element_info.get('attrs', {})

        # Strategy 1: ID selector (most reliable)
        if 'id' in attrs:
            selectors.append(f"#{attrs['id']}")

        # Strategy 2: Name selector
        if 'name' in attrs:
            tag = element_info.get('tag', '')
            selectors.append(f"{tag}[name='{attrs['name']}']")

        # Strategy 3: Aria-label
        if 'aria-label' in attrs:
            selectors.append(f"[aria-label='{attrs['aria-label']}']")

        # Strategy 4: Text content (for buttons, links)
        text = element_info.get('text', '')
        if text:
            tag = element_info.get('tag', '')
            if tag in ['button', 'a']:
                # Use text content
                selectors.append(f"{tag}:has-text('{text[:50]}')")

        # Strategy 5: Type + placeholder (for inputs)
        if 'type' in attrs and 'placeholder' in attrs:
            selectors.append(f"input[type='{attrs['type']}'][placeholder='{attrs['placeholder']}']")

        # Strategy 6: Class-based (less reliable but worth trying)
        if 'class' in attrs:
            classes = attrs['class'].split()[:2]  # Use first 2 classes
            if classes:
                selector = ''.join([f'.{c}' for c in classes])
                selectors.append(selector)

        return selectors

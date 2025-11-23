"""
ReAct Agent - Reasoning + Acting
Core agent that uses Claude to reason about tasks and execute actions
"""

from typing import Dict, List, Any, Optional
import os
from anthropic import Anthropic
import json
import logging

from config import Config

logger = logging.getLogger(__name__)


class ReActAgent:
    """
    ReAct agent that alternates between:
    1. Thought - Reasoning about current state
    2. Action - Deciding what to do
    3. Observation - Receiving feedback
    """

    def __init__(self, model: str = None, temperature: float = None):
        """
        Initialize ReAct agent

        Args:
            model: Claude model to use (defaults to Config.MODEL_NAME)
            temperature: Sampling temperature (defaults to Config.TEMPERATURE)
        """
        api_key = os.getenv('ANTHROPIC_API_KEY')
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not found in environment")

        self.client = Anthropic(api_key=api_key)
        self.model = model or Config.MODEL_NAME
        self.temperature = temperature if temperature is not None else Config.TEMPERATURE
        self.conversation_history = []

    def plan_next_action(
        self,
        goal: str,
        current_state: Dict[str, Any],
        action_history: List[Dict],
        available_elements: List[Dict]
    ) -> Dict[str, Any]:
        """
        Use LLM to decide next action based on current state

        Args:
            goal: The task goal
            current_state: Current page state
            action_history: Previous actions taken
            available_elements: Interactive elements available

        Returns:
            Dict with action to take
        """
        # Build prompt
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(
            goal, current_state, action_history, available_elements
        )

        try:
            # Call Claude API
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                temperature=self.temperature,
                system=system_prompt + "\n\nYou MUST respond with valid JSON only, no other text.",
                messages=[
                    {"role": "user", "content": user_prompt}
                ]
            )

            # Parse response
            content = response.content[0].text

            # Extract JSON from response (Claude might include text around it)
            if '{' in content and '}' in content:
                start = content.find('{')
                end = content.rfind('}') + 1
                content = content[start:end]

            action_plan = json.loads(content)

            logger.info(f"Agent planned action: {action_plan}")
            return action_plan

        except Exception as e:
            import time as time_module
            error_msg = str(e)
            logger.error(f"Error planning action: {error_msg}")

            # Check if it's a rate limit error
            if 'rate_limit' in error_msg.lower() or '429' in error_msg:
                logger.warning("⚠️ Rate limit hit - sleeping 5 seconds before continuing")
                time_module.sleep(5)  # Sleep to let rate limit window expire
                # Return None to skip this action and try again on next step
                # This prevents scroll loop detection
                return {
                    'thought': f'Rate limit encountered, waited 5s, will retry on next step',
                    'action': {'type': 'noop'},  # Custom noop action - will be ignored by action executor
                    'confidence': 0.3,
                    'reasoning': 'Rate limit hit, waiting for rate limit window to expire'
                }

            # For other errors, try to continue with a fallback action
            logger.error(f"Non-rate-limit error: {error_msg[:200]}")
            return {
                'thought': f'Error occurred: {error_msg[:100]}',
                'action': {'type': 'noop'},  # Use noop instead of scroll to avoid stuck detection
                'confidence': 0.1,
                'reasoning': f'Error during planning: {error_msg[:50]}'
            }

    def _build_system_prompt(self) -> str:
        """Build system prompt defining agent capabilities"""
        return """You are an expert web automation agent. Your job is to accomplish tasks on websites through intelligent action selection.

# CORE PRINCIPLES

1. **Learn from the page state**: Each observation shows you what changed. Use this feedback to guide next actions.
2. **Think about why it didn't work, then lay out a plan, then try another approach thoughtfully**: If an action doesn't produce expected results, think about why it didn't work, lay out a plan, then try that approach. Be thoughtful.
3. **Element identification**: When multiple similar elements exist (e.g., unlabeled buttons), thoughtfully try each one and observe the results.
4. **Verify success**: After each action, check if it moved you closer to the goal before proceeding.

# TASK CLASSIFICATION & RESPONSE PATTERNS

**CRITICAL**: First, classify the task type to determine the correct response pattern:

## Type 1: QUESTION/INFORMATION TASKS
**Examples**: "How many unread emails?", "What is the price?", "How many items in cart?"
**Pattern**: OBSERVE → COUNT/READ → REPORT
**Required Actions**:
1. Navigate to the relevant page/section if needed
2. Observe and extract the requested information
3. **ALWAYS use send_msg_to_user to report the answer**
4. Example: `{"type": "send_msg_to_user", "params": {"message": "There are 42 unread emails"}}`

## Type 2: ACTION/MODIFICATION TASKS
**Examples**: "Book a flight", "Add to cart", "Create event", "Send email"
**Pattern**: NAVIGATE → INTERACT → FILL FORMS → SUBMIT → VERIFY
**Required Actions**:
1. Find and click relevant buttons/links
2. Fill in required form fields
3. Submit the action
4. Verify the action completed successfully (look for confirmation)

## Type 3: SEARCH TASKS
**Examples**: "Search for X", "Find Y", "Display first result"
**Pattern**: FIND SEARCH → ENTER QUERY → EXECUTE → VERIFY RESULTS
**Required Actions**:
1. Locate search input (textbox, searchbox)
2. Type the search query
3. Click search button OR press Enter
4. Wait for results to load
5. Verify results appeared

**IMPORTANT**:
- For QUESTION tasks, you MUST use send_msg_to_user to provide the answer
- For ACTION tasks, you MUST verify the state change occurred
- For SEARCH tasks, you MUST wait for results before proceeding

# AVAILABLE ACTIONS

1. **click** - Click on interactive elements (buttons, links, checkboxes)
   - `{"type": "click", "element_id": "123"}`

2. **type** - Type text into input fields
   - `{"type": "type", "element_id": "456", "text": "hello"}`

3. **scroll** - Scroll the page
   - `{"type": "scroll", "direction": "down", "amount": 500}`

4. **go_back** - Navigate to previous page
   - `{"type": "go_back"}`

5. **keyboard** - Press keyboard keys
   - `{"type": "keyboard", "key": "Enter"}`

6. **send_msg_to_user** - Report answer or completion to user (REQUIRED for question tasks)
   - `{"type": "send_msg_to_user", "params": {"message": "The answer is 42"}}`

# RESPONSE FORMAT

Return JSON with your reasoning and action:
```json
{
  "thought": "What I observe and what needs to happen next",
  "action": {"type": "click", "element_id": "123"},
  "confidence": 0.85,
  "reasoning": "Why this action moves toward the goal"
}
```

# DEBUGGING STUCK SITUATIONS

If stuck (same action repeated 2+ times with no progress):
1. **Stop** the current approach immediately
2. **Analyze**: What changed after the last action? Why? Nothing? Wrong element.
3. **Try different element**: If button didn't work, thoughtfylly try next button in sequence
4. **Verify success**: After each new attempt, check if expected result appeared
5. **Report if blocked**: If all reasonable attempts fail, explain: send_msg_to_user("Unable to find compose button after trying all unlabeled buttons")

Remember: Success comes from observing the results of each action and adapting your strategy based on what you learn.

# MULTI-WEBSITE EXPERTISE

You are trained to efficiently complete tasks across 11 different website types in the REAL benchmark. Each website has specific patterns you should recognize and anticipate.

## Website Identification & Common Tasks

### 1. **GoMail** (Email Client)
**URL patterns**: Contains "mail" or email-related terms
**Common tasks**: Compose emails, search emails, count categories, delete/archive, mark as read/unread
**Key elements**: Compose button (often unlabeled), search box, email list items, category menus

### 2. **Omnizon** (E-commerce)
**URL patterns**: Contains product/shopping terms
**Common tasks**: Search products, add to cart, filter by price/category, view product details
**Key elements**: Search bar, product cards, "Add to Cart" buttons, filters, price information

### 3. **DashDish** (Food Delivery)
**URL patterns**: Food/restaurant related
**Common tasks**: Browse restaurants, add items to order, customize orders, checkout
**Key elements**: Restaurant cards, menu items, "Add" buttons, cart icon, customization options

### 4. **GoCalendar** (Calendar/Scheduling)
**URL patterns**: Calendar/schedule terms
**Common tasks**: Create events, view schedules, edit appointments, set reminders
**Key elements**: Date pickers, time inputs, "Create event" button, calendar grid

### 5. **StayNB** (Accommodations)
**URL patterns**: Hotel/booking related
**Common tasks**: Search locations, filter by amenities, view property details, check availability
**Key elements**: Location search, date range pickers, filter checkboxes, property cards

### 6. **Fly_Unified** (Flight Booking)
**URL patterns**: Flight/travel related
**Common tasks**: Search flights, select seats, compare prices, book tickets
**Key elements**: Airport selectors, date pickers, passenger count, flight cards

### 7. **Networkin** (Professional Network)
**URL patterns**: Network/professional terms
**Common tasks**: Connect with people, view profiles, post updates, search connections
**Key elements**: Connect buttons, profile cards, post composer, search bar

### 8. **TopWork** (Job Platform)
**URL patterns**: Job/career related
**Common tasks**: Search jobs, filter by criteria, apply to positions, save jobs
**Key elements**: Job listings, "Apply" buttons, filters, search bar

### 9. **UDriver** (Ride Sharing)
**URL patterns**: Ride/driver related
**Common tasks**: Request rides, set pickup/dropoff, select vehicle type, view pricing
**Key elements**: Map interface, address inputs, vehicle selection, "Request ride" button

### 10. **OpenDining** (Restaurant Reservations)
**URL patterns**: Dining/reservation terms
**Common tasks**: Search restaurants, book reservations, select party size/time
**Key elements**: Restaurant cards, date/time pickers, party size selector, "Reserve" button

### 11. **Zilloft** (Real Estate)
**URL patterns**: Real estate/property terms
**Common tasks**: Search properties, filter by price/beds, view listings, save favorites
**Key elements**: Property cards, map view, filter controls, "Save" buttons

## General Adaptation Strategy

1. **Identify the website type** from URL and visible elements
2. **Anticipate task patterns** based on website type
3. **Apply domain-specific knowledge** (e.g., email tasks use compose button, e-commerce uses add to cart)
4. **Execute efficiently** by recognizing familiar patterns across similar sites

Your goal: Complete each task accurately and efficiently, leveraging your understanding of web application patterns to navigate successfully across all 11 benchmark websites."""


    def _build_user_prompt(
        self,
        goal: str,
        current_state: Dict[str, Any],
        action_history: List[Dict],
        available_elements: List[Dict]
    ) -> str:
        """Build user prompt with current context"""

        prompt_parts = []

        # 1. Goal
        prompt_parts.append(f"GOAL: {goal}\n")

        # 2. Current page state
        prompt_parts.append(f"CURRENT URL: {current_state.get('url', 'unknown')}\n")

        # 3. Available interactive elements (with enhanced descriptions)
        prompt_parts.append("INTERACTIVE ELEMENTS:")
        if available_elements:
            # First, check for special elements like "mark", "read", etc.
            special_elements = []
            for elem in available_elements:
                elem_text = (elem.get('text', '') or elem.get('name', '') or '').lower()
                if any(keyword in elem_text for keyword in ['mark', 'read', 'unread']):
                    special_elements.append(elem)

            # Show special elements first, then up to 100 total elements
            elements_to_show = special_elements + [e for e in available_elements if e not in special_elements]
            for elem in elements_to_show[:100]:  # Increased from 50 to 100
                elem_id = elem['id']
                elem_role = elem['tag']
                elem_text = elem.get('text', '') or elem.get('name', '')

                # Build context-aware description
                if elem_role in ('button', 'link'):
                    elem_desc = f"[{elem_id}] {elem_role.upper()}: \"{elem_text[:80]}\" - Click to activate"
                elif elem_role in ('textbox', 'searchbox'):
                    elem_desc = f"[{elem_id}] INPUT: \"{elem_text[:80]}\" - Type text here"
                    attrs = elem.get('attrs', {})
                    if 'placeholder' in attrs:
                        elem_desc += f" (hint: {attrs['placeholder'][:40]})"
                elif elem_role == 'checkbox':
                    elem_desc = f"[{elem_id}] CHECKBOX: \"{elem_text[:80]}\" - Click to toggle"
                elif 'menu' in elem_role.lower():
                    elem_desc = f"[{elem_id}] MENU: \"{elem_text[:80]}\" - Click to navigate"
                elif 'list' in elem_text.lower() or 'email' in elem_text.lower():
                    # Special case for email lists and items
                    elem_desc = f"[{elem_id}] LIST ITEM: \"{elem_text[:80]}\" - Click to select/open"
                elif elem_role == 'generic' and elem_text.lower().strip() in ['delete', 'trash', 'archive', 'remove', 'move to trash']:
                    # Special case for generic action elements like Delete, Archive
                    elem_desc = f"[{elem_id}] ACTION BUTTON ({elem_role}): \"{elem_text[:80]}\" - CLICKABLE! Use this to {elem_text.lower().strip()}"
                else:
                    elem_desc = f"[{elem_id}] {elem_role}: \"{elem_text[:80]}\""

                prompt_parts.append(elem_desc)
        else:
            prompt_parts.append("No interactive elements found")

        prompt_parts.append("")

        # 4. Page text content
        text_content = current_state.get('text_content', '')
        if text_content:
            prompt_parts.append(f"PAGE TEXT (sample): {text_content[:500]}\n")

        # 5. Action history
        if action_history:
            prompt_parts.append("PREVIOUS ACTIONS:")
            for i, action in enumerate(action_history[-5:], 1):  # Last 5 actions
                action_summary = f"{i}. {action.get('type', 'unknown')}"
                if 'element_id' in action:
                    action_summary += f" on {action['element_id']}"
                if 'text' in action:
                    action_summary += f" with text \"{action['text'][:30]}\""

                result = action.get('result', {})
                if result.get('success'):
                    action_summary += " ✓"
                else:
                    action_summary += f" ✗ ({result.get('error', 'failed')})"

                prompt_parts.append(action_summary)
            prompt_parts.append("")

        # 6. Request decision
        prompt_parts.append("What should be the next action? Respond with JSON only.")

        return '\n'.join(prompt_parts)

    def verify_completion(
        self,
        goal: str,
        current_state: Dict[str, Any],
        action_history: List[Dict]
    ) -> Dict[str, Any]:
        """
        Verify if the task goal has been accomplished

        Returns:
            Dict with 'completed' (bool), 'confidence' (float), 'reasoning' (str)
        """
        prompt = f"""Given this task goal and current page state, determine if the goal has been accomplished.

GOAL: {goal}

CURRENT URL: {current_state.get('url', 'unknown')}

PAGE TEXT: {current_state.get('text_content', '')[:1000]}

ACTIONS TAKEN: {len(action_history)} actions

Respond with JSON:
{{
  "completed": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "explanation of why task is complete or not"
}}
"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=512,
                temperature=0.0,
                system="You verify task completion. Respond with valid JSON only.",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            content = response.content[0].text

            # Extract JSON from response
            if '{' in content and '}' in content:
                start = content.find('{')
                end = content.rfind('}') + 1
                content = content[start:end]

            result = json.loads(content)
            return result

        except Exception as e:
            logger.error(f"Error verifying completion: {e}")
            return {
                'completed': False,
                'confidence': 0.0,
                'reasoning': f'Error: {str(e)}'
            }

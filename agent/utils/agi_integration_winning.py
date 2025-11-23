"""
AGI Integration for Winning Web Agent (Opus 4.1 + Accessibility Tree)
Uses the standalone winning_agent.py logic integrated with REAL harness
"""

import os
import json
from typing import Dict, List, Tuple
from playwright.sync_api import Page
from anthropic import Anthropic


class WinningAgentArgs:
    """Agent configuration for REAL harness"""
    def __init__(self, agent_name: str, model_name: str, anthropic_api_key: str):
        self.agent_name = agent_name
        self.model_name = model_name
        self.anthropic_api_key = anthropic_api_key

    def make_agent(self):
        """Factory method required by REAL harness"""
        return WinningAgent(self)


class WinningAgent:
    """
    Winning Web Agent implementation using:
    - Claude Opus 4.1 for superior reasoning
    - Accessibility tree parsing with smart filtering
    - Multi-strategy element clicking
    - Dropout pattern instructions
    """

    def __init__(self, args: WinningAgentArgs):
        self.model = args.model_name
        self.client = Anthropic(api_key=args.anthropic_api_key)
        self.action_history = []

    def get_action(self, obs: Dict) -> Tuple[str, Dict]:
        """
        Main entry point called by REAL harness

        Returns: (action_str, action_dict)
        """

        page = obs.get('page')  # Playwright page object
        goal = obs.get('goal', obs.get('task', ''))

        # Extract elements with smart filtering
        elements = self._get_filtered_elements(page)

        # Call Claude Opus 4.1 for decision
        action_decision = self._call_llm(page, goal, elements)

        # Convert to REAL harness format
        action_str, action_dict = self._format_action(action_decision)

        # Track history
        self.action_history.append(action_str)

        return action_str, action_dict

    def _get_filtered_elements(self, page: Page) -> List[Dict]:
        """Extract and filter interactive elements"""
        try:
            # Get accessibility snapshot
            snapshot = page.accessibility.snapshot()

            INTERACTIVE_ROLES = {
                'button', 'link', 'textbox', 'checkbox',
                'combobox', 'menuitem', 'option', 'listbox',
                'searchbox', 'tab', 'radio', 'img', 'heading'
            }

            elements = []
            element_id = 1

            def traverse(node, depth=0):
                nonlocal element_id
                if not node:
                    return

                role = node.get('role', '')
                name = node.get('name', '')
                value = node.get('value', '')

                if role.lower() in INTERACTIVE_ROLES:
                    elements.append({
                        'id': element_id,
                        'role': role,
                        'name': name,
                        'value': value,
                        'depth': depth
                    })
                    element_id += 1

                for child in node.get('children', []):
                    traverse(child, depth + 1)

            traverse(snapshot)

            # Smart filtering
            prioritized = []
            links = []

            for elem in elements:
                if not elem['name'] or len(elem['name'].strip()) == 0:
                    continue

                role = elem['role'].lower()
                if role in ['button', 'textbox', 'searchbox', 'combobox', 'checkbox', 'radio']:
                    prioritized.append(elem)
                elif role == 'link' and len(prioritized) < 20:
                    links.append(elem)

            filtered = (prioritized[:20] + links[:5])

            if len(filtered) > 0:
                print(f"✅ Filtered from {len(elements)} to {len(filtered)} elements")
                return filtered

            # DOM fallback
            if len(elements) == 0:
                print("⚠️ Accessibility tree empty, trying DOM fallback...")
                return self._get_elements_from_dom(page)

            return elements

        except Exception as e:
            print(f"⚠️ Error in element extraction: {e}")
            return self._get_elements_from_dom(page)

    def _get_elements_from_dom(self, page: Page) -> List[Dict]:
        """DOM fallback with smart filtering"""
        try:
            js_code = """
            () => {
                const elements = [];
                let id = 1;

                const selectors = 'button, a[href], input, select, textarea, [role="button"], [onclick]';
                document.querySelectorAll(selectors).forEach(el => {
                    const rect = el.getBoundingClientRect();
                    if (rect.width === 0 || rect.height === 0) return;

                    const style = window.getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden') return;

                    const text = el.textContent.trim();
                    if (text.length > 200) return;

                    el.setAttribute('data-agent-id', id);

                    elements.push({
                        id: id++,
                        role: el.getAttribute('role') || el.tagName.toLowerCase(),
                        name: text.substring(0, 100) ||
                              el.getAttribute('aria-label') ||
                              el.getAttribute('title') ||
                              el.getAttribute('placeholder') || '',
                        value: el.value || '',
                        depth: 0
                    });
                });

                return elements;
            }
            """

            elements = page.evaluate(js_code)

            # Same smart filtering
            prioritized = []
            links = []

            for elem in elements:
                if not elem['name'] or len(elem['name'].strip()) == 0:
                    continue

                role = elem['role'].lower()
                if role in ['button', 'input', 'textarea', 'select', 'searchbox', 'combobox']:
                    prioritized.append(elem)
                elif len(prioritized) < 20:
                    links.append(elem)

            result = (prioritized[:20] + links[:5])
            print(f"✅ DOM fallback: Filtered from {len(elements)} to {len(result)} elements")
            return result

        except Exception as e:
            print(f"⚠️ DOM fallback failed: {e}")
            return []

    def _call_llm(self, page: Page, goal: str, elements: List[Dict]) -> Dict:
        """Call Claude Opus 4.1 for next action"""

        url = page.url

        # Format elements for prompt
        elements_text = "\n".join([
            f"[{e['id']}] {e['role']} \"{e['name'][:50]}\" {('(value: ' + e['value'] + ')') if e.get('value') else ''}"
            for e in elements[:30]
        ])

        # Format history
        history_text = "\n".join(self.action_history[-5:]) if self.action_history else "(no actions yet)"

        prompt = f"""You are an expert web automation agent. Your goal is to complete the task by interacting with the website.

**GOAL:** {goal}

**CURRENT URL:** {url}

**AVAILABLE ELEMENTS (Accessibility Tree):**
{elements_text}

**PREVIOUS ACTIONS:**
{history_text}

**CRITICAL INSTRUCTIONS:**

1. **Dropdown Pattern:** When you type in a search/combobox and options appear:
   - Look for NEW elements with role "option" or "listbox"
   - Click the OPTION element (e.g., [25] option "Product Name"), NOT the combobox again
   - Example: After typing "laptop", click [25] option "Dell Laptop", not [10] combobox

2. **Action Indeterminacy:** After each action, the page may still be loading. I will handle waiting for networkidle.

3. **Modals & Overlays:** If you see "close", "dismiss", or "x" buttons, click them first to clear overlays.

4. **Stuck Prevention:** Don't repeat the same action more than once. If previous action was "click [5]", don't do "click [5]" again.

5. **Termination:** When task is complete, output {{"action": "done"}}

**OUTPUT FORMAT (JSON only, no explanation):**

{{"action": "click|type|select|goto|done", "element_id": <number>, "value": "<text for type/select>"}}
"""

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = message.content[0].text.strip()

            # Extract JSON
            if '```json' in response_text:
                response_text = response_text.split('```json')[1].split('```')[0].strip()
            elif '```' in response_text:
                response_text = response_text.split('```')[1].split('```')[0].strip()

            decision = json.loads(response_text)
            print(f"🤖 Agent decision: {json.dumps(decision, indent=2)}")

            return decision

        except Exception as e:
            print(f"❌ LLM call failed: {e}")
            return {"action": "done"}

    def _format_action(self, decision: Dict) -> Tuple[str, Dict]:
        """Convert decision to REAL harness format"""

        action_type = decision.get('action', 'done')

        if action_type == 'done':
            return 'stop()', {}

        elif action_type == 'click':
            elem_id = decision.get('element_id', 0)
            return f'click("{elem_id}")', {'action': 'click', 'element_id': elem_id}

        elif action_type == 'type':
            elem_id = decision.get('element_id', 0)
            value = decision.get('value', '')
            return f'fill("{elem_id}", "{value}")', {'action': 'fill', 'element_id': elem_id, 'value': value}

        elif action_type == 'select':
            elem_id = decision.get('element_id', 0)
            value = decision.get('value', '')
            return f'select_option("{elem_id}", "{value}")', {'action': 'select_option', 'element_id': elem_id, 'value': value}

        elif action_type == 'goto':
            url = decision.get('value', '')
            return f'goto("{url}")', {'action': 'goto', 'url': url}

        else:
            return 'stop()', {}


# Export for REAL harness
CustomAgentArgs = WinningAgentArgs
CustomAgent = WinningAgent

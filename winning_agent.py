#!/usr/bin/env python3
"""
WINNING WEB AGENT FOR REAL BENCHMARK
Uses Accessibility Tree + Set-of-Marks + Claude Opus 4.1
"""

import os
import json
import time
from typing import Dict, List, Optional, Tuple
from playwright.sync_api import sync_playwright, Page, Browser
from anthropic import Anthropic

# ============================================================================
# CONFIGURATION
# ============================================================================

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    raise ValueError("❌ ANTHROPIC_API_KEY environment variable not set!")

# Use Claude Opus 4.1 for superior reasoning
MODEL = "claude-3-7-sonnet-20250219"

# Maximum steps before giving up
MAX_STEPS = 10

# History to track last N actions (prevent loops)
HISTORY_SIZE = 5


# ============================================================================
# ACCESSIBILITY TREE PARSING (THE SECRET SAUCE)
# ============================================================================

def get_accessibility_tree(page: Page) -> List[Dict]:
    """
    Extract simplified accessibility tree with only interactive elements.
    Falls back to DOM parsing if accessibility tree is empty.

    Returns list of dicts: {id: int, role: str, name: str, value: str}
    """
    try:
        # Get full accessibility snapshot
        snapshot = page.accessibility.snapshot()

        # Roles we care about (interactive elements only)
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

            # Filter to interactive elements only
            if role.lower() in INTERACTIVE_ROLES:
                elements.append({
                    'id': element_id,
                    'role': role,
                    'name': name,
                    'value': value,
                    'depth': depth
                })
                element_id += 1

            # Recursively traverse children
            for child in node.get('children', []):
                traverse(child, depth + 1)

        traverse(snapshot)

        # Smart filtering: prioritize buttons, inputs over links
        # Skip elements with empty names
        prioritized = []
        links = []

        for elem in elements:
            # Skip elements with no useful name/text
            if not elem['name'] or len(elem['name'].strip()) == 0:
                continue

            role = elem['role'].lower()
            if role in ['button', 'textbox', 'searchbox', 'combobox', 'checkbox', 'radio']:
                prioritized.append(elem)
            elif role == 'link' and len(prioritized) < 20:
                links.append(elem)

        # Return 20 priority + 5 links = 25 total
        filtered = (prioritized[:20] + links[:5])

        if len(filtered) > 0:
            print(f"✅ Filtered from {len(elements)} to {len(filtered)} priority elements")
            return filtered

        # Fallback: If no elements found, try DOM parsing
        if len(elements) == 0:
            print("⚠️ Accessibility tree empty, falling back to DOM parsing...")
            return get_elements_from_dom(page)

        # If filtering was too aggressive, return all elements (shouldn't happen)
        print(f"⚠️ Filtering removed all elements, returning all {len(elements)} elements")
        return elements

    except Exception as e:
        print(f"⚠️ Error getting accessibility tree: {e}")
        # Try DOM fallback
        return get_elements_from_dom(page)


def get_elements_from_dom(page: Page) -> List[Dict]:
    """
    Fallback: Extract interactive elements directly from DOM.
    IMPROVED: Better filtering, adds bid attribute for reliable clicking
    """
    try:
        js_code = """
        () => {
            const elements = [];
            let id = 1;

            // Select all interactive elements
            const selectors = 'button, a[href], input, select, textarea, [role="button"], [onclick]';
            document.querySelectorAll(selectors).forEach(el => {
                // Skip hidden elements
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return;

                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') return;

                // Skip navigation/footer clutter (heuristic)
                const text = el.textContent.trim();
                if (text.length > 200) return; // Skip very long text (likely not a button)

                // Add bid attribute for reliable clicking
                el.setAttribute('data-agent-id', id);

                elements.push({
                    id: id++,
                    role: el.getAttribute('role') || el.tagName.toLowerCase(),
                    name: text.substring(0, 100) ||
                          el.getAttribute('aria-label') ||
                          el.getAttribute('title') ||
                          el.getAttribute('placeholder') ||
                          el.getAttribute('name') || '',
                    value: el.value || '',
                    depth: 0,
                    bid: id - 1  // BrowserGym-style bid
                });
            });

            return elements;
        }
        """

        elements = page.evaluate(js_code)

        # Smart filtering: prioritize buttons, inputs over links
        prioritized = []
        links = []

        for elem in elements:
            # Skip elements with no useful name/text
            if not elem['name'] or len(elem['name'].strip()) == 0:
                continue

            role = elem['role'].lower()
            if role in ['button', 'input', 'textarea', 'select', 'searchbox', 'combobox']:
                prioritized.append(elem)
            elif len(prioritized) < 20:  # Only add links if we need more elements
                links.append(elem)

        # Return top priority elements first, then links, limit to 25 total
        result = (prioritized[:20] + links[:5])
        print(f"✅ Filtered from {len(elements)} to {len(result)} priority elements")
        return result

    except Exception as e:
        print(f"⚠️ DOM fallback also failed: {e}")
        return []


def format_elements_for_llm(elements: List[Dict]) -> str:
    """
    Format element list as clean text for LLM.

    Format: [ID] Role "Name" Value
    """
    if not elements:
        return "No interactive elements found."

    lines = []
    for elem in elements[:50]:  # Limit to first 50 to save tokens
        name = elem['name'][:50] if elem['name'] else ''
        value = elem['value'][:30] if elem['value'] else ''

        line = f"[{elem['id']}] {elem['role']}"
        if name:
            line += f' "{name}"'
        if value:
            line += f' = {value}'

        lines.append(line)

    return '\n'.join(lines)


def inject_element_labels(page: Page, elements: List[Dict]):
    """
    Inject visual labels on page (Set-of-Marks approach).
    Overlay element IDs as red badges for visual debugging.
    """
    try:
        # JavaScript to add labels
        js_code = """
        (elements) => {
            // Remove existing labels
            document.querySelectorAll('.agent-label').forEach(el => el.remove());

            // Add new labels
            elements.forEach(elem => {
                try {
                    // Find element by accessibility name (approximate)
                    const candidates = document.querySelectorAll(`[aria-label*="${elem.name}"], [title*="${elem.name}"], button, a, input`);

                    if (candidates.length > 0) {
                        const target = candidates[0];
                        const rect = target.getBoundingClientRect();

                        if (rect.width > 0 && rect.height > 0) {
                            const label = document.createElement('div');
                            label.className = 'agent-label';
                            label.textContent = elem.id;
                            label.style.position = 'fixed';
                            label.style.left = rect.left + 'px';
                            label.style.top = rect.top + 'px';
                            label.style.background = 'red';
                            label.style.color = 'white';
                            label.style.padding = '2px 6px';
                            label.style.fontSize = '12px';
                            label.style.fontWeight = 'bold';
                            label.style.borderRadius = '3px';
                            label.style.zIndex = '999999';
                            label.style.pointerEvents = 'none';
                            document.body.appendChild(label);
                        }
                    }
                } catch (e) {}
            });
        }
        """

        page.evaluate(js_code, elements[:20])  # Label first 20 elements
    except Exception as e:
        # Non-critical - labels are just for debugging
        pass


# ============================================================================
# ACTION EXECUTION
# ============================================================================

def execute_action(page: Page, action: Dict, elements: List[Dict]) -> Tuple[bool, str]:
    """
    Execute action from LLM response.

    Returns: (success: bool, message: str)
    """
    action_type = action.get('action', '').lower()
    element_id = action.get('element_id')
    value = action.get('value', '')

    try:
        # Find element by ID
        target_elem = None
        for elem in elements:
            if elem['id'] == element_id:
                target_elem = elem
                break

        if not target_elem and action_type != 'goto':
            return False, f"Element #{element_id} not found"

        # Execute based on action type
        if action_type == 'click':
            # Find by accessibility name
            name = target_elem['name']

            # Try multiple strategies
            success = False

            # Strategy 1: By data-agent-id (most reliable for DOM elements)
            try:
                page.click(f'[data-agent-id="{element_id}"]', timeout=5000)
                success = True
            except Exception:
                pass

            # Strategy 2: By aria-label
            if not success and name:
                try:
                    page.click(f'[aria-label="{name}"]', timeout=5000)
                    success = True
                except Exception:
                    pass

            # Strategy 3: By button/link text (exact match)
            if not success and name:
                try:
                    page.get_by_role(target_elem['role'], name=name, exact=True).click(timeout=5000)
                    success = True
                except Exception:
                    pass

            # Strategy 4: By partial text (last resort)
            if not success and name and len(name) > 3:
                try:
                    page.get_by_text(name[:50], exact=False).first.click(timeout=5000)
                    success = True
                except Exception:
                    pass

            if not success:
                return False, f"Could not click element #{element_id} '{name[:30]}'"

            # Wait for navigation/network to settle
            page.wait_for_load_state("networkidle", timeout=10000)
            return True, f"Clicked [{element_id}] {name[:50]}"

        elif action_type == 'type':
            name = target_elem['name']

            # Find input field and type
            try:
                # Try by role
                page.get_by_role(target_elem['role'], name=name).fill(value, timeout=5000)
            except:
                # Try by placeholder
                try:
                    page.get_by_placeholder(name).fill(value, timeout=5000)
                except:
                    # Try generic input
                    page.locator(f'input[type="text"], input[type="search"], textarea').first.fill(value, timeout=5000)

            # Small delay for UI to update
            time.sleep(0.5)
            return True, f"Typed '{value}' into [{element_id}] {name}"

        elif action_type == 'select':
            name = target_elem['name']

            # Click dropdown option
            try:
                page.get_by_role('option', name=value).click(timeout=5000)
            except:
                try:
                    page.select_option(f'[aria-label="{name}"]', label=value, timeout=5000)
                except:
                    return False, f"Could not select '{value}' in [{element_id}]"

            page.wait_for_load_state("networkidle", timeout=10000)
            return True, f"Selected '{value}' in [{element_id}] {name}"

        elif action_type == 'goto':
            url = action.get('url', value)
            page.goto(url, wait_until="networkidle", timeout=30000)
            return True, f"Navigated to {url}"

        elif action_type == 'submit':
            # Press Enter to submit form
            page.keyboard.press('Enter')
            page.wait_for_load_state("networkidle", timeout=10000)
            return True, "Submitted form"

        elif action_type == 'done':
            return True, "Task marked as complete"

        else:
            return False, f"Unknown action type: {action_type}"

    except Exception as e:
        return False, f"Action failed: {str(e)[:100]}"


# ============================================================================
# LLM AGENT REASONING
# ============================================================================

def call_agent_llm(
    goal: str,
    url: str,
    elements_text: str,
    history: List[str],
    step: int
) -> Optional[Dict]:
    """
    Call Claude Opus 4.1 to decide next action.

    Returns: action dict or None if failed
    """
    client = Anthropic(api_key=ANTHROPIC_API_KEY)

    # Build history text
    history_text = '\n'.join(history[-HISTORY_SIZE:]) if history else "No previous actions"

    # Craft the prompt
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

Examples:
- {{"action": "click", "element_id": 12}}
- {{"action": "type", "element_id": 5, "value": "laptop"}}
- {{"action": "select", "element_id": 8, "value": "Option 2"}}
- {{"action": "goto", "url": "https://example.com"}}
- {{"action": "done"}}

Now output your next action as JSON:"""

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=500,
            temperature=0.0,
            messages=[{
                "role": "user",
                "content": prompt
            }]
        )

        # Parse response
        text = response.content[0].text.strip()

        # Extract JSON (handle markdown code blocks)
        if '```' in text:
            # Extract from code block
            import re
            match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
            if match:
                text = match.group(1)

        action = json.loads(text)

        print(f"🤖 Agent decision: {json.dumps(action, indent=2)}")
        return action

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse LLM response as JSON: {text}")
        return None
    except Exception as e:
        print(f"❌ LLM call failed: {e}")
        return None


# ============================================================================
# MAIN AGENT LOOP
# ============================================================================

def run_agent(start_url: str, goal: str, headless: bool = False):
    """
    Main agent execution loop.
    """
    print("="*70)
    print("🚀 WINNING WEB AGENT")
    print("="*70)
    print(f"🎯 Goal: {goal}")
    print(f"🌍 Start URL: {start_url}")
    print(f"🤖 Model: {MODEL}")
    print(f"📊 Max Steps: {MAX_STEPS}")
    print("="*70)
    print()

    history = []

    with sync_playwright() as p:
        # Launch browser (headless=False to see it work!)
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={'width': 1280, 'height': 720},
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        )
        page = context.new_page()

        # Navigate to start URL
        print(f"📍 Navigating to {start_url}...")
        page.goto(start_url, wait_until="networkidle", timeout=30000)
        print(f"✅ Loaded: {page.url}\n")

        # Main loop
        for step in range(1, MAX_STEPS + 1):
            print(f"\n{'='*70}")
            print(f"STEP {step}/{MAX_STEPS}")
            print(f"{'='*70}")

            # Get current state
            current_url = page.url
            print(f"📍 URL: {current_url}")

            # Extract accessibility tree
            print("🔍 Extracting accessibility tree...")
            elements = get_accessibility_tree(page)
            print(f"✅ Found {len(elements)} interactive elements")

            if len(elements) == 0:
                print("❌ No interactive elements found - page may not be loaded properly")
                break

            # Inject visual labels (optional, for debugging)
            inject_element_labels(page, elements)

            # Format for LLM
            elements_text = format_elements_for_llm(elements)

            # Call agent LLM
            print("🤖 Calling Claude Opus 4.1 for next action...")
            action = call_agent_llm(goal, current_url, elements_text, history, step)

            if not action:
                print("❌ Failed to get action from LLM")
                break

            # Check for completion
            if action.get('action') == 'done':
                print("\n✅ Agent marked task as COMPLETE!")
                print(f"📊 Completed in {step} steps")
                break

            # Execute action
            print(f"⚡ Executing action: {action}")
            success, message = execute_action(page, action, elements)

            if success:
                print(f"✅ {message}")
                history.append(f"Step {step}: {message} -> {page.url}")
            else:
                print(f"❌ {message}")
                history.append(f"Step {step}: FAILED - {message}")

            # Small delay between actions
            time.sleep(1)

        else:
            print(f"\n⚠️ Reached max steps ({MAX_STEPS}) without completion")

        # Keep browser open for inspection (only in interactive mode)
        # if not headless:
        #     print("\n🔍 Browser kept open for inspection. Press Enter to close...")
        #     input()

        browser.close()

    print("\n" + "="*70)
    print("🏁 AGENT FINISHED")
    print("="*70)


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import sys

    # Check for command line args or prompt user
    if len(sys.argv) >= 3:
        start_url = sys.argv[1]
        goal = sys.argv[2]
    else:
        print("🎯 WINNING WEB AGENT - REAL Benchmark")
        print("="*70)
        print()

        start_url = input("Enter START_URL (e.g., https://evals-udriver.vercel.app/): ").strip()
        goal = input("Enter GOAL (e.g., Book a ride from A to B): ").strip()

        if not start_url or not goal:
            print("❌ Both START_URL and GOAL are required!")
            sys.exit(1)

    # Run agent
    run_agent(start_url, goal, headless=False)

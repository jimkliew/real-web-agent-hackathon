"""
AGI SDK Integration
Implements Agent interface for AGI benchmarking
"""

import logging
import time
import dataclasses
from typing import Optional

from agisdk.REAL.browsergym.experiments import Agent, AbstractAgentArgs
from agisdk.REAL.browsergym.utils.obs import flatten_axtree_to_str
from agent.perception.accessibility_tree import AccessibilityTreeParser
from agent.core.react_agent import ReActAgent

logger = logging.getLogger(__name__)


@dataclasses.dataclass
class CustomAgentArgs(AbstractAgentArgs):
    """Configuration for our custom agent"""
    agent_name: str = "CustomReActAgent"
    model_name: str = "gpt-4o-mini"
    openai_api_key: Optional[str] = None

    def make_agent(self) -> Agent:
        """Create and return agent instance"""
        return CustomAgent(
            model_name=self.model_name,
            openai_api_key=self.openai_api_key
        )


class CustomAgent(Agent):
    """
    Our custom agent integrated with AGI SDK
    Uses ReAct reasoning with accessibility tree parsing
    """

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        openai_api_key: Optional[str] = None
    ):
        super().__init__()
        self.model_name = model_name

        # Initialize components
        self.parser = AccessibilityTreeParser()
        self.react_agent = ReActAgent(model=model_name)

        # State tracking
        self.action_history = []
        self.step_count = 0
        self.session_start_time = time.time()
        self.last_observation = None
        self.goal = None

    def obs_preprocessor(self, obs: dict) -> dict:
        """
        Preprocess observation from browsergym
        Extracts accessibility tree and relevant info
        """
        try:
            # Extract goal
            goal_object = obs.get("goal_object", {})
            self.goal = goal_object.get("text", "") if isinstance(goal_object, dict) else str(goal_object)

            # Get accessibility tree - it may be in different formats
            axtree_obj = obs.get("axtree_object", {})
            try:
                if isinstance(axtree_obj, dict) and 'nodes' in axtree_obj:
                    # Use our flatten function
                    axtree_str = flatten_axtree_to_str(axtree_obj)
                else:
                    # Fallback: convert to string
                    axtree_str = str(axtree_obj)[:2000]
            except Exception as axtree_error:
                logger.warning(f"Error flattening axtree: {axtree_error}")
                axtree_str = ""

            # Get chat messages for additional context
            chat_messages = obs.get("chat_messages", [])
            chat_text = "\n".join([msg.get("message", "") for msg in chat_messages if isinstance(msg, dict)])

            # Our custom parsing
            current_state = {
                'url': obs.get('url', 'unknown'),
                'axtree': axtree_str,
                'text_content': (axtree_str[:800] + "\n" + chat_text[:200]) if axtree_str else chat_text[:1000],
                'last_action': obs.get('last_action', ''),
                'last_action_error': obs.get('last_action_error', ''),
                'elements': []  # Will be populated from axtree
            }

            # Store for metrics
            self.last_observation = obs

            return current_state

        except Exception as e:
            logger.error(f"Error preprocessing observation: {e}", exc_info=True)
            return {
                'url': 'unknown',
                'axtree': '',
                'text_content': '',
                'elements': []
            }

    def get_action(self, obs: dict) -> tuple:
        """
        Get next action from agent
        This is called by the AGI SDK environment

        Returns:
            Tuple of (action_string, agent_info_dict)
        """
        try:
            self.step_count += 1
            logger.info(f"Step {self.step_count}")

            # Preprocess observation
            current_state = self.obs_preprocessor(obs)

            # Parse interactive elements from axtree
            elements = self._parse_elements_from_axtree(current_state.get('axtree', ''))
            current_state['elements'] = elements

            # Use ReAct agent to decide next action
            action_plan = self.react_agent.plan_next_action(
                goal=self.goal or "Complete the task",
                current_state=current_state,
                action_history=self.action_history,
                available_elements=elements
            )

            # Record action
            agent_info = {
                'step': self.step_count,
                'thought': action_plan.get('thought', ''),
                'confidence': action_plan.get('confidence', 0.0),
                'reasoning': action_plan.get('reasoning', '')
            }

            self.action_history.append({
                **agent_info,
                'action': action_plan.get('action', {})
            })

            # Convert our action format to browsergym format
            browsergym_action = self._convert_to_browsergym_action(
                action_plan.get('action', {})
            )

            logger.info(f"Action: {browsergym_action}")

            # Return tuple as required by browsergym
            return browsergym_action, agent_info

        except Exception as e:
            logger.error(f"Error getting action: {e}", exc_info=True)
            # Return a safe default action with info
            return "noop()", {'error': str(e)}

    def _parse_elements_from_axtree(self, axtree_str: str) -> list:
        """
        Parse interactive elements from accessibility tree string
        Simple version - just extract visible elements
        """
        elements = []

        # Split by lines and look for interactive elements
        lines = axtree_str.split('\n')
        elem_id = 0

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Look for common interactive patterns
            is_interactive = any(keyword in line.lower() for keyword in [
                'button', 'link', 'input', 'textbox', 'search', 'click',
                'submit', 'form', 'checkbox', 'radio'
            ])

            if is_interactive:
                elements.append({
                    'id': f'elem_{elem_id}',
                    'tag': 'interactive',
                    'text': line[:100],
                    'attrs': {}
                })
                elem_id += 1

        return elements[:30]  # Limit to 30 elements

    def _convert_to_browsergym_action(self, action: dict) -> str:
        """
        Convert our action format to browsergym action string

        BrowserGym action format:
        - click("element text")
        - fill("element text", "text to type")
        - scroll(direction="down")
        - go_back()
        - send_msg_to_user("message")
        """
        action_type = action.get('type', 'noop')

        if action_type == 'click':
            # Extract element text from our element_id
            element_id = action.get('element_id', '')
            # Find element in last action history
            if self.action_history:
                last_state_elements = []
                for hist in reversed(self.action_history):
                    if 'elements' in hist:
                        last_state_elements = hist.get('elements', [])
                        break

                # Find matching element
                for elem in last_state_elements:
                    if elem['id'] == element_id:
                        text = elem.get('text', '')[:50]
                        return f'click("{text}")'

            # Fallback
            return 'noop()'

        elif action_type == 'type':
            element_id = action.get('element_id', '')
            text_to_type = action.get('text', '')

            # Similar to click, find element text
            element_text = "input"
            return f'fill("{element_text}", "{text_to_type}")'

        elif action_type == 'scroll':
            direction = action.get('direction', 'down')
            return f'scroll(direction="{direction}")'

        elif action_type == 'go_back':
            return 'go_back()'

        elif action_type == 'send_msg_to_user':
            message = action.get('message', 'Task complete')
            return f'send_msg_to_user("{message}")'

        elif action_type == 'stop':
            return 'send_msg_to_user("Task completed")'

        else:
            return 'noop()'

    def close(self):
        """Called when agent session is complete"""
        if self.last_observation:
            success = self.last_observation.get('success', None)
            reward = self.last_observation.get('reward', 0)
            time_taken = time.time() - self.session_start_time

            logger.info(f"Session complete - Success: {success}, Steps: {self.step_count}, Time: {time_taken:.1f}s")

        super().close()

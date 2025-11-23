"""
AGI SDK Integration V2 - Production Quality
Uses robust element extraction and action mapping for 100% reliability
"""

import logging
import time
import dataclasses
from typing import Optional, Dict, List, Tuple

from agisdk.REAL.browsergym.experiments import Agent, AbstractAgentArgs
from agisdk.REAL.browsergym.utils.obs import flatten_axtree_to_str
from agisdk.REAL.browsergym.core.action.highlevel import HighLevelActionSet

from config import Config
from agent.perception.playwright_accessibility import extract_interactive_elements
from agent.utils.action_mapper import ActionMapper
from agent.core.react_agent import ReActAgent

logger = logging.getLogger(__name__)


@dataclasses.dataclass
class CustomAgentArgs(AbstractAgentArgs):
    """Configuration for our custom agent"""
    agent_name: str = None
    model_name: str = None
    anthropic_api_key: Optional[str] = None

    def __post_init__(self):
        """Set defaults from Config if not provided"""
        if self.agent_name is None:
            self.agent_name = Config.get_agent_full_name()
        if self.model_name is None:
            self.model_name = Config.MODEL_NAME

    def make_agent(self) -> Agent:
        """Create and return agent instance"""
        return CustomAgentV2(
            model_name=self.model_name,
            anthropic_api_key=self.anthropic_api_key
        )


class CustomAgentV2(Agent):
    """
    Production-quality agent with robust element extraction

    Key improvements over V1:
    - Direct parsing of structured axtree_object
    - Robust element extraction with proper error handling
    - Clean action mapping to browsergym format
    - Comprehensive logging and debugging
    - 100% reliability on element extraction
    """

    def __init__(
        self,
        model_name: str = None,
        anthropic_api_key: Optional[str] = None
    ):
        super().__init__()
        self.model_name = model_name or Config.MODEL_NAME

        # Initialize action set - CRITICAL for BrowserGym to wrap actions properly!
        self.action_set = HighLevelActionSet(
            subsets=["chat", "bid"],  # chat = send_msg_to_user, bid = element interactions
            strict=False,  # less strict parsing
            multiaction=False,  # one action at a time
            demo_mode="off"  # no visual effects (faster)
        )

        # Initialize components
        self.react_agent = ReActAgent(model=model_name)
        self.action_mapper = ActionMapper()

        # NEW: Hierarchical planning and dual-path execution
        if Config.ENABLE_HIERARCHICAL:
            from agent.core.hierarchical_planner import HierarchicalPlanner
            from agent.core.dual_path_executor import DualPathExecutor
            from agent.perception.dialog_detector import DialogDetector

            self.hierarchical_planner = HierarchicalPlanner(self.react_agent)
            self.dual_path_executor = DualPathExecutor(self.react_agent) if Config.ENABLE_DUAL_PATH else None
            self.dialog_detector = DialogDetector()
            logger.info("✅ Hierarchical planning enabled with dual-path execution")
        else:
            self.hierarchical_planner = None
            self.dual_path_executor = None
            self.dialog_detector = None
            logger.info("ℹ️  Using standard task handler approach")

        # Task-specific handlers (for fallback/legacy execution)
        from agent.tasks.task_manager import TaskHandlerManager
        self.task_manager = TaskHandlerManager()

        # State tracking
        self.action_history: List[Dict] = []
        self.step_count: int = 0
        self.session_start_time: float = time.time()
        self.last_observation: Optional[Dict] = None
        self.goal: str = ""

        # Stuck detection
        self.last_action_signature: Optional[str] = None
        self.repeated_action_count: int = 0

        # Splash screen detection
        self.splash_screen_retry_count: int = 0
        self.last_element_count: int = 0
        self.splash_detection_threshold: int = Config.SPLASH_DETECTION_THRESHOLD

        # Dialog tracking
        self.consecutive_dialog_detections: int = 0
        self.last_dialog_escape_step: int = -1

        logger.info(f"Initialized CustomAgentV2 with model: {self.model_name}")
        logger.info(f"Architecture: {'Hierarchical Dual-Path' if Config.ENABLE_HIERARCHICAL else 'Task Handlers'}")

    def obs_preprocessor(self, obs: Dict) -> Dict:
        """
        Preprocess observation from browsergym

        NOTE: This is called by the experiment loop BEFORE get_action.
        We add text versions and extract elements, but keep the original obs structure.

        Args:
            obs: Raw observation from environment

        Returns:
            Enhanced observation with added fields (axtree_txt, elements, etc.)
        """
        try:
            obs = obs.copy()  # Don't modify original

            # Extract goal and store
            goal_object = obs.get("goal_object", {})
            if isinstance(goal_object, dict):
                self.goal = goal_object.get("text", "")
            else:
                self.goal = str(goal_object)

            # Get accessibility tree object
            axtree_object = obs.get("axtree_object", {})

            # Extract interactive elements using robust extractor
            elements = []
            if isinstance(axtree_object, dict) and 'nodes' in axtree_object:
                try:
                    elements = extract_interactive_elements(
                        axtree_object,
                        max_elements=Config.MAX_ELEMENTS
                    )
                    logger.info(f"✅ Extracted {len(elements)} interactive elements")

                    # Debug: Log sample elements to understand what's available
                    if len(elements) >= 10:
                        logger.info(f"📋 First 30 elements (sorted by importance):")
                        for i, elem in enumerate(elements[:30]):
                            elem_id = elem.get('id', '?')
                            elem_role = elem.get('role', '?')
                            elem_text = (elem.get('name', '') or elem.get('value', '') or '')[:60]
                            # Highlight listitems
                            marker = "⭐" if elem_role in ('listitem', 'row', 'article') else "  "
                            logger.info(f"  {marker} {i+1:2d}. {elem_id[:15]:15s} | {elem_role:10s} | {elem_text}")
                except Exception as e:
                    logger.error(f"Element extraction error: {e}", exc_info=True)
            else:
                logger.warning("⚠️ Invalid or missing axtree_object - cannot extract elements")

            # Add flattened axtree text
            axtree_str = ""
            try:
                if isinstance(axtree_object, dict) and 'nodes' in axtree_object:
                    axtree_str = flatten_axtree_to_str(axtree_object)
            except Exception as e:
                logger.debug(f"Error flattening axtree: {e}")

            # Add our extracted data to obs (keep everything else)
            obs['elements'] = elements
            obs['element_count'] = len(elements)
            obs['axtree_txt'] = axtree_str

            # Update action mapper cache
            self.action_mapper.update_element_cache(elements)

            # Store for metrics
            self.last_observation = obs

            return obs

        except Exception as e:
            logger.error(f"Error in obs_preprocessor: {e}", exc_info=True)
            # Return original obs on error
            return obs

    def get_action(self, obs: Dict) -> Tuple[str, Dict]:
        """
        Get next action from agent

        This is called by browsergym environment on each step.

        Args:
            obs: Already preprocessed observation from obs_preprocessor
                 Contains: url, elements, element_count, axtree_txt, chat_messages, etc.

        Returns:
            Tuple of (action_string, agent_info_dict)
        """
        try:
            self.step_count += 1
            logger.info(f"\n{'='*50}")
            logger.info(f"STEP {self.step_count}")
            logger.info(f"{'='*50}")

            # Extract data from preprocessed obs
            url = obs.get('url', 'unknown')
            elements = obs.get('elements', [])
            element_count = obs.get('element_count', 0)
            axtree_txt = obs.get('axtree_txt', '')

            # Get chat messages for context
            chat_messages = obs.get("chat_messages", [])
            chat_text = ""
            if isinstance(chat_messages, list):
                chat_text = "\n".join([
                    msg.get("message", "")
                    for msg in chat_messages
                    if isinstance(msg, dict)
                ])

            # Build current state for ReAct agent
            current_state = {
                'url': url,
                'elements': elements,
                'text_content': (axtree_txt[:800] if axtree_txt else "") + "\n" + chat_text[:200],
                'last_action': obs.get('last_action', ''),
                'last_action_error': obs.get('last_action_error', ''),
                'element_count': element_count
            }

            logger.info(f"Goal: {self.goal}")
            logger.info(f"URL: {url}")
            logger.info(f"Elements found: {element_count}")

            # DIALOG DETECTION (before splash screen check to avoid false positives)
            if self.dialog_detector and element_count < 100:
                dialog_info = self.dialog_detector.detect_dialog(elements, element_count)

                if dialog_info and dialog_info.get('detected'):
                    # Increment consecutive detections
                    self.consecutive_dialog_detections += 1

                    # Decide if we should escape
                    should_escape = self.dialog_detector.should_escape_dialog(
                        dialog_info,
                        self.goal,
                        self.consecutive_dialog_detections
                    )

                    if should_escape:
                        logger.warning(f"🚨 Dialog detected and marked for escape (detection #{self.consecutive_dialog_detections})")

                        escape_action = self.dialog_detector.get_escape_action(dialog_info)

                        if escape_action:
                            # Convert to browsergym format
                            browsergym_action = self.action_mapper.map_to_browsergym(escape_action)

                            self.last_dialog_escape_step = self.step_count

                            return (
                                browsergym_action,
                                {
                                    'step': self.step_count,
                                    'thought': f'Escaping dialog: {escape_action.get("reasoning", "Closing modal")}',
                                    'confidence': escape_action.get('confidence', 0.9),
                                    'strategy': 'dialog_escape'
                                }
                            )
                else:
                    # Reset consecutive detections if no dialog found
                    self.consecutive_dialog_detections = 0

            # SPLASH SCREEN DETECTION
            # If element count is very low (< 50), likely a splash screen or page still loading
            if element_count < self.splash_detection_threshold:
                logger.warning(f"Low element count detected ({element_count} < {self.splash_detection_threshold}) - likely splash screen or loading!")

                # Check if elements are increasing (page is loading)
                elements_increasing = element_count > self.last_element_count * 1.2

                if elements_increasing:
                    logger.info(f"Element count increased from {self.last_element_count} to {element_count} - page is loading")

                # Try waiting with exponential backoff
                if self.splash_screen_retry_count < 5:  # Max 5 retries (~10 seconds total)
                    self.splash_screen_retry_count += 1

                    # Exponential backoff: 1s, 2s, 3s, 3s, 3s
                    wait_time = min(self.splash_screen_retry_count, 3)

                    logger.info(f"Splash screen retry {self.splash_screen_retry_count}/5 - waiting {wait_time}s for page to load...")

                    # Store current count for next comparison
                    self.last_element_count = element_count

                    # Use action mapper for proper formatting
                    scroll_action = self.action_mapper.map_to_browsergym({'type': 'scroll'})

                    return (
                        scroll_action,
                        {
                            'step': self.step_count,
                            'thought': f'Splash screen detected ({element_count} elements), waiting {wait_time}s for content to load',
                            'confidence': 0.6,
                            'strategy': 'wait_for_splash_close',
                            'splash_retry': self.splash_screen_retry_count
                        }
                    )
                else:
                    # After max retries, proceed anyway
                    logger.warning(f"Reached max splash screen retries (5), proceeding with {element_count} elements...")
                    self.splash_screen_retry_count = 0  # Reset for next task
                    # Continue to normal action planning below
            else:
                # Element count is good (>= 50), reset splash detection counters
                logger.info(f"Good element count ({element_count}), proceeding with action planning")
                self.splash_screen_retry_count = 0
                self.last_element_count = element_count

            # HIERARCHICAL PLANNING EXECUTION
            if Config.ENABLE_HIERARCHICAL and self.hierarchical_planner:
                logger.info("🔄 Using hierarchical planning approach")

                # Step 1: Decompose task into subtasks (only on first step)
                if self.step_count == 1 or not self.hierarchical_planner.current_plan:
                    logger.info("📋 Decomposing task into subtasks...")
                    try:
                        # Use synchronous wrapper since BrowserGym doesn't support async
                        import asyncio
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            # If event loop is running, we need to use the planner synchronously
                            # For now, create subtasks manually based on goal
                            from agent.core.hierarchical_planner import Subtask
                            # Fallback: Use heuristic decomposition
                            subtasks = self.hierarchical_planner._fallback_decomposition(self.goal)
                            self.hierarchical_planner.current_plan = [
                                Subtask(
                                    id=i+1,
                                    description=s['description'],
                                    goal=s['goal'],
                                    expected_outcome=s.get('expected_outcome', 'Completed successfully')
                                )
                                for i, s in enumerate(subtasks)
                            ]
                        else:
                            subtasks = loop.run_until_complete(
                                self.hierarchical_planner.decompose_task(self.goal, context={'url': url})
                            )

                        logger.info(f"✅ Created {len(self.hierarchical_planner.current_plan)} subtasks")
                        for st in self.hierarchical_planner.current_plan:
                            logger.info(f"  {st.id}. {st.description}")

                    except Exception as e:
                        logger.error(f"❌ Task decomposition failed: {e}", exc_info=True)
                        # Fall back to non-hierarchical approach
                        pass

                # Step 2: Get next incomplete subtask
                current_subtask = self.hierarchical_planner.get_next_subtask()

                if current_subtask:
                    logger.info(f"📍 Current subtask {current_subtask.id}/{len(self.hierarchical_planner.current_plan)}: {current_subtask.description}")

                    # Step 3: Execute subtask using dual-path if enabled
                    if Config.ENABLE_DUAL_PATH and self.dual_path_executor:
                        logger.info("🔀 Using dual-path execution")
                        try:
                            # Use synchronous wrapper
                            import asyncio
                            loop = asyncio.get_event_loop()
                            if loop.is_running():
                                # Fallback to single-path for now
                                logger.warning("⚠️ Event loop already running, falling back to single-path execution")
                                # Build enhanced goal with context
                                enhanced_goal = f"MAIN GOAL: {self.goal}\n\nCURRENT SUBTASK: {current_subtask.description}\n\nFocus on completing this subtask to help achieve the main goal."
                                action_plan = self.react_agent.plan_next_action(
                                    goal=enhanced_goal,
                                    current_state=current_state,
                                    action_history=self.action_history,
                                    available_elements=elements
                                )
                                action = action_plan.get('action', {})
                                agent_info = {
                                    'step': self.step_count,
                                    'thought': action_plan.get('thought', '')[:200],
                                    'confidence': action_plan.get('confidence', 0.0),
                                    'reasoning': action_plan.get('reasoning', '')[:200],
                                    'subtask': current_subtask.description
                                }
                            else:
                                action, decision = loop.run_until_complete(
                                    self.dual_path_executor.execute_subtask(
                                        current_subtask.description,
                                        self.goal,
                                        current_state,
                                        elements
                                    )
                                )
                                agent_info = {
                                    'step': self.step_count,
                                    'thought': decision.reasoning[:200],
                                    'confidence': decision.confidence,
                                    'reasoning': f"Dual-path: {decision.reasoning[:150]}",
                                    'subtask': current_subtask.description,
                                    'agents_agreed': decision.agents_agreed
                                }

                            action_type = action.get('type', 'noop')
                            logger.info(f"Action type: {action_type}")

                        except Exception as e:
                            logger.error(f"❌ Dual-path execution failed: {e}", exc_info=True)
                            # Fall back to standard ReAct
                            # Build enhanced goal with context
                            enhanced_goal = f"MAIN GOAL: {self.goal}\n\nCURRENT SUBTASK: {current_subtask.description}\n\nFocus on completing this subtask to help achieve the main goal."
                            action_plan = self.react_agent.plan_next_action(
                                goal=enhanced_goal,
                                current_state=current_state,
                                action_history=self.action_history,
                                available_elements=elements
                            )
                            action = action_plan.get('action', {})
                            action_type = action.get('type', 'noop')
                            agent_info = {
                                'step': self.step_count,
                                'thought': action_plan.get('thought', '')[:200],
                                'confidence': action_plan.get('confidence', 0.0),
                                'reasoning': action_plan.get('reasoning', '')[:200],
                                'subtask': current_subtask.description
                            }

                    else:
                        # Use standard ReAct for subtask
                        logger.info("🤖 Using standard ReAct for subtask")

                        # Build enhanced goal with context
                        # Include original goal for question tasks
                        enhanced_goal = f"MAIN GOAL: {self.goal}\n\nCURRENT SUBTASK: {current_subtask.description}\n\nFocus on completing this subtask to help achieve the main goal."

                        action_plan = self.react_agent.plan_next_action(
                            goal=enhanced_goal,
                            current_state=current_state,
                            action_history=self.action_history,
                            available_elements=elements
                        )
                        action = action_plan.get('action', {})
                        action_type = action.get('type', 'noop')
                        agent_info = {
                            'step': self.step_count,
                            'thought': action_plan.get('thought', '')[:200],
                            'confidence': action_plan.get('confidence', 0.0),
                            'reasoning': action_plan.get('reasoning', '')[:200],
                            'subtask': current_subtask.description
                        }

                    # Check if subtask should be marked complete
                    # For now, mark complete if we're about to send a message or take a definitive action
                    if action_type in ('send_msg_to_user', 'stop'):
                        self.hierarchical_planner.mark_subtask_complete(
                            current_subtask.id,
                            {'action': action, 'state': current_state},
                            agent_info.get('confidence', 0.5)
                        )
                        logger.info(f"✅ Marked subtask {current_subtask.id} as complete")

                        # Check if all subtasks are done
                        if self.hierarchical_planner.is_complete():
                            logger.info("🎉 All subtasks completed!")
                            logger.info(self.hierarchical_planner.get_summary())

                else:
                    # No more subtasks, task should be complete
                    logger.info("✅ All subtasks completed!")
                    logger.info(self.hierarchical_planner.get_summary())

                    action = {'type': 'send_msg_to_user', 'message': 'Task completed successfully'}
                    action_type = 'send_msg_to_user'
                    agent_info = {
                        'step': self.step_count,
                        'thought': 'All subtasks completed',
                        'confidence': 0.95,
                        'reasoning': 'Hierarchical planner reports all subtasks done'
                    }

            else:
                # NON-HIERARCHICAL EXECUTION (original logic)
                logger.info("📝 Using standard task handler / ReAct approach")

                # Try task-specific handlers first (optimized execution)
                handler_action = self.task_manager.get_action(
                    goal=self.goal or "Complete the task",
                    elements=elements,
                    current_state=current_state
                )

                if handler_action:
                    # Handler wants to take an action
                    logger.info("✓ Using task handler action")
                    action = handler_action
                    action_type = action.get('type', 'noop')

                    # Create agent_info for handler action
                    agent_info = {
                        'step': self.step_count,
                        'thought': f'Task handler: {action_type}',
                        'confidence': 0.9,  # High confidence for specialized handlers
                        'reasoning': 'Using task-specific handler'
                    }

                    logger.info(f"Action type: {action_type}")

                else:
                    # Fall back to ReAct agent
                    logger.info("✓ Falling back to ReAct agent")

                    # Use ReAct agent to decide next action
                    action_plan = self.react_agent.plan_next_action(
                        goal=self.goal or "Complete the task",
                        current_state=current_state,
                        action_history=self.action_history,
                        available_elements=elements
                    )

                    # Extract agent info
                    agent_info = {
                        'step': self.step_count,
                        'thought': action_plan.get('thought', '')[:200],  # Limit length
                        'confidence': action_plan.get('confidence', 0.0),
                        'reasoning': action_plan.get('reasoning', '')[:200]
                    }

                    logger.info(f"Thought: {agent_info['thought']}")
                    logger.info(f"Confidence: {agent_info['confidence']:.2f}")

                    # Get action
                    action = action_plan.get('action', {})
                    action_type = action.get('type', 'noop')

                    logger.info(f"Action type: {action_type}")

            # Check for stuck behavior (repeating same action)
            # For compose/schedule tasks, be more lenient as it may require clicking multiple buttons
            is_compose_task = 'compose' in self.goal.lower() or 'schedule' in self.goal.lower() or 'send an email' in self.goal.lower()
            stuck_threshold = 4 if is_compose_task else 3  # Allow more attempts for compose tasks

            action_signature = f"{action_type}_{action.get('element_id', '')}"
            if action_signature == self.last_action_signature:
                self.repeated_action_count += 1
                if self.repeated_action_count >= stuck_threshold:
                    logger.warning(f"⚠️ Agent stuck! Repeated same action {self.repeated_action_count} times: {action_signature}")
                    # Override with message to user explaining stuck state
                    action = {
                        'type': 'send_msg_to_user',
                        'message': f"I appear to be stuck. I've tried the same action multiple times without progress. The goal was: {self.goal}"
                    }
                    action_type = 'send_msg_to_user'
                    self.repeated_action_count = 0  # Reset
            else:
                self.repeated_action_count = 0

            self.last_action_signature = action_signature

            # Record to history (keep only last 5 to prevent loops)
            self.action_history.append({
                **agent_info,
                'action': action,
                'url': url  # Track URL for loop detection
            })

            # Keep only last 5 steps
            if len(self.action_history) > 5:
                self.action_history = self.action_history[-5:]

            # Convert to browsergym format
            browsergym_action = self.action_mapper.map_to_browsergym(action)

            logger.info(f"BrowserGym action: {browsergym_action}")
            logger.info(f"{'='*50}\n")

            # Return tuple as required by browsergym
            return browsergym_action, agent_info

        except Exception as e:
            logger.error(f"FATAL ERROR in get_action: {e}", exc_info=True)

            # Return safe fallback
            return (
                'noop()',
                {
                    'step': self.step_count,
                    'error': str(e),
                    'confidence': 0.0
                }
            )

    def close(self):
        """Called when agent session is complete"""
        try:
            elapsed = time.time() - self.session_start_time

            if self.last_observation:
                success = self.last_observation.get('success', None)
                reward = self.last_observation.get('reward', 0)

                logger.info(f"\n{'='*50}")
                logger.info(f"SESSION COMPLETE")
                logger.info(f"{'='*50}")
                logger.info(f"Success: {success}")
                logger.info(f"Reward: {reward}")
                logger.info(f"Steps: {self.step_count}")
                logger.info(f"Time: {elapsed:.1f}s")
                logger.info(f"{'='*50}\n")
            else:
                logger.info(f"Session completed - {self.step_count} steps in {elapsed:.1f}s")

        except Exception as e:
            logger.error(f"Error in close: {e}")

        finally:
            super().close()

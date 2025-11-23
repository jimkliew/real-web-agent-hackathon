"""
Hierarchical Task Planner
Breaks complex tasks into 3-5 manageable subtasks for sequential execution
Based on Agent-E architecture proven to give +15% improvement
"""

import json
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from config import Config

logger = logging.getLogger(__name__)


@dataclass
class Subtask:
    """Represents a single subtask in the execution plan"""
    id: int
    description: str
    goal: str
    expected_outcome: str
    confidence: float = 0.0
    completed: bool = False
    result: Optional[Dict] = None


class HierarchicalPlanner:
    """
    Breaks complex web tasks into simple, sequential subtasks

    Architecture:
    1. Task Decomposition - Break goal into 3-5 subtasks
    2. Subtask Execution - Execute each subtask independently
    3. Result Validation - Verify subtask completion
    4. Progress Tracking - Monitor overall task progress
    """

    def __init__(self, llm_client):
        """
        Initialize hierarchical planner

        Args:
            llm_client: LLM client for task decomposition (ReActAgent)
        """
        self.llm = llm_client
        self.current_plan: List[Subtask] = []
        self.execution_history: List[Dict] = []

    async def decompose_task(self, goal: str, context: Dict = None) -> List[Subtask]:
        """
        Decompose complex task into 3-5 simple subtasks

        Args:
            goal: High-level task description
            context: Optional context about the task (website, domain, etc.)

        Returns:
            List of Subtask objects
        """
        logger.info(f"🔍 Decomposing task: {goal}")

        # Build prompt for task decomposition
        prompt = self._build_decomposition_prompt(goal, context)

        # Get LLM to break down the task
        try:
            # Use the LLM to generate subtasks
            response = await self.llm.plan_next_action(
                goal=prompt,
                current_state={"context": context or {}},
                action_history=[],
                available_elements=[]
            )

            # Parse the response
            subtasks_data = self._parse_decomposition_response(response, goal)

            # Create Subtask objects
            subtasks = []
            for i, subtask_desc in enumerate(subtasks_data):
                subtask = Subtask(
                    id=i + 1,
                    description=subtask_desc['description'],
                    goal=subtask_desc['goal'],
                    expected_outcome=subtask_desc.get('expected_outcome', 'Subtask completed successfully'),
                    confidence=0.0
                )
                subtasks.append(subtask)

            self.current_plan = subtasks

            logger.info(f"✅ Created {len(subtasks)} subtasks:")
            for subtask in subtasks:
                logger.info(f"  {subtask.id}. {subtask.description}")

            return subtasks

        except Exception as e:
            logger.error(f"❌ Task decomposition failed: {e}")
            # Fallback: create a single subtask with the original goal
            fallback_subtask = Subtask(
                id=1,
                description=goal,
                goal=goal,
                expected_outcome="Task completed"
            )
            return [fallback_subtask]

    def _build_decomposition_prompt(self, goal: str, context: Dict = None) -> str:
        """Build prompt for LLM to decompose task"""

        context_str = ""
        if context:
            if 'website' in context:
                context_str += f"\nWebsite: {context['website']}"
            if 'task_type' in context:
                context_str += f"\nTask Type: {context['task_type']}"

        prompt = f"""You are a task planning expert. Break down this web automation task into {Config.MIN_SUBTASKS}-{Config.MAX_SUBTASKS} simple, sequential subtasks.

High-level Goal: {goal}{context_str}

CRITICAL: First determine the task type:
- INFORMATION RETRIEVAL: Questions asking "How many", "What is", "Count", "Find number", etc. → These need to READ information, NOT modify it
- ACTION/MODIFICATION: Tasks that compose, send, create, order, book, etc. → These need to PERFORM actions

Requirements:
1. Each subtask should be a single, clear action
2. Subtasks should be ordered logically (first things first)
3. Each subtask should be independently verifiable
4. Avoid overly complex or ambiguous subtasks

Examples:

INFORMATION RETRIEVAL TASK:
Task: "How many unread emails are in the Inbox?"
Subtasks:
1. Locate inbox section and unread count indicator
2. Read and extract the unread count number
3. Verify the count is accurate by checking inbox view
4. Report the answer

Task: "What is the price of the Margherita pizza?"
Subtasks:
1. Navigate to menu or search for pizza
2. Locate Margherita pizza item
3. Find and read the price displayed
4. Report the price

ACTION/MODIFICATION TASK:
Task: "Order pizza from DashDish"
Subtasks:
1. Navigate to dashdish.com homepage
2. Find and click pizza category or search for pizza
3. Select a pizza option (e.g., Margherita)
4. Add selected pizza to cart
5. Proceed to checkout

Task: "Compose email to john@example.com with subject 'Meeting Notes'"
Subtasks:
1. Find and click compose/new email button
2. Fill recipient field with john@example.com
3. Fill subject field with 'Meeting Notes'
4. Fill email body with message content
5. Click send button

Now break down this task into subtasks:
Task: {goal}

Return ONLY a JSON array of objects with this exact format:
[
  {{"description": "Subtask 1 description", "goal": "Clear goal statement", "expected_outcome": "What success looks like"}},
  {{"description": "Subtask 2 description", "goal": "Clear goal statement", "expected_outcome": "What success looks like"}}
]
"""
        return prompt

    def _parse_decomposition_response(self, response: Dict, original_goal: str) -> List[Dict]:
        """Parse LLM response into subtask list"""

        try:
            # Try to extract JSON from response
            response_text = response.get('thought', '') or response.get('reasoning', '') or str(response)

            # Look for JSON array in the response
            import re
            json_match = re.search(r'\[[\s\S]*\]', response_text)

            if json_match:
                subtasks_json = json.loads(json_match.group(0))

                # Validate and normalize
                if isinstance(subtasks_json, list) and len(subtasks_json) >= Config.MIN_SUBTASKS:
                    # Ensure each item has required fields
                    normalized = []
                    for i, item in enumerate(subtasks_json[:Config.MAX_SUBTASKS]):
                        if isinstance(item, dict):
                            normalized.append({
                                'description': item.get('description', f'Subtask {i+1}'),
                                'goal': item.get('goal', item.get('description', '')),
                                'expected_outcome': item.get('expected_outcome', 'Completed successfully')
                            })
                        elif isinstance(item, str):
                            normalized.append({
                                'description': item,
                                'goal': item,
                                'expected_outcome': 'Completed successfully'
                            })

                    if len(normalized) >= Config.MIN_SUBTASKS:
                        return normalized

            # Fallback: try to split the goal into logical steps
            logger.warning(f"⚠️ Could not parse LLM response, using fallback decomposition")
            return self._fallback_decomposition(original_goal)

        except Exception as e:
            logger.error(f"❌ Error parsing decomposition: {e}")
            return self._fallback_decomposition(original_goal)

    def _fallback_decomposition(self, goal: str) -> List[Dict]:
        """Fallback decomposition if LLM fails"""

        goal_lower = goal.lower()

        # CRITICAL: Detect information retrieval vs action tasks
        info_retrieval_keywords = ['how many', 'what is', 'what are', 'count', 'find number', 'list', 'show', 'display', 'read']
        action_keywords = ['compose', 'send', 'create', 'order', 'book', 'add', 'delete', 'modify', 'update', 'write']

        # Check if this is an information retrieval task
        is_info_retrieval = any(keyword in goal_lower for keyword in info_retrieval_keywords)
        is_action = any(keyword in goal_lower for keyword in action_keywords)

        # If it's clearly a question (information retrieval), use READ-ONLY approach
        if is_info_retrieval and not is_action:
            logger.info("📖 Detected INFORMATION RETRIEVAL task - using read-only approach")
            return [
                {'description': f'Locate information needed to answer: {goal}', 'goal': 'Find relevant UI elements', 'expected_outcome': 'Located information on page'},
                {'description': 'Read and extract the required information', 'goal': 'Extract answer from visible elements', 'expected_outcome': 'Information extracted'},
                {'description': 'Verify and report answer', 'goal': 'Confirm accuracy and provide answer', 'expected_outcome': 'Answer reported'}
            ]

        # Specific action patterns
        if "compose" in goal_lower and "email" in goal_lower and not is_info_retrieval:
            logger.info("✉️ Detected COMPOSE EMAIL task")
            return [
                {'description': 'Find and click compose/new email button', 'goal': 'Open compose dialog', 'expected_outcome': 'Compose form visible'},
                {'description': 'Fill email recipient field', 'goal': 'Enter recipient email', 'expected_outcome': 'Recipient entered'},
                {'description': 'Fill subject and body', 'goal': 'Complete email content', 'expected_outcome': 'Email drafted'},
                {'description': 'Send email', 'goal': 'Click send button', 'expected_outcome': 'Email sent successfully'}
            ]
        elif "search" in goal_lower and not is_info_retrieval:
            logger.info("🔍 Detected SEARCH task")
            return [
                {'description': 'Navigate to search', 'goal': 'Find search box', 'expected_outcome': 'Search box visible'},
                {'description': 'Enter search query', 'goal': 'Type search terms', 'expected_outcome': 'Query entered'},
                {'description': 'Execute search', 'goal': 'Submit search', 'expected_outcome': 'Results displayed'},
                {'description': 'Verify results', 'goal': 'Check search results', 'expected_outcome': 'Relevant results found'}
            ]
        elif "order" in goal_lower or "book" in goal_lower:
            logger.info("🛒 Detected ORDER/BOOKING task")
            return [
                {'description': 'Navigate to product/service page', 'goal': 'Find item to order/book', 'expected_outcome': 'Item page loaded'},
                {'description': 'Select options and add to cart', 'goal': 'Configure and add item', 'expected_outcome': 'Added to cart'},
                {'description': 'Proceed to checkout', 'goal': 'Navigate to checkout', 'expected_outcome': 'Checkout page reached'}
            ]
        else:
            # Generic decomposition - Don't assume action type
            logger.info("⚙️ Using GENERIC task decomposition")
            return [
                {'description': f'Analyze task: {goal}', 'goal': 'Understand what needs to be done', 'expected_outcome': 'Task understood'},
                {'description': 'Locate relevant UI elements', 'goal': 'Find elements to interact with', 'expected_outcome': 'Elements found'},
                {'description': 'Execute required actions', 'goal': 'Perform task actions', 'expected_outcome': 'Actions completed'}
            ]

    def get_next_subtask(self) -> Optional[Subtask]:
        """Get the next incomplete subtask"""
        for subtask in self.current_plan:
            if not subtask.completed:
                return subtask
        return None

    def mark_subtask_complete(self, subtask_id: int, result: Dict, confidence: float):
        """Mark a subtask as completed"""
        for subtask in self.current_plan:
            if subtask.id == subtask_id:
                subtask.completed = True
                subtask.result = result
                subtask.confidence = confidence
                logger.info(f"✅ Subtask {subtask_id} completed (confidence: {confidence:.2f})")
                break

    def get_progress(self) -> Dict:
        """Get current execution progress"""
        completed = sum(1 for s in self.current_plan if s.completed)
        total = len(self.current_plan)

        return {
            'completed': completed,
            'total': total,
            'progress': completed / total if total > 0 else 0,
            'current_subtask': self.get_next_subtask(),
            'plan': self.current_plan
        }

    def is_complete(self) -> bool:
        """Check if all subtasks are completed"""
        return all(subtask.completed for subtask in self.current_plan)

    def get_summary(self) -> str:
        """Get execution summary"""
        progress = self.get_progress()

        summary = f"\n{'='*60}\n"
        summary += f"📊 TASK EXECUTION SUMMARY\n"
        summary += f"{'='*60}\n"
        summary += f"Progress: {progress['completed']}/{progress['total']} subtasks completed\n"
        summary += f"\nSubtask Details:\n"

        for subtask in self.current_plan:
            status = "✅" if subtask.completed else "⏳"
            conf_str = f" (confidence: {subtask.confidence:.2f})" if subtask.completed else ""
            summary += f"  {status} {subtask.id}. {subtask.description}{conf_str}\n"

        summary += f"{'='*60}\n"

        return summary

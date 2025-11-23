"""
Dual-Path Collaborative Agent System
Two agents work in parallel with different strategies, sharing insights
Manager agent resolves disagreements and makes final decisions
"""

import asyncio
import json
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

from config import Config

logger = logging.getLogger(__name__)


class StrategyType(Enum):
    """Different execution strategies"""
    VISION_FIRST = "vision_first"
    SEARCH_FIRST = "search_first"
    DIRECT = "direct"


@dataclass
class AgentProposal:
    """Proposal from an agent"""
    agent_id: str
    strategy: StrategyType
    action: Dict
    reasoning: str
    confidence: float
    alternative_actions: List[Dict] = None


@dataclass
class ManagerDecision:
    """Final decision from manager agent"""
    chosen_action: Dict
    reasoning: str
    confidence: float
    agents_agreed: bool
    discussion_rounds: int


class DualPathExecutor:
    """
    Executes subtasks using two parallel strategies with collaborative decision-making

    Architecture:
    1. Agent A (Vision-First): Analyzes screenshots, identifies visual elements
    2. Agent B (Search-First): Uses search/navigation, prefers text-based interaction
    3. Both agents propose actions independently
    4. If they agree (>80% similar) → Execute
    5. If they disagree → Discuss (max 2 rounds) → Manager decides
    """

    def __init__(self, llm_client):
        """
        Initialize dual-path executor

        Args:
            llm_client: LLM client for both agents and manager
        """
        self.llm = llm_client
        self.agent_a_history: List[Dict] = []
        self.agent_b_history: List[Dict] = []
        self.discussion_history: List[Dict] = []

    async def execute_subtask(
        self,
        subtask: str,
        goal: str,
        page_state: Dict,
        elements: List[Dict]
    ) -> Tuple[Dict, ManagerDecision]:
        """
        Execute subtask using dual-path collaborative approach

        Args:
            subtask: Current subtask description
            goal: Overall task goal
            page_state: Current page state
            elements: Available interactive elements

        Returns:
            Tuple of (action_result, manager_decision)
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"🔄 DUAL-PATH EXECUTION: {subtask}")
        logger.info(f"{'='*60}")

        # Phase 1: Both agents analyze and propose actions
        logger.info("📊 Phase 1: Parallel Analysis")

        proposals = await asyncio.gather(
            self._agent_a_propose(subtask, goal, page_state, elements),
            self._agent_b_propose(subtask, goal, page_state, elements)
        )

        proposal_a, proposal_b = proposals

        # Log proposals
        logger.info(f"\n🤖 Agent A (Vision-First):")
        logger.info(f"  Action: {proposal_a.action.get('type', 'unknown')}")
        logger.info(f"  Reasoning: {proposal_a.reasoning[:100]}...")
        logger.info(f"  Confidence: {proposal_a.confidence:.2f}")

        logger.info(f"\n🤖 Agent B (Search-First):")
        logger.info(f"  Action: {proposal_b.action.get('type', 'unknown')}")
        logger.info(f"  Reasoning: {proposal_b.reasoning[:100]}...")
        logger.info(f"  Confidence: {proposal_b.confidence:.2f}")

        # Phase 2: Check for agreement
        agreement_score = self._calculate_agreement(proposal_a, proposal_b)
        logger.info(f"\n🤝 Agreement Score: {agreement_score:.2f}")

        if agreement_score >= Config.AGREEMENT_THRESHOLD:
            # Agents agree - execute immediately
            logger.info("✅ Agents agree! Executing action...")

            decision = ManagerDecision(
                chosen_action=proposal_a.action,  # Use higher confidence proposal
                reasoning=f"Both agents agree (score: {agreement_score:.2f})",
                confidence=max(proposal_a.confidence, proposal_b.confidence),
                agents_agreed=True,
                discussion_rounds=0
            )

            return proposal_a.action, decision

        # Phase 3: Agents disagree - Facilitate discussion
        logger.info("⚠️  Agents disagree! Starting discussion...")

        final_proposal, discussion_rounds = await self._facilitate_discussion(
            proposal_a,
            proposal_b,
            subtask,
            goal,
            page_state,
            elements
        )

        # Phase 4: Manager makes final decision
        logger.info(f"\n👨‍💼 Manager making final decision after {discussion_rounds} rounds...")

        decision = await self._manager_decide(
            proposal_a,
            proposal_b,
            final_proposal,
            subtask,
            goal,
            page_state,
            discussion_rounds
        )

        logger.info(f"✅ Final Decision: {decision.chosen_action.get('type', 'unknown')}")
        logger.info(f"   Reasoning: {decision.reasoning[:150]}...")
        logger.info(f"   Confidence: {decision.confidence:.2f}")

        return decision.chosen_action, decision

    async def _agent_a_propose(
        self,
        subtask: str,
        goal: str,
        page_state: Dict,
        elements: List[Dict]
    ) -> AgentProposal:
        """Agent A: Vision-First Strategy"""

        prompt = f"""You are Agent A using a VISION-FIRST strategy.

Current Subtask: {subtask}
Overall Goal: {goal}

Strategy: Prioritize visual elements, screenshots, and UI layout understanding.
Approach:
1. Look for visual cues (buttons, icons, colors)
2. Consider UI patterns and layout
3. Prefer visible interactive elements
4. Use accessibility labels and ARIA roles

Available Elements: {len(elements)} interactive elements
Page State: {json.dumps(page_state, indent=2)[:200]}

Based on visual analysis, what action should we take?

Respond with JSON:
{{
    "action": {{
        "type": "click|type|scroll|etc",
        "target": "element_id or description",
        "value": "optional value for type actions"
    }},
    "reasoning": "Why this action from a visual perspective",
    "confidence": 0.0-1.0,
    "alternative_actions": [
        {{"type": "...", "target": "...", "reasoning": "..."}}
    ]
}}
"""

        try:
            response = await self.llm.plan_next_action(
                goal=prompt,
                current_state=page_state,
                action_history=self.agent_a_history,
                available_elements=elements[:50]  # Limit to reduce token usage
            )

            # Parse response
            action, reasoning, confidence = self._parse_agent_response(response, elements)

            proposal = AgentProposal(
                agent_id="agent_a",
                strategy=StrategyType.VISION_FIRST,
                action=action,
                reasoning=reasoning,
                confidence=confidence
            )

            self.agent_a_history.append({
                'subtask': subtask,
                'proposal': action,
                'reasoning': reasoning
            })

            return proposal

        except Exception as e:
            logger.error(f"❌ Agent A proposal failed: {e}")
            return self._fallback_proposal("agent_a", StrategyType.VISION_FIRST, elements)

    async def _agent_b_propose(
        self,
        subtask: str,
        goal: str,
        page_state: Dict,
        elements: List[Dict]
    ) -> AgentProposal:
        """Agent B: Search-First Strategy"""

        prompt = f"""You are Agent B using a SEARCH-FIRST strategy.

Current Subtask: {subtask}
Overall Goal: {goal}

Strategy: Prioritize search functionality, text-based navigation, and efficient paths.
Approach:
1. Look for search boxes and filters first
2. Use direct navigation (URLs, links)
3. Prefer keyboard shortcuts and text input
4. Optimize for speed and efficiency

Available Elements: {len(elements)} interactive elements
Page State: {json.dumps(page_state, indent=2)[:200]}

Based on search-first strategy, what action should we take?

Respond with JSON:
{{
    "action": {{
        "type": "click|type|scroll|etc",
        "target": "element_id or description",
        "value": "optional value for type actions"
    }},
    "reasoning": "Why this action from a search-first perspective",
    "confidence": 0.0-1.0,
    "alternative_actions": [
        {{"type": "...", "target": "...", "reasoning": "..."}}
    ]
}}
"""

        try:
            response = await self.llm.plan_next_action(
                goal=prompt,
                current_state=page_state,
                action_history=self.agent_b_history,
                available_elements=elements[:50]
            )

            # Parse response
            action, reasoning, confidence = self._parse_agent_response(response, elements)

            proposal = AgentProposal(
                agent_id="agent_b",
                strategy=StrategyType.SEARCH_FIRST,
                action=action,
                reasoning=reasoning,
                confidence=confidence
            )

            self.agent_b_history.append({
                'subtask': subtask,
                'proposal': action,
                'reasoning': reasoning
            })

            return proposal

        except Exception as e:
            logger.error(f"❌ Agent B proposal failed: {e}")
            return self._fallback_proposal("agent_b", StrategyType.SEARCH_FIRST, elements)

    def _calculate_agreement(self, proposal_a: AgentProposal, proposal_b: AgentProposal) -> float:
        """Calculate how much two proposals agree"""

        score = 0.0

        # Check if action types match
        if proposal_a.action.get('type') == proposal_b.action.get('type'):
            score += 0.4

        # Check if targets are similar
        target_a = str(proposal_a.action.get('target', ''))
        target_b = str(proposal_b.action.get('target', ''))

        if target_a and target_b:
            # Simple string similarity
            if target_a == target_b:
                score += 0.4
            elif target_a in target_b or target_b in target_a:
                score += 0.2

        # Check if values match (for type actions)
        if proposal_a.action.get('value') == proposal_b.action.get('value'):
            score += 0.2

        return min(score, 1.0)

    async def _facilitate_discussion(
        self,
        proposal_a: AgentProposal,
        proposal_b: AgentProposal,
        subtask: str,
        goal: str,
        page_state: Dict,
        elements: List[Dict]
    ) -> Tuple[AgentProposal, int]:
        """
        Facilitate discussion between agents (max 2 rounds)
        Each agent can refine their proposal based on the other's reasoning
        """

        discussion_rounds = 0

        for round_num in range(Config.MAX_DISCUSSION_ROUNDS):
            discussion_rounds += 1
            logger.info(f"\n💬 Discussion Round {round_num + 1}/{Config.MAX_DISCUSSION_ROUNDS}")

            # Agent A reconsiders given Agent B's proposal
            prompt_a = f"""Agent B proposed a different action.

Your Original Proposal:
  Action: {json.dumps(proposal_a.action)}
  Reasoning: {proposal_a.reasoning}

Agent B's Proposal:
  Action: {json.dumps(proposal_b.action)}
  Reasoning: {proposal_b.reasoning}

Do you want to:
1. Maintain your original proposal (respond with "maintain")
2. Adjust your proposal (provide new action JSON)
3. Agree with Agent B (respond with "agree")

Consider: {subtask}
"""

            # Simplified discussion - in real implementation, would call LLM
            # For now, default to maintaining proposals
            logger.info("  Agent A maintains proposal")
            logger.info("  Agent B maintains proposal")

            # After max rounds, return the higher confidence proposal
            if discussion_rounds >= Config.MAX_DISCUSSION_ROUNDS:
                if proposal_a.confidence >= proposal_b.confidence:
                    logger.info(f"  → Choosing Agent A's proposal (confidence: {proposal_a.confidence:.2f})")
                    return proposal_a, discussion_rounds
                else:
                    logger.info(f"  → Choosing Agent B's proposal (confidence: {proposal_b.confidence:.2f})")
                    return proposal_b, discussion_rounds

        # Shouldn't reach here, but return higher confidence
        return proposal_a if proposal_a.confidence >= proposal_b.confidence else proposal_b, discussion_rounds

    async def _manager_decide(
        self,
        proposal_a: AgentProposal,
        proposal_b: AgentProposal,
        final_proposal: AgentProposal,
        subtask: str,
        goal: str,
        page_state: Dict,
        discussion_rounds: int
    ) -> ManagerDecision:
        """Manager makes final decision after discussion"""

        prompt = f"""You are the Manager Agent making a final decision.

Current Subtask: {subtask}
Overall Goal: {goal}

After {discussion_rounds} rounds of discussion:

Agent A (Vision-First) proposes:
  Action: {json.dumps(proposal_a.action)}
  Reasoning: {proposal_a.reasoning[:200]}
  Confidence: {proposal_a.confidence}

Agent B (Search-First) proposes:
  Action: {json.dumps(proposal_b.action)}
  Reasoning: {proposal_b.reasoning[:200]}
  Confidence: {proposal_b.confidence}

As the Manager, which action should we execute?

Respond with JSON:
{{
    "chosen_action": {{...}},  # The action to execute
    "reasoning": "Why you chose this action",
    "confidence": 0.0-1.0
}}
"""

        try:
            # For now, use simple heuristic: choose higher confidence
            # In full implementation, would call LLM for manager decision

            if proposal_a.confidence >= proposal_b.confidence:
                chosen = proposal_a
                reasoning = f"Chose Agent A's proposal due to higher confidence ({proposal_a.confidence:.2f} vs {proposal_b.confidence:.2f})"
            else:
                chosen = proposal_b
                reasoning = f"Chose Agent B's proposal due to higher confidence ({proposal_b.confidence:.2f} vs {proposal_a.confidence:.2f})"

            decision = ManagerDecision(
                chosen_action=chosen.action,
                reasoning=reasoning,
                confidence=chosen.confidence,
                agents_agreed=False,
                discussion_rounds=discussion_rounds
            )

            return decision

        except Exception as e:
            logger.error(f"❌ Manager decision failed: {e}")
            # Fallback to higher confidence proposal
            chosen = proposal_a if proposal_a.confidence >= proposal_b.confidence else proposal_b
            return ManagerDecision(
                chosen_action=chosen.action,
                reasoning="Manager decision failed, using higher confidence proposal",
                confidence=chosen.confidence,
                agents_agreed=False,
                discussion_rounds=discussion_rounds
            )

    def _parse_agent_response(self, response: Dict, elements: List[Dict]) -> Tuple[Dict, str, float]:
        """Parse agent response into action, reasoning, confidence"""

        # Extract action from response
        action = response.get('action', {})
        reasoning = response.get('thought', '') or response.get('reasoning', '')
        confidence = 0.7  # Default confidence

        # If action not properly formatted, try to extract from response
        if not action or not action.get('type'):
            action_type = response.get('action_type', 'click')
            target = response.get('target', '')

            action = {
                'type': action_type,
                'target': target,
                'value': response.get('value', '')
            }

        return action, reasoning, confidence

    def _fallback_proposal(self, agent_id: str, strategy: StrategyType, elements: List[Dict]) -> AgentProposal:
        """Fallback proposal if agent fails"""

        # Simple fallback: click first visible button
        for element in elements:
            if element.get('tag') == 'button' or element.get('role') == 'button':
                return AgentProposal(
                    agent_id=agent_id,
                    strategy=strategy,
                    action={'type': 'click', 'target': element.get('id', '0')},
                    reasoning="Fallback: clicking first available button",
                    confidence=0.3
                )

        # Ultimate fallback: noop
        return AgentProposal(
            agent_id=agent_id,
            strategy=strategy,
            action={'type': 'noop'},
            reasoning="Fallback: no clear action",
            confidence=0.1
        )

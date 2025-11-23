"""
Playwright Accessibility Tree Parser
Uses page.accessibility.snapshot() for proper accessibility tree extraction
Filters to only interactive roles: button, link, textbox, checkbox, combobox, menuitem
"""

from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


class PlaywrightAccessibilityParser:
    """
    Extracts accessibility tree using Playwright's native API
    Filters to only the 6 critical interactive roles
    """

    # The 6 critical interactive roles (as specified)
    INTERACTIVE_ROLES = {
        'button',
        'link',
        'textbox',
        'checkbox',
        'combobox',
        'menuitem'
    }

    def __init__(self):
        self.element_map = {}  # Maps element_id to element info
        self.element_counter = 0

    def get_accessibility_tree(self, page) -> Dict[str, Any]:
        """
        Extract accessibility tree from page using Playwright API

        Args:
            page: Playwright page object

        Returns:
            Dict with:
                - elements: List of interactive elements with [ID] Role "Name" Value format
                - element_map: Mapping of IDs to element info
                - count: Number of interactive elements found
        """
        self.element_map = {}
        self.element_counter = 0

        try:
            # Get accessibility snapshot from Playwright
            snapshot = page.accessibility.snapshot()

            if not snapshot:
                logger.warning("No accessibility snapshot available")
                return {
                    'elements': [],
                    'element_map': {},
                    'count': 0
                }

            # Extract and filter interactive elements
            elements = []
            self._extract_elements(snapshot, elements)

            # Filter to only the 6 interactive roles
            filtered_elements = [
                elem for elem in elements
                if elem.get('role') in self.INTERACTIVE_ROLES
            ]

            logger.info(f"Found {len(filtered_elements)} interactive elements (from {len(elements)} total)")

            return {
                'elements': filtered_elements,
                'element_map': self.element_map,
                'count': len(filtered_elements)
            }

        except Exception as e:
            logger.error(f"Error extracting accessibility tree: {e}")
            return {
                'elements': [],
                'element_map': {},
                'count': 0
            }

    def _extract_elements(self, node: Dict, elements: List[Dict], depth: int = 0, max_depth: int = 50):
        """
        Recursively extract elements from accessibility tree

        Args:
            node: Current node in accessibility tree
            elements: List to append elements to
            depth: Current depth in tree
            max_depth: Maximum depth to traverse
        """
        if not node or depth > max_depth:
            return

        # Get node properties
        role = node.get('role')
        name = node.get('name', '')
        value = node.get('value', '')

        # Only process nodes with a role
        if role:
            # Assign unique ID
            self.element_counter += 1
            element_id = self.element_counter

            # Create element info
            element_info = {
                'id': element_id,
                'role': role,
                'name': name,
                'value': value,
                'depth': depth
            }

            # Store in map
            self.element_map[element_id] = element_info

            # Add to list
            elements.append(element_info)

        # Recursively process children
        children = node.get('children', [])
        for child in children:
            self._extract_elements(child, elements, depth + 1, max_depth)

    def format_elements_for_llm(self, elements: List[Dict]) -> str:
        """
        Format elements in the required format: [ID] Role "Name" Value

        Args:
            elements: List of element dictionaries

        Returns:
            Formatted string for LLM prompt
        """
        lines = []
        lines.append("INTERACTIVE ELEMENTS:")
        lines.append("")

        for elem in elements:
            element_id = elem['id']
            role = elem['role']
            name = elem.get('name', '')
            value = elem.get('value', '')

            # Format: [ID] Role "Name" Value
            if value:
                line = f"[{element_id}] {role.upper()} \"{name}\" = {value}"
            else:
                line = f"[{element_id}] {role.upper()} \"{name}\""

            lines.append(line)

        return "\n".join(lines)

    def get_element_by_id(self, element_id: int) -> Optional[Dict]:
        """Get element info by ID"""
        return self.element_map.get(element_id)


def extract_interactive_elements(page) -> tuple[List[Dict], Dict[int, Dict]]:
    """
    Convenience function to extract interactive elements from page

    Returns:
        Tuple of (elements_list, element_map)
    """
    parser = PlaywrightAccessibilityParser()
    result = parser.get_accessibility_tree(page)
    return result['elements'], result['element_map']

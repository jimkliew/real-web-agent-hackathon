"""
Robust Element Extractor for Accessibility Trees
Extracts interactive elements from browsergym axtree_object with 100% reliability
"""

from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ElementRole(Enum):
    """Interactive element roles we care about"""
    BUTTON = "button"
    LINK = "link"
    TEXTBOX = "textbox"
    SEARCHBOX = "searchbox"
    COMBOBOX = "combobox"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    MENUITEM = "menuitem"
    MENUITEMCHECKBOX = "menuitemcheckbox"
    MENUITEMRADIO = "menuitemradio"
    TAB = "tab"
    SWITCH = "switch"
    SPINBUTTON = "spinbutton"
    SLIDER = "slider"
    LISTBOX = "listbox"
    OPTION = "option"
    TEXTFIELD = "textfield"

    @classmethod
    def is_interactive(cls, role: str) -> bool:
        """Check if a role is interactive"""
        try:
            cls(role.lower())
            return True
        except ValueError:
            # Also check for common interactive patterns
            role_lower = role.lower()
            return any(keyword in role_lower for keyword in [
                'button', 'link', 'input', 'text', 'search',
                'menu', 'option', 'check', 'radio', 'tab',
                'switch', 'slider', 'combo'
            ])


@dataclass
class InteractiveElement:
    """
    Represents an interactive element extracted from accessibility tree

    Attributes:
        bid: BrowserGym ID - unique identifier for the element
        role: Accessibility role (button, link, textbox, etc.)
        name: Human-readable name/label of the element
        value: Current value (for inputs)
        properties: Additional properties (required, focused, etc.)
        interactable: Whether element can be interacted with
        selector: Text to use for browsergym actions
    """
    bid: str
    role: str
    name: str
    value: Optional[str] = None
    properties: Dict[str, any] = field(default_factory=dict)
    interactable: bool = True
    selector: str = ""

    def __post_init__(self):
        """Generate selector if not provided"""
        if not self.selector:
            self.selector = self._generate_selector()

    def _generate_selector(self) -> str:
        """Generate a text selector for browsergym actions"""
        # Use name as primary selector
        if self.name:
            # Clean up the name - remove extra whitespace
            clean_name = ' '.join(self.name.split())
            # Limit length for selector
            return clean_name[:100] if clean_name else self.bid
        return self.bid

    def to_dict(self) -> Dict:
        """Convert to dictionary for agent consumption"""
        return {
            'id': self.bid,
            'role': self.role,
            'tag': self.role,  # Alias for compatibility with react_agent
            'name': self.name,
            'value': self.value,
            'text': self.selector,
            'properties': self.properties,
            'attrs': self.properties,  # Alias for compatibility with react_agent
            'interactable': self.interactable
        }


class ElementExtractor:
    """
    Extracts interactive elements from browsergym accessibility tree

    This class provides robust, fail-safe extraction of interactive elements
    from the accessibility tree object returned by browsergym environments.

    Key features:
    - Direct parsing of structured axtree_object (not flattened string)
    - Comprehensive error handling
    - Support for all interactive element types
    - Deduplication of similar elements
    - Proper logging and debugging
    """

    # Roles that are definitely interactive
    INTERACTIVE_ROLES: Set[str] = {
        'button', 'link', 'textbox', 'searchbox', 'combobox',
        'checkbox', 'radio', 'menuitem', 'menuitemcheckbox',
        'menuitemradio', 'tab', 'switch', 'spinbutton', 'slider',
        'listbox', 'option', 'textfield'
    }

    # Roles that might be interactive based on properties
    POTENTIALLY_INTERACTIVE_ROLES: Set[str] = {
        'generic', 'group', 'region', 'article', 'navigation',
        'complementary', 'contentinfo', 'banner', 'main'
    }

    # Properties that indicate interactability
    INTERACTIVE_PROPERTIES: Set[str] = {
        'clickable', 'focusable', 'editable', 'required'
    }

    def __init__(self, max_elements: int = 50):
        """
        Initialize extractor

        Args:
            max_elements: Maximum number of elements to extract (prevents overflow)
        """
        self.max_elements = max_elements
        self.elements: List[InteractiveElement] = []
        self.seen_bids: Set[str] = set()

    def extract(self, axtree_object: Dict) -> List[InteractiveElement]:
        """
        Extract interactive elements from accessibility tree

        Args:
            axtree_object: The accessibility tree object from browsergym observation

        Returns:
            List of InteractiveElement objects, sorted by importance

        Raises:
            ValueError: If axtree_object is invalid
        """
        # Reset state
        self.elements = []
        self.seen_bids = set()

        # Validate input
        if not isinstance(axtree_object, dict):
            logger.warning(f"Invalid axtree_object type: {type(axtree_object)}")
            return []

        if 'nodes' not in axtree_object:
            logger.warning("axtree_object missing 'nodes' key")
            return []

        nodes = axtree_object['nodes']
        if not isinstance(nodes, list) or len(nodes) == 0:
            logger.warning(f"Invalid nodes: {type(nodes)}, length: {len(nodes) if isinstance(nodes, list) else 0}")
            return []

        logger.info(f"Extracting elements from {len(nodes)} nodes")

        # Build node index for quick lookup
        node_id_to_idx = {}
        for idx, node in enumerate(nodes):
            if isinstance(node, dict) and 'nodeId' in node:
                node_id_to_idx[node['nodeId']] = idx

        # Extract elements from tree (DFS traversal)
        try:
            self._extract_from_nodes(nodes, node_id_to_idx)
        except Exception as e:
            logger.error(f"Error during extraction: {e}", exc_info=True)

        # Sort by importance (buttons/links first, then inputs, then others)
        sorted_elements = self._sort_by_importance(self.elements)

        # Limit to max_elements
        final_elements = sorted_elements[:self.max_elements]

        logger.info(f"Extracted {len(final_elements)} interactive elements")

        return final_elements

    def _extract_from_nodes(
        self,
        nodes: List[Dict],
        node_id_to_idx: Dict[str, int]
    ) -> None:
        """
        Extract elements by traversing all nodes

        Args:
            nodes: List of accessibility tree nodes
            node_id_to_idx: Mapping from node ID to index
        """
        for idx, node in enumerate(nodes):
            try:
                element = self._process_node(node)
                if element and element.bid not in self.seen_bids:
                    self.elements.append(element)
                    self.seen_bids.add(element.bid)

                    # Stop if we have enough elements
                    if len(self.elements) >= self.max_elements:
                        logger.debug(f"Reached max_elements limit: {self.max_elements}")
                        break

            except Exception as e:
                logger.debug(f"Error processing node {idx}: {e}")
                continue

    def _process_node(self, node: Dict) -> Optional[InteractiveElement]:
        """
        Process a single node and extract element if interactive

        Args:
            node: Accessibility tree node

        Returns:
            InteractiveElement if node is interactive, None otherwise
        """
        if not isinstance(node, dict):
            return None

        # Extract basic info
        role_obj = node.get('role', {})
        if not isinstance(role_obj, dict):
            return None

        role = role_obj.get('value', '').lower()
        if not role:
            return None

        # Check if interactive
        is_interactive = self._is_interactive(role, node)
        if not is_interactive:
            return None

        # Extract BID (browsergym ID)
        bid = node.get('browsergym_id')
        if not bid:
            # No BID means we can't interact with it via browsergym actions
            return None

        # Extract name
        name_obj = node.get('name', {})
        name = name_obj.get('value', '') if isinstance(name_obj, dict) else ''

        # Extract value (for inputs)
        value_obj = node.get('value', {})
        value = None
        if isinstance(value_obj, dict) and 'value' in value_obj:
            value = value_obj['value']

        # Extract properties
        properties = self._extract_properties(node)

        # Create element
        element = InteractiveElement(
            bid=bid,
            role=role,
            name=name or f"{role}_{bid}",  # Fallback name
            value=value,
            properties=properties,
            interactable=True
        )

        return element

    def _is_interactive(self, role: str, node: Dict) -> bool:
        """
        Determine if a node is interactive

        Args:
            role: Node role
            node: Node dictionary

        Returns:
            True if interactive
        """
        # KEY INSIGHT: If an element has a browsergym_id (BID), it means
        # browsergym considers it interactable, so we should include it
        # regardless of role or name
        bid = node.get('browsergym_id')
        if bid:
            # Has BID - browsergym marked it as interactable
            # Filter out only truly non-interactive roles
            if role in ('none',):  # Only exclude role "none"
                return False

            # Accept any element with a BID
            # (browsergym assigns BIDs to interactive elements)
            return True

        # Definitely interactive roles (even without BID)
        if role in self.INTERACTIVE_ROLES:
            return True

        # Check via ElementRole enum
        if ElementRole.is_interactive(role):
            return True

        # Potentially interactive - check properties
        if role in self.POTENTIALLY_INTERACTIVE_ROLES:
            properties = node.get('properties', [])
            for prop in properties:
                if isinstance(prop, dict):
                    prop_name = prop.get('name', '').lower()
                    if prop_name in self.INTERACTIVE_PROPERTIES:
                        prop_value = prop.get('value', {})
                        if isinstance(prop_value, dict):
                            if prop_value.get('value') is True:
                                return True

        return False

    def _extract_properties(self, node: Dict) -> Dict[str, any]:
        """
        Extract relevant properties from node

        Args:
            node: Node dictionary

        Returns:
            Dictionary of properties
        """
        properties = {}

        node_props = node.get('properties', [])
        if not isinstance(node_props, list):
            return properties

        for prop in node_props:
            if not isinstance(prop, dict):
                continue

            prop_name = prop.get('name')
            prop_value_obj = prop.get('value', {})

            if not prop_name or not isinstance(prop_value_obj, dict):
                continue

            prop_value = prop_value_obj.get('value')

            # Store relevant properties
            if prop_name in ('required', 'focused', 'disabled', 'readonly', 'checked'):
                properties[prop_name] = prop_value
            elif prop_name == 'placeholder':
                properties[prop_name] = prop_value

        return properties

    def _sort_by_importance(self, elements: List[InteractiveElement]) -> List[InteractiveElement]:
        """
        Sort elements by importance for agent decision-making

        Priority order:
        1. Buttons and links (most common actions)
        2. Text inputs and searchboxes
        3. Checkboxes, radios, and other controls
        4. Everything else

        Args:
            elements: List of elements

        Returns:
            Sorted list
        """
        def importance_score(elem: InteractiveElement) -> Tuple[int, str]:
            role = elem.role.lower()

            # Primary interactive elements
            if role in ('button', 'link'):
                return (0, elem.name)

            # Input elements
            elif role in ('textbox', 'searchbox', 'textfield'):
                return (1, elem.name)

            # List items (emails, products, etc.) - HIGH PRIORITY for selection tasks!
            elif role in ('listitem', 'row', 'article', 'cell'):
                return (2, elem.name)

            # Selection elements
            elif role in ('checkbox', 'radio', 'combobox', 'listbox'):
                return (3, elem.name)

            # Menu and navigation - LOWER priority than content
            elif 'menu' in role or role in ('tab', 'option'):
                return (4, elem.name)

            # Everything else
            else:
                return (5, elem.name)

        return sorted(elements, key=importance_score)

    def extract_to_dict_list(self, axtree_object: Dict) -> List[Dict]:
        """
        Convenience method to extract and convert to dict list

        Args:
            axtree_object: Accessibility tree object

        Returns:
            List of element dictionaries
        """
        elements = self.extract(axtree_object)
        return [elem.to_dict() for elem in elements]


def extract_interactive_elements(
    axtree_object: Dict,
    max_elements: int = 50
) -> List[Dict]:
    """
    Convenience function for extracting interactive elements

    Args:
        axtree_object: Accessibility tree from browsergym observation
        max_elements: Maximum elements to return

    Returns:
        List of element dictionaries suitable for agent consumption

    Example:
        >>> elements = extract_interactive_elements(obs['axtree_object'])
        >>> for elem in elements:
        ...     print(f"{elem['id']}: {elem['role']} - {elem['name']}")
    """
    extractor = ElementExtractor(max_elements=max_elements)
    return extractor.extract_to_dict_list(axtree_object)

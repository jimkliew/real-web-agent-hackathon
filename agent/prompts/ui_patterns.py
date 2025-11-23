"""
UI Pattern Knowledge for Few-Shot Learning
Teaches the agent to recognize common UI patterns in web applications
"""

# Email interface patterns
EMAIL_UI_PATTERNS = """
## Email Interface UI Patterns

### Compose/New Email Button
**Purpose:** Opens dialog to write a new email

**Visual Characteristics:**
- Often unlabeled (just an icon)
- Located in top-left corner or left sidebar
- Usually the FIRST prominent button in the interface
- Common icons: pencil, plus (+), pen, edit
- Often has primary color (blue, red) or stands out visually
- May be a floating action button (FAB)

**Common IDs/Labels:**
- Labeled: "Compose", "New Email", "Write", "New Message"
- Unlabeled: First button in sidebar, button with no text near top

**Position Heuristics:**
- X coordinate: Usually < 300px (left side)
- Y coordinate: Usually < 300px (top area)
- Typically appears BEFORE inbox/folder list

**Examples across email clients:**
- Gmail: Blue circular FAB with '+' icon, bottom-right OR blue "Compose" button top-left
- Outlook: "New Email" button in toolbar, top-left
- ProtonMail: "Compose" button in left sidebar
- Yahoo Mail: "Compose" button top-left
- GoMail (test app): Unlabeled button, top-left sidebar

**Decision Rule:**
When you see multiple unlabeled buttons in an email interface:
1. The compose button is usually the FIRST unlabeled button
2. It's positioned at the TOP of the sidebar or main area
3. It's NOT in a modal/dialog (those are usually secondary actions)
4. If there's a button with ID like 'button_189' or 'button_194' with NO text, and it's near the top-left, it's likely compose

**Anti-patterns (NOT compose buttons):**
- Buttons labeled "Create new label", "Settings", "Search"
- Buttons inside email rows (those are for individual emails)
- Buttons in the bottom toolbar
- Close/cancel buttons (labeled 'close', 'x', 'cancel')

### Search Box
**Purpose:** Filter/search emails

**Visual Characteristics:**
- Input field with type='search' or role='searchbox'
- Usually has placeholder text like "Search mail", "Search", "Find"
- Located in top toolbar or header
- Often has magnifying glass icon

**Common patterns:**
- Appears in top-right or center of header
- May have an associated "Search" button next to it
- Usually wider than other input fields (300-500px)

**Decision Rule:**
- Look for role='searchbox' or input with placeholder containing 'search'
- Prefer search over manual scanning when task mentions "find", "search for", "all emails from"

### Inbox/Email List
**Purpose:** Displays list of emails

**Visual Characteristics:**
- Container with multiple list items (role='listitem')
- Each item shows: sender, subject, preview, timestamp
- Usually scrollable
- Takes up majority of screen space

**Common patterns:**
- Each email is a separate listitem with clickable area
- Selection checkboxes on left side
- Preview text truncated with '...'

### Email Action Buttons
**Purpose:** Perform actions on selected emails

**Common actions:**
- Delete/Trash: Usually labeled "Delete" or trash icon
- Archive: May be labeled "Archive" or box icon
- Mark as read/unread: Eye icon or "Mark as read"
- Move to folder: Folder icon or "Move"

**Position:** Usually in toolbar above email list OR in dropdown menu

## Recognition Strategy

When navigating an email interface for the first time:

1. **Identify the compose button:**
   - Scan for button with compose-related keywords
   - If none found, look for FIRST unlabeled button in top-left
   - Check position: x < 300, y < 300
   - Verify it's NOT inside a dialog or modal

2. **Locate search functionality:**
   - Look for searchbox role or search input
   - Check for magnifying glass icon
   - Usually in header/toolbar

3. **Find email list:**
   - Look for container with multiple listitems
   - Each item should have email metadata (sender, subject)

4. **Identify action buttons:**
   - Look for buttons in toolbar above email list
   - Common labels: Delete, Archive, Move, Mark as read

## Task-Specific Strategies

### "Compose new email" tasks:
1. Look for compose button (see patterns above)
2. If multiple unlabeled buttons, click the FIRST one in top-left
3. Wait for compose dialog to appear
4. Fill recipient, subject, body fields
5. Click "Send" button

### "Search for emails" tasks:
1. Locate search box (role='searchbox')
2. Type search query
3. Press Enter or click Search button
4. Wait for results to load

### "Delete/Move emails" tasks:
1. Use search to find specific emails (if task mentions sender/subject)
2. Select emails using checkboxes
3. Click Delete/Move button in toolbar
4. Confirm action if dialog appears

## Confidence Scoring

When deciding which button to click:

**High confidence (0.9):**
- Button labeled "Compose", "New Email", "Write"
- Searchbox with role='searchbox'
- Button with compose icon in expected position

**Medium confidence (0.7):**
- First unlabeled button in top-left (likely compose)
- Input field in header (likely search)
- Button near top with primary color

**Low confidence (0.5):**
- Multiple unlabeled buttons, unsure which is compose
- No clear search box visible
- Need to guess between similar elements

**Use low confidence when:**
- You're guessing between multiple similar elements
- The UI doesn't match expected patterns
- You need to try and see what happens
"""

# Calendar interface patterns
CALENDAR_UI_PATTERNS = """
## Calendar Interface UI Patterns

### New Event Button
**Common labels:** "Create", "New Event", "+", "Add Event"
**Position:** Top-left or top-right
**Visual:** Often brightly colored button

### Date Picker
**Common patterns:** Grid of dates, current date highlighted
**Actions:** Click date to select, use arrows to change month

### Event List
**Common patterns:** List of events with time, title, location
**Actions:** Click event to view/edit details
"""

# E-commerce interface patterns
ECOMMERCE_UI_PATTERNS = """
## E-commerce Interface UI Patterns

### Search Box
**Position:** Top-center or top-right of header
**Common placeholders:** "Search products", "What are you looking for?"
**Pattern:** Large, prominent input field

### Product Cards
**Elements:** Image, title, price, "Add to Cart" button
**Layout:** Grid of cards, 2-4 columns
**Actions:** Click card for details, click button to add to cart

### Shopping Cart
**Icons:** Shopping cart icon with item count badge
**Position:** Top-right corner
**Actions:** Click to view cart contents

### Filters/Categories
**Position:** Left sidebar
**Elements:** Checkboxes, dropdowns, price ranges
**Common labels:** "Category", "Price", "Brand", "Rating"
"""

def get_ui_patterns_for_domain(url: str) -> str:
    """
    Get relevant UI patterns based on URL domain

    Args:
        url: Current page URL

    Returns:
        UI patterns text to include in agent prompt
    """
    url_lower = url.lower()

    if 'mail' in url_lower or 'email' in url_lower:
        return EMAIL_UI_PATTERNS
    elif 'calendar' in url_lower or 'cal' in url_lower:
        return CALENDAR_UI_PATTERNS
    elif 'shop' in url_lower or 'store' in url_lower or 'amazon' in url_lower:
        return ECOMMERCE_UI_PATTERNS
    else:
        # Return generic patterns for unknown domains
        return EMAIL_UI_PATTERNS  # Default to email as it's most common in tests


def get_element_identification_guidance(task_goal: str, elements: list) -> str:
    """
    Provide specific guidance for identifying elements based on task goal

    Args:
        task_goal: The current task goal
        elements: Available elements

    Returns:
        Specific guidance text
    """
    task_lower = task_goal.lower()

    guidance = "\n## Element Identification Guidance\n\n"

    # Compose email task
    if 'compose' in task_lower or 'new email' in task_lower or 'send email' in task_lower:
        # Count unlabeled buttons
        unlabeled_buttons = [
            el for el in elements
            if el.get('role') == 'button' and not el.get('name') and not el.get('text')
        ]

        if unlabeled_buttons:
            first_button_id = unlabeled_buttons[0].get('id', 'unknown')
            guidance += f"""
**Task:** Compose new email

**Likely compose button:** Element ID '{first_button_id}'
**Reasoning:** This is the first unlabeled button in the interface, which is typically the compose button in email apps.

**Action:** Click element '{first_button_id}' to open compose dialog.

**If that doesn't work:** Look for buttons labeled "Compose", "New", "Write", or try the second unlabeled button.
"""
        else:
            guidance += """
**Task:** Compose new email

**Look for:** Button labeled "Compose", "New Email", "Write", or "New Message"
**Position:** Usually top-left corner or left sidebar
**Fallback:** Look for button with pencil/plus icon
"""

    # Search task
    elif 'search' in task_lower or 'find' in task_lower or 'from' in task_lower:
        search_elements = [
            el for el in elements
            if el.get('role') in ['searchbox', 'textbox'] and 'search' in el.get('name', '').lower()
        ]

        if search_elements:
            search_id = search_elements[0].get('id', 'unknown')
            guidance += f"""
**Task:** Search for emails

**Search box found:** Element ID '{search_id}'

**Action plan:**
1. Click element '{search_id}' to focus search box
2. Type your search query
3. Press Enter to search

**Search query extraction:** Look for quoted text or specific names in the task goal.
"""
        else:
            guidance += """
**Task:** Search for emails

**Look for:** Search box or input field with placeholder like "Search mail"
**Position:** Usually in top toolbar or header
**Role:** Should have role='searchbox' or 'textbox'
**Fallback:** Manual scanning through email list
"""

    # Delete/Move task
    elif 'delete' in task_lower or 'trash' in task_lower or 'move' in task_lower:
        guidance += """
**Task:** Delete or move emails

**Strategy:**
1. First, USE SEARCH to find the specific emails mentioned in the task
2. Select emails using checkboxes (if available)
3. Click Delete/Trash button in toolbar
4. Confirm if dialog appears

**Important:** Don't try to manually find emails by scrolling. Use search functionality first!
"""

    return guidance

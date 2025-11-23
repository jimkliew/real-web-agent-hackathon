"""
Task 5 Handler: Schedule Email
Composes an email and schedules it to be sent at a specific date/time
"""
import logging
import re
from typing import Dict, List, Optional
from .base_handler import BaseTaskHandler

logger = logging.getLogger(__name__)


class ScheduleEmailHandler(BaseTaskHandler):
    """
    Handles email scheduling workflow
    Pattern: "Schedule email to X, subject Y, body Z, send on DATE at TIME"
    """

    def __init__(self):
        super().__init__()
        # States: find_compose → fill_fields → open_schedule → set_date → set_time → confirm
        self.state = 'find_compose'
        self.recipient = ''
        self.subject = ''
        self.body = ''
        self.schedule_date = ''  # e.g., "Monday", "Tomorrow", "2024-03-15"
        self.schedule_time = ''  # e.g., "9:00 AM", "14:30"
        self.fields_filled = False
        self.scroll_attempts = 0
        self.max_scroll_attempts = 3
        self.schedule_menu_attempts = 0
        self.max_schedule_menu_attempts = 5

    def can_handle(self, goal: str) -> bool:
        """Detect schedule email tasks"""
        goal_lower = goal.lower()

        # Must have "schedule" keyword
        has_schedule = 'schedule' in goal_lower

        # Must be email-related
        has_email = ('email' in goal_lower or 'message' in goal_lower)

        # Should have time/date indicators
        has_timing = any(word in goal_lower for word in
                        ['send on', 'send at', 'monday', 'tuesday', 'wednesday',
                         'thursday', 'friday', 'saturday', 'sunday', 'tomorrow',
                         'am', 'pm', ':00'])

        return has_schedule and has_email and has_timing

    def execute(self, goal: str, elements: List[Dict], current_state: Dict) -> Optional[Dict]:
        """Execute schedule email workflow"""

        # Parse goal on first execution
        if not self.recipient:
            self._parse_goal(goal)

        self.log_action(f"STATE: {self.state}",
                       f"To={self.recipient}, Date={self.schedule_date}, Time={self.schedule_time}")

        # State machine execution
        if self.state == 'find_compose':
            return self._find_and_click_compose(elements)

        elif self.state == 'fill_fields':
            return self._fill_email_fields(elements)

        elif self.state == 'open_schedule':
            return self._open_schedule_menu(elements)

        elif self.state == 'set_date':
            return self._set_schedule_date(elements)

        elif self.state == 'set_time':
            return self._set_schedule_time(elements)

        elif self.state == 'confirm':
            return self._confirm_schedule(elements)

        return None

    def _parse_goal(self, goal: str):
        """Extract recipient, subject, body, date, time from goal"""

        # Extract recipient (email address)
        email_match = re.search(r'[\w\.-]+@[\w\.-]+', goal)
        if email_match:
            self.recipient = email_match.group(0)

        # Extract subject
        subject_match = re.search(r'subject\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if subject_match:
            self.subject = subject_match.group(1)

        # Extract body
        body_match = re.search(r'body\s+["\']([^"\']+)["\']', goal, re.IGNORECASE)
        if body_match:
            self.body = body_match.group(1)

        # Extract date (look for day names or "tomorrow")
        date_patterns = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday',
                        'saturday', 'sunday', 'tomorrow', 'next week']
        goal_lower = goal.lower()
        for day in date_patterns:
            if day in goal_lower:
                self.schedule_date = day.capitalize()
                break

        # Extract time (look for HH:MM AM/PM pattern)
        time_match = re.search(r'(\d{1,2}):?(\d{2})?\s*(am|pm)', goal, re.IGNORECASE)
        if time_match:
            hour = time_match.group(1)
            minute = time_match.group(2) or '00'
            period = time_match.group(3).upper()
            self.schedule_time = f"{hour}:{minute} {period}"

        self.log_action("PARSED",
                       f"To={self.recipient}, Subj={self.subject}, "
                       f"Date={self.schedule_date}, Time={self.schedule_time}")

    def _find_and_click_compose(self, elements: List[Dict]) -> Optional[Dict]:
        """Find and click compose button (reuse Task 3 logic)"""

        # Strategy 1: Look for "Compose" button
        compose_btn = self.find_button(elements, 'Compose')
        if compose_btn:
            self.log_action("FOUND", f"Compose button: {compose_btn['id']}")
            self.state = 'fill_fields'
            self.scroll_attempts = 0
            return {
                'type': 'click',
                'element_id': compose_btn['id']
            }

        # Strategy 2: Look for compose-related buttons with context
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '').lower()
                if any(word in name for word in ['compose', 'new email', 'new message', 'write']):
                    if 'label' not in name:
                        self.log_action("FOUND", f"Compose button: {elem['id']}")
                        self.state = 'fill_fields'
                        self.scroll_attempts = 0
                        return {
                            'type': 'click',
                            'element_id': elem['id']
                        }

        # Strategy 3: Generic "New" button (with exclusions)
        new_btn = self.find_button(elements, 'New')
        if new_btn:
            btn_name = new_btn.get('name', '').lower()
            if 'label' not in btn_name and 'folder' not in btn_name:
                self.log_action("FOUND", f"New button: {new_btn['id']}")
                self.state = 'fill_fields'
                self.scroll_attempts = 0
                return {
                    'type': 'click',
                    'element_id': new_btn['id']
                }

        # Strategy 4: Look for any button with "+" or similar compose indicators
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '')
                # Look for buttons with + or create/write indicators
                if name in ['+', '✏️', '✉️'] or 'create' in name.lower() or 'write' in name.lower():
                    self.log_action("FOUND", f"Create button: {elem['id']}")
                    self.state = 'fill_fields'
                    self.scroll_attempts = 0
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        # Check scroll attempts
        self.scroll_attempts += 1
        if self.scroll_attempts >= self.max_scroll_attempts:
            self.log_action("FALLBACK", f"Max scroll attempts ({self.max_scroll_attempts}) reached, falling back to LLM")
            self.scroll_attempts = 0
            return None  # Fall back to LLM

        self.log_action("NOT_FOUND", f"Compose button not found (attempt {self.scroll_attempts}/{self.max_scroll_attempts})")
        return {'type': 'scroll', 'direction': 'up', 'amount': 300}

    def _fill_email_fields(self, elements: List[Dict]) -> Optional[Dict]:
        """Fill To, Subject, and Body fields"""

        if self.fields_filled:
            # Move to schedule menu
            self.state = 'open_schedule'
            return None

        # Fill To field
        to_field = self.find_input_field(elements, 'To')
        if to_field and self.recipient:
            self.log_action("FILLING", f"To field with {self.recipient}")
            return {
                'type': 'fill',
                'element_id': to_field['id'],
                'value': self.recipient
            }

        # Fill Subject field
        subject_field = self.find_input_field(elements, 'Subject')
        if subject_field and self.subject:
            self.log_action("FILLING", f"Subject field")
            return {
                'type': 'fill',
                'element_id': subject_field['id'],
                'value': self.subject
            }

        # Fill Body field
        for elem in elements:
            if elem.get('role') in ['textbox', 'textarea']:
                name = elem.get('name', '').lower()
                if any(word in name for word in ['body', 'message', 'compose']):
                    if self.body:
                        self.log_action("FILLING", "Body field")
                        self.fields_filled = True
                        return {
                            'type': 'fill',
                            'element_id': elem['id'],
                            'value': self.body
                        }

        # If all fields filled or can't find more, move to schedule
        self.log_action("INFO", "Fields filled, moving to schedule")
        self.fields_filled = True
        self.state = 'open_schedule'
        return None

    def _open_schedule_menu(self, elements: List[Dict]) -> Optional[Dict]:
        """Open the schedule send menu"""

        # Look for "Schedule send" button
        schedule_btn = self.find_button(elements, 'Schedule send')
        if schedule_btn:
            self.log_action("CLICKING", "Schedule send button")
            self.state = 'set_date'
            self.schedule_menu_attempts = 0
            return {
                'type': 'click',
                'element_id': schedule_btn['id']
            }

        # Look for "Schedule" button
        schedule_btn = self.find_button(elements, 'Schedule')
        if schedule_btn:
            self.log_action("CLICKING", "Schedule button")
            self.state = 'set_date'
            self.schedule_menu_attempts = 0
            return {
                'type': 'click',
                'element_id': schedule_btn['id']
            }

        # Look for clock/timer icon button
        for elem in elements:
            if elem.get('role') == 'button':
                name = elem.get('name', '').lower()
                if 'schedule' in name or 'send later' in name or 'timer' in name:
                    self.log_action("CLICKING", f"Schedule-like button: {elem['id']}")
                    self.state = 'set_date'
                    self.schedule_menu_attempts = 0
                    return {
                        'type': 'click',
                        'element_id': elem['id']
                    }

        # Try dropdown/menu near send button
        send_btn = self.find_button(elements, 'Send')
        if send_btn:
            # Look for dropdown arrow near send button
            for elem in elements:
                if elem.get('role') == 'button':
                    name = elem.get('name', '').lower()
                    if 'dropdown' in name or 'more' in name or 'options' in name:
                        self.log_action("CLICKING", "Dropdown near send")
                        self.schedule_menu_attempts = 0
                        return {
                            'type': 'click',
                            'element_id': elem['id']
                        }

        # Check attempts and fall back to LLM
        self.schedule_menu_attempts += 1
        if self.schedule_menu_attempts >= self.max_schedule_menu_attempts:
            self.log_action("FALLBACK", f"Max schedule menu attempts ({self.max_schedule_menu_attempts}) reached, falling back to LLM")
            self.schedule_menu_attempts = 0
            return None  # Fall back to LLM

        self.log_action("NOT_FOUND", f"Schedule menu not found (attempt {self.schedule_menu_attempts}/{self.max_schedule_menu_attempts})")
        return None  # Wait for next cycle

    def _set_schedule_date(self, elements: List[Dict]) -> Optional[Dict]:
        """Set the schedule date"""

        if not self.schedule_date:
            self.log_action("ERROR", "No schedule date specified")
            return None

        # Look for date picker or day buttons
        for elem in elements:
            name = elem.get('name', '').lower()

            # Match day name
            if self.schedule_date.lower() in name:
                self.log_action("CLICKING", f"Date option: {self.schedule_date}")
                self.state = 'set_time'
                return {
                    'type': 'click',
                    'element_id': elem['id']
                }

        # Look for "Tomorrow" option
        if self.schedule_date.lower() == 'tomorrow':
            tomorrow_elem = self.find_element_by_text(elements, 'Tomorrow')
            if tomorrow_elem:
                self.log_action("CLICKING", "Tomorrow option")
                self.state = 'set_time'
                return {
                    'type': 'click',
                    'element_id': tomorrow_elem['id']
                }

        self.log_action("NOT_FOUND", f"Date option '{self.schedule_date}' not found")
        # Try moving to time anyway
        self.state = 'set_time'
        return None

    def _set_schedule_time(self, elements: List[Dict]) -> Optional[Dict]:
        """Set the schedule time"""

        if not self.schedule_time:
            self.log_action("ERROR", "No schedule time specified")
            return None

        # Look for time picker or time input
        time_input = self.find_input_field(elements, 'Time')
        if time_input:
            self.log_action("FILLING", f"Time field with {self.schedule_time}")
            self.state = 'confirm'
            return {
                'type': 'fill',
                'element_id': time_input['id'],
                'value': self.schedule_time
            }

        # Look for specific time options
        for elem in elements:
            name = elem.get('name', '').lower()
            time_lower = self.schedule_time.lower()

            # Match time string (e.g., "9:00 am")
            if time_lower in name:
                self.log_action("CLICKING", f"Time option: {self.schedule_time}")
                self.state = 'confirm'
                return {
                    'type': 'click',
                    'element_id': elem['id']
                }

        self.log_action("NOT_FOUND", f"Time option '{self.schedule_time}' not found")
        # Try confirming anyway
        self.state = 'confirm'
        return None

    def _confirm_schedule(self, elements: List[Dict]) -> Optional[Dict]:
        """Confirm the scheduled send"""

        # Look for "Schedule send" confirmation button
        confirm_btn = self.find_button(elements, 'Schedule send')
        if confirm_btn:
            self.log_action("CLICKING", "Schedule send confirmation")
            self.state = 'find_compose'  # Reset for next task
            return {
                'type': 'click',
                'element_id': confirm_btn['id']
            }

        # Look for generic "Confirm" or "OK" button
        for btn_text in ['Confirm', 'OK', 'Done', 'Schedule']:
            btn = self.find_button(elements, btn_text)
            if btn:
                self.log_action("CLICKING", f"{btn_text} button")
                self.state = 'find_compose'
                return {
                    'type': 'click',
                    'element_id': btn['id']
                }

        self.log_action("NOT_FOUND", "Confirmation button not found")
        return None

"""
Utility functions for meeting transcript analysis.
"""
import json
import re
from datetime import datetime, timedelta
from dateutil import parser as date_parser
from typing import Dict, List, Optional, Tuple


def load_people_directory(filepath: str) -> Dict[str, Dict[str, str]]:
    """Load the people directory from JSON file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # Validate structure
            if not isinstance(data, dict):
                return {}
            # Ensure all entries have required fields
            validated = {}
            for name, info in data.items():
                if isinstance(info, dict):
                    validated[name] = {
                        'email': info.get('email', ''),
                        'role': info.get('role', '')
                    }
            return validated
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}
    except Exception:
        return {}


def match_name(first_name: str, people_dir: Dict[str, Dict[str, str]]) -> Optional[str]:
    """
    Match a first name (or partial name) to a full name in the people directory.
    Returns the full name if found, None otherwise.
    """
    first_name_lower = first_name.strip().lower()
    
    # Try exact first name match
    for full_name in people_dir.keys():
        name_parts = full_name.split()
        if name_parts and name_parts[0].lower() == first_name_lower:
            return full_name
    
    # Try partial match
    for full_name in people_dir.keys():
        if first_name_lower in full_name.lower():
            return full_name
    
    return None


def resolve_deadline(deadline_text: str, reference_date: str) -> Optional[str]:
    """
    Resolve relative deadlines using the reference date.
    Returns ISO format date string (YYYY-MM-DD) or None if unclear.
    """
    try:
        ref_date = datetime.strptime(reference_date, '%Y-%m-%d')
    except ValueError:
        # Try alternative formats
        ref_date = date_parser.parse(reference_date).date()
        ref_date = datetime.combine(ref_date, datetime.min.time())
    
    deadline_text = deadline_text.lower().strip()
    
    # Handle "by Friday", "next Friday", etc.
    days_of_week = {
        'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
        'friday': 4, 'saturday': 5, 'sunday': 6
    }
    
    # Extract day of week
    for day_name, day_num in days_of_week.items():
        if day_name in deadline_text:
            is_next = 'next' in deadline_text
            # Calculate days until that day
            current_day = ref_date.weekday()
            days_ahead = day_num - current_day
            
            if days_ahead < 0 or is_next:
                days_ahead += 7  # Next week
            
            if is_next and day_num == current_day:
                days_ahead = 7  # Next week's same day
            
            target_date = ref_date + timedelta(days=days_ahead)
            return target_date.strftime('%Y-%m-%d')
    
    # Handle "by the 15th", "on the 15th", etc.
    date_match = re.search(r'(?:by|on|before)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?', deadline_text)
    if date_match:
        day = int(date_match.group(1))
        target_date = ref_date.replace(day=day)
        # If day has passed, assume next month
        if target_date < ref_date:
            if ref_date.month == 12:
                target_date = target_date.replace(year=ref_date.year + 1, month=1)
            else:
                target_date = target_date.replace(month=ref_date.month + 1)
        return target_date.strftime('%Y-%m-%d')
    
    # Handle "next week", "in a week", "week from now"
    if 'next week' in deadline_text or 'in a week' in deadline_text or 'week from now' in deadline_text:
        target_date = ref_date + timedelta(weeks=1)
        return target_date.strftime('%Y-%m-%d')
    
    # Handle "today", "end of day"
    if 'today' in deadline_text or 'end of day' in deadline_text:
        return ref_date.strftime('%Y-%m-%d')
    
    # Handle "end of week" (assuming Friday)
    if 'end of week' in deadline_text or 'eow' in deadline_text:
        days_until_friday = (4 - ref_date.weekday()) % 7
        if days_until_friday == 0:
            days_until_friday = 7
        target_date = ref_date + timedelta(days=days_until_friday)
        return target_date.strftime('%Y-%m-%d')
    
    # Handle "ASAP", "immediately", "urgent"
    if any(word in deadline_text for word in ['asap', 'immediately', 'urgent', 'right away']):
        return ref_date.strftime('%Y-%m-%d')
    
    # Handle "in X days"
    days_match = re.search(r'in\s+(\d+)\s+days?', deadline_text)
    if days_match:
        days = int(days_match.group(1))
        target_date = ref_date + timedelta(days=days)
        return target_date.strftime('%Y-%m-%d')
    
    # Handle "in two weeks", "in 2 weeks"
    weeks_match = re.search(r'in\s+(\d+)\s+weeks?', deadline_text)
    if weeks_match:
        weeks = int(weeks_match.group(1))
        target_date = ref_date + timedelta(weeks=weeks)
        return target_date.strftime('%Y-%m-%d')
    
    # Try to parse as absolute date
    try:
        parsed_date = date_parser.parse(deadline_text, default=ref_date)
        return parsed_date.strftime('%Y-%m-%d')
    except:
        pass
    
    return None


def determine_priority(evidence: str) -> str:
    """
    Determine priority based on urgency language in the evidence text.
    Returns "High", "Medium", or "Low".
    """
    evidence_lower = evidence.lower()
    
    # High priority indicators
    high_priority_words = ['asap', 'urgent', 'critical', 'immediately', 'right away', 
                          'today', 'end of day', 'blocking', 'must', 'required']
    if any(word in evidence_lower for word in high_priority_words):
        return "High"
    
    # Medium priority indicators (specific deadlines)
    if any(word in evidence_lower for word in ['by friday', 'by next', 'by the', 
                                               'end of week', 'deadline', 'by']):
        return "Medium"
    
    # Default to Low if no urgency indicators
    return "Low"


def validate_json_output(output: dict) -> dict:
    """
    Validate and ensure the JSON output has the correct structure.
    Handles any malformed or missing data gracefully.
    """
    if not isinstance(output, dict):
        # Return empty structure if output is not a dict
        return {
            'action_items': [],
            'key_decisions': [],
            'risks_questions': [],
            'follow_up_emails': [],
            'summary': ''
        }
    
    required_keys = ['action_items', 'key_decisions', 'risks_questions', 
                     'follow_up_emails', 'summary']
    
    validated = {}
    
    # Ensure all required keys exist with safe defaults
    for key in required_keys:
        if key not in output:
            validated[key] = [] if key != 'summary' else ""
        else:
            value = output[key]
            # Ensure correct type
            if key == 'summary':
                validated[key] = str(value) if value else ""
            else:
                validated[key] = value if isinstance(value, list) else []
    
    # Validate action_items structure
    if isinstance(validated['action_items'], list):
        for item in validated['action_items']:
            if not isinstance(item, dict):
                continue
            required_item_keys = ['task', 'owner', 'deadline', 'priority', 'evidence']
            for key in required_item_keys:
                if key not in item:
                    if key == 'priority':
                        item[key] = "Low"
                    elif key == 'deadline':
                        item[key] = None
                    else:
                        item[key] = ""
                # Ensure types are correct
                if key == 'priority' and item[key] not in ['High', 'Medium', 'Low']:
                    item[key] = "Medium"
    
    # Validate follow_up_emails structure
    if isinstance(validated['follow_up_emails'], list):
        for email in validated['follow_up_emails']:
            if not isinstance(email, dict):
                continue
            required_email_keys = ['to', 'subject', 'body']
            for key in required_email_keys:
                if key not in email:
                    email[key] = ""
                # Ensure string type
                email[key] = str(email[key]) if email[key] else ""
    
    # Validate key_decisions and risks_questions are lists of strings
    for key in ['key_decisions', 'risks_questions']:
        if isinstance(validated[key], list):
            validated[key] = [str(item) for item in validated[key] if item]
        else:
            validated[key] = []
    
    return validated

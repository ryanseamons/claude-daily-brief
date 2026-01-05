#!/usr/bin/env python3
"""
Google Calendar helper using CalDAV with App Password.
Works with both read and write operations.

Usage:
    source ~/.claude/venv/bin/activate
    python3 ~/.claude/calendar_helper.py ryan@latitude.io today
    python3 ~/.claude/calendar_helper.py ryan@latitude.io week
    python3 ~/.claude/calendar_helper.py ryan@latitude.io add "Meeting" "2026-01-15 10:00" "2026-01-15 11:00"
"""

import caldav
import subprocess
import sys
from datetime import datetime, timedelta

def get_password(email_addr):
    result = subprocess.run(
        ['security', 'find-generic-password', '-a', email_addr, '-s', 'gmail-imap', '-w'],
        capture_output=True, text=True
    )
    return result.stdout.strip().replace(' ', '')

def get_calendar(email):
    password = get_password(email)
    url = f'https://www.google.com/calendar/dav/{email}/events/'
    client = caldav.DAVClient(url=url, username=email, password=password)
    principal = client.principal()
    return principal.calendars()[0]

def get_events(email, days=1):
    """Get events for the next N days"""
    calendar = get_calendar(email)

    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=days)

    events = calendar.search(start=start, end=end, event=True, expand=True)

    results = []
    for event in events:
        try:
            vevent = event.vobject_instance.vevent
            summary = str(vevent.summary.value) if hasattr(vevent, 'summary') else 'No title'
            dtstart = vevent.dtstart.value
            dtend = vevent.dtend.value if hasattr(vevent, 'dtend') else None
            location = str(vevent.location.value) if hasattr(vevent, 'location') else ''

            results.append({
                'summary': summary,
                'start': dtstart,
                'end': dtend,
                'location': location
            })
        except Exception as e:
            pass

    # Sort by start time
    results.sort(key=lambda x: x['start'] if hasattr(x['start'], 'timestamp') else datetime.min)
    return results

def event_exists(calendar, summary, start):
    """Check if an event with similar summary already exists at the given time"""
    from datetime import timedelta

    # Search for events in a window around the start time
    search_start = start - timedelta(hours=1)
    search_end = start + timedelta(hours=1)

    events = calendar.search(start=search_start, end=search_end, event=True, expand=True)

    for event in events:
        try:
            vevent = event.vobject_instance.vevent
            existing_summary = str(vevent.summary.value) if hasattr(vevent, 'summary') else ''

            # Check if summaries are similar (case-insensitive, partial match)
            if summary.lower() in existing_summary.lower() or existing_summary.lower() in summary.lower():
                return True
        except:
            pass

    return False

def add_event(email, summary, start_str, end_str, location='', description='', check_duplicate=True):
    """Add an event to the calendar (checks for duplicates by default)"""
    calendar = get_calendar(email)

    # Parse dates
    start = datetime.strptime(start_str, '%Y-%m-%d %H:%M')
    end = datetime.strptime(end_str, '%Y-%m-%d %H:%M')

    # Check for duplicates
    if check_duplicate and event_exists(calendar, summary, start):
        return False  # Event already exists

    ical = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Claude//Daily Brief//EN
BEGIN:VEVENT
DTSTART;TZID=America/Denver:{start.strftime('%Y%m%dT%H%M%S')}
DTEND;TZID=America/Denver:{end.strftime('%Y%m%dT%H%M%S')}
SUMMARY:{summary}
DESCRIPTION:{description.replace(chr(10), '\\n')}
LOCATION:{location}
END:VEVENT
END:VCALENDAR"""

    calendar.save_event(ical)
    return True

def print_events(events):
    """Pretty print events"""
    current_date = None
    for e in events:
        start = e['start']
        if hasattr(start, 'strftime'):
            date_str = start.strftime('%a %b %d')
            time_str = start.strftime('%H:%M')
        else:
            date_str = str(start)
            time_str = ''

        if date_str != current_date:
            print(f"\n{date_str}")
            current_date = date_str

        loc = f" @ {e['location']}" if e['location'] else ''
        print(f"  {time_str}  {e['summary']}{loc}")

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python3 calendar_helper.py EMAIL COMMAND [args]")
        print("Commands: today, week, add")
        sys.exit(1)

    email = sys.argv[1]
    command = sys.argv[2]

    if command == 'today':
        events = get_events(email, days=1)
        print(f"Today's events for {email}:")
        print_events(events)

    elif command == 'week':
        events = get_events(email, days=7)
        print(f"This week's events for {email}:")
        print_events(events)

    elif command == 'add':
        if len(sys.argv) < 6:
            print("Usage: add SUMMARY START END [LOCATION]")
            sys.exit(1)
        summary = sys.argv[3]
        start = sys.argv[4]
        end = sys.argv[5]
        location = sys.argv[6] if len(sys.argv) > 6 else ''
        add_event(email, summary, start, end, location)
        print(f"Added: {summary}")

    else:
        print(f"Unknown command: {command}")

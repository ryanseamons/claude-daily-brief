# Claude Daily Brief & Email Triage

A Claude Code skill that generates a focused morning briefing from Gmail, Google Calendar, and iMessage. Also includes intelligent email triage for work email.

**Philosophy:** Think Ocean's 11 casino briefing—crisp, prioritized, actionable. Not a data dump.

**Features:**
- Interactive checkboxes on action items (persisted via localStorage)
- **Dismissible items** — Acknowledge "heads up" items, they fade away
- **Brief ↔ Triage integration** — Dismissed items inform email triage (auto-archive)
- Date-based file naming (`daily-brief-2026-01-04.html`) — each day's state preserved
- Progress bar and stats in header
- Auto-cleanup of briefs older than 30 days

## What It Does

### Daily Brief
- Pulls today's calendar events (work + personal)
- Scans recent emails for urgent/important items
- Checks iMessages for family/important contacts
- Generates a styled HTML briefing with sections:
  - **Critical** — Urgent items needing immediate action
  - **Today** — Your schedule at a glance
  - **Heads Up** — Coming soon / situational awareness
  - **Action Items** — Concrete next steps

### Email Triage
- Categorizes emails by intent (not just sender)
- Forwards receipts to expense tracking (Ramp)
- Moves emails to appropriate Gmail labels
- Surfaces important items, archives noise

## Prerequisites

- macOS (uses Keychain for secure credential storage)
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code)
- Google accounts with [App Passwords](https://myaccount.google.com/apppasswords) enabled
- Python 3 (comes with macOS)
- Node.js with Playwright (for brief state reading): `npm install -g playwright`

## Setup

### 1. Generate Google App Passwords

App Passwords let Claude access Gmail and Calendar without OAuth complexity.

1. Go to [Google App Passwords](https://myaccount.google.com/apppasswords)
2. Sign in to each Google account you want to use
3. Generate an app password (select "Mail" or "Other")
4. Save the 16-character password (you'll need it next)

**Note:** App Passwords require 2-factor authentication to be enabled on your Google account.

### 2. Store Passwords in macOS Keychain

For each email account, run:

```bash
security add-generic-password -a "your-email@gmail.com" -s "gmail-imap" -w "xxxx xxxx xxxx xxxx"
```

Replace `your-email@gmail.com` with your email and `xxxx xxxx xxxx xxxx` with the app password.

**Example:**
```bash
# Personal account
security add-generic-password -a "john@gmail.com" -s "gmail-imap" -w "abcd efgh ijkl mnop"

# Work account
security add-generic-password -a "john@company.com" -s "gmail-imap" -w "qrst uvwx yzab cdef"
```

To verify it worked:
```bash
security find-generic-password -a "your-email@gmail.com" -s "gmail-imap" -w
```

### 3. Create Python Virtual Environment

Claude Code needs `caldav` and `vobject` packages for calendar access:

```bash
# Create venv in Claude's config directory
python3 -m venv ~/.claude/venv

# Activate and install packages
source ~/.claude/venv/bin/activate
pip install caldav vobject

# Deactivate when done
deactivate
```

### 4. Create the Calendar Helper Script

Create `~/.claude/calendar_helper.py`:

```python
#!/usr/bin/env python3
"""
Google Calendar helper using CalDAV with App Password.
Works with both read and write operations.

Usage:
    source ~/.claude/venv/bin/activate
    python3 ~/.claude/calendar_helper.py your@email.com today
    python3 ~/.claude/calendar_helper.py your@email.com week
    python3 ~/.claude/calendar_helper.py your@email.com add "Meeting" "2026-01-15 10:00" "2026-01-15 11:00"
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

    # Adjust timezone as needed (default: America/Denver)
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
        result = add_event(email, summary, start, end, location)
        if result:
            print(f"Added: {summary}")
        else:
            print(f"Skipped (already exists): {summary}")

    else:
        print(f"Unknown command: {command}")
```

### 5. Create the Skill Files

Create `~/.claude/skills/daily-brief.md` and `~/.claude/skills/email-triage.md`. Copy the contents from the `skills/` folder in this repo.

### 6. Create Personal Context (Optional)

For persistent context across sessions, create `~/.claude/context/ryan.md` with info Claude should remember:

```markdown
# Personal Context

## Family
- Spouse: [Name]
- Kids: [Names, ages]

## Work
- Company: [Company name]
- Role: [Your role]
- Email: [work email]

## Email Preferences
- Work: Triage aggressively, zero inbox goal
- Personal: Surface in daily brief, don't auto-act
- Receipts over $500: Always surface for awareness

## Key Contacts
- Boss: [Name, email]
- Team: [Names]
```

## Usage

Once set up, just ask Claude Code:

```
run daily brief
```

or

```
triage my work email
```

Claude will:
1. Read the skill instructions from `~/.claude/skills/`
2. Connect to Gmail via IMAP using your app passwords
3. Connect to Google Calendar via CalDAV
4. Generate the briefing or perform triage

### Quick Access

Add this alias to your `~/.zshrc` for instant access to today's brief:

```bash
# Daily Brief shortcut
alias brief="open /tmp/daily-brief-$(date +%Y-%m-%d).html"
```

Then just type `brief` in terminal to open today's briefing.

### The Daily Workflow

1. **Morning:** Ask Claude to "run daily brief"
2. **Review:** Brief opens in browser with your schedule, critical items, action items
3. **Process:** Check off completed actions, dismiss acknowledged "heads up" items
4. **Triage:** Ask Claude to "triage my work email" — it reads what you've dismissed and auto-archives matching emails
5. **Throughout day:** Type `brief` to reopen and track progress

## How It Works

### Gmail Access (IMAP)

```python
import imaplib
import subprocess

def get_password(email_addr):
    result = subprocess.run(
        ['security', 'find-generic-password', '-a', email_addr, '-s', 'gmail-imap', '-w'],
        capture_output=True, text=True
    )
    return result.stdout.strip().replace(' ', '')

def connect_gmail(email_addr):
    password = get_password(email_addr)
    mail = imaplib.IMAP4_SSL('imap.gmail.com')
    mail.login(email_addr, password)
    return mail
```

### Calendar Access (CalDAV)

CalDAV works with Google app passwords—no OAuth required!

**Endpoint:** `https://www.google.com/calendar/dav/{email}/events/`

```python
import caldav

def get_calendar(email):
    password = get_password(email)
    url = f'https://www.google.com/calendar/dav/{email}/events/'
    client = caldav.DAVClient(url=url, username=email, password=password)
    return client.principal().calendars()[0]
```

### Moving Emails (Gmail-specific)

Gmail IMAP requires the `MOVE` command with UIDs:

```python
def archive_email(mail, uid_str):
    """Archive = move to All Mail (removes from inbox)"""
    return mail.uid('MOVE', uid_str, '"[Gmail]/All Mail"')

def move_to_label(mail, uid_str, label):
    """Move email to a Gmail label"""
    return mail.uid('MOVE', uid_str, f'"{label}"')
```

### Forwarding with Attachments

To forward emails and preserve attachments:

```python
from email.mime.multipart import MIMEMultipart
from email.mime.message import MIMEMessage

def forward_email(original_msg, to_addr, from_addr):
    fwd = MIMEMultipart()
    fwd['From'] = from_addr
    fwd['To'] = to_addr
    fwd['Subject'] = f"Fwd: {original_msg['Subject']}"

    # Attach original as message/rfc822 (preserves everything)
    fwd.attach(MIMEMessage(original_msg))

    # Send via SMTP...
```

### Brief ↔ Triage Integration

The daily brief stores interaction state (checked actions, dismissed items) in localStorage. When you dismiss a "heads up" item, it can include an `email-hint` that tells triage what to auto-archive.

**How it works:**

1. Brief items have `data-email-hint` attributes:
```html
<div class="heads-up-item dismissible" data-id="headsup-gusto" data-email-hint="gusto contribution">
```

2. When you dismiss an item, the hint is saved to localStorage

3. The `brief_state.py` script reads this state via Playwright:
```bash
python3 ~/.claude/brief_state.py  # Shows today's dismissed items
```

4. Triage checks dismissed hints and auto-archives matching emails

**Example flow:**
- Brief shows "Gusto contribution invoice ready"
- You click dismiss (you've seen it, don't need to act)
- Later, triage runs and sees "gusto contribution" was dismissed
- Gusto emails get auto-archived instead of needing manual triage

### Brief State Script

Create `~/.claude/brief_state.py` to read brief state from the browser:

```python
#!/usr/bin/env python3
"""Read daily brief state via Playwright."""

from playwright.sync_api import sync_playwright
from datetime import datetime

def get_brief_state(date=None):
    if date is None:
        date = datetime.now().strftime('%Y-%m-%d')

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(f'file:///tmp/daily-brief-{date}.html')

        state = page.evaluate(f'''() => {{
            return JSON.parse(localStorage.getItem("daily-brief-{date}") || "{{}}")
        }}''')

        browser.close()
        return state

if __name__ == '__main__':
    import sys
    date = sys.argv[1] if len(sys.argv) > 1 else None
    state = get_brief_state(date)

    print("Completed actions:", list(state.get('actions', {}).keys()))
    print("Dismissed items:", list(state.get('dismissed', {}).keys()))
```

## Why Not MCP Servers?

You might wonder about using MCP servers like `@gongrzhe/server-gmail-autoauth-mcp`. Those use OAuth which requires:
- Google Cloud Console project setup
- OAuth consent screen configuration
- Redirect URI configuration
- Token refresh handling

Our approach using **App Passwords** is simpler:
- No Google Cloud project needed
- No OAuth dance
- Works immediately
- Same functionality for our use case

## File Structure

```
~/.claude/
├── skills/
│   ├── daily-brief.md      # Brief generation instructions
│   └── email-triage.md     # Triage logic and patterns
├── context/
│   └── your-name.md        # Personal context (family, preferences)
├── calendar_helper.py      # CalDAV read/write helper
├── brief_state.py          # Read brief state via Playwright
├── email-patterns.json     # Auto-triage patterns
└── venv/                   # Python packages (caldav, vobject)
    └── bin/activate

/tmp/
└── daily-brief-YYYY-MM-DD.html  # Generated briefs (one per day)
```

## Troubleshooting

### "App password not found"
Make sure you stored the password in Keychain:
```bash
security find-generic-password -a "your@email.com" -s "gmail-imap" -w
```

### "Authentication failed"
- Verify 2FA is enabled on your Google account
- Generate a new app password
- Make sure there are no spaces when storing in Keychain

### "CalDAV connection failed"
- Verify the email address is correct
- Check that IMAP is enabled in Gmail settings
- Try regenerating the app password

### "Module not found: caldav"
Activate the venv before running:
```bash
source ~/.claude/venv/bin/activate
python3 ~/.claude/calendar_helper.py ...
```

## License

MIT

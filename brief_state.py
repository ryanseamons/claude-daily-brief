#!/usr/bin/env python3
"""
Read daily brief state from browser localStorage via Playwright.
Used by email triage to know what items have been dismissed/acknowledged.

Usage:
    python3 ~/.claude/brief_state.py [date]
    python3 ~/.claude/brief_state.py           # today's state
    python3 ~/.claude/brief_state.py 2026-01-04  # specific date
"""

import json
import sys
from datetime import datetime
from playwright.sync_api import sync_playwright

def get_brief_state(date=None):
    """
    Extract state from the daily brief's localStorage.
    Returns dict with 'actions' (checked items) and 'dismissed' (acknowledged items).
    """
    if date is None:
        date = datetime.now().strftime('%Y-%m-%d')

    brief_path = f'/tmp/daily-brief-{date}.html'
    storage_key = f'daily-brief-{date}'

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            page.goto(f'file://{brief_path}')

            # Read localStorage
            state = page.evaluate(f'''() => {{
                const data = localStorage.getItem("{storage_key}");
                return data ? JSON.parse(data) : null;
            }}''')

            # Also read the triage summary
            triage_state = page.evaluate('''() => {
                const data = localStorage.getItem("daily-brief-triage-state");
                return data ? JSON.parse(data) : null;
            }''')

            browser.close()

            return {
                'date': date,
                'state': state,
                'triage_hints': triage_state
            }

        except Exception as e:
            browser.close()
            return {
                'date': date,
                'error': str(e),
                'state': None,
                'triage_hints': None
            }

def get_dismissed_email_hints(date=None):
    """
    Get just the email hints for dismissed items.
    Useful for triage to know what to auto-archive.
    """
    result = get_brief_state(date)

    if result.get('triage_hints'):
        return result['triage_hints'].get('dismissed', [])

    # Fallback: parse from state
    if result.get('state') and result['state'].get('dismissed'):
        hints = []
        for item_id, info in result['state']['dismissed'].items():
            if isinstance(info, dict) and info.get('hint'):
                hints.append({
                    'id': item_id,
                    'hint': info['hint']
                })
        return hints

    return []

if __name__ == '__main__':
    date = sys.argv[1] if len(sys.argv) > 1 else None

    print(f"Daily Brief State for {date or 'today'}:")
    print("-" * 40)

    result = get_brief_state(date)

    if result.get('error'):
        print(f"Error: {result['error']}")
    else:
        state = result.get('state') or {}

        # Actions
        actions = state.get('actions', {})
        if actions:
            print(f"\nCompleted Actions ({len(actions)}):")
            for action_id in actions:
                print(f"  ✓ {action_id}")

        # Dismissed
        dismissed = state.get('dismissed', {})
        if dismissed:
            print(f"\nDismissed Items ({len(dismissed)}):")
            for item_id, info in dismissed.items():
                hint = info.get('hint', '') if isinstance(info, dict) else ''
                hint_str = f" (hint: {hint})" if hint else ""
                print(f"  ✕ {item_id}{hint_str}")

        # Triage hints summary
        hints = get_dismissed_email_hints(date)
        if hints:
            print(f"\nEmail Hints for Triage:")
            for h in hints:
                print(f"  → {h['hint']}")

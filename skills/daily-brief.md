# Daily Brief

Generate a focused morning briefing. Not everything - just what matters.

**Before running:** Read `~/.claude/context/ryan.md` for personal context (family, interests, preferences).

## Philosophy

Think Ocean's 11 casino briefing: crisp, prioritized, actionable.
- What's critical
- What needs your attention today
- What's coming that you should know about

**Not** a data dump. **Not** every email. Just the signal.

## Output Structure

### CRITICAL
Things requiring immediate action or awareness:
- Urgent emails from important people (boss, key clients, family emergencies)
- Calendar conflicts or prep needed for imminent meetings
- Messages that have been waiting too long for response
- Security alerts, failed payments, time-sensitive items

### TODAY
Your day at a glance:
- Key meetings with context (who, why it matters, any prep needed)
- Deadlines
- Commitments you made

### HEADS UP
Coming soon / situational awareness:
- Tomorrow's important meetings
- Emails that need response but aren't urgent
- Threads to monitor

### ACTION ITEMS
Concrete next steps:
- Respond to X about Y
- Prepare for Z meeting
- Follow up with W

## Data Sources

### Gmail (via IMAP)
- Personal: ryanseamons@gmail.com
- Work: ryan@latitude.io
- Passwords in macOS Keychain under "gmail-imap"

```python
import imaplib, subprocess
def get_password(email):
    r = subprocess.run(['security', 'find-generic-password', '-a', email, '-s', 'gmail-imap', '-w'], capture_output=True, text=True)
    return r.stdout.strip().replace(' ', '')
```

### Google Calendar (via CalDAV)
CalDAV works with app passwords (unlike Google Calendar API which requires OAuth).

```bash
# Activate venv first
source ~/.claude/venv/bin/activate

# Then use calendar helper
python3 ~/.claude/calendar_helper.py ryan@latitude.io today
python3 ~/.claude/calendar_helper.py ryan@latitude.io week
```

**CalDAV endpoint:** `https://www.google.com/calendar/dav/{email}/events/`

```python
import caldav

def get_calendar(email):
    password = get_password(email)  # From keychain
    url = f'https://www.google.com/calendar/dav/{email}/events/'
    client = caldav.DAVClient(url=url, username=email, password=password)
    return client.principal().calendars()[0]

# Read events
events = calendar.search(start=start, end=end, event=True, expand=True)

# Write events (add to calendar)
calendar.save_event(ical_string)
```

### iMessage
- Database: `~/Library/Messages/chat.db`
- Contacts: `~/Library/Application Support/AddressBook/Sources/*/AddressBook-v22.abcddb`

## Prioritization Logic

**HIGH PRIORITY emails** (surface in CRITICAL):
- From: boss, direct reports, family, VIPs you define
- Subject contains: urgent, ASAP, action required, deadline
- Flagged or starred
- Reply threads where you're the bottleneck

**MEDIUM PRIORITY** (surface in HEADS UP):
- Work emails needing response
- Meeting invites
- Requests with flexible deadlines

**LOW PRIORITY** (don't surface unless asked):
- Newsletters, marketing
- Automated notifications
- CC'd threads
- Receipts (handled by triage skill)

## Meeting Context

For important meetings, include:
- Who's attending
- What it's about (from calendar description or recent email threads)
- Any prep needed
- Recent context (last email exchange, previous meeting notes)

## Tone

Direct. No fluff. Like a chief of staff briefing:
- "You have a 1:1 with Doug at 12:30. He's a frontend candidate - review his portfolio before."
- "Kami needs prescription pickup - she's almost out."
- "3 work emails need response, oldest is 2 days."

## HTML Output

Always generate output as a styled HTML file at `/tmp/daily-brief-YYYY-MM-DD.html` (using the current date) and open it in the browser.

**Important:** Use the date in the filename (e.g., `daily-brief-2026-01-04.html`) so each day's brief is preserved.

### HTML Template

Use this improved template with dark header, progress bar, and color-coded tags:

```html
<!DOCTYPE html>
<html><head>
<meta charset="UTF-8">
<title>Daily Brief - YYYY-MM-DD</title>
<style>
* { box-sizing: border-box; }
body { font-family: 'SF Mono', Monaco, 'Consolas', monospace; max-width: 720px; margin: 0 auto; padding: 30px 20px; background: #f8f9fa; color: #1a1a2e; line-height: 1.5; }

/* Dark header with gradient */
.header { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: white; padding: 24px 28px; border-radius: 12px; margin-bottom: 28px; box-shadow: 0 4px 20px rgba(26, 26, 46, 0.15); }
.header h1 { font-size: 26px; margin: 0 0 6px 0; font-weight: 600; letter-spacing: -0.5px; }
.header .date { color: rgba(255,255,255,0.7); font-size: 13px; }
.header .day-type { display: inline-block; background: rgba(255,255,255,0.15); padding: 3px 10px; border-radius: 20px; font-size: 11px; margin-left: 8px; text-transform: uppercase; letter-spacing: 0.5px; }

/* Section headers */
h2 { font-size: 11px; color: #666; letter-spacing: 2px; border-bottom: 3px solid #e74c3c; padding-bottom: 10px; margin-top: 32px; margin-bottom: 16px; text-transform: uppercase; font-weight: 600; }
h2.today { border-color: #3498db; }
h2.heads-up { border-color: #f39c12; }
h2.church { border-color: #9b59b6; }
h2.actions { border-color: #27ae60; }

/* Critical items */
.critical-item { background: #fff5f5; border-left: 4px solid #e74c3c; padding: 14px 18px; margin: 12px 0; border-radius: 0 8px 8px 0; box-shadow: 0 2px 8px rgba(231, 76, 60, 0.08); }
.critical-item strong { color: #c0392b; font-size: 14px; display: block; margin-bottom: 4px; }
.critical-item span { color: #666; font-size: 13px; }

/* Schedule card */
.schedule { background: #fff; padding: 20px 24px; margin: 16px 0; border-radius: 10px; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.schedule-row { display: flex; padding: 10px 0; border-bottom: 1px solid #f0f0f0; align-items: center; }
.schedule-row:last-child { border-bottom: none; }
.time { width: 65px; color: #3498db; flex-shrink: 0; font-weight: 600; font-size: 13px; }
.event { flex-grow: 1; }
.empty-state { text-align: center; color: #999; padding: 20px; font-style: italic; }
.empty-state .emoji { font-size: 24px; margin-bottom: 8px; display: block; }

/* Heads up section with date badges */
.heads-up-section { background: #fff; border-radius: 10px; padding: 16px 20px; margin: 16px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.heads-up-label { font-size: 10px; color: #f39c12; text-transform: uppercase; margin-bottom: 12px; font-weight: 700; letter-spacing: 1px; }
.heads-up-item { padding: 10px 0; border-bottom: 1px solid #f5f5f5; display: flex; align-items: flex-start; }
.heads-up-item:last-child { border-bottom: none; }
.heads-up-date { background: #fff3e0; color: #e67e22; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 4px; margin-right: 12px; flex-shrink: 0; min-width: 65px; text-align: center; }
.heads-up-content { flex-grow: 1; font-size: 13px; }

/* Tables with zebra striping */
table { width: 100%; border-collapse: collapse; margin: 16px 0; background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
th { background: #f8f9fa; text-align: left; padding: 12px 16px; font-size: 10px; text-transform: uppercase; color: #666; letter-spacing: 1px; font-weight: 700; }
td { padding: 12px 16px; border-top: 1px solid #f0f0f0; font-size: 13px; }
tr:nth-child(even) td { background: #fafbfc; }
tr:hover td { background: #f5f7fa; }

/* Action items container */
.actions-container { background: #fff; border-radius: 10px; padding: 8px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.action-item { display: flex; align-items: center; padding: 14px 20px; cursor: pointer; transition: background 0.15s ease; }
.action-item:hover { background: #f8f9fa; }
.action-item input[type="checkbox"] { width: 22px; height: 22px; margin-right: 14px; flex-shrink: 0; cursor: pointer; accent-color: #27ae60; }
.action-item.checked { background: #f8fff8; }
.action-item.checked .action-text { text-decoration: line-through; color: #aaa; }
.action-item.checked .tag { opacity: 0.4; }
.action-text { flex-grow: 1; font-size: 14px; }
.action-text strong { font-weight: 600; }
.action-text span.detail { color: #888; font-size: 13px; }

/* Color-coded tags */
.tag { font-size: 9px; padding: 3px 8px; border-radius: 4px; margin-left: 10px; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase; }
.tag.critical { background: #fee2e2; color: #dc2626; }
.tag.ops { background: #ffedd5; color: #c2410c; }
.tag.church { background: #f3e8ff; color: #7c3aed; }
.tag.work { background: #dbeafe; color: #2563eb; }

/* Progress bar */
.progress-container { margin-top: 16px; padding: 0 20px 16px; }
.progress-bar { height: 6px; background: #e5e7eb; border-radius: 3px; overflow: hidden; margin-bottom: 8px; }
.progress-fill { height: 100%; background: linear-gradient(90deg, #27ae60, #2ecc71); border-radius: 3px; transition: width 0.3s ease; width: 0%; }
.progress-text { font-size: 12px; color: #27ae60; font-weight: 600; }

/* Note/suggestion box */
.note { background: #eff6ff; border-left: 4px solid #3b82f6; padding: 14px 18px; margin: 24px 0; font-size: 13px; color: #1e40af; border-radius: 0 8px 8px 0; }
.note strong { display: block; margin-bottom: 4px; }

.footer { margin-top: 32px; padding-top: 16px; border-top: 1px solid #e5e7eb; font-size: 11px; color: #9ca3af; text-align: center; }
</style>
</head><body>

<div class="header">
  <h1>Daily Brief</h1>
  <div class="date" data-date="YYYY-MM-DD">Day, Month DD @ HH:MM AM<span class="day-type">Day Type</span></div>
</div>

<h2>Critical</h2>
<div class="critical-item">
  <strong>Item Title</strong>
  <span>Description of the critical item</span>
</div>

<h2 class="today">Today</h2>
<div class="schedule">
  <div class="schedule-row"><span class="time">09:00</span><span class="event">Meeting name</span></div>
  <!-- Or for empty days: -->
  <div class="empty-state"><span class="emoji">🌙</span>No scheduled events today</div>
</div>

<h2 class="heads-up">Heads Up</h2>
<div class="heads-up-section">
  <div class="heads-up-label">This Week</div>
  <div class="heads-up-item">
    <div class="heads-up-date">Mon 1/5</div>
    <div class="heads-up-content"><strong>Event</strong> @ 12:30 — details</div>
  </div>
</div>

<h2 class="actions">Action Items</h2>
<div class="actions-container" id="actions">
  <div class="action-item" data-id="action-1">
    <input type="checkbox" id="check-1">
    <label for="check-1" class="action-text"><strong>Task</strong> <span class="detail">— details</span><span class="tag ops">OPS</span></label>
  </div>
  <div class="progress-container">
    <div class="progress-bar"><div class="progress-fill" id="progress-fill"></div></div>
    <div class="progress-text" id="progress-text">0 of N completed</div>
  </div>
</div>

<div class="footer">Sources: Gmail · Calendar · iMessage</div>

<script>
(function() {
  const dateEl = document.querySelector('.date');
  const briefDate = dateEl ? dateEl.dataset.date : new Date().toISOString().split('T')[0];
  const storageKey = 'daily-brief-' + briefDate;

  function loadState() { try { return JSON.parse(localStorage.getItem(storageKey)) || {}; } catch (e) { return {}; } }
  function saveState(state) { localStorage.setItem(storageKey, JSON.stringify(state)); }

  function updateProgress() {
    const items = document.querySelectorAll('.action-item');
    const checked = document.querySelectorAll('.action-item.checked');
    const total = items.length, done = checked.length;
    const pct = total > 0 ? (done / total) * 100 : 0;
    const fill = document.getElementById('progress-fill');
    const text = document.getElementById('progress-text');
    if (fill) fill.style.width = pct + '%';
    if (text) text.textContent = done + ' of ' + total + ' completed';
  }

  const state = loadState();
  document.querySelectorAll('.action-item').forEach(function(item) {
    const id = item.dataset.id;
    const checkbox = item.querySelector('input[type="checkbox"]');
    if (!checkbox || !id) return;
    if (state[id]) { checkbox.checked = true; item.classList.add('checked'); }
    checkbox.addEventListener('change', function() {
      const newState = loadState();
      if (checkbox.checked) { item.classList.add('checked'); newState[id] = true; }
      else { item.classList.remove('checked'); delete newState[id]; }
      saveState(newState);
      updateProgress();
    });
    item.addEventListener('click', function(e) {
      if (e.target.tagName !== 'INPUT') { checkbox.checked = !checkbox.checked; checkbox.dispatchEvent(new Event('change')); }
    });
  });
  updateProgress();

  // Cleanup old entries (30+ days)
  const now = new Date();
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const key = localStorage.key(i);
    if (key && key.startsWith('daily-brief-')) {
      const date = new Date(key.replace('daily-brief-', ''));
      if ((now - date) > 30 * 24 * 60 * 60 * 1000) localStorage.removeItem(key);
    }
  }
})();
</script>
</body></html>
```

### Tag Classes
Use these CSS classes for color-coded tags:
- `.tag.critical` — Red (urgent/review items)
- `.tag.ops` — Orange (operations/infrastructure)
- `.tag.church` — Purple (church-related)
- `.tag.work` — Blue (work items)

### Section Colors
- **Critical** (red #e74c3c) — Urgent items needing immediate action
- **Today** (blue #3498db) — Today's schedule
- **Heads Up** (orange #f39c12) — Coming soon / awareness
- **Triage** (purple #9b59b6) — Email triage summary
- **Actions** (green #27ae60) — Concrete next steps

### After generating
1. Write to `/tmp/daily-brief-YYYY-MM-DD.html` (use actual date, e.g., `daily-brief-2026-01-04.html`)
2. Run `open /tmp/daily-brief-YYYY-MM-DD.html` to display in browser
3. Checkbox state persists in localStorage, keyed by date

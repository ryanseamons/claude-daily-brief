# Email Triage

Triage work email (ryan@latitude.io) intelligently — handle minutia automatically while surfacing things that matter.

**Before running:**
1. Read `~/.claude/context/ryan.md` for personal context (family, interests, key contacts)
2. Check today's daily brief state to see what's been dismissed/acknowledged

## Daily Brief Integration

The daily brief tracks what Ryan has seen and dismissed. **Before triaging, read the brief state:**

```bash
# Get dismissed items from today's brief
python3 ~/.claude/brief_state.py
```

**How to use brief state in triage:**
- Items with `data-email-hint` that are dismissed → auto-archive matching emails
- For example: if "cloudflare invoice" is dismissed in brief → archive Cloudflare invoice emails
- If "railway build" is dismissed → archive Railway build notification emails

```python
# In triage code, check if an email matches a dismissed hint
from brief_state import get_dismissed_email_hints

dismissed_hints = get_dismissed_email_hints()  # Returns list of {'id': ..., 'hint': ...}

def should_auto_archive(email_subject, email_from):
    """Check if email matches a dismissed brief item"""
    subject_lower = email_subject.lower()
    from_lower = email_from.lower()

    for item in dismissed_hints:
        hint = item['hint'].lower()
        # If hint appears in subject or from, user has acknowledged this
        if hint in subject_lower or hint in from_lower:
            return True
    return False
```

**Flow:**
1. User runs daily brief → sees items → dismisses "acknowledged" items
2. User runs triage → triage reads dismissed hints
3. Emails matching dismissed hints get auto-archived (user already knows about them)
4. Fresh/new items get normal triage treatment

## Philosophy

**Goal:** Zero inbox, but never miss something important.

The key insight: **the same sender can send very different types of emails**. Anthropic might send:
- A receipt (→ forward to Ramp, archive)
- An API deprecation notice (→ Review, this matters)
- A sales person reaching out (→ Archive)
- A support reply to your ticket (→ Needs Response)

**Don't pattern match on sender. Understand the email's intent.**

## Decision Framework

For each email, ask:

1. **Is a human writing to me specifically?** → Needs Response (even from "automated" senders)
2. **Is this a receipt/invoice?** → Forward to Ramp, then:
   - Under $100: Archive silently
   - $100-500: Archive, note in daily brief
   - Over $500: Review (flag for awareness)
3. **Is this an announcement I should know about?** → Review if relevant to our stack/business
4. **Is this purely automated noise?** → Archive
5. **Am I unsure?** → Leave in inbox for manual review

## Categories

### NEEDS RESPONSE
A human needs something from Ryan:
- Direct questions or asks
- Decisions needed
- Approvals requested
- Interview/candidate communication
- Customer issues
- Someone from a vendor reaching out personally (not automated)

**Signal words:** "Could you", "Can we", "What do you think", "Following up", names in greeting

### REVIEW
Worth reading but no response needed:
- Significant announcements (product changes, API updates, pricing changes)
- Financial summaries (monthly digests, cash flow)
- Large transactions ($500+)
- Security alerts that need verification
- Team updates with substance

### FORWARD + ARCHIVE
Receipts and routine items to route elsewhere:

| Type | Forward To | Then |
|------|-----------|------|
| Receipts under $100 | receipts@ramp.com | Archive silently |
| Receipts $100-500 | receipts@ramp.com | Archive, note in brief |
| Receipts over $500 | receipts@ramp.com | Keep in Review |
| Tax/compliance docs | finance@latitude.io | Archive |
| HR admin | hr@latitude.io | Archive |

### ARCHIVE (No Forward)
Automated noise with no action needed:
- Marketing/sales outreach
- Newsletters (unless intentionally subscribed)
- Vendor changelogs (unless relevant)
- Social media notifications
- "Welcome to X" onboarding emails
- Login alerts from expected devices
- Automated "your payment processed" confirmations

## Distinguishing Human vs. Automated

**Signs it's a human:**
- Uses your name naturally in the body
- References specific context ("Following up on our call...")
- Asks a question requiring thought
- Has a personal sign-off
- CC's other humans
- Reply in an existing thread

**Signs it's automated:**
- Generic greeting or no greeting
- Templated content
- "Do not reply to this email"
- Sent from noreply@ or notifications@
- Matches a known template (receipts, alerts, digests)

## Auto-Forward Rules

### Receipts to Ramp
Detect receipts/invoices by:
- Subject: "receipt", "invoice", "payment", "order confirmation", "subscription"
- From: known vendors (Stripe, AWS, Google, GitHub, Figma, etc.)
- Attachment: PDF with "invoice" or "receipt" in name

**Action**: Forward to receipts@ramp.com with original intact

### Ops Items
- Infrastructure alerts (AWS, GCP, Datadog, PagerDuty)
- Vendor account notifications
- Security alerts (non-urgent)
- Tool/service updates

**Action**: Forward to ops@latitude.io

### Finance Items
- Financial reports
- Billing inquiries
- Budget requests
- Expense policy questions

**Action**: Forward to finance@latitude.io

### HR Items
- Benefits enrollment
- Policy updates
- Team scheduling
- Onboarding/offboarding

**Action**: Forward to hr@latitude.io

## Permission Model

### Always Ask First
- New sender patterns (never seen before)
- Ambiguous categorization
- High-value/sensitive content
- Anything involving money > $500
- External parties

### Auto-handle After Approval
Once you approve a pattern, remember it:
- "Always forward Stripe receipts to Ramp" → auto-forward future Stripe receipts
- "Always archive Mailchimp marketing" → auto-archive
- Store approved patterns in `~/.claude/email-patterns.json`

### Never Auto-handle
- Emails from executives
- Customer complaints
- Legal/compliance
- Anything marked urgent/confidential

## Proposed Drafts

For emails needing response, propose a draft:

```
FROM: nick@linear.com
SUBJECT: Workspace invitation
CATEGORY: NEEDS RESPONSE

SUMMARY: Nick invited you to join Linear workspace for Latitude.

PROPOSED DRAFT:
---
Thanks Nick! Just accepted the invite. Looking forward to using Linear.

Best,
Ryan
---

[ ] Send as-is
[ ] Edit draft
[ ] Skip for now
```

## Implementation

### Gmail IMAP Connection
```python
import imaplib
import subprocess

def get_password(email_addr):
    result = subprocess.run(
        ['security', 'find-generic-password', '-a', email_addr, '-s', 'gmail-imap', '-w'],
        capture_output=True, text=True
    )
    return result.stdout.strip().replace(' ', '')

def connect_gmail(email_addr='ryan@latitude.io'):
    password = get_password(email_addr)
    mail = imaplib.IMAP4_SSL('imap.gmail.com')
    mail.login(email_addr, password)
    return mail
```

### Moving Emails (Gmail IMAP)
**IMPORTANT**: Gmail IMAP requires the `MOVE` command with UIDs to actually remove emails from inbox.
```python
def move_to_label(mail, uid_str, label):
    """Move email to a Gmail label (removes from inbox)"""
    # Use MOVE command - this removes from source folder
    result = mail.uid('MOVE', uid_str, f'"{label}"')
    return result[0] == 'OK'

def archive_email(mail, uid_str):
    """Archive = move to All Mail (removes from inbox)"""
    return move_to_label(mail, uid_str, '[Gmail]/All Mail')

# Usage:
mail.select('INBOX')
status, data = mail.uid('search', None, 'ALL')
for uid in data[0].split():
    uid_str = uid.decode()
    # Categorize and move
    move_to_label(mail, uid_str, 'Needs Response')  # or 'Review' or archive
```

### Forwarding Email (Preserving Attachments)
**IMPORTANT**: Forward as `message/rfc822` to preserve HTML and attachments for Ramp.
```python
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.message import MIMEMessage
from email.mime.text import MIMEText

def forward_email_with_attachments(original_msg, to_addr, from_addr='ryan@latitude.io'):
    """Forward email preserving all attachments and formatting"""
    password = get_password(from_addr)

    # Create wrapper message
    fwd = MIMEMultipart()
    fwd['From'] = from_addr
    fwd['To'] = to_addr
    fwd['Subject'] = f"Fwd: {original_msg['Subject']}"

    # Add brief intro
    intro = MIMEText("Forwarded for expense tracking.\n\n")
    fwd.attach(intro)

    # Attach original email as message/rfc822 (preserves everything)
    attachment = MIMEMessage(original_msg)
    fwd.attach(attachment)

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
        server.login(from_addr, password)
        server.send_message(fwd)
```

### Categorization Patterns
```python
def categorize_email(subject, from_addr):
    subject_lower = subject.lower()
    from_lower = from_addr.lower()

    # ARCHIVE patterns
    if any([
        'receipt' in subject_lower,
        'invoice' in subject_lower,
        'railway' in from_lower,
        'konvoy' in from_lower,
        'twitch' in from_lower,
        'substack' in from_lower,
        'welcome to linear' in subject_lower,
        'new login to linear' in subject_lower,
        'ramp' in from_lower,
        ('security alert' in subject_lower and 'google' in from_lower),
    ]):
        return 'archive'

    # NEEDS RESPONSE patterns
    if any([
        'unsuccessful' in subject_lower,
        'payment failed' in subject_lower,
        'invited you' in subject_lower,
        'expir' in subject_lower,
        'voice mail' in subject_lower,
    ]):
        return 'needs_response'

    # REVIEW patterns
    if any([
        'mercury' in from_lower,
        'instagram' in from_lower,
        'coaching' in subject_lower,
        'api key' in subject_lower,
        'paypal' in from_lower,
        'canceled' in subject_lower,
    ]):
        return 'review'

    return None  # Leave in inbox for manual review
```

### Pattern Storage
```json
// ~/.claude/email-patterns.json
{
  "auto_forward": [
    {"from_contains": "stripe.com", "to": "receipts@ramp.com"},
    {"from_contains": "anthropic", "subject_contains": "receipt", "to": "receipts@ramp.com"},
    {"from_contains": "openrouter", "to": "receipts@ramp.com"},
    {"from_contains": "hugging face", "to": "receipts@ramp.com"},
    {"from_contains": "browserstack", "to": "receipts@ramp.com"},
    {"from_contains": "texas workforce", "to": "finance@latitude.io"}
  ],
  "auto_archive": [
    {"from_contains": "railway"},
    {"from_contains": "konvoy"},
    {"from_contains": "twitch"},
    {"from_contains": "substack"}
  ]
}
```

## Example Session

```
WORK EMAIL TRIAGE - 12 unread emails

NEEDS RESPONSE (3)
1. Nick (Linear) - Workspace invitation
   → Proposed draft ready

2. Doug Stewart - Interview follow-up questions
   → Needs your input on technical questions

3. Sarah (customer) - API integration help
   → Technical question about webhooks

AUTO-FORWARD (4)
4. Stripe - Receipt for $99.00 → receipts@ramp.com ✓
5. AWS - January invoice → receipts@ramp.com ✓
6. Datadog - Alert resolved → ops@latitude.io ✓
7. Gusto - Payroll processed → hr@latitude.io ✓

REVIEW (3)
8. Team standup notes
9. Product roadmap update
10. Engineering weekly digest

ARCHIVE (2)
11. SaaStr newsletter
12. Cold outreach from vendor

---
[a]pprove all auto-forwards | [r]eview item # | [d]raft response to # | [s]kip
```

## Safety Rails

- **Dry run mode**: Show what would happen without doing it
- **Undo window**: 30-second undo for auto-forwards
- **Daily digest**: Summary of auto-handled items
- **Audit log**: Track all automated actions in `~/.claude/email-triage.log`

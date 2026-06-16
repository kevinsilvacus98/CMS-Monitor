# 🏥 CMS Drug Price Negotiation — Release Monitor

Automatically checks CMS.gov every **Monday at 8 AM ET** for new documents,
guidance releases, ICR files, and press releases related to the Medicare Drug
Price Negotiation Program, then sends you a formatted email summary.

---

## What it monitors

| Page | What it tracks |
|---|---|
| **Guidance & Policy Documents** | Draft/final guidance PDFs, fact sheets, policy docs |
| **Negotiation Program Overview** | Any new links or document drops on the main program page |
| **CMS Newsroom – Press Releases** | Press releases mentioning negotiation, MFP, selected drugs |

> To add more pages, edit the `CMS_PAGES` list in `scripts/cms_monitor.py`.

---

## Setup (one-time, ~10 minutes)

### Step 1 — Fork or create the GitHub repo

1. Go to [github.com](https://github.com) → **New repository**
2. Name it `cms-monitor` (or anything you like)
3. Upload all files from this folder, keeping the directory structure intact:

```
cms-monitor/
├── .github/
│   └── workflows/
│       └── cms_monitor.yml
├── scripts/
│   └── cms_monitor.py
├── snapshots.json          ← create this as an empty file: {}
└── README.md
```

---

### Step 2 — Add your email credentials as GitHub Secrets

Go to your repo → **Settings → Secrets and variables → Actions → New repository secret**

Add each of these five secrets:

| Secret name | What to put |
|---|---|
| `SMTP_HOST` | Your email provider's SMTP server (see table below) |
| `SMTP_PORT` | Usually `587` |
| `SMTP_USER` | Your full email address used to *send* alerts |
| `SMTP_PASS` | Your email password or app password |
| `NOTIFY_EMAIL` | The email address where you want to *receive* alerts |

#### SMTP settings by provider

| Provider | SMTP_HOST | SMTP_PORT | Password note |
|---|---|---|---|
| **Gmail** | `smtp.gmail.com` | `587` | Use an [App Password](https://myaccount.google.com/apppasswords) (requires 2FA) |
| **Outlook / Office 365** | `smtp.office365.com` | `587` | Your regular Microsoft password |
| **Outlook.com / Hotmail** | `smtp-mail.outlook.com` | `587` | Your regular Microsoft password |

> **Gmail users:** You must generate an App Password.
> Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords),
> select "Mail" + "Other", copy the 16-character code, and use that as `SMTP_PASS`.

---

### Step 3 — Create an empty `snapshots.json`

Create a file called `snapshots.json` in the root of the repo with just:
```json
{}
```
This is the baseline. On the first run, it will populate and email you all
currently detected links. From the second run onward it will only alert on *new* items.

---

### Step 4 — Test it manually

1. Go to your repo → **Actions** tab
2. Click **CMS Drug Price Negotiation Monitor** in the left sidebar
3. Click **Run workflow** → **Run workflow** (green button)
4. Watch the logs — you should receive an email within ~30 seconds

---

## Changing the schedule

Edit `.github/workflows/cms_monitor.yml`, line 6:

```yaml
- cron: "0 13 * * 1"   # Every Monday at 13:00 UTC (8 AM ET)
```

Use [crontab.guru](https://crontab.guru) to build a custom schedule.

Common examples:
- Every day at 9 AM ET: `0 14 * * *`
- Every Monday + Thursday: `0 13 * * 1,4`
- Every weekday: `0 13 * * 1-5`

---

## Adding more CMS pages to monitor

Open `scripts/cms_monitor.py` and add entries to the `CMS_PAGES` list:

```python
{
    "name": "ICR Manufacturer Submissions",
    "url":  "https://www.cms.gov/...",
    # Optional: only alert on links containing these words
    "keyword_filter": ["ICR", "manufacturer", "clinical"],
},
```

---

## How it works

```
Every Monday 8 AM ET
       ↓
GitHub Actions spins up a free Ubuntu runner
       ↓
cms_monitor.py fetches each CMS page
       ↓
Compares links to snapshots.json (committed in the repo)
       ↓
New links found? → Sends a formatted HTML email
No changes?     → Logs "No new content" — no email
       ↓
Commits updated snapshots.json back to the repo
```

The snapshot file lives *in your repo*, so it persists between runs for free —
no database or external storage needed.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| No email received | Check the Actions run log for errors; verify all 5 Secrets are set |
| Gmail "authentication failed" | Make sure you're using an App Password, not your account password |
| First run sends too many links | Normal — the first run captures the baseline. Only new items trigger future emails |
| CMS page unreachable | CMS occasionally has maintenance windows; the next scheduled run will catch up |

"""
CMS Medicare Drug Price Negotiation Program - Release Monitor
Checks CMS website pages for new documents/links and sends email alerts.
"""

import os
import json
import hashlib
import smtplib
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

# ─────────────────────────────────────────────────────────────
# CMS pages to monitor
# Add or remove URLs here as needed
# ─────────────────────────────────────────────────────────────
CMS_PAGES = [
    {
        "name": "Guidance & Policy Documents",
        "url": "https://www.cms.gov/priorities/medicare-prescription-drug-affordability/overview/medicare-drug-price-negotiation-program/guidance-policy-documents",
    },
    {
        "name": "Medicare Drug Price Negotiation – Overview",
        "url": "https://www.cms.gov/priorities/medicare-prescription-drug-affordability/overview/medicare-drug-price-negotiation-program",
    },
    {
        "name": "CMS Newsroom – Drug Price Negotiation Press Releases",
        "url": "https://www.cms.gov/about-cms/contact/newsroom/press-releases",
        "keyword_filter": ["negotiation", "drug price", "IRA", "maximum fair price", "MFP", "selected drug"],
    },
]

SNAPSHOT_FILE = Path("snapshots.json")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CMS-Monitor/1.0; research-automation)"
}


# ─────────────────────────────────────────────────────────────
# Snapshot helpers
# ─────────────────────────────────────────────────────────────

def load_snapshots() -> dict:
    if SNAPSHOT_FILE.exists():
        with open(SNAPSHOT_FILE) as f:
            return json.load(f)
    return {}


def save_snapshots(snapshots: dict):
    with open(SNAPSHOT_FILE, "w") as f:
        json.dump(snapshots, f, indent=2)


def fingerprint(links: list[dict]) -> str:
    """Stable hash of the full link set for change detection."""
    blob = json.dumps(sorted(links, key=lambda x: x["href"]), sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


# ─────────────────────────────────────────────────────────────
# Scraping
# ─────────────────────────────────────────────────────────────

def scrape_links(page: dict) -> list[dict]:
    """Extract all document/PDF links from a CMS page."""
    resp = requests.get(page["url"], headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    keyword_filter = page.get("keyword_filter")
    links = []

    for a in soup.find_all("a", href=True):
        href: str = a["href"].strip()
        text: str = a.get_text(strip=True)

        # Resolve relative URLs
        if href.startswith("/"):
            href = "https://www.cms.gov" + href

        # Only care about CMS-domain links to PDFs, ZIPs, or meaningful pages
        if not (
            href.startswith("https://www.cms.gov")
            or href.startswith("https://cms.gov")
        ):
            continue

        if not text or len(text) < 5:
            continue

        # Optional keyword filter (used for press-release page)
        if keyword_filter:
            combined = (text + " " + href).lower()
            if not any(kw.lower() in combined for kw in keyword_filter):
                continue

        links.append({"href": href, "text": text})

    # Deduplicate by href
    seen = set()
    unique = []
    for link in links:
        if link["href"] not in seen:
            seen.add(link["href"])
            unique.append(link)

    return unique


def find_new_links(old_links: list[dict], new_links: list[dict]) -> list[dict]:
    old_hrefs = {l["href"] for l in old_links}
    return [l for l in new_links if l["href"] not in old_hrefs]


# ─────────────────────────────────────────────────────────────
# Email
# ─────────────────────────────────────────────────────────────

def build_email_html(changes: list[dict]) -> str:
    today = datetime.utcnow().strftime("%B %d, %Y")
    rows = ""
    for change in changes:
        page_name = change["page_name"]
        page_url = change["page_url"]
        new_items = change["new_links"]
        rows += f"""
        <tr>
          <td style="padding:12px 16px; background:#f0f4ff; font-weight:600;
                     color:#1a3c8f; border-left:4px solid #1a3c8f;">
            <a href="{page_url}" style="color:#1a3c8f; text-decoration:none;">
              {page_name}
            </a>
            &nbsp;({len(new_items)} new item{"s" if len(new_items) != 1 else ""})
          </td>
        </tr>
        """
        for item in new_items:
            rows += f"""
        <tr>
          <td style="padding:8px 16px 8px 28px; border-bottom:1px solid #e8ecf5;">
            🔗 <a href="{item['href']}" style="color:#0066cc;">{item['text']}</a>
          </td>
        </tr>
            """

    return f"""
    <html><body style="font-family:Arial,sans-serif; color:#222; max-width:700px; margin:auto;">
      <div style="background:#1a3c8f; color:#fff; padding:20px 24px; border-radius:6px 6px 0 0;">
        <h2 style="margin:0;">🏥 CMS Drug Price Negotiation — New Releases Detected</h2>
        <p style="margin:4px 0 0; opacity:0.85;">Weekly scan completed {today}</p>
      </div>
      <div style="border:1px solid #dde3f0; border-top:none; border-radius:0 0 6px 6px; overflow:hidden;">
        <table width="100%" cellpadding="0" cellspacing="0">
          {rows}
          <tr>
            <td style="padding:16px; background:#fafbff; font-size:12px; color:#777;
                       border-top:1px solid #e8ecf5;">
              Automated monitor — run every Monday at 8 AM ET via GitHub Actions.<br>
              Source pages: CMS.gov Medicare Drug Price Negotiation Program.
            </td>
          </tr>
        </table>
      </div>
    </body></html>
    """


def send_email(subject: str, html_body: str):
    smtp_host = os.environ["SMTP_HOST"]
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ["SMTP_USER"]
    smtp_pass = os.environ["SMTP_PASS"]
    to_addr   = os.environ["NOTIFY_EMAIL"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = smtp_user
    msg["To"]      = to_addr
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(smtp_host, smtp_port) as s:
        s.ehlo()
        s.starttls()
        s.login(smtp_user, smtp_pass)
        s.sendmail(smtp_user, to_addr, msg.as_string())
    print(f"✅  Email sent to {to_addr}")


# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────

def main():
    print(f"🔍  CMS Monitor starting — {datetime.utcnow().isoformat()}")
    snapshots = load_snapshots()
    all_changes = []

    for page in CMS_PAGES:
        print(f"   Checking: {page['name']}")
        try:
            current_links = scrape_links(page)
        except Exception as e:
            print(f"   ⚠️  Failed to scrape {page['url']}: {e}")
            continue

        page_key = page["url"]
        prev = snapshots.get(page_key, {})
        prev_links = prev.get("links", [])
        prev_fp    = prev.get("fingerprint", "")
        curr_fp    = fingerprint(current_links)

        if curr_fp != prev_fp:
            new_links = find_new_links(prev_links, current_links)
            print(f"   ✨  {len(new_links)} new link(s) found on {page['name']}")
            if new_links:
                all_changes.append({
                    "page_name":  page["name"],
                    "page_url":   page["url"],
                    "new_links":  new_links,
                })
        else:
            print(f"   ✓   No changes on {page['name']}")

        # Always update snapshot
        snapshots[page_key] = {
            "links":       current_links,
            "fingerprint": curr_fp,
            "last_checked": datetime.utcnow().isoformat(),
        }

    save_snapshots(snapshots)

    if all_changes:
        total = sum(len(c["new_links"]) for c in all_changes)
        subject = f"[CMS Monitor] {total} new release(s) detected — {datetime.utcnow().strftime('%b %d, %Y')}"
        html = build_email_html(all_changes)
        send_email(subject, html)
    else:
        print("✅  No new content detected — no email sent.")

    print("Done.")


if __name__ == "__main__":
    main()

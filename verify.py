import re
from urllib.parse import urlparse

FREE_EMAIL = {"gmail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "outlook.com",
              "hotmail.com", "live.com", "rediffmail.com", "protonmail.com",
              "proton.me", "icloud.com", "ymail.com", "aol.com"}

# Shared platforms: they do not show which company is behind a link
THIRD_PARTY = ["linkedin.com", "naukri.com", "internshala.com", "unstop.com",
               "indeed.com", "greenhouse.io", "lever.co", "forms.gle",
               "docs.google.com", "bit.ly", "tinyurl.com", "wa.me",
               "whatsapp.com", "t.me", "telegram.me", "instagram.com", "facebook.com"]

EMAIL = re.compile(r"[\w.+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})")
FULL_LINK = re.compile(r"(?:https?://|www\.)[^\s<>\"'(),]+", re.I)
# Links written without http or www. Endings must be in small letters (so "M.Tech" is skipped)
BARE_LINK = re.compile(
    r"(?<![@\w.-])(?:[A-Za-z0-9-]+\.)*[A-Za-z0-9-]{2,}\."
    r"(?:com|in|org|net|io|co|ai|me|ly|gle|info|xyz|online|site|top|tech|app)(?![\w-])(?!\.\w)")


def get_domain(address):
    address = address.strip().rstrip(".,;:!?").lower()
    if "://" not in address:
        address = "https://" + address
    try:
        host = urlparse(address).hostname or ""
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def belongs_to(domain, parent):
    return domain == parent or domain.endswith("." + parent)


def check_company(text, official):
    """Compare emails and links in the post with the website entered by the user."""
    emails = {d.lower() for d in EMAIL.findall(text)}
    remaining = EMAIL.sub(" ", text)
    links = {get_domain(x) for x in FULL_LINK.findall(remaining)}
    remaining = FULL_LINK.sub(" ", remaining)
    links |= {get_domain(x) for x in BARE_LINK.findall(remaining)}
    links.discard("")

    details = []
    for d in sorted(emails & FREE_EMAIL):
        details.append(f"Free email service used for contact: {d}")

    site = get_domain(official) if official.strip() else ""
    valid = ("." in site and " " not in site
             and site not in {"co.in", "org.in", "ac.in", "net.in", "co.uk"}
             and not any(belongs_to(site, p) for p in THIRD_PARTY)
             and site not in FREE_EMAIL)
    if not valid:
        reason = ("Enter the company's own official website to compare domains."
                  if official.strip() else "Official website was not entered.")
        return {"status": "Unable to verify", "details": [reason] + details}

    match = mismatch = shared = 0
    found = [("Email", d) for d in sorted(emails)] + [("Link", d) for d in sorted(links)]
    for kind, domain in found:
        if belongs_to(domain, site):
            match += 1
            details.append(f"{kind} matches {site}: {domain}")
        elif any(belongs_to(domain, p) for p in THIRD_PARTY):
            shared += 1
            details.append(f"{kind} is on a shared platform, check it yourself: {domain}")
        else:
            mismatch += 1
            details.append(f"{kind} does not match {site}: {domain}")

    if mismatch:
        status = "Domain does not match"
    elif match and shared:
        status = "Partly matches"
    elif match:
        status = "Domain matches"
    else:
        status = "Unable to verify"
        details.append("No company email or link was found to compare.")
    return {"status": status, "details": details}
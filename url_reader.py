import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

MAX_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_CHARS = 20000
MAX_REDIRECTS = 3


def is_safe_url(url):
    """Allow only public web addresses (blocks localhost and private networks)."""
    try:
        parts = urlparse(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        if parts.username or parts.password or parts.port not in (None, 80, 443):
            return False
        addresses = socket.getaddrinfo(parts.hostname, None)
        return all(ipaddress.ip_address(a[4][0].split("%")[0]).is_global
                   for a in addresses)
    except (ValueError, OSError):
        return False


def read_url(url):
    """Return (text, error, note)."""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    try:
        # Redirects are followed one by one so that each address is checked
        for _ in range(MAX_REDIRECTS + 1):
            if not is_safe_url(url):
                return "", "This link is not allowed or could not be found.", ""
            response = requests.get(url, timeout=10, stream=True,
                                    allow_redirects=False,
                                    headers={"User-Agent": "Mozilla/5.0 JobShield"})
            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])
                response.close()
                continue
            break
        else:
            return "", "Too many redirects.", ""

        if response.status_code != 200:
            return "", f"The website did not allow reading this page (code {response.status_code}). Upload a screenshot instead.", ""
        if "text/html" not in response.headers.get("Content-Type", "").lower():
            return "", "This link is not a normal web page.", ""

        data = b""
        for chunk in response.iter_content(8192):
            data += chunk
            if len(data) > MAX_BYTES:
                return "", "This page is too large. Copy and paste the job text instead.", ""
    except requests.RequestException:
        return "", "Could not open this link. Check it or upload a screenshot.", ""

    soup = BeautifulSoup(data, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "svg", "form"]):
        tag.decompose()
    # Add line breaks only after block elements, so bold words stay in the sentence
    for tag in soup(["p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.append("\n")
    lines = [" ".join(line.split()) for line in soup.get_text().splitlines()]
    text = "\n".join(line for line in lines if line)

    if len(text.split()) < 20:
        return "", "Very little text was found. This page may need login or JavaScript. Upload a screenshot instead.", ""

    note = " Remove menu text or other lines that are not part of the job post."
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS]
        note += " The page was long, so only the first part is shown."
    return text, "", note
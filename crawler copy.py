import requests
import csv
import time
import os
import re
import json
from bs4 import BeautifulSoup
from urllib.parse import quote_plus

# ── CONFIG ──────────────────────────────────────────────────────
INPUT_DIR = "state_csvs"
OUTPUT_FILE = "all_companies_contacts.csv"
PROGRESS_FILE = "crawler_progress.json"

SLEEP_SECONDS = 1.5
TIMEOUT = 120
MAX_RETRIES = 3

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

OUTPUT_FIELDS = [
    "Prospect Company Name",
    "Company Activity",
    "Prospect Company Location",
    "Contact Person & Designation",
    "Contact Number",
    "Prospect Website",
]


# ── HELPER FUNCTIONS ────────────────────────────────────────────
def extract_phones(text):
    patterns = [
        r'\+91[\-\s]?\d{10}',
        r'\+91[\-\s]?\d{5}[\-\s]?\d{5}',
        r'0\d{2,4}[\-\s]?\d{6,8}',
        r'[6789]\d{9}',
    ]
    phones = []
    for pat in patterns:
        phones.extend(re.findall(pat, text))
    seen = set()
    clean = []
    for p in phones:
        digits = re.sub(r'\D', '', p)[-10:]
        if digits not in seen and len(digits) >= 10:
            seen.add(digits)
            clean.append(p.strip())
    return clean


def extract_emails(text):
    emails = re.findall(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', text)
    seen = set()
    clean = []
    for e in emails:
        if e.lower() not in seen:
            seen.add(e.lower())
            clean.append(e)
    return clean


def get_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def extract_ddg_url(href):
    """Extract real URL from DuckDuckGo redirect link."""
    if not href:
        return None
    # DuckDuckGo redirect: //duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com&rut=...
    if "uddg=" in href:
        from urllib.parse import unquote
        try:
            real = href.split("uddg=")[1].split("&")[0]
            return unquote(real)
        except Exception:
            pass
    # If it's already a direct URL
    if href.startswith("http") and "duckduckgo" not in href:
        return href
    return None


def extract_directors(soup, text=""):
    """Extract contact person name + designation from page."""
    directors = []

    # From tables
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) >= 2:
            name = cells[0].get_text(strip=True)
            desig = cells[1].get_text(strip=True)
            if name and len(name) > 2 and len(name) < 60:
                if any(kw in desig.lower() for kw in
                       ["director", "manager", "secretary", "ceo", "cfo", "cto", "coo",
                        "partner", "member", "officer", "chairman", "chairperson",
                        "managing", "whole-time", "additional", "nominee",
                        "founder", "co-founder", "owner", "proprietor",
                        "president", "vice president", "vp",
                        "head", "lead", "chief", "principal",
                        "engineer", "developer", "analyst", "consultant",
                        "accountant", "auditor", "advocate", "lawyer",
                        "executive", "coordinator", "supervisor", "admin",
                        "hr", "human resource", "marketing", "sales",
                        "finance", "operations", "logistics", "procurement",
                        "employee", "staff", "associate", "assistant",
                        "advisor", "counsel", "representative", "agent",
                        "technician", "specialist", "architect", "designer",
                        "incharge", "in-charge", "in charge"]):
                    phone = ""
                    for td in cells[2:]:
                        tp = extract_phones(td.get_text(strip=True))
                        if tp:
                            phone = tp[0]
                            break
                    directors.append({"name": name, "designation": desig, "phone": phone})

    # From director links
    for link in soup.find_all("a", href=re.compile(r"/director/", re.I)):
        name = link.get_text(strip=True)
        desig = "Director"
        parent = link.find_parent("tr")
        if parent:
            for td in parent.find_all("td"):
                td_t = td.get_text(strip=True).lower()
                if any(kw in td_t for kw in ["director", "manager", "secretary",
                                              "ceo", "cfo", "cto", "coo", "chairman",
                                              "managing", "founder", "owner", "partner",
                                              "head", "lead", "executive", "officer",
                                              "employee", "engineer", "analyst",
                                              "accountant", "hr", "sales", "marketing"]):
                    desig = td.get_text(strip=True)
                    break
        if name and len(name) > 2:
            directors.append({"name": name, "designation": desig, "phone": ""})

    # From text patterns (Name - Designation)
    if text:
        designations = ["director", "ceo", "cto", "coo", "cfo",
                        "founder", "co-founder", "owner", "proprietor",
                        "manager", "partner", "chairman", "secretary",
                        "managing director", "md", "president", "vp",
                        "vice president", "head", "lead", "chief",
                        "executive", "engineer", "analyst", "consultant",
                        "accountant", "hr manager", "sales manager",
                        "marketing manager", "admin", "supervisor",
                        "coordinator", "specialist", "architect"]
        for desig in designations:
            for pat in [
                rf'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s*[,\-–:]\s*{desig}',
                rf'{desig}\s*[,\-–:]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            ]:
                for match in re.findall(pat, text, re.I):
                    if 3 < len(match) < 50:
                        directors.append({"name": match.strip(), "designation": desig.title(), "phone": ""})

    # Filter out garbage names
    junk_words = [
        "name", "din", "director", "designation", "status", "search",
        "business information", "company name", "contact person",
        "click here", "view more", "read more", "show more",
        "sign in", "sign up", "login", "register", "subscribe",
        "home", "about", "menu", "navigation", "filter", "sort",
        "results", "page", "next", "previous", "back", "close",
        "advertisement", "sponsored", "cookie", "privacy",
        "terms", "disclaimer", "copyright", "all rights",
    ]

    # Deduplicate and filter
    seen = set()
    unique = []
    for d in directors:
        key = d["name"].strip().lower()
        # Skip if: already seen, too short, is junk, has numbers, all caps single word
        if key in seen:
            continue
        if len(key) < 4 or len(key) > 50:
            continue
        if any(junk in key for junk in junk_words):
            continue
        if re.search(r'\d', key):
            continue
        # Must look like a person name (at least 2 words, mostly letters)
        words = key.split()
        if len(words) < 2:
            continue
        if not all(re.match(r'^[a-z.\-\']+$', w) for w in words):
            continue
        seen.add(key)
        unique.append(d)
    return unique


# ── SOURCE 1: MCA ──────────────────────────────────────────────
def fetch_mca(cin):
    try:
        r = get_session().get(
            "https://www.mca.gov.in/mcafoportal/companyLLPMasterData.do",
            params={"companyID": cin}, timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        info = {}

        for row in soup.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) >= 2:
                label = cells[0].get_text(strip=True).lower()
                value = cells[1].get_text(strip=True)
                if "phone" in label or "mobile" in label:
                    info["phone"] = value
                elif "address" in label and "registered" in label:
                    info["address"] = value
                elif "activity" in label or "principal business" in label or "description" in label:
                    info["activity"] = value
                elif "industrial" in label or "nic code" in label:
                    info["activity"] = value

        info["directors"] = extract_directors(soup)
        return info if info.get("phone") or info.get("directors") else None
    except Exception:
        return None


# ── SOURCE 2: ZAUBACORP ────────────────────────────────────────
def fetch_zauba(cin):
    try:
        r = get_session().get(f"https://www.zaubacorp.com/company/{cin}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        info = {}

        phones = extract_phones(text)
        if phones:
            info["phone"] = "; ".join(phones[:2])

        addr = soup.find(string=re.compile(r"Registered.*Address", re.I))
        if addr:
            p = addr.find_parent()
            if p and p.find_next_sibling():
                info["address"] = p.find_next_sibling().get_text(strip=True)[:300]

        # Activity / Industry
        for label_text in ["Principal Business Activity", "Activity", "Industry",
                           "NIC Code", "Description of Activity", "Business Activity"]:
            tag = soup.find(string=re.compile(label_text, re.I))
            if tag:
                p = tag.find_parent()
                if p:
                    sib = p.find_next_sibling()
                    if sib:
                        val = sib.get_text(strip=True)[:200]
                        if val and len(val) > 3:
                            info["activity"] = val
                            break

        info["directors"] = extract_directors(soup, text)

        # Website
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "http" in href and "zaubacorp" not in href and "google" not in href:
                info["website"] = href
                break

        return info if info.get("phone") or info.get("directors") else None
    except Exception:
        return None


# ── SOURCE 3: TOFLER ───────────────────────────────────────────
def fetch_tofler(company_name):
    try:
        s = get_session()
        r = s.get(f"https://www.tofler.in/search?q={quote_plus(company_name)}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        link = soup.find("a", href=re.compile(r"/[a-z].*-company"))
        if not link:
            return None

        time.sleep(SLEEP_SECONDS)
        r2 = s.get("https://www.tofler.in" + link["href"], timeout=TIMEOUT)
        r2.raise_for_status()
        soup = BeautifulSoup(r2.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        info = {}

        phones = extract_phones(text)
        if phones:
            info["phone"] = "; ".join(phones[:2])

        addr = soup.find(string=re.compile(r"Registered (Office )?Address", re.I))
        if addr:
            p = addr.find_parent()
            if p and p.find_next_sibling():
                info["address"] = p.find_next_sibling().get_text(strip=True)[:300]

        # Activity / Industry
        for label_text in ["Principal Business", "Activity", "Industry", "Nature of Business",
                           "Business Description", "Products", "Services"]:
            tag = soup.find(string=re.compile(label_text, re.I))
            if tag:
                p = tag.find_parent()
                if p:
                    sib = p.find_next_sibling()
                    if sib:
                        val = sib.get_text(strip=True)[:200]
                        if val and len(val) > 3:
                            info["activity"] = val
                            break

        # Website
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http") and "tofler" not in href and "google" not in href:
                info["website"] = href
                break

        info["directors"] = extract_directors(soup, text)
        return info if info.get("phone") or info.get("directors") else None
    except Exception:
        return None


# ── SOURCE 4: INDIAMART ────────────────────────────────────────
def fetch_indiamart(company_name):
    try:
        s = get_session()
        r = s.get(f"https://dir.indiamart.com/search.mp?ss={quote_plus(company_name)}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        info = {}
        directors = []

        cards = soup.find_all("div", class_=re.compile(r"lst-cl|cardwrap|productwrap|card", re.I))
        for card in cards[:3]:
            card_text = card.get_text(" ", strip=True)

            # Contact person
            person_tag = card.find(string=re.compile(r"Contact Person|Contact|Owner|Proprietor", re.I))
            if person_tag:
                p = person_tag.find_parent()
                if p:
                    name = re.sub(r'Contact Person[:\s]*', '', p.get_text(strip=True), flags=re.I).strip()
                    if name and len(name) > 2:
                        desig_tag = card.find(string=re.compile(
                            r"Owner|Proprietor|Director|Manager|Partner|CEO", re.I))
                        desig = desig_tag.get_text(strip=True) if desig_tag else "Contact Person"
                        directors.append({"name": name, "designation": desig, "phone": ""})

            for cls in ["pnm", "contact-name", "lcname"]:
                el = card.find(class_=re.compile(cls, re.I))
                if el:
                    name = el.get_text(strip=True)
                    if name and len(name) > 2:
                        directors.append({"name": name, "designation": "Contact Person", "phone": ""})
                    break

            phones = extract_phones(card_text)
            if phones and "phone" not in info:
                info["phone"] = "; ".join(phones[:2])

            addr_el = card.find(class_=re.compile(r"addr|address|location|lcity", re.I))
            if addr_el and "address" not in info:
                info["address"] = addr_el.get_text(strip=True)[:300]

            # Products / Activity from IndiaMART
            if "activity" not in info:
                for cls in ["product", "prd-name", "service", "heading", "title"]:
                    prod_el = card.find(class_=re.compile(cls, re.I))
                    if prod_el:
                        val = prod_el.get_text(strip=True)[:200]
                        if val and len(val) > 3:
                            info["activity"] = val
                            break

        for btn in soup.find_all(attrs={"data-mobile": True}):
            if "phone" not in info:
                info["phone"] = btn["data-mobile"]
        for btn in soup.find_all(attrs={"data-phone": True}):
            if "phone" not in info:
                info["phone"] = btn["data-phone"]

        # Website from company links
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http") and "indiamart" not in href and "google" not in href:
                info["website"] = href
                break

        info["directors"] = directors
        return info if info.get("phone") or directors else None
    except Exception:
        return None


# ── SOURCE 5: JUSTDIAL ─────────────────────────────────────────
def fetch_justdial(company_name, state=""):
    try:
        s = get_session()
        city = state.replace(" ", "-") if state else "india"
        r = s.get(f"https://www.justdial.com/{city}/{quote_plus(company_name)}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        info = {}
        directors = []

        for tag in soup.find_all(attrs={"data-mobileno": True}):
            info["phone"] = tag["data-mobileno"]
            break
        if "phone" not in info:
            phones = extract_phones(text)
            if phones:
                info["phone"] = "; ".join(phones[:2])

        for cls in ["contact-info", "cntct", "owner", "store-name"]:
            el = soup.find(class_=re.compile(cls, re.I))
            if el:
                name = el.get_text(strip=True)
                if name and 2 < len(name) < 60:
                    directors.append({"name": name, "designation": "Contact Person", "phone": ""})
                break

        addr_el = soup.find(class_=re.compile(r"address|addr|location", re.I))
        if addr_el:
            info["address"] = addr_el.get_text(strip=True)[:300]

        # Website
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http") and "justdial" not in href and "google" not in href:
                info["website"] = href
                break

        info["directors"] = directors
        return info if "phone" in info else None
    except Exception:
        return None


# ── SOURCE 6: DUCKDUCKGO ───────────────────────────────────────
def fetch_duckduckgo(company_name):
    try:
        s = get_session()
        query = f"{company_name} India contact person phone number director"
        r = s.get(f"https://html.duckduckgo.com/html/?q={quote_plus(query)}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        info = {}
        all_text = ""

        results = soup.find_all("div", class_=re.compile(r"result", re.I))
        for result in results[:5]:
            rt = result.get_text(" ", strip=True)
            all_text += " " + rt
            if "phone" not in info:
                phones = extract_phones(rt)
                if phones:
                    info["phone"] = "; ".join(phones[:2])

        # Website from result links
        for a in soup.find_all("a", class_="result__a"):
            real_url = extract_ddg_url(a.get("href", ""))
            if real_url and not any(d in real_url.lower() for d in SKIP_DOMAINS):
                info["website"] = real_url
                break
        # Fallback: use text content of result__url
        if "website" not in info:
            for a in soup.find_all("a", class_="result__url"):
                url_text = a.get_text(strip=True)
                if url_text and not any(d in url_text.lower() for d in SKIP_DOMAINS):
                    if not url_text.startswith("http"):
                        url_text = "https://" + url_text
                    info["website"] = url_text
                    break

        info["directors"] = extract_directors(BeautifulSoup("", "html.parser"), all_text)
        return info if info.get("phone") or info.get("directors") else None
    except Exception:
        return None


# ── SOURCE 7: GOOGLE ───────────────────────────────────────────
def fetch_google(company_name):
    try:
        s = get_session()
        s.headers["User-Agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36")
        query = f'"{company_name}" India phone contact director'
        r = s.get(f"https://www.google.com/search?q={quote_plus(query)}&num=5", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        info = {}

        phones = extract_phones(text)
        if phones:
            info["phone"] = "; ".join(phones[:3])

        # Website
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("/url?q="):
                real_url = href.split("/url?q=")[1].split("&")[0]
                skip = ["google", "youtube", "facebook", "twitter", "linkedin",
                        "wikipedia", "zaubacorp", "tofler", "indiamart", "justdial"]
                if not any(d in real_url for d in skip):
                    info["website"] = real_url
                    break

        info["directors"] = extract_directors(soup, text)
        return info if info.get("phone") or info.get("directors") else None
    except Exception:
        return None


# ── SOURCE 8: DEDICATED WEBSITE FINDER ─────────────────────────
SKIP_DOMAINS = ["google", "youtube", "facebook", "twitter", "linkedin",
                "wikipedia", "zaubacorp", "tofler", "indiamart", "justdial",
                "ambitionbox", "glassdoor", "naukri", "indeed", "instagram",
                "pinterest", "quora", "reddit", "crunchbase", "mca.gov",
                "duckduckgo", "bing", "yahoo", "amazon", "flipkart"]


def find_company_website(company_name):
    """Search for the company's official website using DuckDuckGo + Google."""
    # Try DuckDuckGo first (doesn't block)
    website = _find_website_duckduckgo(company_name)
    if website:
        return website

    time.sleep(SLEEP_SECONDS)

    # Fallback to Google
    website = _find_website_google(company_name)
    return website


def _find_website_duckduckgo(company_name):
    """Find website via DuckDuckGo."""
    try:
        s = get_session()
        query = f"{company_name} official website"
        r = s.get(f"https://html.duckduckgo.com/html/?q={quote_plus(query)}", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        # Extract real URLs from result links (redirect URLs contain uddg= param)
        for a in soup.find_all("a", class_="result__a"):
            real_url = extract_ddg_url(a.get("href", ""))
            if real_url and not any(d in real_url.lower() for d in SKIP_DOMAINS):
                return real_url

        # Fallback: use displayed URL text from result__url
        for a in soup.find_all("a", class_="result__url"):
            url_text = a.get_text(strip=True)
            if url_text and not any(d in url_text.lower() for d in SKIP_DOMAINS):
                if not url_text.startswith("http"):
                    url_text = "https://" + url_text
                return url_text

        return None
    except Exception:
        return None


def _find_website_google(company_name):
    """Find website via Google."""
    try:
        s = get_session()
        s.headers["User-Agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36")
        query = f'{company_name} official website India'
        r = s.get(f"https://www.google.com/search?q={quote_plus(query)}&num=5", timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("/url?q="):
                real_url = href.split("/url?q=")[1].split("&")[0]
                if not any(d in real_url.lower() for d in SKIP_DOMAINS):
                    return real_url
        return None
    except Exception:
        return None


# ── EXTRACT LOCATION FROM ADDRESS ──────────────────────────────
def extract_location(address, state=""):
    """Extract city/town from address, return as 'City, State'."""
    state_title = state.title() if state else ""

    if not address:
        return state_title

    # Known Indian cities to look for
    major_cities = [
        "mumbai", "delhi", "bangalore", "bengaluru", "hyderabad", "ahmedabad",
        "chennai", "kolkata", "pune", "jaipur", "lucknow", "kanpur", "nagpur",
        "indore", "thane", "bhopal", "visakhapatnam", "pimpri", "patna",
        "vadodara", "ghaziabad", "ludhiana", "agra", "nashik", "faridabad",
        "meerut", "rajkot", "varanasi", "srinagar", "aurangabad", "dhanbad",
        "amritsar", "navi mumbai", "allahabad", "ranchi", "howrah", "coimbatore",
        "jabalpur", "gwalior", "vijayawada", "jodhpur", "madurai", "raipur",
        "kota", "chandigarh", "guwahati", "solapur", "hubli", "mysore",
        "tiruchirappalli", "bareilly", "aligarh", "tiruppur", "moradabad",
        "jalandhar", "bhubaneswar", "salem", "warangal", "guntur", "bhiwandi",
        "saharanpur", "gorakhpur", "bikaner", "amravati", "noida", "jamshedpur",
        "bhilai", "cuttack", "firozabad", "kochi", "nellore", "bhavnagar",
        "dehradun", "durgapur", "asansol", "rourkela", "nanded", "kolhapur",
        "ajmer", "akola", "gulbarga", "jamnagar", "ujjain", "loni", "siliguri",
        "gurgaon", "gurugram", "secunderabad", "erode", "thiruvananthapuram",
    ]

    addr_lower = address.lower()

    # Try to find a known city in the address
    for city in major_cities:
        if city in addr_lower:
            return f"{city.title()}, {state_title}"

    # Fallback: parse from address parts
    addr_clean = re.sub(r'\b\d{6}\b', '', address)  # remove pin code
    parts = [p.strip().rstrip(".") for p in addr_clean.split(",") if p.strip()]

    # Remove parts that look like state names, "India", or are too short
    skip_words = ["india", state.lower() if state else ""]
    filtered = []
    for part in reversed(parts):
        p_lower = part.strip().lower()
        if len(p_lower) > 2 and not re.match(r'^\d+', p_lower) and p_lower not in skip_words:
            filtered.append(part.strip())
            if len(filtered) >= 1:
                break

    if filtered:
        return f"{filtered[0]}, {state_title}"

    return state_title


# ── MAIN CRAWLER ────────────────────────────────────────────────
def crawl_company(row, state_name):
    """Try all sources, return formatted result or None if no contact."""
    cin = row.get("CIN") or row.get("CompanyCIN") or row.get("cin") or ""
    company_name = (row.get("CompanyName") or row.get("companyName")
                    or row.get("company_name") or "Unknown")

    all_phones = []
    all_directors = []
    all_addresses = []
    all_websites = []
    all_activities = []

    # Run all sources
    sources_to_try = []

    if cin:
        sources_to_try.append(("MCA", lambda: fetch_mca(cin)))
        sources_to_try.append(("ZaubaCorp", lambda: fetch_zauba(cin)))
    if company_name:
        sources_to_try.append(("Tofler", lambda: fetch_tofler(company_name)))
        sources_to_try.append(("IndiaMART", lambda: fetch_indiamart(company_name)))
        sources_to_try.append(("JustDial", lambda: fetch_justdial(company_name, state_name)))

    for src_name, fetch_fn in sources_to_try:
        try:
            print(f"      [{src_name}] trying...")
            data = fetch_fn()
            if data:
                if data.get("phone"):
                    all_phones.append(data["phone"])
                    print(f"      [{src_name}] phone: {data['phone'][:30]}")
                if data.get("address"):
                    all_addresses.append(data["address"])
                if data.get("website"):
                    all_websites.append(data["website"])
                    print(f"      [{src_name}] website: {data['website'][:50]}")
                if data.get("directors"):
                    all_directors.extend(data["directors"])
                    print(f"      [{src_name}] directors: {len(data['directors'])}")
                if data.get("activity"):
                    all_activities.append(data["activity"])
                    print(f"      [{src_name}] activity: {data['activity'][:40]}")

                # If we have phone + director + website, good enough
                if all_phones and all_directors and all_websites:
                    break
            else:
                print(f"      [{src_name}] no data")
        except Exception as e:
            print(f"      [{src_name}] error: {e}")
        time.sleep(SLEEP_SECONDS)

    # Try DuckDuckGo if missing phone, directors, OR website
    if not all_phones or not all_directors or not all_websites:
        if company_name:
            try:
                print(f"      [DuckDuckGo] trying...")
                data = fetch_duckduckgo(company_name)
                if data:
                    if data.get("phone"):
                        all_phones.append(data["phone"])
                        print(f"      [DuckDuckGo] phone: {data['phone'][:30]}")
                    if data.get("directors"):
                        all_directors.extend(data["directors"])
                    if data.get("website"):
                        all_websites.append(data["website"])
                        print(f"      [DuckDuckGo] website: {data['website'][:50]}")
                else:
                    print(f"      [DuckDuckGo] no data")
            except Exception as e:
                print(f"      [DuckDuckGo] error: {e}")
            time.sleep(SLEEP_SECONDS)

    # Try Google if still missing phone, directors, OR website
    if not all_phones or not all_directors or not all_websites:
        if company_name:
            try:
                print(f"      [Google] trying...")
                data = fetch_google(company_name)
                if data:
                    if data.get("phone"):
                        all_phones.append(data["phone"])
                    if data.get("directors"):
                        all_directors.extend(data["directors"])
                    if data.get("website"):
                        all_websites.append(data["website"])
                        print(f"      [Google] website: {data['website'][:50]}")
                else:
                    print(f"      [Google] no data")
            except Exception as e:
                print(f"      [Google] error: {e}")
            time.sleep(SLEEP_SECONDS)

    # SKIP if no contact number found
    if not all_phones:
        return None

    # Dedicated website search if still no website found
    if not all_websites and company_name:
        try:
            print(f"      [WebsiteFinder] searching...")
            website = find_company_website(company_name)
            if website:
                all_websites.append(website)
                print(f"      [WebsiteFinder] found: {website[:50]}")
            else:
                print(f"      [WebsiteFinder] not found")
        except Exception as e:
            print(f"      [WebsiteFinder] error: {e}")
        time.sleep(SLEEP_SECONDS)

    # Build contact person & designation string
    seen_names = set()
    unique_dirs = []
    for d in all_directors:
        key = d["name"].strip().lower()
        if key not in seen_names and key not in ("name", "din", "director", "designation", "status"):
            seen_names.add(key)
            unique_dirs.append(d)

    contact_parts = []
    for d in unique_dirs[:3]:
        name = d["name"].strip()
        desig = d.get("designation", "").strip()
        phone = d.get("phone", "").strip()
        entry = f"{name} ({desig})" if desig else name
        if phone:
            entry += f" - {phone}"
        contact_parts.append(entry)

    contact_str = " | ".join(contact_parts) if contact_parts else ""

    # Build phone string (deduplicated)
    phone_seen = set()
    phone_list = []
    for p in all_phones:
        for individual in p.split(";"):
            individual = individual.strip()
            digits = re.sub(r'\D', '', individual)[-10:]
            if digits not in phone_seen and len(digits) >= 10:
                phone_seen.add(digits)
                phone_list.append(individual)

    # Location
    address = all_addresses[0] if all_addresses else ""
    location = extract_location(address, state_name)

    # Website
    website = all_websites[0] if all_websites else ""

    return {
        "Prospect Company Name": company_name,
        "Company Activity": all_activities[0] if all_activities else "",
        "Prospect Company Location": location,
        "Contact Person & Designation": contact_str,
        "Contact Number": "; ".join(phone_list[:3]),
        "Prospect Website": website,
    }


def load_progress():
    """Load progress from file — returns (state_file_index, row_index, seen_companies set)."""
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return (
            data.get("state_file_index", 0),
            data.get("row_index", 0),
            set(data.get("seen_companies", [])),
            data.get("total_found", 0),
            data.get("total_skipped", 0),
        )
    return 0, 0, set(), 0, 0


def save_progress(state_file_index, row_index, seen_companies, total_found, total_skipped):
    """Save current progress to file."""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "state_file_index": state_file_index,
            "row_index": row_index,
            "seen_companies": list(seen_companies),
            "total_found": total_found,
            "total_skipped": total_skipped,
        }, f)


# ── ENTRY POINT ─────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("COMPANY CONTACT CRAWLER")
    print("Sources: MCA | ZaubaCorp | Tofler | IndiaMART |")
    print("         JustDial | DuckDuckGo | Google")
    print(f"Output : {OUTPUT_FILE}")
    print("=" * 60)

    if not os.path.exists(INPUT_DIR):
        print(f"\nERROR: '{INPUT_DIR}' folder not found.")
        print("Run su.py first to download state company CSVs.")
        exit(1)

    csv_files = sorted([f for f in os.listdir(INPUT_DIR) if f.endswith(".csv")])
    if not csv_files:
        print(f"\nNo CSV files found in '{INPUT_DIR}/'.")
        exit(1)

    print(f"\nFound {len(csv_files)} state CSV files.\n")

    # Load saved progress
    resume_state_idx, resume_row_idx, seen_companies, total_found, total_skipped = load_progress()

    if resume_state_idx > 0 or resume_row_idx > 0:
        print(f"RESUMING from state #{resume_state_idx + 1}, row #{resume_row_idx + 1}")
        print(f"  Already found: {total_found} | Skipped: {total_skipped}")
        print(f"  Companies tracked: {len(seen_companies)}\n")

    # Check if output CSV already has header
    first_write = not os.path.exists(OUTPUT_FILE) or os.path.getsize(OUTPUT_FILE) == 0

    for idx, filename in enumerate(csv_files):
        # Skip already completed state files
        if idx < resume_state_idx:
            continue

        state_name = filename.replace("_companies.csv", "").replace("_", " ")
        csv_path = os.path.join(INPUT_DIR, filename)

        with open(csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        # Determine starting row
        start_row = resume_row_idx if idx == resume_state_idx else 0

        print(f"\n{'='*60}")
        print(f"[{idx + 1}/{len(csv_files)}] {state_name.upper()} — {len(rows)} companies"
              f"{f' (starting from row {start_row + 1})' if start_row > 0 else ''}")
        print(f"{'='*60}")

        for i in range(start_row, len(rows)):
            row = rows[i]
            company_name = (row.get("CompanyName") or row.get("companyName")
                            or row.get("company_name") or "").strip()

            # Skip duplicates
            if company_name.lower() in seen_companies:
                continue
            seen_companies.add(company_name.lower())

            print(f"  [{state_name}] {i + 1}/{len(rows)}: {company_name[:50]}")

            try:
                result = crawl_company(row, state_name)
            except Exception as e:
                print(f"    ERROR: {e}")
                result = None

            if result:
                with open(OUTPUT_FILE, "a", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=OUTPUT_FIELDS)
                    if first_write:
                        writer.writeheader()
                        first_write = False
                    writer.writerow(result)

                total_found += 1
                print(f"    FOUND: {result['Contact Number'][:30]} | "
                      f"{result['Contact Person & Designation'][:40]}")
            else:
                total_skipped += 1
                print(f"    No contact — skipped")

            # Save progress after every company
            save_progress(idx, i + 1, seen_companies, total_found, total_skipped)

        print(f"  [{state_name}] Done. Total contacts so far: {total_found}")

        # Save progress after completing a state
        save_progress(idx + 1, 0, seen_companies, total_found, total_skipped)

    # Clean up progress file on completion
    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)

    print(f"\n{'='*60}")
    print(f"COMPLETED!")
    print(f"  Companies with contacts: {total_found}")
    print(f"  Companies skipped (no contact): {total_skipped}")
    print(f"  Output: {OUTPUT_FILE}")
    print(f"{'='*60}")

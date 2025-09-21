#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# fetch-jobs.py - version complète et robuste avec adaptation Leboncoin (recherche large 20km Carnoules)
# Conserve stratégie persistante (strategies.json), cloudscraper, Selenium fallback, parsers spécialisés.
# Les URLs problématiques (hellowork, monster, ...) restent commentées comme demandé.

import os
import json
import time
import re
import pandas as pd
import random
import threading
import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from typing import List, Optional, Set, Tuple, Dict
from urllib.parse import urljoin, urlparse, quote_plus

import requests
from bs4 import BeautifulSoup

# optional libs
try:
    import cloudscraper
    HAS_CLOUDSCRAPER = True
except Exception:
    cloudscraper = None
    HAS_CLOUDSCRAPER = False

try:
    from fake_useragent import UserAgent
    HAS_FAKE_UA = True
    UA_GEN = UserAgent()
except Exception:
    HAS_FAKE_UA = False
    UA_GEN = None

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options as ChromeOptions
    from selenium.webdriver.chrome.service import Service as ChromeService
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except Exception:
    SELENIUM_AVAILABLE = False

# ---------------- CONFIG ----------------
STRATEGIES_PATH = "strategies.json"
OUT_JSON = "jobs_combined.json"

# Area config
CENTER = "Carnoules"
SEARCH_CITIES = [
    "Carnoules","Pignans","Cuers","Pierrefeu-du-Var","Pierrefeu","Gonfaron","Besse-sur-Issole",
    "Puget-Ville","Rocbaron","Flassans-sur-Issole","Brignoles","Garéoult"
]
POSTAL = {
    "Carnoules":"83660","Pignans":"83790","Cuers":"83390","Pierrefeu-du-Var":"83390","Pierrefeu":"83390",
    "Gonfaron":"83590","Besse-sur-Issole":"83890","Puget-Ville":"83390","Rocbaron":"83136","Brignoles":"83170","Garéoult":"83136"
}

# Concurrency & limits
CONCURRENCY = 6
TIMEOUT = 14
RETRIES = 2
SLEEP_MIN = 0.12
SLEEP_JITTER = (0.03, 0.12)
MAX_PER_SITE = 60
MAX_GLOBAL = 800
VALIDATE_LINKS = True

# Domains that often need Selenium
FORCE_SELENIUM_DOMAINS = {
    "fr.indeed.com", "www.indeed.com",
    "www.hellowork.com", "www.talent.com", "www.meteojob.com",
    "fr.jooble.org", "www.jooble.org"
}

# Headers baseline
BASE_HEADERS = {
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.7,en;q=0.5",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Referer": "https://www.google.com/",
    "Connection": "keep-alive",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"Linux\""
}

KEYWORDS_RE = re.compile(r"(temps[\s-]?partiel|mi[\s-]?temps|mi temps|part[\s-]?time|part-time)", re.I)

# ---------------- SESSIONS ----------------
SESSION = requests.Session()
SESSION.headers.update(BASE_HEADERS)
SCRAPER = cloudscraper.create_scraper() if HAS_CLOUDSCRAPER else None

# ---------------- STRATEGIES PERSISTENCE ----------------
_strategy_lock = threading.Lock()
def load_strategies(path: str = STRATEGIES_PATH) -> Dict[str, str]:
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_strategies(strategies: Dict[str, str], path: str = STRATEGIES_PATH):
    with _strategy_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(strategies, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

# ---------------- UTILS ----------------
def rand_ua() -> str:
    if HAS_FAKE_UA:
        try:
            return UA_GEN.random
        except Exception:
            pass
    choices = [
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    ]
    return random.choice(choices)

def sleep_short():
    time.sleep(SLEEP_MIN + random.uniform(*SLEEP_JITTER))

@dataclass
class Job:
    title: str
    desc: str
    loc: str
    url: str
    source: str

def short(text: str, n: int = 160) -> str:
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text).strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"

# ---------------- URL BUILDER ----------------
def build_search_urls(cities: List[str]) -> List[str]:
    urls = []
    # Leboncoin: user-provided manual URL for 20km around Carnoules - keep this exact wide search
    urls.append("https://www.leboncoin.fr/recherche?category=33&locations=Carnoules_83660__43.30248_6.1891_5000_20000")
    # Other sites - keep wide list but comment problematic ones per request (these remain as comments)
    for city in cities:
        cq = quote_plus(city)
        pc = POSTAL.get(city, "")
        urls.extend([
            # Indeed (kept but may need Selenium): 
            f"https://fr.indeed.com/jobs?q=temps+partiel&l={cq}%20{('(' + pc + ')' if pc else '')}&radius=15",
            # Jooble (commented out per user): 
            # f"https://fr.jooble.org/emploi-temps-partiel-{cq}",
            # Hellowork (commented out):
            # f"https://www.hellowork.com/fr-fr/emplois/recherche.html?k=temps%20partiel&l={cq}",
            # Monster (commented out):
            # f"https://www.monster.fr/emploi/recherche/?q=temps+partiel&where={cq}",
            f"https://www.optioncarriere.com/emploi-temps-partiel-a-{cq.replace('+','-')}.html",
            f"https://www.adecco.fr/resultats-offres-emploi/?k=temps+partiel&l={cq}",
            f"https://www.talent.com/fr/recherche?job=temps+partiel&l={cq}",
            # Meteojob (kept but may require Selenium):
            f"https://www.meteojob.com/recherche?keywords=temps+partiel&location={cq}",
        ])
        if pc:
            urls.append(f"https://candidat.pole-emploi.fr/offres/recherche?lieux={pc}&rayon=20&tempsPartiel=true")
    # dedupe preserve order
    seen = set()
    out = []
    for u in urls:
        if u in seen: continue
        seen.add(u); out.append(u)
    return out

# ---------------- FETCH MECHANISMS ----------------
def fetch_requests(url: str) -> Optional[str]:
    headers = BASE_HEADERS.copy()
    headers["User-Agent"] = rand_ua()
    try:
        r = SESSION.get(url, headers=headers, timeout=TIMEOUT)
        if r.status_code == 200 and "text/html" in r.headers.get("Content-Type",""):
            return r.text
    except Exception:
        pass
    return None

def fetch_cloudscraper(url: str) -> Optional[str]:
    if not HAS_CLOUDSCRAPER or SCRAPER is None:
        return None
    headers = BASE_HEADERS.copy()
    headers["User-Agent"] = rand_ua()
    try:
        r = SCRAPER.get(url, headers=headers, timeout=TIMEOUT)
        if r.status_code == 200 and "text/html" in r.headers.get("Content-Type",""):
            return r.text
    except Exception:
        pass
    return None

# Selenium management
_selenium_lock = threading.Lock()
_selenium_driver = None
def ensure_selenium_driver():
    global _selenium_driver
    if not SELENIUM_AVAILABLE:
        return None
    with _selenium_lock:
        if _selenium_driver is not None:
            return _selenium_driver
        try:
            opts = ChromeOptions()
            opts.add_argument("--headless=new")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--disable-blink-features=AutomationControlled")
            opts.add_argument(f"--user-agent={rand_ua()}")
            service = ChromeService(ChromeDriverManager().install())
            _selenium_driver = webdriver.Chrome(service=service, options=opts)
            _selenium_driver.set_page_load_timeout(25)
            return _selenium_driver
        except Exception:
            _selenium_driver = None
            return None

def fetch_selenium(url: str) -> Optional[str]:
    driver = ensure_selenium_driver()
    if not driver:
        return None
    with _selenium_lock:
        try:
            driver.get(url)
            time.sleep(2.5)
            html = driver.page_source
            # transfer cookies to SESSION and SCRAPER
            try:
                domain = urlparse(url).netloc
                for ck in driver.get_cookies():
                    name = ck.get("name"); val = ck.get("value")
                    if name:
                        SESSION.cookies.set(name, val, domain=ck.get("domain") or domain, path=ck.get("path","/"))
                        if HAS_CLOUDSCRAPER:
                            SCRAPER.cookies.set(name, val, domain=ck.get("domain") or domain, path=ck.get("path","/"))
            except Exception:
                pass
            return html
        except Exception:
            return None

# Link validation
def link_ok(url: str, timeout: int = 8) -> bool:
    if url.startswith(("javascript:", "mailto:", "#")):
        return False
    headers = BASE_HEADERS.copy()
    headers["User-Agent"] = rand_ua()
    try:
        r = SESSION.get(url, headers=headers, timeout=timeout, stream=True, allow_redirects=True)
        code = r.status_code
        r.close()
        return code in (200, 301, 302)
    except Exception:
        return False

# ---------------- FETCH WITH STRATEGY ----------------
def fetch_with_strategy(url: str, strategies: Dict[str, str]) -> Tuple[str, Optional[str], str]:
    domain = urlparse(url).netloc
    preferred = strategies.get(domain)
    order = []
    if preferred:
        order.append(preferred)
    for m in ("requests", "cloudscraper", "selenium"):
        if m not in order:
            order.append(m)
    html = None
    used = "none"
    for method in order:
        if method == "requests":
            html = fetch_requests(url)
        elif method == "cloudscraper":
            html = fetch_cloudscraper(url)
        elif method == "selenium":
            html = fetch_selenium(url)
        if html:
            used = method
            strategies[domain] = method
            break
        time.sleep(0.3 + random.random() * 0.4)
    return url, html, used

# ---------------- PARSERS ----------------
def parse_generic(html: str, base: str) -> List[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: List[Job] = []
    anchors = soup.find_all("a", href=True)
    for a in anchors:
        title = (a.get_text(" ", strip=True) or a.get("title") or "").strip()
        if not title:
            continue
        parent_text = a.find_parent().get_text(" ", strip=True) if a.find_parent() else ""
        combined = " ".join([title, parent_text])
        if not KEYWORDS_RE.search(combined):
            continue
        href = a["href"]
        url = urljoin(base, href)
        loc = ""
        for c in SEARCH_CITIES:
            if c.lower() in combined.lower():
                loc = c; break
        jobs.append(Job(title=short(title,120), desc=short(parent_text,200), loc=loc or CENTER, url=url, source=urlparse(base).netloc))
        if len(jobs) >= MAX_PER_SITE:
            break
    return jobs

def parse_pole_emploi(html: str, base: str) -> List[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: List[Job] = []
    for block in soup.select("li, article, div"):
        text = block.get_text(" ", strip=True)
        if not KEYWORDS_RE.search(text):
            continue
        a = block.find("a", href=True)
        if not a:
            continue
        title = a.get_text(" ", strip=True) or text[:120]
        href = a["href"]
        url = urljoin(base, href)
        loc = ""
        for c in SEARCH_CITIES:
            if c.lower() in text.lower():
                loc = c; break
        jobs.append(Job(title=short(title,120), desc=short(text,200), loc=loc or CENTER, url=url, source=urlparse(base).netloc))
        if len(jobs) >= MAX_PER_SITE:
            break
    return jobs

def parse_leboncoin(html: str, base: str) -> List[Job]:
    # IMPORTANT: Leboncoin parser here does NOT apply KEYWORDS_RE filter.
    # It returns all job-related links found in the provided Leboncoin HTML (wide search).
    soup = BeautifulSoup(html, "html.parser")
    jobs: List[Job] = []
    for a in soup.select("a[href*='/offre/'], a[href*='/vi/'], a[href*='/annonce/'], a[href*='/a/']"):
        href = a.get("href")
        title = a.get("title") or a.get_text(" ", strip=True)
        if not href or not title:
            continue
        parent = a.find_parent()
        text = parent.get_text(" ", strip=True) if parent else title
        url = urljoin(base, href)
        loc = ""
        for c in SEARCH_CITIES:
            if c.lower() in text.lower():
                loc = c; break
        jobs.append(Job(title=short(title,120), desc=short(text,200), loc=loc or CENTER, url=url, source=urlparse(base).netloc))
        if len(jobs) >= MAX_PER_SITE:
            break
    return jobs

def parse_optioncarriere(html: str, base: str) -> List[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: List[Job] = []
    for a in soup.select("article a, a[href*='/offres-']"):
        title = a.get_text(" ", strip=True)
        if not title:
            continue
        parent = a.find_parent("article") or a.find_parent("div")
        text = parent.get_text(" ", strip=True) if parent else title
        if not KEYWORDS_RE.search(title + " " + text):
            continue
        href = a.get("href")
        url = urljoin(base, href)
        loc = ""
        for c in SEARCH_CITIES:
            if c.lower() in text.lower():
                loc = c; break
        jobs.append(Job(title=short(title,120), desc=short(text,200), loc=loc or CENTER, url=url, source=urlparse(base).netloc))
        if len(jobs) >= MAX_PER_SITE:
            break
    return jobs

def parse_indeed(html: str, base: str) -> List[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: List[Job] = []
    for a in soup.select("a[href*='/viewjob'], a[data-jk], a[href*='/pagead/'], a[href*='/rc/clk']"):
        href = a.get("href")
        title = a.get("aria-label") or a.get("title") or a.get_text(" ", strip=True)
        if not href or not title:
            continue
        parent = a.find_parent()
        text = parent.get_text(" ", strip=True) if parent else title
        if not KEYWORDS_RE.search(title + " " + text):
            continue
        url = urljoin(base, href)
        loc = ""
        for c in SEARCH_CITIES:
            if c.lower() in text.lower():
                loc = c; break
        jobs.append(Job(title=short(title,120), desc=short(text,200), loc=loc or CENTER, url=url, source=urlparse(base).netloc))
        if len(jobs) >= MAX_PER_SITE:
            break
    return jobs

PARSER_MAP = {
    "candidat.pole-emploi.fr": parse_pole_emploi,
    "www.leboncoin.fr": parse_leboncoin,
    "leboncoin.fr": parse_leboncoin,
    "www.optioncarriere.com": parse_optioncarriere,
    "optioncarriere.com": parse_optioncarriere,
    "fr.indeed.com": parse_indeed,
    "www.indeed.com": parse_indeed
}

def extract_candidates(html: str, base: str) -> List[Job]:
    domain = urlparse(base).netloc
    parser = PARSER_MAP.get(domain, None)
    try:
        if parser:
            return parser(html, base)
    except Exception:
        pass
    return parse_generic(html, base)


# ---------------- Output CSV -------------------

def write_csv(jobs: List[Job], path: str = "jobs_combined.csv"):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=",")

        # Conditions de recherche dans des colonnes
        writer.writerow(["Recherche", "emplois à temps partiel / mi-temps"])
        writer.writerow(["Périmètre", "20 km autour de Carnoules (83660)"])
        writer.writerow([])  # Ligne vide séparatrice

        # En-têtes colonnes
        writer.writerow(["Titre", "Description", "Localisation", "Lien", "Source"])

        # Offres
        for j in jobs:
            writer.writerow([j.title, j.desc, j.loc, j.url, j.source])

    print(f"Wrote {len(jobs)} offers to {path}")

# ---------------- MAIN PIPELINE ----------------

def run_all():


    strategies = load_strategies()
    urls = build_search_urls(SEARCH_CITIES)
    print(f"Total search URLs: {len(urls)}")
    results: List[Job] = []
    seen_urls: Set[str] = set()
    per_site_counts: Dict[str, int] = {}
    

    # Stage 1: fetch pages in parallel
    pages: List[Tuple[str, Optional[str], str]] = []
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as ex:
        future_map = {ex.submit(fetch_with_strategy, u, strategies): u for u in urls}
        for fut in as_completed(future_map):
            u = future_map[fut]
            try:
                url, html, method = fut.result()
            except Exception:
                url, html, method = u, None, "fail"
            domain = urlparse(url).netloc
            print(f"[fetch] {domain} -> {method}")
            pages.append((url, html, method))
            sleep_short()

    # Stage 2: extract candidates and validate links
    for url, html, method in pages:
        domain = urlparse(url).netloc
        if not html:
            per_site_counts[domain] = per_site_counts.get(domain, 0) + 0
            continue
        try:
            candidates = extract_candidates(html, url)
        except Exception:
            candidates = []
        kept = 0
        for j in candidates:
            if j.url in seen_urls:
                continue
            if VALIDATE_LINKS and not link_ok(j.url):
                continue
            seen_urls.add(j.url)
            results.append(j)
            kept += 1
            if len(results) >= MAX_GLOBAL:
                break
        per_site_counts[domain] = per_site_counts.get(domain, 0) + kept
        print(f"[extract] {domain}: kept={kept} total={len(results)}")
        if len(results) >= MAX_GLOBAL:
            break

    # Stage 3: persist strategies and results
    save_strategies(strategies)
    results.sort(key=lambda x: (x.source or "", x.title.lower()))
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, ensure_ascii=False, indent=2)

    print(f"\nTotal offers written: {len(results)} -> {OUT_JSON}")
    print("Per-site kept counts:")
    for k, v in sorted(per_site_counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")

    # Conditions
    conditions = "Recherche: emplois à temps partiel / mi-temps autour de Carnoules (20 km), toutes sources"
    write_csv(results, "jobs_combined.csv")

    

    # cleanup selenium driver if created
    global _selenium_driver
    if _selenium_driver:
        try:
            _selenium_driver.quit()
        except Exception:
            pass
        _selenium_driver = None

if __name__ == "__main__":
    run_all()

#!/usr/bin/env python3
"""Collect the day's data into docs/data/. Standard library only.

A source that fails keeps its previous data and is marked on the Sources page.
"""
import csv
import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import classify
import credit
import heatmap
import sectors
from sources import DIRECTORY, FEED_FLAGS, FEEDS, MACRO

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(IST)
UA = "Mozilla/5.0 (compatible; BharatBriefing/1.0; personal research)"

INDEX_HISTORY_DAYS = int(os.environ.get("INDEX_HISTORY_DAYS", 1100))
PRICE_HISTORY_DAYS = int(os.environ.get("PRICE_HISTORY_DAYS", 380))
BREADTH_HISTORY_DAYS = int(os.environ.get("BREADTH_HISTORY_DAYS", 180))
KEEP_DAYS = {"filings": 30, "policy": 180, "news": 45}
LONG_LIVED = ("Economists & newsletters", "Fund house views", "Company and sector research")

INDICES = [
    "Nifty 50", "Nifty Next 50", "Nifty 500", "NIFTY Midcap 100", "NIFTY Smallcap 100",
    "Nifty Bank", "Nifty Financial Services", "Nifty IT", "Nifty Auto", "Nifty Pharma",
    "Nifty FMCG", "Nifty Metal", "Nifty Energy", "Nifty Realty", "Nifty PSU Bank",
    "Nifty Private Bank", "Nifty Media", "Nifty Oil & Gas", "Nifty Consumer Durables",
    "Nifty Infrastructure", "Nifty India Defence", "India VIX",
]


def get(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or attempt == tries - 1:
                raise
        except OSError:
            if attempt == tries - 1:
                raise
        time.sleep(2 * (attempt + 1))


def load(name, default):
    path = DATA / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    (DATA / f"{name}.json").write_text(text, encoding="utf-8")


def num(value):
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return None


def clean(text, limit=320):
    text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text or "")))
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def parse_date(text):
    text = (text or "").strip()
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%a, %d %b %Y %H:%M:%S", "%d %b, %Y %z"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=IST)
        except ValueError:
            pass
    try:
        parsed = parsedate_to_datetime(text)
        return (parsed if parsed.tzinfo else parsed.replace(tzinfo=IST)).astimezone(IST)
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(text).astimezone(IST)
    except ValueError:
        return None


# ---------- news, filings and policy ----------

def parse_feed(raw):
    raw = raw.lstrip(b"\xef\xbb\xbf \r\n\t")
    if b"<!DOCTYPE" in raw[:2000] or b"<!ENTITY" in raw:
        raise ValueError("not an RSS feed (HTML page or entity declarations)")
    root = ET.fromstring(raw)
    for item in root.iter():
        if item.tag.split("}")[-1] not in ("item", "entry"):  # RSS, Atom
            continue
        fields = {}
        for child in item:
            name = child.tag.split("}")[-1]
            if name == "link" and "href" in child.attrib:
                if child.get("rel", "alternate") == "alternate":
                    fields["link"] = child.get("href")
            else:
                fields[name] = child.text or ""
        fields.setdefault("description", fields.get("summary") or fields.get("content") or "")
        fields.setdefault("pubDate", fields.get("published") or fields.get("updated") or "")
        yield fields


DSP_VIEWS = re.compile(r"^(netra|converse|the navigator|5things|the report card|the transcript|tathya|neev|on record|"
                       r"annual report nectar)", re.I)


def dsp_items(raw):
    """DSP embeds its document library in the page; keep the market views, not the forms and factsheets."""
    entry = re.compile(r'"\d+":(\{"title":"(?:[^"\\]|\\.)*","meta_tags".*?"raw_file":"(?:[^"\\]|\\.)*"\})')
    days = {}
    for match in entry.finditer(raw.decode("utf-8", "replace")):
        doc = json.loads(match.group(1))
        stamp = re.search(r"/(\d{16})_", doc["raw_file"])  # upload time in microseconds
        if stamp and DSP_VIEWS.match(doc["title"]):
            when = datetime.fromtimestamp(int(stamp.group(1)) / 1e6, IST)
            days.setdefault(when.date(), []).append(
                {"title": doc["title"], "link": "https://www.dspim.com/" + urllib.parse.quote(doc["raw_file"]),
                 "pubDate": when.isoformat()})
    if not days:
        raise ValueError("no documents found; the DSP page layout may have changed")
    # A day with many uploads is the archive being re-loaded, so its dates say nothing about age
    for docs in days.values():
        if len(docs) <= 8:
            yield from docs


def absl_items(raw, page_url):
    """Aditya Birla Sun Life lists its monthly outlooks as cards: link, "Market Outlook - Month Year", summary."""
    card = re.compile(r'<a href="(/abslamc-knowledge-centre/articles/[^"]+)">(?:(?!</a>).)*?<h5[^>]*>(.*?)</h5>\s*'
                      r'<p class="card_ans">(.*?)</p>', re.S)
    found = 0
    for link, title, summary in card.findall(raw.decode("utf-8", "replace")):
        month = re.search(r"([A-Z][a-z]+) (\d{4})", title)
        if month:
            found += 1
            when = datetime.strptime(" ".join(month.groups()), "%B %Y").replace(tzinfo=IST)
            yield {"title": title, "description": summary, "pubDate": when.isoformat(),
                   "link": urllib.parse.urljoin(page_url, link)}
    if not found:
        raise ValueError("no outlooks found; the page layout may have changed")


def icici_items(folder):
    """ICICI Prudential has no readable list, but its debt outlook is published under a fixed monthly name."""
    month, found = NOW.date().replace(day=1), 0
    for _ in range(5):
        title = f"Fixed Income Outlook for {month:%b %Y}"
        url = folder + urllib.parse.quote(title + ".pdf")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
            with urllib.request.urlopen(request, timeout=40) as response:
                if response.headers.get_content_type() == "application/pdf":
                    found += 1
                    yield {"title": title, "link": url,
                           "pubDate": datetime(month.year, month.month, 1, tzinfo=IST).isoformat()}
        except urllib.error.HTTPError as e:
            if e.code != 404:  # 404 means that month is not out yet
                raise
        month = (month - timedelta(days=1)).replace(day=1)
    if not found:
        raise ValueError("no recent outlook found; the file naming may have changed")


def update_brokers(status):
    """Broker research reports listed by Business Standard: who said what, with the report itself."""
    url = "https://www.business-standard.com/markets/research-report"
    try:
        page = get(url).decode("utf-8", "replace")
        data = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, flags=re.S)
        rows = json.loads(data.group(1))["props"]["pageProps"]["response2"]["data"]
        cutoff = (NOW.date() - timedelta(days=30)).isoformat()
        reports = []
        for r in rows:
            day = datetime.strptime(r["brokertips_date"], "%d/%m/%Y").date().isoformat()
            if day >= cutoff and r.get("pdf_path"):
                name = re.sub(r" (Ltd\.?|Limited)$", "", r.get("company_full_name") or r["company_name"])
                reports.append([day, name, r["broker_name"], r.get("action") or "",
                                num(r.get("price")), num(r.get("target_price")), r.get("report_name") or "",
                                "https://bsmedia.business-standard.com" + urllib.parse.quote(r["pdf_path"])])
        if not reports:
            raise ValueError("no reports found; the page layout may have changed")
        reports = list({tuple(r[:6]): r for r in reports}.values())  # the listing repeats some reports
        save("brokers", sorted(reports, key=lambda r: r[0], reverse=True))
        record(status, "bs_brokers", "Business Standard · Broker reports", url, len(reports))
    except Exception as e:
        record(status, "bs_brokers", "Business Standard · Broker reports", url, error=e)


SUBSTACK_TURN = threading.Lock()


def fetch_feed(feed):
    fid, publisher, section, category, url, official = feed
    out = []
    special = {"dsp": lambda: dsp_items(get(url)), "absl": lambda: absl_items(get(url), url),
               "icici": lambda: icici_items(url)}
    if ".substack.com" in url:
        with SUBSTACK_TURN:
            time.sleep(2)
            raw_feed = get(url)
        special[fid] = lambda: parse_feed(raw_feed)
    for raw in (special[fid]() if fid in special else parse_feed(get(url))):
        link = raw.get("link", "").strip().replace("nseindia.in/", "nseindia.com/")
        title = clean(raw.get("title"), 220)
        if not title or not link.startswith(("http://", "https://")):
            continue
        summary = clean(raw.get("description"))
        when = parse_date(raw.get("pubDate") or raw.get("date"))
        # Several NSE feeds reuse one landing-page link, so the text is part of the id
        uid = hashlib.sha1(f"{fid}|{link}|{title}|{summary}".encode()).hexdigest()[:14]
        out.append({
            "id": uid, "feed": fid, "src": publisher, "cat": category, "title": title,
            "summary": "" if summary == title else summary, "link": link,
            "date": (when or NOW).isoformat(timespec="seconds"), "official": official,
        })
        if not when:
            out[-1]["undated"] = True  # shown with the time it was first seen
    return out


def is_manual(url):
    """Substack refuses GitHub's servers; these are updated with tracker/newsletters.py."""
    return ".substack.com" in url


def update_feeds(status, feeds=None):
    if feeds is None:
        feeds = [f for f in FEEDS if not (os.environ.get("GITHUB_ACTIONS") and is_manual(f[4]))]
        for fid, publisher, _, category, url, _ in FEEDS:
            if is_manual(url) and fid not in {f[0] for f in feeds}:
                previous = status.get(fid, {})
                status[fid] = {"name": f"{publisher} · {category}", "url": url, "ok": True, "manual": True,
                               "count": previous.get("count"), "lastOk": previous.get("lastOk"), "error": None}
    old = {s: load(s, []) for s in KEEP_DAYS}
    with ThreadPoolExecutor(8) as pool:
        jobs = {f[0]: pool.submit(fetch_feed, f) for f in feeds}
    fresh = {s: [] for s in KEEP_DAYS}
    for feed in feeds:
        fid, publisher, section, category, url, _ = feed
        try:
            items = jobs[fid].result()
            fresh[section] += items
            record(status, fid, f"{publisher} · {category}", url, len(items))
        except Exception as e:
            record(status, fid, f"{publisher} · {category}", url, error=e)
    for section, days in KEEP_DAYS.items():
        merged = {i["id"]: i for i in old[section]}
        for item in fresh[section]:
            if item.get("undated") and item["id"] in merged:
                item["date"] = merged[item["id"]]["date"]
            merged[item["id"]] = item
        cutoff = (NOW - timedelta(days=days)).isoformat()
        long_cutoff = (NOW - timedelta(days=200)).isoformat()  # blogs and fund houses publish rarely
        items = sorted(merged.values(), key=lambda i: i["date"], reverse=True)
        items = [i for i in items if i["date"] >= (long_cutoff if i["cat"] in LONG_LIVED else cutoff)]
        if section != "filings":
            items = [classify.tag(i) for i in items
                     if classify.relevant(i, section, FEED_FLAGS.get(i["feed"], {}))]
        save(section, items[:6000])


def record(status, sid, name, url, count=None, error=None):
    previous = status.get(sid, {})
    ok = error is None
    status[sid] = {
        "name": name, "url": url, "ok": ok, "count": count,
        "lastOk": NOW.isoformat(timespec="minutes") if ok else previous.get("lastOk"),
        "error": None if ok else f"{type(error).__name__}: {error}"[:160],
    }
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {error}"), file=sys.stderr)


# ---------- daily exchange files ----------

def weekdays_back(days):
    for offset in range(days, -1, -1):
        day = NOW.date() - timedelta(days=offset)
        if day.weekday() < 5 or (NOW.date() - day).days < 10:  # include special sessions
            yield day


def file_date(text):
    """The trading date written inside an NSE daily file."""
    first = next(csv.DictReader(io.StringIO(text), skipinitialspace=True), {})
    for column, fmt in (("DATE1", "%d-%b-%Y"), ("Index Date", "%d-%m-%Y")):
        if column in first:
            return datetime.strptime(first[column].strip(), fmt).date()


def fetch_days(url_template, days, have, parse, holidays):
    """Download the missing daily files; returns {iso_date: parsed}."""
    todo = [d for d in weekdays_back(days)
            if d.isoformat() not in have and d.isoformat() not in holidays]

    def one(day):
        try:
            text = get(url_template.format(day.strftime("%d%m%Y"))).decode("utf-8-sig")
            # NSE re-publishes the previous session's file on some non-trading days
            if file_date(text) not in (None, day):
                if (NOW.date() - day).days > 7:
                    holidays.add(day.isoformat())
                return day, None
            return day, parse(text)
        except urllib.error.HTTPError as e:
            if e.code == 404 and (NOW.date() - day).days > 7:
                holidays.add(day.isoformat())
            elif e.code != 404:
                print(f"     {day}: HTTP {e.code}", file=sys.stderr)
        except OSError as e:
            print(f"     {day}: {e}", file=sys.stderr)
        return day, None

    with ThreadPoolExecutor(4) as pool:
        return {d.isoformat(): p for d, p in pool.map(one, todo) if p}


def parse_indices(text):
    rows = {}
    for r in csv.DictReader(io.StringIO(text)):
        name = r["Index Name"].strip()
        if name in INDICES:
            rows[name] = [num(r["Closing Index Value"]), num(r["Change(%)"]),
                          num(r["P/E"]), num(r["P/B"]), num(r["Div Yield"])]
    return rows


def update_indices(status, holidays):
    url = "https://archives.nseindia.com/content/indices/ind_close_all_{}.csv"
    series = load("indices", {})
    have = {row[0] for rows in series.values() for row in rows}
    try:
        for day, rows in sorted(fetch_days(url, INDEX_HISTORY_DAYS, have, parse_indices, holidays).items()):
            for name, values in rows.items():
                series.setdefault(name, []).append([day, *values])
        if not series:
            raise ValueError("no index files downloaded")
        for rows in series.values():
            rows.sort()
        save("indices", series)
        record(status, "nse_indices", "NSE · Index closes and valuations", url.format("DDMMYYYY"), len(series))
    except Exception as e:
        record(status, "nse_indices", "NSE · Index closes and valuations", url.format("DDMMYYYY"), error=e)


def parse_bhav(text):
    stocks = []
    for r in csv.DictReader(io.StringIO(text), skipinitialspace=True):
        if r.get("SERIES") != "EQ":
            continue
        close, prev = num(r["CLOSE_PRICE"]), num(r["PREV_CLOSE"])
        turnover = num(r["TURNOVER_LACS"]) or 0
        if close and prev:
            stocks.append([r["SYMBOL"], close, round((close / prev - 1) * 100, 2),
                           round(turnover / 100, 1), num(r.get("DELIV_PER"))])
    return stocks


def update_breadth(status, holidays):
    url = "https://archives.nseindia.com/products/content/sec_bhavdata_full_{}.csv"
    breadth = load("breadth", [])
    have = {row[0] for row in breadth}
    try:
        days = fetch_days(url, BREADTH_HISTORY_DAYS, have, parse_bhav, holidays)
        for day, stocks in days.items():
            breadth.append([day,
                            sum(s[2] > 0 for s in stocks), sum(s[2] < 0 for s in stocks),
                            sum(s[2] == 0 for s in stocks),
                            round(sum(s[3] for s in stocks))])
        breadth.sort()
        if not breadth:
            raise ValueError("no price files downloaded")
        save("breadth", breadth)
        if days and max(days) == breadth[-1][0]:
            stocks = days[max(days)]
            liquid = [s for s in stocks if s[3] >= 10]  # at least ₹10 crore traded
            save("movers", {
                "date": max(days),
                "gainers": sorted(liquid, key=lambda s: -s[2])[:15],
                "losers": sorted(liquid, key=lambda s: s[2])[:15],
                "active": sorted(stocks, key=lambda s: -s[3])[:15],
            })
        record(status, "nse_bhav", "NSE · Daily price file", url.format("DDMMYYYY"), len(breadth))
    except Exception as e:
        record(status, "nse_bhav", "NSE · Daily price file", url.format("DDMMYYYY"), error=e)


def update_companies(status):
    """NSE's own industry classification of the Nifty 500, to name who a policy touches."""
    url = "https://nsearchives.nseindia.com/content/indices/ind_nifty{}list.csv"
    try:
        rows = {n: list(csv.DictReader(io.StringIO(get(url.format(n)).decode("utf-8-sig")))) for n in (500, 100)}
        large = {r["Symbol"] for r in rows[100]}
        companies = {r["Symbol"]: [re.sub(r" (Ltd\.?|Limited)$", "", r["Company Name"]), r["Industry"],
                                   int(r["Symbol"] in large)] for r in rows[500]}
        # Theme companies outside the Nifty 500 still need a name
        listed = get("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv").decode("utf-8-sig")
        wanted = {s for t in classify.THEMES.values() for s in t[2].split()} - companies.keys()
        for r in csv.DictReader(io.StringIO(listed), skipinitialspace=True):
            if r["SYMBOL"] in wanted:
                companies[r["SYMBOL"]] = [re.sub(r" (Ltd\.?|Limited)$", "", r["NAME OF COMPANY"]), "", 0]
        if not companies:
            raise ValueError("empty company list")
        save("companies", companies)
        record(status, "nse_companies", "NSE · Company industry list", url.format(500), len(companies))
    except Exception as e:
        record(status, "nse_companies", "NSE · Company industry list", url.format(500), error=e)


def update_prices(status, holidays):
    """A year of daily closes for each company that gets its own page."""
    url = "https://archives.nseindia.com/products/content/sec_bhavdata_full_{}.csv"
    wanted = set(load("companies", {}))
    stored = load("prices", {"days": [], "stocks": {}})
    table = {day: {s: rows[i] for s, rows in stored["stocks"].items() if rows[i]}
             for i, day in enumerate(stored["days"])}

    def parse(text):
        rows = {}
        for r in csv.DictReader(io.StringIO(text), skipinitialspace=True):
            if r.get("SYMBOL") in wanted and r.get("SERIES") in ("EQ", "BE") and num(r["CLOSE_PRICE"]):
                turnover = num(r["TURNOVER_LACS"]) or 0
                rows[r["SYMBOL"]] = [num(r["CLOSE_PRICE"]), num(r["PREV_CLOSE"]),
                                     round(turnover / 100, 1), num(r.get("DELIV_PER"))]
        return rows

    try:
        new = fetch_days(url, PRICE_HISTORY_DAYS, set(table), parse, holidays)
        table.update(new)
        cutoff = (NOW.date() - timedelta(days=PRICE_HISTORY_DAYS)).isoformat()
        days = sorted(d for d in table if d >= cutoff)
        if not days:
            raise ValueError("no price files downloaded")
        if new:
            symbols = sorted({s for d in days for s in table[d]})
            save("prices", {"days": days, "stocks": {s: [table[d].get(s) for d in days] for s in symbols}})
        record(status, "nse_prices", "NSE · Company price history", url.format("DDMMYYYY"), len(days))
    except Exception as e:
        record(status, "nse_prices", "NSE · Company price history", url.format("DDMMYYYY"), error=e)


def update_deals(status):
    deals = load("deals", [])
    seen = {tuple(d) for d in deals}
    for kind in ("bulk", "block"):
        url = f"https://archives.nseindia.com/content/equities/{kind}.csv"
        try:
            count = 0
            for r in csv.reader(io.StringIO(get(url).decode("utf-8-sig"))):
                if len(r) < 7 or r[0] == "Date":
                    continue
                try:
                    day = datetime.strptime(r[0].strip(), "%d-%b-%Y").date().isoformat()
                except ValueError:
                    continue
                row = (day, kind, r[1], r[3], r[4], num(r[5]), num(r[6]))
                count += 1
                if row not in seen:
                    seen.add(row)
                    deals.append(list(row))
            record(status, f"nse_{kind}", f"NSE · {kind.title()} deals", url, count)
        except Exception as e:
            record(status, f"nse_{kind}", f"NSE · {kind.title()} deals", url, error=e)
    cutoff = (NOW.date() - timedelta(days=30)).isoformat()
    save("deals", sorted((d for d in deals if d[0] >= cutoff), reverse=True))


# ---------- rates and macro ----------

RATE_PATTERNS = {
    "repo": r"Policy Repo Rate\s*:\s*([\d.]+)%",
    "sdf": r"Standing Deposit Facility Rate\s*:\s*([\d.]+)%",
    "msf": r"Marginal Standing Facility Rate\s*:\s*([\d.]+)%",
    "crr": r"CRR\s*:\s*([\d.]+)%",
    "slr": r"SLR\s*:\s*([\d.]+)%",
    "usdinr": r"INR / 1 USD\s*:\s*([\d.]+)",
    "eurinr": r"INR / 1 EUR\s*:\s*([\d.]+)",
    "gs10": r"GS 2036\s*:\s*([\d.]+)%",
    "tbill91": r"91 day T-bills\s*:\s*([\d.]+)%",
}


def update_rates(status):
    url = "https://www.rbi.org.in/"
    history = load("rates", [])
    try:
        page = get(url).decode("utf-8", "replace")
        page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
        found = {k: float(m.group(1)) for k, p in RATE_PATTERNS.items() if (m := re.search(p, text))}
        if "repo" not in found:
            raise ValueError("rate table not found; the RBI home page layout may have changed")
        today = NOW.date().isoformat()
        history = [h for h in history if h["date"] != today] + [{"date": today, **found}]
        save("rates", history)
        record(status, "rbi_rates", "RBI · Current rates", url, len(found))
    except Exception as e:
        record(status, "rbi_rates", "RBI · Current rates", url, error=e)


FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd=2000-01-01"

# key -> (title, publisher, download URL, page to cite, date column, value column)
HISTORY = {
    **{key: (title, f"FRED {code}", FRED.format(code), f"https://fred.stlouisfed.org/series/{code}",
             "observation_date", code)
       for key, title, code in [
           ("usdinr", "₹ per US dollar", "DEXINUS"),
           ("gs10", "10-year government bond yield %", "INDIRLTLT01STM"),
           ("mm3", "3-month interbank rate %", "INDIR3TIB01STM"),
           ("call", "Overnight call money rate %", "IRSTCI01INM156N"),
       ]},
}


def download(url):
    """FRED drops Python's connections and HTTP/2 ones, so it is read with curl over HTTP/1.1."""
    if "stlouisfed.org" not in url:
        return get(url)
    return subprocess.run(["curl", "-sSf", "--http1.1", "--retry", "2", "-m", "60", url],
                          check=True, capture_output=True, timeout=200).stdout


RBI = "https://www.rbi.org.in/Scripts/"
HANDBOOK = RBI + "AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20Economy"


def page_text(fragment):
    fragment = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def rbi_page(url):
    return get(url).decode("utf-8", "replace")


def repo_history():
    """Every repo rate change: the RBI Handbook table, then the policy statements issued after it."""
    link = re.search(r"PublicationsView\.aspx\?id=(\d+)[^>]*>[^<]*Major Monetary Policy Rates", rbi_page(HANDBOOK))
    if not link:
        raise ValueError("policy rate table not found in the RBI Handbook")
    table_url = f"{RBI}PublicationsView.aspx?id={link.group(1)}"
    changes, table_end = {}, ""
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", rbi_page(table_url), flags=re.S | re.I):
        cells = [page_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S | re.I)]
        if len(cells) < 8 or not re.fullmatch(r"\d\d-\d\d-\d{4}", cells[0]):
            continue
        day = datetime.strptime(cells[0], "%d-%m-%Y").date().isoformat()
        table_end = max(table_end, day)
        rate = num(cells[2])  # columns: date, bank rate, repo, ...
        if rate is not None:
            changes[day] = rate
    if not changes:
        raise ValueError("no rows read from the RBI policy rate table")

    index = rbi_page(RBI + "Annualpolicy.aspx")
    statements = re.findall(r"<a[^>]+href=['\"]?([^'\" >]*prid=\d+)[^>]*>(.*?)</a>", index, flags=re.S)
    for url, title in statements:
        m = re.match(r"Governor.s Statement\W+(\w+ \d\d?, \d{4})", page_text(title))
        if not m:
            continue
        day = datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
        if day <= table_end:
            continue
        decision = re.search(r"MPC[^%]{0,80}?(?:voted|decided)[^%]{0,80}?policy repo rate[^%]{0,120}?"
                             r"(?:to|at) (\d+\.\d+) per cent", page_text(rbi_page(url)))
        if not decision:
            raise ValueError(f"could not read the repo rate in the statement of {day}")
        changes[day] = float(decision.group(1))

    points = []
    for day, rate in sorted(changes.items()):
        if not points or points[-1][1] != rate:
            points.append([day, rate])
    return {"title": "Policy repo rate %", "publisher": "RBI Handbook and policy statements",
            "url": table_url, "points": points, "step": True}


def update_credit(status):
    """Once a day at most: RBI publishes these tables monthly."""
    store = load("credit", {})
    today = NOW.date()
    if store.get("checked") == today.isoformat():
        return
    fetched, missing, refused = credit.update(store, lambda url: get(url, tries=1), today)
    save("credit", store)
    error = None
    if refused or not store.get("industry"):  # show a refusal even though earlier figures are still on the page
        error = OSError(refused or "no tables found yet")
    record(status, "rbi_credit", "RBI · Bank lending by industry", credit.SITE, len(store.get("industry", {})), error)
    print(f"     credit: {fetched} issues added, {missing} still to fetch" + (f", stopped: {refused}" if refused else ""),
          file=sys.stderr)


def update_heatmap(status):
    """Once a day at most: a new Bulletin appears monthly."""
    store = load("heatmap", {})
    today = NOW.date()
    if store.get("checked") == today.isoformat():
        return
    name, error = "RBI · Indicator heatmaps", None
    try:
        store = heatmap.update(store, lambda url: get(url, tries=1), DATA / "heatmap", today,
                               lambda: time.sleep(credit.PAUSE))
    except Exception as e:
        error = e
    store["checked"] = today.isoformat()
    save("heatmap", store)
    record(status, "rbi_heatmap", name, credit.SITE, len(store.get("tables", [])), error)


def update_history(status):
    history = load("history", {})
    for key, (title, publisher, url, page, date_col, value_col) in HISTORY.items():
        try:
            rows = csv.DictReader(io.StringIO(download(url).decode("utf-8-sig")))
            points = [[r[date_col], v] for r in rows
                      if (v := num(r[value_col])) is not None and v == v]  # v == v drops NaN
            if not points:
                raise ValueError("no observations in the download")
            history[key] = {"title": title, "publisher": publisher, "url": page, "points": sorted(points)}
            record(status, f"history_{key}", f"History · {title} ({publisher})", url, len(points))
        except Exception as e:
            record(status, f"history_{key}", f"History · {title} ({publisher})", url, error=e)
    try:
        repo = repo_history()
        history["repo"] = repo
        current = (load("rates", []) or [{}])[-1].get("repo")
        if current is not None and repo["points"][-1][1] != current:
            raise ValueError(f"history ends at {repo['points'][-1][1]} but the RBI home page shows {current}")
        record(status, "history_repo", "History · Policy repo rate (RBI)", repo["url"], len(repo["points"]))
    except Exception as e:
        record(status, "history_repo", "History · Policy repo rate (RBI)", HANDBOOK, error=e)
    save("history", history)


def update_macro(status):
    macro = load("macro", {})
    base = "https://api.worldbank.org/v2/country/IND/indicator/{}?format=json&per_page=80"
    errors, count = None, 0
    for code, (title, unit) in MACRO.items():
        try:
            rows = json.loads(get(base.format(code)))[1]
            scale = {"US$ tn": 1e12, "US$ bn": 1e9}.get(unit, 1)
            points = sorted([int(r["date"]), round(r["value"] / scale, 3)]
                            for r in rows if r["value"] is not None and int(r["date"]) >= 2000)
            if points:
                macro[code] = {"title": title, "unit": unit, "points": points,
                               "url": f"https://data.worldbank.org/indicator/{code}?locations=IN"}
                count += 1
        except Exception as e:
            errors = e
    save("macro", macro)
    record(status, "worldbank", "World Bank · Macro indicators", "https://api.worldbank.org/",
           count, errors if count == 0 else None)


def bundle():
    """One script file, so the site also works when opened straight from disk."""
    names = ["filings", "policy", "news", "indices", "breadth", "movers", "deals",
             "rates", "history", "companies", "brokers", "credit", "heatmap", "activity", "sectors", "macro", "status", "meta"]
    data = {n: load(n, None) for n in names}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (DATA / "bundle.js").write_text(f"window.DATA={text};\n", encoding="utf-8")
    prices = json.dumps(load("prices", {"days": [], "stocks": {}}), separators=(",", ":"))
    (DATA / "prices.js").write_text(f"window.PRICES={prices};\n", encoding="utf-8")


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    status = load("status", {})
    holidays = set(load("holidays", []))
    update_feeds(status)
    update_indices(status, holidays)
    update_breadth(status, set(holidays))
    save("sectors", sectors.summarise(load("prices", {"days": [], "stocks": {}}), load("companies", {})))
    update_deals(status)
    update_companies(status)
    update_prices(status, set(holidays))
    update_rates(status)
    update_history(status)
    update_credit(status)
    update_heatmap(status)
    update_macro(status)
    update_brokers(status)
    save("holidays", sorted(holidays))
    save("status", status)
    save("meta", {"updated": NOW.isoformat(timespec="minutes"), "directory": DIRECTORY})
    bundle()
    ok = sum(s["ok"] for s in status.values())
    print(f"{ok}/{len(status)} sources updated", file=sys.stderr)
    if ok == 0:
        sys.exit("every source failed")


if __name__ == "__main__":
    main()

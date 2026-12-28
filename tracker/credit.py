"""Bank lending by industry, from the tables in the RBI Bulletin.

RBI allows reproduction with acknowledgement. Its firewall turns away some automated requests, so this asks
slowly, fetches each Bulletin only once and stops at the first refusal; the next day picks up where it left off.
"""
import html
import re
import time
from datetime import date, datetime

SITE = "https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx"
TABLES = {"industry": "Industry-wise Deployment of Gross Bank Credit",
          "sector": "Deployment of Gross Bank Credit by Major Sectors"}
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
PAUSE = 8  # seconds between requests
PER_RUN = 12  # Bulletin issues fetched in one go, so a first backfill is spread over a few days


def cells_of(page):
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        yield [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
               for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S)]


def number(text):
    text = text.replace(",", "").strip()
    return float(text) if re.fullmatch(r"-?\d+(\.\d+)?", text) else None


def parse_table(page):
    """{code: {name, levels: {date: Rs crore}, yoy: {date: %}}} and the latest date in the table."""
    rows = list(cells_of(page))
    years = dates = None
    for i, row in enumerate(rows[:12]):
        days = [re.match(r"([A-Z][a-z]{2})[a-z]*\.?\s*(\d{1,2})\b", c) for c in row]
        if len(row) >= 3 and all(days[:3]):
            years = [int(y) for r in rows[:i] for y in r if re.fullmatch(r"20\d\d", y)]
            dates = days[:3]
            break
    if not dates or len(years) < 2:
        raise ValueError("date headings not found; the table layout may have changed")
    # headings read: end-March (a year of its own), then the year-ago column, then this year's two columns
    year_ago, latest_year = years[-2], years[-1]
    when = [date(year_ago, MONTHS[dates[0][1].lower()], int(dates[0][2]))]
    for found in dates[1:3]:
        month = MONTHS[found[1].lower()]
        when.append(date(latest_year, month, int(found[2])))
    out = {}
    for row in rows:
        if len(row) != 7:
            continue
        label = re.match(r"^\(?(\d+(?:\.\d+)*|[IV]+)\.?\s+(.+)$", row[0])
        values = [number(c) for c in row[1:]]
        if not label or values[3] is None:
            continue
        code = label[1].rstrip(".")
        name = re.sub(r"\s*of which,?$|\s*\([\d.]+ to [\d.]+\)$", "", label[2]).strip()
        name = re.sub(r"(?<=[A-Za-z)])\d$", "", name).strip()  # footnote marker
        if code in out:  # the priority-sector memo repeats some numbering
            continue
        levels = {d.isoformat(): v for d, v in zip((when[0], when[1], when[2]), values[1:4]) if v is not None}
        yoy = {when[2].isoformat(): values[5]} if values[5] is not None else {}
        out[code] = {"name": name, "levels": levels, "yoy": yoy}
    if not out:
        raise ValueError("no rows read; the table layout may have changed")
    return out, when[2]


def links(index_page):
    """The article number of each table listed in one month's Bulletin."""
    found = {}
    for ident, title in re.findall(r"<a[^>]+href=['\"]?[^'\" >]*Id=(\d+)[^>]*>(.*?)</a>", index_page, flags=re.S):
        title = re.sub(r"<[^>]+>|\s+", " ", title).strip()
        for key, wanted in TABLES.items():
            if title.endswith(wanted):
                found[key] = ident
    return found


def wanted_issues(today):
    """(year, month) of the Bulletins to hold: every recent month, and December back to 2022 for the long view."""
    recent = [((today.year * 12 + today.month - 1 - back) // 12, (today.month - 1 - back) % 12 + 1)
              for back in range(0, 24)]
    yearly = [(year, 12) for year in range(today.year - 1, 2021, -1)]
    return list(dict.fromkeys(recent[:3] + yearly + recent[3:]))


def update(store, get, today):
    """Add any Bulletin not yet held. store is the saved JSON; get downloads one URL. Returns a note on progress."""
    done = store.setdefault("issues", {})

    def page(url):
        text = get(url).decode("utf-8", "replace")
        if re.search(r"<title>\s*(Request Rejected|Unauthorised Access)", text):
            raise OSError("RBI's firewall refused the request")
        return text

    for key in TABLES:
        store.setdefault(key, {})
    fetched, refused = 0, None
    for year, month in wanted_issues(today):
        issue = f"{year}-{month:02d}"
        if issue in done or fetched >= PER_RUN:
            continue
        try:
            found = links(page(f"{SITE}?yr={year}&mon={month}"))
            if not found:  # not published yet, or an issue without these tables
                if (today - date(year, month, 1)).days > 75:
                    done[issue] = None
                time.sleep(PAUSE)
                continue
            for key, ident in found.items():
                time.sleep(PAUSE)
                table, latest = parse_table(page(f"{SITE}?Id={ident}"))
                for code, row in table.items():
                    kept = store[key].setdefault(code, {"name": row["name"], "levels": {}, "yoy": {}})
                    if latest.isoformat() >= max(kept["yoy"], default=""):
                        kept["name"] = row["name"]
                    kept["levels"].update(row["levels"])
                    kept["yoy"].update(row["yoy"])
            done[issue] = found
            fetched += 1
            time.sleep(PAUSE)
        except ValueError as error:  # a differently laid out table, as in some March issues: leave it out
            print(f"     credit: skipped {issue}: {error}")
            done[issue] = None
        except Exception as error:  # a refusal: keep what we have and stop
            refused = f"{type(error).__name__}: {error}"
            break
    store["checked"] = datetime.combine(today, datetime.min.time()).date().isoformat()
    missing = [f"{y}-{m:02d}" for y, m in wanted_issues(today)[3:] if f"{y}-{m:02d}" not in done]
    return fetched, len(missing), refused

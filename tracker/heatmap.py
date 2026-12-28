"""RBI's high-frequency indicator heatmaps, from the monthly "State of the Economy" article.

They are saved exactly as published (RBI allows accurate, unmodified reproduction with acknowledgement).
"""
import html
import re

import credit

ARTICLE = "State of the Economy"
WANTED = re.compile(r"^Table III\.\d+\W.*(high.frequency|employment indicator|demand condition)", re.I)


def article_id(index_page):
    for ident, title in re.findall(r"<a[^>]+href=['\"]?[^'\" >]*Id=(\d+)[^>]*>(.*?)</a>", index_page, flags=re.S):
        if re.sub(r"<[^>]+>|\s+", " ", title).strip() == ARTICLE:
            return ident


def table_images(article):
    """[(title, image URL)] for the indicator tables, in the order printed."""
    found = []
    for tag in re.findall(r"<img\b[^>]*>", article):
        source = re.search(r'src="(https://www\.rbi\.org\.in/[^"]+\.(?:jpg|jpeg|png))"', tag, re.I)
        title = re.search(r'title="([^"]+)"', tag)
        if source and title and WANTED.search(html.unescape(title[1])):
            found.append((html.unescape(title[1]), source[1]))
    return found


def update(store, get, folder, today, pause):
    """Fetch the newest issue's tables if not already held. Returns the new store, or the old one unchanged."""
    def page(url):
        text = get(url).decode("utf-8", "replace")
        if re.search(r"<title>\s*(Request Rejected|Unauthorised Access)", text):
            raise OSError("RBI's firewall refused the request")
        return text

    for back in range(3):  # the newest Bulletin is this month's or one of the two before
        year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
        issue = f"{year}-{month + 1:02d}"
        if issue == store.get("issue"):
            return store
        ident = article_id(page(f"{credit.SITE}?yr={year}&mon={month + 1}"))
        if ident:
            break
        pause()
    else:
        raise ValueError("no State of the Economy article found in the last three Bulletins")
    url = f"{credit.SITE}?Id={ident}"
    pause()
    images = table_images(page(url))
    if not images:
        raise ValueError(f"no indicator tables found in the {issue} article; its layout may have changed")
    downloaded = []
    for number, (title, source) in enumerate(images, 1):
        pause()
        data = get(source)
        if not data.startswith((b"\xff\xd8", b"\x89PNG")):
            raise OSError("RBI returned something other than an image")
        downloaded.append((title, f"{issue}-{number}.{'png' if data[:2] != bytes([255, 216]) else 'jpg'}", data))
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    for _, name, data in downloaded:
        (folder / name).write_bytes(data)
    return {"issue": issue, "url": url, "tables": [{"title": t, "file": n} for t, n, _ in downloaded]}

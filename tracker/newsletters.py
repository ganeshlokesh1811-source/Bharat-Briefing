#!/usr/bin/env python3
"""Update the Substack newsletters from your own computer, then publish them.

Substack refuses GitHub's servers, so the automatic update cannot fetch these.
Run from the repository folder:  python tracker/newsletters.py
"""
import subprocess
import sys

import fetch
from sources import FEEDS

FILES = ["docs/data/news.json", "docs/data/status.json"]


def git(*args, check=True):
    return subprocess.run(["git", "-C", str(fetch.ROOT), *args], check=check)


def start_clean():
    """Start from the latest version on GitHub.

    Anything left by an interrupted run is thrown away: it is only fetched data, and this run fetches it again.
    Keeping it would conflict with the automatic updates.
    """
    git("checkout", "HEAD", "--", *FILES)
    git("fetch")
    unpublished = subprocess.run(["git", "-C", str(fetch.ROOT), "log", "--format=%s", "@{u}..HEAD"],
                                 check=True, capture_output=True, text=True).stdout.split("\n")
    if set(filter(None, unpublished)) == {"Update newsletters"}:
        git("reset", "--keep", "@{u}")
    git("pull", "--rebase")


def main():
    publish = "--no-push" not in sys.argv
    if publish:
        start_clean()
    status = fetch.load("status", {})
    feeds = [f for f in FEEDS if fetch.is_manual(f[4])]
    fetch.update_feeds(status, feeds)
    fetch.save("status", status)
    if not any(status[f[0]]["ok"] for f in feeds):
        sys.exit("No newsletter could be read; nothing was published.")
    git("add", *FILES)
    if git("diff", "--cached", "--quiet", check=False).returncode:
        git("commit", "-m", "Update newsletters")
    if publish:
        git("pull", "--rebase")
        git("push")
        print("Published. The website refreshes in a few minutes.")


if __name__ == "__main__":
    main()

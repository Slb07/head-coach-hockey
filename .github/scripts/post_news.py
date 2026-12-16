"""Post new studio-news items to the Discord #announcements webhook (2026-12-16).

Runs from GitHub Actions when news/*.txt changes. An item counts as new when its ID was not in the
file before this push, so editing an old item never re-posts it. The webhook URL is the repo secret
DISCORD_NEWS_WEBHOOK; it is never written to the repo.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

GAME = os.environ.get("GAME_NAME", "Head Coach")
FILE = os.environ["NEWS_FILE"]
BEFORE = os.environ.get("BEFORE", "")
HOOK = os.environ.get("DISCORD_NEWS_WEBHOOK", "")


def items(text):
    out = []
    lines = [l for l in text.replace("\r", "").split("\n") if not l.startswith("#")]
    for block in "\n".join(lines).split("\n==="):
        block = block.strip("\n=")
        head, _, body = block.partition("\n\n")
        meta = {}
        for line in head.split("\n"):
            key, sep, value = line.partition(":")
            if sep:
                meta[key.strip().upper()] = value.strip()
        if meta.get("ID"):
            meta["BODY"] = body.strip()
            out.append(meta)
    return out


def old_ids():
    if not BEFORE or set(BEFORE) == {"0"}:
        return None
    try:
        old = subprocess.run(["git", "show", BEFORE + ":" + FILE], capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return set()
    return {i["ID"] for i in items(old)}


def tidy(s):
    # {GOLD WORDS} in the game become bold here. The text stays in capitals, as in the game.
    s = re.sub(r"\{([^}]*)\}", r"**\1**", s)
    return s


def main():
    if not HOOK:
        print("no webhook secret, nothing posted")
        return
    seen = old_ids()
    if seen is None:
        print("first push of this file, nothing posted")
        return
    new = [i for i in items(open(FILE, encoding="utf-8").read()) if i["ID"] not in seen]
    for item in reversed(new):          # the file is newest first; post oldest first
        embed = {"title": item.get("TITLE", "News"), "description": tidy(item["BODY"])[:3900],
                 "color": 0xF5C518, "footer": {"text": GAME}}
        button = item.get("BUTTON", "")
        if "|" in button:
            label, link = [p.strip() for p in button.split("|", 1)]
            if link.startswith("https://"):
                embed["description"] += "\n\n[" + label.title() + "](" + link + ")"
        data = json.dumps({"embeds": [embed], "allowed_mentions": {"parse": []}}).encode()
        req = urllib.request.Request(HOOK, data=data, headers={"Content-Type": "application/json",
                                                               "User-Agent": "head-coach-news"})
        urllib.request.urlopen(req, timeout=20).read()
        print("posted", item["ID"])
    if not new:
        print("no new items")


if __name__ == "__main__":
    sys.exit(main())

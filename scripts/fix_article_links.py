#!/usr/bin/env python3
"""Fix WeRSS article links for one account.

WeRSS stores article urls as https://mp.weixin.qq.com/s/WR... built from the
WeRead reviewId. Opening such a link returns "参数错误". The correct original
link must be rebuilt from the article content page, which carries __biz,
mid, idx and sn.

Usage:
  python3 fix_article_links.py MP_WXS_3706219688

The script reads the WeRead cookie from ~/workspace/we-mp-rss/data/wx.lic,
fetches /web/mp/content for every article of that account whose stored url
is a WR link, extracts biz/mid/idx/sn, and updates the url in
~/workspace/we-mp-rss/data/db.db. It prints how many links were fixed.
Run it after every collect, before presenting a list or relying on the RSS
feed, because a new collect writes WR links again.
"""
import json
import re
import sqlite3
import sys
import time

import requests
import yaml

DB = "/home/hatch/workspace/we-mp-rss/data/db.db"
LIC = "/home/hatch/workspace/we-mp-rss/data/wx.lic"

HEAD_RE = re.compile(r'biz:\s*""\s*\|\|\s*"([^"]+)".*?mid:\s*""\s*\|\|\s*"([^"]+)".*?idx:\s*""\s*\|\|\s*"([^"]+)".*?sn:\s*""\s*\|\|\s*"([^"]+)"', re.S)
FULL_RE = re.compile(r"__biz=([^&\"'\\]+)(?:\\\\x26amp;|&|&amp;)mid=(\d+)(?:\\\\x26amp;|&|&amp;)idx=(\d+)(?:\\\\x26amp;|&|&amp;)sn=([0-9a-f]{32})")


def extract_link(text):
    m = HEAD_RE.search(text)
    if m:
        biz, mid, idx, sn = m.groups()
        return f"https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}&sn={sn}"
    m = FULL_RE.search(text)
    if m:
        biz, mid, idx, sn = m.groups()
        return f"https://mp.weixin.qq.com/s?__biz={biz}&mid={mid}&idx={idx}&sn={sn}"
    return ""


def main():
    if len(sys.argv) < 2:
        print("usage: fix_article_links.py MP_WXS_<fakeid>")
        raise SystemExit(1)
    book_id = sys.argv[1]
    cookie = yaml.safe_load(open(LIC))["weread_data"]["accounts"][0]["cookie"]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Cookie": cookie,
        "Referer": "https://weread.qq.com/",
    }
    con = sqlite3.connect(DB, timeout=30)
    cur = con.cursor()
    cur.execute("SELECT id, title, url FROM articles WHERE mp_id=?", (book_id,))
    rows = cur.fetchall()
    fixed = 0
    skipped = 0
    failed = []
    for article_id, title, url in rows:
        if url and "__biz=" in url:
            skipped += 1
            continue
        # DB id is "<fakeid>-<reviewId without MP_WXS_ prefix>"
        review_id = "MP_WXS_" + article_id.split("-", 1)[1]
        link = ""
        try:
            with requests.get(
                "https://weread.qq.com/web/mp/content",
                params={"reviewId": review_id},
                headers=headers,
                timeout=30,
                stream=True,
            ) as r:
                head = b""
                for chunk in r.iter_content(chunk_size=8192):
                    head += chunk
                    if len(head) > 150000:
                        break
                link = extract_link(head.decode("utf-8", errors="ignore"))
            if not link:
                r = requests.get(
                    "https://weread.qq.com/web/mp/content",
                    params={"reviewId": review_id},
                    headers=headers,
                    timeout=60,
                )
                link = extract_link(r.text)
        except Exception as exc:
            failed.append((title, str(exc)))
            continue
        if not link:
            failed.append((title, "no biz/mid/sn found"))
            continue
        cur.execute("UPDATE articles SET url=? WHERE id=?", (link, article_id))
        con.commit()
        fixed += 1
        print(f"fixed: {title} -> {link}")
        time.sleep(0.5)
    print(f"done: fixed={fixed} already_ok={skipped} failed={len(failed)} total={len(rows)}")
    for title, why in failed:
        print(f"FAILED: {title}: {why}")


if __name__ == "__main__":
    main()

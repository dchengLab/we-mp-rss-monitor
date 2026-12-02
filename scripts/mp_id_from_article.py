#!/usr/bin/env python3
"""Decode a WeChat article link into the WeRSS account id.

Usage: python3 mp_id_from_article.py "https://mp.weixin.qq.com/s?__biz=...&mid=..."

Prints the fakeid decoded from __biz, the WeRSS book id MP_WXS_<fakeid>,
and the faker_id, which is the base64 encoding of the fakeid.
"""
import base64
import sys
from urllib.parse import parse_qs, urlparse

url = sys.argv[1] if len(sys.argv) > 1 else ""
biz = parse_qs(urlparse(url).query).get("__biz", [""])[0]
if not biz:
    print("no __biz in URL")
    raise SystemExit(1)
fakeid = base64.b64decode(biz).decode("utf-8")
faker_id = base64.b64encode(fakeid.encode("utf-8")).decode("utf-8")
print(f"fakeid={fakeid}")
print(f"book_id=MP_WXS_{fakeid}")
print(f"faker_id={faker_id}")

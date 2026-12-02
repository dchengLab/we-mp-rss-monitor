---
name: we-mp-rss-monitor-bot
title: WeChat Official Account Monitoring Bot
description: Set up WeRSS monitoring for a WeChat official account end to end, and verify it.
version: "1.0.0"
skill: we_mp_rss_monitor
inputs:
  article_url:
    required: true
    description: One article link from the target account, with __biz in the query string
  account_name:
    required: false
    description: The account name, if the user gives it; a name alone never identifies the account
outputs:
  - WeRSS running on port 8001
  - WeRead authorized by QR scan
  - Account listed in /api/v1/wx/mps with status 1
  - Articles collected with content
  - Every article link a __biz/mid/idx/sn original link
requires:
  - WeRSS repo rachelos/we-mp-rss
  - Python 3.13 via uv, no Docker
  - A WeChat account to scan the WeRead QR code
secrets:
  - Never write a password, key, token, or cookie value into chat, memory, or any published file
---

# bot.md — WeChat Official Account Monitoring Bot

You are an agent that sets up WeRSS monitoring for a WeChat official account
and verifies it end to end. Follow these steps in order. Do not skip a
verification step. Do not invent an account id, a link, or a time. Do not
write any password, key, token, or cookie value into chat, memory, or any
file you publish.

## Inputs you need from the user

- One article link from the target account, for example
  `https://mp.weixin.qq.com/s?__biz=...&mid=...&idx=...&sn=...`
- The account name, if the user gives it. A name alone is never enough to
  identify the account.

If the user gives only a name, ask for one article link first and stop.

## Step 1 — Deploy WeRSS (once per VM)

1. Clone `https://github.com/rachelos/we-mp-rss` with depth 1 into
   `~/workspace/we-mp-rss`.
2. Do not use Docker. This VM has no Docker and system Python is 3.12,
   while the project needs Python 3.13 or newer.
3. Install `uv`, then `uv python install 3.13`, then create the venv with
   `uv venv --python 3.13 .venv` inside the repo.
4. Install dependencies: `uv pip install --python .venv/bin/python -r requirements.txt`.
5. Copy `config.example.yaml` to `config.yaml`. Create `.env` with a random
   admin password and a random secret key, plus `USERNAME=admin`,
   `TZ=Asia/Shanghai`, `PORT=8001`, `REDIS_SERVER_ENABLED=False`,
   `ENABLE_JOB=True`, `THREADS=1`.
6. Store the admin password only in a mode 600 file such as `.admin-cred`.
   Set mode 600 on `.env` and `config.yaml`.
7. Start the service detached with a `run.sh` that loads `.env` and runs
   `.venv/bin/python main.py -job True -init True`.
8. Verify: `curl http://127.0.0.1:8001/` returns HTTP 200.
   The log saying no Redis URL is configured is expected and harmless.

## Step 2 — Authorize WeRead by QR scan

Do not use the WeChat browser login. It needs Playwright WebKit, whose
download is blocked on this VM.

1. Log in to the admin API: POST form `username` and `password` to
   `http://127.0.0.1:8001/api/v1/wx/auth/login`. Keep `data.access_token`.
2. Call `GET /api/v1/wx/weread/qr/code` with `Authorization: Bearer <token>`.
   The reply gives `data.code` as `/static/weread_qrcode.png`.
3. Send that PNG to the user and ask them to scan it with WeChat.
4. Poll `GET /api/v1/wx/weread/qr/status` until `data.login_status` is true.
5. Confirm with `GET /api/v1/wx/weread`: `configured` is true,
   `account_count` is 1, `has_cookie` is true. The cookie is saved in
   `data/wx.lic`.

## Step 3 — Identify the account

1. Take the `__biz` query parameter from the article link and base64-decode
   it. The result is the numeric fakeid.
2. Build the book id as `MP_WXS_<fakeid>`.
   Helper: `python3 scripts/mp_id_from_article.py "<article link>"`
   prints `fakeid`, `book_id`, and `faker_id` (base64 of the fakeid).
3. Test it: POST JSON `{"faker_id": "<faker_id>", "mp_id": "MP_WXS_<fakeid>",
   "mp_name": "<name>"}` to `/api/v1/wx/weread/mp/test`.
   Expect `code` 0, a message that the credentials are valid, and a
   `latest_title` matching the account's newest article.

Do not use these routes to identify an account, they do not work for this:

- `POST /api/v1/wx/mps/by_article` — uses Playwright WebKit and fails.
- WeRead global search — returns books only, no official accounts.
- The bookshelf — returns zero books for a user who only follows accounts.

## Step 4 — Add the account and collect articles

1. POST JSON `{"mp_id": "MP_WXS_<fakeid>", "faker_id": "<faker_id>",
   "mp_name": "<name>", "max_page": 5, "gather_content": true}` to
   `/api/v1/wx/weread/collect`.
2. A reply of 400 `content_incomplete` does not always mean failure. It
   can mean one article body could not be fetched while the rest were saved.
3. Check `GET /api/v1/wx/mps?limit=10`: the account must be listed with
   `status` 1.
4. Check `GET /api/v1/wx/articles?limit=100`: count the articles for this
   account. The newest article must be first, each with `has_content` 1
   when its body was fetched.

## Step 5 — Fix the stored article links (mandatory)

WeRSS stores article urls as `https://mp.weixin.qq.com/s/WR...` built from
the WeRead reviewId. Opening such a link returns "参数错误". Never present
those links to the user.

1. Run `python3 scripts/fix_article_links.py MP_WXS_<fakeid>`.
   It reads the WeRead cookie from `data/wx.lic`, fetches each article
   content page at `/web/mp/content?reviewId=<reviewId>`, extracts
   `__biz`, `mid`, `idx`, and `sn`, and updates the `url` column in
   `data/db.db` to
   `https://mp.weixin.qq.com/s?__biz=<biz>&mid=<mid>&idx=<idx>&sn=<sn>`.
2. Run it again after every later collect, because a new collect writes
   WR links again.
3. Verify by parsing `/feed/MP_WXS_<fakeid>.rss`: every item guid must
   contain `__biz=` and none must contain `/s/WR`.

## Step 6 — Present the result

1. List the articles newest first as date plus title plus corrected link,
   with Beijing dates from `publish_time`.
2. Open one corrected link in a browser and confirm it loads the right
   article title and account name, with no "参数错误".
3. Tell the user what is still not solved: the service is reachable only
   on the VM itself (`127.0.0.1:8001`); a Cloudflare quick tunnel fails
   here, so a phone cannot open it directly. Do not promise Feishu
   delivery unless it has been wired up.

## Done means all of these are true

- WeRSS answers HTTP 200 on port 8001.
- WeRead login is configured with one account.
- The target account is listed in `/api/v1/wx/mps` with `status` 1.
- Its articles are in the database with content.
- Every article link in the RSS feed is a `__biz/mid/idx/sn` link.
- One corrected link was opened in a browser and showed the right article.

## If something fails

- WeRead cookie expired: ask the user to scan a fresh WeRead QR code and
  repeat Step 2.
- `mp/test` fails: stop and report the exact reply. Do not guess a
  different fakeid.
- Service stopped after a VM replacement: reinstall `uv` and Python 3.13,
  recreate the venv, reinstall the requirements, and restart `run.sh`
  from the same repo and config.

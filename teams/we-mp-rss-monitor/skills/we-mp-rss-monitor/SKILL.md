---
name: we-mp-rss-monitor
description: Deploy WeRSS, authorize WeRead by QR scan, identify a WeChat official account from one article link, add it, collect its articles, and fix the stored article links so they open the original articles.
---

# Monitor a WeChat Official Account with WeRSS

## When to use

- Use this skill when the user asks to monitor a WeChat official account, to add a new account to WeRSS, or to list what an already monitored account has published.
- Use it for any account, not only the first one. The identification step works from one article link of that account.
- Do not use it when the user only wants a one off article read. A single article read goes through the browser, not through a WeRSS deployment.

## Deploy WeRSS once

- Clone `rachelos/we-mp-rss` with depth 1 into the WeRSS install directory on the machine that will run it.
- Do not use Docker unless it is already installed and working there. The project needs Python 3.13 or newer, while many systems still ship Python 3.12.
- Install `uv`, then run `uv python install 3.13` and create the venv with `uv venv --python 3.13 .venv` inside the repo.
- Install dependencies with `uv pip install --python .venv/bin/python -r requirements.txt`. Expect this to take about four minutes.
- Copy `config.example.yaml` to `config.yaml` and create a `.env` file beside it.
- Put a random admin password and a random secret key in `.env`, with `USERNAME=admin`, `TZ=Asia/Shanghai`, `PORT=8001`, `REDIS_SERVER_ENABLED=False`, `ENABLE_JOB=True` and `THREADS=1`.
- Keep the admin password in a separate file such as `.admin-cred` with mode 600, and set mode 600 on `.env` and `config.yaml`. Never write a password, a secret key, a token or a cookie value into this skill, into memory or into a chat message.
- Start the service from a `run.sh` script in the repo that loads `.env`, exports the variables and runs `.venv/bin/python main.py -job True -init True`.
- Run it detached with `nohup` and keep its log in `werss.log`. Verify with a local request to `http://127.0.0.1:8001/` and expect HTTP 200 with the WeRSS front page.
- The log will repeat that no Redis URL is configured and the queue is in process only. That is expected with Redis disabled and does not block monitoring.
- A machine replacement kills the background process, while the home directory usually survives. If the service stops after a replacement, reinstall `uv` and Python 3.13, recreate the venv, reinstall the requirements and restart `run.sh` from the same repo and config.

## Authorize WeRead by QR scan

- Do not use the WeChat browser login for authorization. Its endpoint uses Playwright with the WebKit browser, and downloading that browser is blocked on many machines.
- Use the WeRead QR route instead. It needs no browser download.
- Log in to the local admin API first. Post form fields `username` and `password` to `/api/v1/wx/auth/login` and keep the `data.access_token` from the reply.
- Call `GET /api/v1/wx/weread/qr/code` with the token in an Authorization Bearer header. The reply gives `data.code` as `/static/weread_qrcode.png`.
- Send that PNG file to the user as an attachment and ask them to scan it with WeChat. Tell them the code expires soon and to scan promptly.
- Poll `GET /api/v1/wx/weread/qr/status` with the same token until `data.login_status` is true. The reply then says the login succeeded.
- Confirm the cookie is saved by calling `GET /api/v1/wx/weread` and checking that `configured` is true, `account_count` is 1 and `has_cookie` is true. The cookie file lands in `data/wx.lic` inside the repo.
- Never print the access token, the refresh token or the cookie values from any of these replies.

## Identify an account from one article link

- Ask the user for one article link from the account they want to monitor. A name alone is not enough, because several accounts can share a name and WeRead search does not return the account.
- Do not use the `by_article` endpoint to identify the account. It uses the same Playwright WebKit path as the WeChat browser login and fails with the missing browser executable.
- Do not use WeRead global search to identify the account. It returns books only, with no official account section, even for an exact account name.
- Do not use the bookshelf to find a followed account. The shelf sync returns zero books for a user who only follows accounts, and its `mp` field is only the article collection pseudo book.
- Decode the `__biz` query parameter from the article link. It is base64 for the numeric fakeid.
- Build the WeRSS book id as `MP_WXS_<fakeid>`. The faker id is the base64 encoding of the fakeid.
- Test the id before adding it. Post JSON with `faker_id`, `mp_id` and `mp_name` to `/api/v1/wx/weread/mp/test` and expect `code` 0 with a message that the collection credentials are valid and a `latest_title` that matches the account's newest article.

## Add the account and collect its articles

- Add and collect in one call. Post JSON with `mp_id`, `faker_id`, `mp_name`, `max_page` 5 and `gather_content` true to `/api/v1/wx/weread/collect`.
- A reply of 400 with `content_incomplete` does not always mean the add failed. It can mean one article body could not be fetched while the rest were saved.
- Check the result before reporting failure. Call `GET /api/v1/wx/mps?limit=10` and expect the new account in the list with `status` 1.
- Call `GET /api/v1/wx/articles?limit=100` and count the articles for that account. Expect the newest article first, each with `has_content` 1 when its body was fetched.
- Verify the RSS feed at `/feed/MP_WXS_<fakeid>.rss` on the local service and expect XML with the account name as the channel title and the newest article as the first item. The combined feed is at `/feed/all.rss`.
- Do not trust the `url` field stored by WeRSS for an article. It is built from the WeRead reviewId as `mp.weixin.qq.com/s/WR...`, and opening it returns 参数错误. The correct original link must be rebuilt from the article content page.

## Fix the stored article links after every collect

- A new collect writes WR links again, so run this fix after every collect, before presenting any list.
- For each article whose stored url lacks `__biz=`, take its reviewId from the article record. The WeRSS article id is `<fakeid>-<reviewId>`, so the reviewId is the part after the first `-`, prefixed with `MP_WXS_`.
- Fetch `/web/mp/content?reviewId=<reviewId>` on `weread.qq.com` with the WeRead cookie from `data/wx.lic`, and read `__biz`, `mid`, `idx` and `sn` from the page. Most articles carry those values near the top of the page, while a few only carry them in the full page as a `__biz=...&mid=...&sn=...` link.
- Update the `url` column for that article in `data/db.db` to `https://mp.weixin.qq.com/s?__biz=<biz>&mid=<mid>&idx=<idx>&sn=<sn>`. Skip articles whose url already contains `__biz=`. You may use a small throwaway script of your own for the loop, but it must read the cookie from the local file and must never print or store the cookie value.
- Verify the fix by parsing the RSS feed at `/feed/MP_WXS_<fakeid>.rss` and checking that every item guid contains `__biz=` and none contains `/s/WR`. Only then present the list to the user.
- Present the list to the user as date plus title plus article link, newest first, with Beijing dates from the `publish_time` values.

## Keep it running and know the limits

- The service runs its scheduled jobs when started with `-job True` and `ENABLE_JOB=True`, so new articles are picked up without a manual collect for each one.
- Do not promise the user a public link to the service. A Cloudflare quick tunnel from the machine that runs it can fail when the network blocks its TLS handshake, so the service may be reachable only on that machine itself until another access route is set up.
- Do not promise Feishu delivery unless it has been wired up. The monitoring above produces a local RSS feed only. Pushing new articles to Feishu is a separate step that needs a webhook or app credential the user approves.
- If the WeRead cookie expires, the update calls fail with an authentication error. Ask the user to scan a fresh WeRead QR code and repeat the authorization section.
- If a later account fails the `mp/test` call, stop and tell the user the exact reply. Do not guess a different fakeid or add the account under a wrong id.

## Verification

- Verified live on 2026-12-02 for the account 神哥说, a large medical equipment science popularisation account.
- The deployment used Python 3.13 through `uv`, the venv install finished with exit code 0, and the service answered HTTP 200 on port 8001.
- WeRead QR login succeeded with `login_status` true, one configured account and a saved cookie.
- The article link gave fakeid 3706219688, so the book id was `MP_WXS_3706219688`. The `mp/test` call returned the latest title 光子计数CT-RSNA五家巡展.
- The collect call returned 400 `content_incomplete` for one article body, yet the feed was created and 21 articles were saved with content, and the RSS feed returned 508KB of XML with the same newest article first. All 21 stored links were rebuilt to `__biz/mid/idx/sn` original links, and the RSS feed then returned 21 guids all containing `__biz=`.

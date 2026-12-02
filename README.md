# we-mp-rss-monitor

Monitor a WeChat Official Account with WeRSS. Deploy WeRSS on a VM, authorize
WeRead by QR scan, identify any official account from one of its article
links, add it, and verify its articles and RSS feed.

This is a Muse skill. Copy the whole folder to
`~/workspace/custom-skills/we_mp_rss_monitor/` and read `SKILL.md`.

## What it covers

- Deploy `rachelos/we-mp-rss` without Docker, with Python 3.13 via `uv`
- Authorize WeRead by QR scan, no Playwright browser download needed
- Identify an account from one article link: decode `__biz` to the fakeid and
  build the WeRSS book id `MP_WXS_<fakeid>`
- Add the account and collect its articles, then verify the RSS feed
- Fix the stored article links: WeRSS writes `mp.weixin.qq.com/s/WR...`
  links that return "参数错误". Rebuild them from the article content page
  as `s?__biz=...&mid=...&idx=...&sn=...` with
  `scripts/fix_article_links.py`

## Files

- `SKILL.md` — the method, verified live on 2026-12-02 for the account 神哥说
- `bot.md` — self-contained instructions for another agent to do the whole
  setup end to end, including what to verify and what not to do
- `skill.yaml` — skill metadata
- `scripts/mp_id_from_article.py` — decode an article link to fakeid / book id
- `scripts/fix_article_links.py` — fix stored WR links in the WeRSS database
- `teams/we-mp-rss-monitor/` — the same bot as a BotMRR Markdown v2
  template folder for MausBot (`bot.md` + `skills/we-mp-rss-monitor/SKILL.md`
  + `README.md`), following `milind-soni/openmausbot-teams` FORMAT.md.
  It passed that repo's own `npm test` (build-catalog + validate).
  The template folder holds no scripts and no credentials: the two helper
  scripts live only here at the repo root, and the template skill describes
  their steps as manual instructions instead.

## Verified

- Account 神哥说, `MP_WXS_3706219688`, 21 articles collected, RSS verified.
- The fix script rebuilt all 21 stored links, 0 failures, and the RSS feed
  then returned 21 guids all containing `__biz=`.

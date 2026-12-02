# WeChat Official Account Monitor

A BotMRR Markdown v2 template folder for MausBot: one bot that sets up
WeRSS monitoring for a WeChat official account end to end.

Import it in MausBot with + → Import… and this folder's link, or give
`bot.md` and its `skills/` folder to any AI agent and ask it to work as
this bot.

## What it does

- Deploys WeRSS (Python 3.13, no Docker)
- Authorizes WeRead by QR scan, no Playwright browser download
- Identifies any account from one of its article links (`__biz` to fakeid)
- Adds the account, collects its articles, and verifies the RSS feed
- Fixes the stored article links: WeRSS writes `mp.weixin.qq.com/s/WR...`
  links that return "参数错误". The bot rebuilds them from each article
  content page as `s?__biz=...&mid=...&idx=...&sn=...`

## Layout

- `bot.md` — the bot, BotMRR v2 frontmatter plus the readable playbook
- `skills/we-mp-rss-monitor/SKILL.md` — the full method the bot follows

The folder holds no scripts and no credentials. The link fix is described
as manual steps in the skill, because a template folder may not contain
executable files.

## Verified

Live on 2026-12-02 for the account 神哥说 (`MP_WXS_3706219688`):
21 articles collected, all 21 stored links rebuilt, RSS verified.

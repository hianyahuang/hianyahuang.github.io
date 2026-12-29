# 机器人顶会与期刊

网站地址：<https://anyanet.top>

机器人学会议的截稿时间、近五年投稿时间线、分领域期刊，以及附 PDF、GitHub 链接的论文库。纯静态网页，托管在 GitHub Pages，没有构建步骤。

| 页面 | 内容 |
| --- | --- |
| 截稿 | 下一场顶会倒计时，17 个会议按截稿时间排列 |
| 时间线 | 2022 届至今的截稿日、会期、地点与录用率 |
| 期刊 | 22 种期刊，按 7 个领域分组 |
| 论文 | 按来源、年份、研究方向筛选和搜索 |

## 修改网站

推送前先拉取，因为自动更新也会往仓库提交数据。在 PyCharm 中：

1. `Ctrl+T` 拉取
2. 修改文件并保存
3. `Alt+0` 勾选文件，填写说明，点 Commit
4. `Ctrl+Shift+K` 推送

| 想改什么 | 改哪里 | 何时生效 |
| --- | --- | --- |
| 网站名称、标题、说明文字 | `index.html` | 推送后一两分钟 |
| 颜色、字号、间距 | `assets/style.css` | 推送后一两分钟 |
| 期刊信息与分组 | `data/journals.json` | 推送后一两分钟；新增期刊的论文需手动运行一次“更新数据” |
| HRI、Humanoids、RoboSoft、AIM、CASE、RO-MAN 的日期 | `config/conferences.json` 的 `editions` | “更新数据”运行完 |
| 更正 ICRA、IROS、RSS、CoRL 与 AI 会议的日期 | `config/conferences.json` 的 `overrides` | “更新数据”运行完 |
| 研究方向的关键词 | `scripts/common.py` 的 `TOPICS` | 手动运行“更新数据”并勾选全部重新拉取 |

不要手动修改 `data/conferences.json`、`data/papers/`、`cache/` 和 `deadlines.ics`，它们由程序生成，会被覆盖。不要删除 `CNAME`，它记录网站域名。

本地预览：在本文件夹运行 `python3 -m http.server 8000`，然后打开 <http://localhost:8000>。

## 自动更新

由 GitHub Actions 的“更新数据”（`.github/workflows/update.yml`）完成：

- 每天北京时间 03:17 左右同步会议日期
- 每周一更新论文
- `config/`、`scripts/` 有改动并推送时，立即运行一次

手动运行：仓库的 Actions 页 → 更新数据 → Run workflow。完整重新拉取约需半小时。

某个数据源取不全时会保留旧数据，日志里显示“失败，保留旧数据”，下次运行时重试。

HRI、Humanoids、RoboSoft、AIM、CASE、RO-MAN 没有自动数据源，新一届日期公布后需手动填写。

## 域名

`anyanet.top` 的解析在 Cloudflare，代理状态均为“仅 DNS”：

| 类型 | 名称 | 内容 |
| --- | --- | --- |
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | hianyahuang.github.io |

如需更换域名，先在仓库 Settings → Pages → Custom domain 填写新域名，再修改解析，最后勾选 Enforce HTTPS。

## 数据来源

- 会议日期：[ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)（MIT）、[Awesome Robotics Conferences](https://github.com/torydebra/AwesomeRoboticsConferencesAndSchoolsList) 与会议官网
- 论文：[Paper Copilot paperlists](https://github.com/papercopilot/paperlists)、[Crossref](https://www.crossref.org)、[arXiv](https://arxiv.org)

投稿前请以会议官网为准。本站只收录标题、作者与链接，不转载论文。

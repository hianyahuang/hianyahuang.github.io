# 机器人顶会与期刊

静态网站，托管在 GitHub Pages：会议截稿、近五年投稿时间线、分领域期刊、论文库。没有构建步骤，改完推送即可生效。

## 上线

1. 在 GitHub 新建公开仓库 `hianyahuang.github.io`，不要勾选添加 README。
2. 在本文件夹运行 `bash publish.sh`。
3. 几分钟后访问 <https://hianyahuang.github.io>。首次推送会自动运行“更新数据”，补全 2025 年以后的 ICRA、IROS 和全部期刊论文，约需十几分钟，进度在仓库的 Actions 页。如果 Actions 提示没有写权限，到 Settings → Actions → General → Workflow permissions 选 Read and write。

## 绑定 anyanet.top

先确认域名仍在你名下，再到域名服务商处删除原有的 A、AAAA、CNAME 和跳转（URL 转发）记录，添加：

| 类型 | 主机记录 | 记录值 |
| --- | --- | --- |
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | hianyahuang.github.io |

然后在仓库 Settings → Pages → Custom domain 填 `anyanet.top` 并保存，检查通过后勾选 Enforce HTTPS。GitHub 会自动在仓库里生成 `CNAME` 文件，之后先 `git pull` 再推送。

解析生效之前不要填 Custom domain，否则 github.io 地址也会跳到旧的网站。

## 修改内容

| 想改什么 | 改哪里 |
| --- | --- |
| HRI、Humanoids、RoboSoft、AIM、CASE、RO-MAN 的日期 | `config/conferences.json` 的 `editions` |
| ICRA、IROS、RSS、CoRL 与 AI 会议的日期 | 自动同步；需要更正时写进 `overrides` |
| 期刊与分组 | `data/journals.json` |
| 研究方向的关键词 | `scripts/common.py` 的 `TOPICS` |
| 页面样式 | `assets/style.css` |

## 数据更新

GitHub Actions 每天同步会议日期，每周一更新论文。也可以在 Actions 页手动运行。

本地预览：`python3 -m http.server 8000`，然后打开 <http://localhost:8000>。

## 数据来源

[ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)（MIT）、[Awesome Robotics Conferences](https://github.com/torydebra/AwesomeRoboticsConferencesAndSchoolsList)、[Paper Copilot paperlists](https://github.com/papercopilot/paperlists)、[Crossref](https://www.crossref.org)、[arXiv](https://arxiv.org)。本站只收录标题、作者与链接，不转载论文。

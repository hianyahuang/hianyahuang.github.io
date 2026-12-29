"""更新论文索引 data/papers/<venue>/<year>.json。

数据源
  papercopilot/paperlists   ICRA / IROS / RSS / CoRL 历年论文列表
  Crossref                  新一届 ICRA / IROS 与全部期刊
  arXiv (cs.RO)             PDF、代码与项目主页；正式论文集上线前，用作者注明的录用信息先行收录

记录字段：t 标题  a 作者  l 论文页  p PDF  x arXiv 编号  g GitHub 仓库  j 项目主页
          d 主题  o 口头报告  u=1 仅由 arXiv 备注得知录用，尚未与正式论文集核对
"""
import argparse, calendar, datetime as dt, glob, hashlib, json, os, re, sys, time, urllib.parse
import xml.etree.ElementTree as ET
from common import *

FIRST = 2022
CONFS = ['icra', 'iros', 'rss', 'corl']
TITLES = {'icra': '{y} IEEE International Conference on Robotics and Automation (ICRA)',
          'iros': '{y} IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)'}
NOW = dt.date.today()


# ---------- 读写 ----------
def read(v, y):
    return load(f'data/papers/{v}/{y}.json') or []


def write(v, y, rows):
    seen, out = set(), []
    for r in rows:
        k = key(r['t'])
        if k and k not in seen:
            seen.add(k)
            out.append({f: r[f] for f in 'talpxgjdou' if r.get(f)})
    out.sort(key=lambda r: (not r.get('o'), key(r['t'])))
    if out:
        save_rows(f'data/papers/{v}/{y}.json', out)
    return out


def merge(old, new, official):
    """official=True：new 是正式列表，以它为准，只从旧记录继承链接。"""
    prev = {key(r['t']): r for r in old}
    if official:
        for r in new:
            o = prev.get(key(r['t']), {})
            for f in 'pxgjd':
                if not r.get(f) and o.get(f):
                    r[f] = o[f]
        return new
    formal = any(not r.get('u') for r in old)
    for r in new:
        o = prev.get(key(r['t']))
        if o:
            for f in 'lpxgj':
                if not o.get(f) and r.get(f):
                    o[f] = r[f]
        elif not formal:
            old.append(r)
            prev[key(r['t'])] = r
    return old


# ---------- paperlists ----------
def paperlists(v, y):
    raw = json.loads(fetch(f'https://raw.githubusercontent.com/papercopilot/paperlists/main/{v}/{v}{y}.json'))
    out = []
    for r in raw:
        if (r.get('status') or '') in ('Reject', 'Withdraw', 'Desk Reject') or not r.get('title'):
            continue
        site = r.get('site') or r.get('oa') or r.get('openreview') or ''
        pdf = r.get('pdf') or ''
        if v == 'corl' and 'openreview.net/forum' in site:
            pdf = site.replace('/forum?', '/pdf?')
        gh = (r.get('github') or '').strip()
        proj = (r.get('project') or '').strip()
        repo = github(gh) or github(r.get('abstract') or '')
        if gh and not github(gh) and 'github.io' in gh and not proj:
            proj = gh
        # 上游数据里偶尔把两个地址粘在一起
        proj = proj.split()[0] if proj.startswith('http') else project(r.get('abstract') or '')
        out.append(dict(t=clean(r['title']), a=authors((r.get('author') or '').split(';')), l=site if site.startswith('http') else '',
                        p=pdf if pdf.startswith('http') else '', g=repo, j=proj,
                        d=topics(r['title'] + ' ' + (r.get('keywords') or ''), r.get('abstract') or ''),
                        o=1 if r.get('status') == 'Oral' else 0))
    return out


# ---------- Crossref ----------
SKIP = re.compile(r'^(table of contents|front cover|back cover|editorial|guest editorial|ieee |\[|corrigendum|erratum|correction|retract|author index|index|masthead|issue information|information for authors|society information|calendar|cover image|in this issue|list of reviewers|reviewers|publisher|title page|copyright|program|keynote|welcome|foreword|preface)', re.I)


def crossref(filt):
    """按游标取完全部结果。Crossref 的某一页可能不满，所以以总数为准，不以页长判断结束。"""
    out, cur, got, total, idle = [], '*', 0, None, 0
    while True:
        q = urllib.parse.urlencode({'filter': filt, 'rows': 500, 'cursor': cur, 'select': 'title,author,DOI,published'})
        m = json.loads(fetch('https://api.crossref.org/works?' + q))['message']
        total = m.get('total-results', 0) if total is None else total
        got += len(m['items'])
        idle = 0 if m['items'] else idle + 1
        for i in m['items']:
            t = clean((i.get('title') or [''])[0])
            if len(t) < 12 or SKIP.match(t) or not i.get('author'):
                continue
            y = ((i.get('published') or {}).get('date-parts') or [[0]])[0][0]
            out.append((y, dict(t=t, a=authors([f"{a.get('given', '')} {a.get('family', a.get('name', ''))}" for a in i['author']]),
                                l='https://doi.org/' + i['DOI'], d=topics(t))))
        cur = m.get('next-cursor') or cur
        if got >= total or idle >= 3:
            break
        time.sleep(1)
    if got < total * 0.98:
        raise RuntimeError(f'只取到 {got}/{total} 条')     # 不完整就不覆盖旧数据
    return out


# ---------- arXiv ----------
A, X, O = '{http://www.w3.org/2005/Atom}', '{http://arxiv.org/schemas/atom}', '{http://a9.com/-/spec/opensearch/1.1/}'


def arxiv(query):
    st = 0
    while True:
        u = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode(
            dict(search_query=query, start=st, max_results=1000, sortBy='submittedDate', sortOrder='ascending'))
        root = ET.fromstring(fetch(u, wait=8))
        es = root.findall(A + 'entry')
        for e in es:
            f = lambda t: re.sub(r'\s+', ' ', e.findtext(t) or '').strip()
            yield dict(id=f(A + 'id').split('/abs/')[-1], t=f(A + 'title'), d=f(A + 'published')[:10], s=f(A + 'summary'),
                       c=f(X + 'comment'), j=f(X + 'journal_ref'), doi=f(X + 'doi'), a=[a.findtext(A + 'name') for a in e.findall(A + 'author')])
        st += len(es)
        time.sleep(3)
        if not es or st >= int(root.find(O + 'totalResults').text):
            return


SHORT = {'icra': r'\bICRA\b|International Conference on Robotics and Automation',
         'iros': r'\bIROS\b|Intelligent Robots and Systems',
         'rss': r'\bRSS\b|Robotics: Science and Systems',
         'corl': r'\bCoRL\b|Conference on Robot Learning'}
JOUR = {'ral': r'10\.1109/lra\.|robotics and automation letters|\bRA-?L\b', 'tro': r'10\.1109/tro\.|transactions on robotics\b(?! and)|\bT-?RO\b',
        'scirobotics': r'10\.1126/scirobotics|science robotics', 'ijrr': r'10\.1177/02783649|journal of robotics research|\bIJRR\b',
        'arcras': r'annurev-control', 'ram': r'10\.1109/mra\.|robotics (?:&|and) automation magazine', 'ras': r'10\.1016/j\.robot\.|robotics and autonomous systems',
        'auro': r'10\.1007/s10514|^autonomous robots', 'npjrobot': r'10\.1038/s44182|npj robotics', 'jfr': r'10\.1002/rob\.|journal of field robotics',
        'tfr': r'10\.1109/tfr\.|transactions on field robotics', 'tmech': r'10\.1109/tmech\.|transactions on mechatronics',
        'tase': r'10\.1109/tase\.|transactions on automation science', 'rcim': r'10\.1016/j\.rcim\.|computer-integrated manufacturing',
        'soro': r'10\.1089/soro\.', 'bb': r'10\.1088/1748-3190|bioinspiration', 'tmrb': r'10\.1109/tmrb\.|medical robotics and bionics',
        'thri': r'transactions on human-robot interaction', 'ijsr': r'10\.1007/s12369|journal of social robotics',
        'toh': r'10\.1109/toh\.|transactions on haptics', 'tiv': r'10\.1109/tiv\.|transactions on intelligent vehicles', 'natmi': r'10\.1038/s42256|nature machine intelligence'}
SHORT = {k: re.compile(v, re.I if k not in ('rss',) else 0) for k, v in SHORT.items()}
JOUR = {k: re.compile(v, re.I) for k, v in JOUR.items()}
NOT_YET = re.compile(r'submitted|under review|in review|submission|workshop|extended abstract|late.breaking|preprint version of|rejected', re.I)
ACCEPT = re.compile(r'accept|publish|appear|present|camera|proceeding|will be|conference|in press', re.I)


def venue_of(r):
    """根据 DOI / journal-ref / comment 判断录用去向。"""
    ref, com, doi = r['j'], r['c'], r['doi']
    text = f'{doi} ; {ref}'
    if re.search('workshop', ref, re.I):
        return None
    yr = lambda s: next((int(y) for y in re.findall(r'(?<!\d)(20[2-3]\d)(?!\d)', s)), 0)
    for v, p in JOUR.items():
        if p.search(doi) or p.search(ref):
            return v, yr(ref) or yr(doi) or int(r['d'][:4])
    for src, strict in ((text, False), (com, True)):
        if strict and (NOT_YET.search(src) or not (ACCEPT.search(src) or len(src) < 40)):
            continue
        for v, p in SHORT.items():
            for m in p.finditer(src):
                near = src[max(0, m.start() - 25):m.end() + 25]
                y = yr(near) or next((2000 + int(a) for a in re.findall(r"^\s*['’]?(2[2-9])(?!\d)", src[m.end():m.end() + 6])), 0)
                if y:
                    return v, y
        if strict:
            for v in ('ral', 'tro', 'ijrr', 'jfr', 'tase', 'tmech', 'soro', 'scirobotics', 'tfr', 'ram', 'ras', 'tmrb', 'thri'):
                if JOUR[v].search(src) and ACCEPT.search(src):
                    return v, yr(src) or int(r['d'][:4])
    return None


LINK = re.compile(r'https?://[^\s,;)\]}>"\']+')
NOPE = re.compile(r'arxiv\.org|doi\.org|github\.com|youtu|ieee|creativecommons|vimeo|bit\.ly|zenodo|springer|sciencedirect|sagepub', re.I)


def links(r):
    txt = r['c'] + ' ' + r['s']
    pj = project(txt) or next((u.rstrip('.') for u in LINK.findall(txt) if not NOPE.search(u)), '')
    return github(txt), pj if len(pj) < 140 else ''


def h(title):
    return hashlib.md5(key(title).encode()).hexdigest()[:12]


def to_row(r):
    g, pj = links(r)
    x = re.sub(r'v\d+$', '', r['id'])
    doi = r['doi'].split()[0] if r['doi'] else ''
    return dict(t=clean(r['t']), a=authors(r['a']), l=('https://doi.org/' + doi) if doi else 'https://arxiv.org/abs/' + x,
                x=x, g=g, j=pj, d=topics(r['t'], r['s']), u=1)


def take(rows, found, month=None):
    """登记 arXiv 记录：写入链接缓存并收集录用论文。"""
    lines = []
    for r in rows:
        g, pj = links(r)
        x = re.sub(r'v\d+$', '', r['id'])
        lines.append('\t'.join((h(r['t']), x, g, pj)))
        v = venue_of(r)
        if not v:
            continue
        # 会议只收已到年份的届次（录用通知之前的“录用”备注不可信）；期刊提前标注明年卷期的归入今年
        name, y = v[0], v[1] if v[0] in CONFS else min(v[1], NOW.year)
        if FIRST <= y <= NOW.year:
            found.setdefault((name, y), []).append(to_row(r))
    if month and lines:
        os.makedirs(path('cache/arxiv'), exist_ok=True)
        with open(path(f'cache/arxiv/{month}.tsv'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(sorted(set(lines))) + '\n')


def cache():
    idx = {}
    for p in sorted(glob.glob(path('cache/arxiv/*.tsv'))):
        with open(p, encoding='utf-8') as f:
            for ln in f:
                c = ln.rstrip('\n').split('\t')
                idx[c[0]] = c[1:]
    return idx


# ---------- 主流程 ----------
def step(name, fn):
    try:
        n = fn()
        print(f'{name}: {n}', flush=True)
    except Exception as e:
        print(f'{name}: 失败，保留旧数据 ({type(e).__name__}: {e})', file=sys.stderr, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--full', action='store_true', help='重新拉取 2022 年以来的全部列表')
    ap.add_argument('--seed', help='本地 arXiv jsonl 目录（仅初始化用）')
    ap.add_argument('--only', help='逗号分隔：paperlists,crossref,arxiv')
    a = ap.parse_args()
    use = set((a.only or 'paperlists,crossref,arxiv').split(','))
    journals = [j for g in load('data/journals.json') for j in g['journals']]
    years = range(FIRST, NOW.year + 1)
    done = load('cache/sources.json') or {}     # 哪些届次/期刊已有正式列表
    if done.get('_v') != 2:     # 第 1 版分页有误，作废其 Crossref 结果并重新全量拉取
        done = {k: v for k, v in done.items() if v == 'paperlists'}
        done['_v'] = 2

    if 'paperlists' in use:
        for v in CONFS:
            for y in years:
                if done.get(f'{v}/{y}') == 'paperlists' and not a.full:
                    continue
                def f(v=v, y=y):
                    try:
                        new = paperlists(v, y)
                    except Exception as e:
                        if getattr(e, 'code', None) == 404:
                            return '暂无'
                        raise
                    if len(new) < 30:
                        return '暂无'
                    write(v, y, merge(read(v, y), new, True))
                    done[f'{v}/{y}'] = 'paperlists'
                    return len(new)
                step(f'paperlists {v} {y}', f)

    if 'crossref' in use:
        for v, t in TITLES.items():
            for y in years:
                if done.get(f'{v}/{y}') == 'paperlists' or (done.get(f'{v}/{y}') and y < NOW.year - 1 and not a.full):
                    continue
                def f(v=v, y=y, t=t):
                    new = [r for _, r in crossref('container-title:' + t.format(y=y))]
                    if len(new) < 100:
                        return '暂无'
                    write(v, y, merge(read(v, y), new, True))
                    done[f'{v}/{y}'] = 'crossref'
                    return len(new)
                step(f'crossref {v} {y}', f)
        for j in journals:
            v = j['id']
            since = FIRST if (a.full or not done.get(v)) else NOW.year - 1
            def f(v=v, j=j, since=since):
                by = {}
                for y, r in crossref(f"issn:{j['issn']},type:journal-article,from-pub-date:{since}"):
                    by.setdefault(min(y, NOW.year), []).append(r)      # 提前标注到明年卷期的，归入今年
                if not by:
                    return '暂无'
                for y, rows in by.items():
                    if y >= since:
                        write(v, y, merge(read(v, y), rows, True))
                done[v] = 'crossref'
                return sum(map(len, by.values()))
            step(f'crossref {v}', f)

    found = {}
    if a.seed:
        for p in sorted(glob.glob(a.seed + '/*.jsonl')):
            take([json.loads(x) for x in open(p, encoding='utf-8') if x.strip()], found, os.path.basename(p)[:6])
    elif 'arxiv' in use:
        d = NOW.replace(day=1)
        for d in ((d - dt.timedelta(days=1)).replace(day=1), d):
            m, end = d.strftime('%Y%m'), calendar.monthrange(d.year, d.month)[1]
            step(f'arxiv {m}', lambda: take(arxiv(f'cat:cs.RO AND submittedDate:[{m}010000 TO {m}{end}2359]'), found, m) or 'ok')
        for v, n in (('icra', 'ICRA'), ('iros', 'IROS'), ('rss', 'RSS'), ('corl', 'CoRL')):
            for y in (NOW.year - 1, NOW.year):
                step(f'arxiv {n} {y}', lambda: take(arxiv(f'cat:cs.RO AND co:"{n} {y}"'), found) or 'ok')
    for (v, y), rows in found.items():
        write(v, y, merge(read(v, y), rows, False))

    # 用 arXiv 缓存补齐 PDF / 代码链接，并生成目录
    idx, index = cache(), {}
    for p in sorted(glob.glob(path('data/papers/*/*.json'))):
        v, y = p.split(os.sep)[-2], int(p.split(os.sep)[-1][:4])
        rows = json.load(open(p, encoding='utf-8'))
        for r in rows:
            c = idx.get(h(r['t'])) if len(key(r['t'])) > 18 else None
            if c:
                r['x'] = r.get('x') or c[0]
                r['g'] = r.get('g') or c[1]
                r['j'] = r.get('j') or c[2]
        rows = write(v, y, rows)
        index.setdefault(v, []).append({'y': y, 'n': len(rows), 'pdf': sum(1 for r in rows if r.get('p') or r.get('x')),
                                        'code': sum(1 for r in rows if r.get('g')),
                                        'src': done.get(f'{v}/{y}') or done.get(v) or 'arxiv'})
    save('cache/sources.json', done)
    old = load('data/papers/index.json') or {}
    if old.get('venues') != index:
        save('data/papers/index.json', {'updated': NOW.isoformat(), 'topics': [[i, n] for i, n, _ in TOPICS], 'venues': index})
    print('论文', sum(e['n'] for v in index.values() for e in v), 'PDF', sum(e['pdf'] for v in index.values() for e in v),
          '代码', sum(e['code'] for v in index.values() for e in v))


if __name__ == '__main__':
    main()

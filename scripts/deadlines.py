"""生成 data/conferences.json 与 deadlines.ics。

ICRA、IROS、RSS、CoRL 与 AI 会议取自 ccfddl/ccf-deadlines（MIT），其余会议在 config/conferences.json 手工维护。
config 里的 overrides 优先于 ccfddl。
"""
import datetime as dt, re, sys
import yaml
from common import fetch, load, save, path

RAW = 'https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/'
FIRST = 2022
MON = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}


def offset(tz):
    if tz in ('AoE', 'aoe'):
        return -12
    m = re.fullmatch(r'UTC([+-]\d+)?', tz or '')
    return int(m.group(1) or 0) if m else None


def span(text, year):
    """'May 30 - June 1, 2023' -> ('2023-05-30','2023-06-01')"""
    hits = re.findall(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:\s*-\s*(\d{1,2})(?!\d))?', text or '', re.I)
    if not hits:
        return None, None
    d = []
    for mo, a, b in hits:
        for x in (a, b):
            if x:
                d.append(dt.date(year, MON[mo.lower()], int(x)))
    return min(d).isoformat(), max(d).isoformat()


def stamp(s, tz):
    """本地截止时间 -> {local, utc}；没有具体时刻的只给日期。"""
    if not s or s == 'TBD':
        return None
    off = offset(tz)
    if len(s) == 10 or off is None:
        return {'date': s[:10]}
    t = dt.datetime.strptime(s, '%Y-%m-%d %H:%M:%S')
    return {'date': s[:10], 'time': s[11:16], 'utc': (t - dt.timedelta(hours=off)).strftime('%Y-%m-%dT%H:%M:%SZ')}


def edition(e, rate=None):
    tz = e.get('tz')
    a, b = span(e.get('dates'), e['year'])
    out = {'year': e['year'], 'link': e['link'], 'place': ', '.join(w.title() if w.isupper() and len(w) > 4 else w for w in e['place'].split(', ')), 'dates': e.get('dates'), 'start': a, 'end': b}
    if tz:
        out['tz'] = tz
    for k in ('abstract', 'deadline', 'rebuttal', 'decision', 'final'):
        v = stamp(e.get(k), tz)
        if v:
            out[k] = v
    if e.get('note'):
        out['note'] = e['note']
    if rate:
        out['rate'] = rate
    return out


def pick(timeline):
    for want in ('Conference papers', 'Regular'):
        for t in timeline:
            if want in (t.get('comment') or ''):
                return t
    return timeline[0]


def from_ccfddl(c):
    y = yaml.safe_load(fetch(RAW + f"conference/{c['ccfddl']}.yml"))[0]
    rates = {}
    try:
        for r in yaml.safe_load(fetch(RAW + f"accept_rates/{c['ccfddl']}.yml"))[0]['accept_rates']:
            if r.get('submitted') and r.get('accepted'):
                rates[r['year']] = [r['accepted'], r['submitted']]
    except Exception as ex:
        print('  录用率缺失', c['id'], ex)
    out = []
    for e in y['confs']:
        if e['year'] < FIRST:
            continue
        t = pick(e['timeline'])
        d = dict(year=e['year'], link=e['link'], place=e['place'], dates=str(e['date']), tz=str(e['timezone']),
                 abstract=t.get('abstract_deadline'), deadline=t.get('deadline'),
                 rebuttal=t.get('rebuttal_deadline'), decision=t.get('decision_deadline'))
        d.update(c['overrides'].get(str(e['year']), {}))
        out.append(edition(d, rates.get(e['year'])))
    return out


def ics(confs):
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//anyanet.top//deadlines//CN', 'X-WR-CALNAME:机器人会议截稿', 'CALSCALE:GREGORIAN']
    label = {'abstract': '摘要截止', 'deadline': '论文截稿', 'decision': '录用通知', 'final': '终稿截止'}
    esc = lambda s: s.replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;')
    today = dt.date.today().isoformat()
    for c in confs:
        for e in c['editions']:
            for k, n in label.items():
                v = e.get(k)
                if not v or v['date'] < today:
                    continue
                L += ['BEGIN:VEVENT', f"UID:{c['id']}-{e['year']}-{k}@anyanet.top", f'DTSTAMP:{now}']
                if 'utc' in v:
                    L.append('DTSTART:' + re.sub(r'[-:]', '', v['utc']))
                else:
                    L.append('DTSTART;VALUE=DATE:' + v['date'].replace('-', ''))
                L += [f"SUMMARY:{esc(c['abbr'] + ' ' + str(e['year']) + ' ' + n)}", f"URL:{e['link']}", 'END:VEVENT']
            if e.get('start') and e['start'] >= today:
                end = (dt.date.fromisoformat(e['end']) + dt.timedelta(days=1)).strftime('%Y%m%d')
                L += ['BEGIN:VEVENT', f"UID:{c['id']}-{e['year']}-conf@anyanet.top", f'DTSTAMP:{now}',
                      'DTSTART;VALUE=DATE:' + e['start'].replace('-', ''), 'DTEND;VALUE=DATE:' + end,
                      f"SUMMARY:{esc(c['abbr'] + ' ' + str(e['year']) + ' 会议')}", f"LOCATION:{esc(e['place'])}", f"URL:{e['link']}", 'END:VEVENT']
    L.append('END:VCALENDAR')
    with open(path('deadlines.ics'), 'w', encoding='utf-8', newline='') as f:
        f.write('\r\n'.join(L) + '\r\n')


def main():
    old = {c['id']: c for c in (load('data/conferences.json') or {}).get('conferences', [])}
    out = []
    for c in load('config/conferences.json'):
        try:
            eds = from_ccfddl(c) if 'ccfddl' in c else [edition(e) for e in c['editions']]
        except Exception as ex:
            print('保留旧数据', c['id'], ex, file=sys.stderr)
            if c['id'] not in old:
                raise
            eds = old[c['id']]['editions']
        r = {k: c[k] for k in ('id', 'abbr', 'name', 'tier', 'field')}
        if c.get('every'):
            r['every'] = c['every']
        r['editions'] = sorted(eds, key=lambda e: e['year'])
        out.append(r)
    prev = load('data/conferences.json') or {}
    if prev.get('conferences') != out:
        save('data/conferences.json', {'updated': dt.date.today().isoformat(), 'conferences': out})
    ics(out)
    print('会议', len(out), '届次', sum(len(c['editions']) for c in out))


if __name__ == '__main__':
    main()

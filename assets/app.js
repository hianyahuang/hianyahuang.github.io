{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url = u => /^https?:\/\//i.test(u || '') ? esc(u) : '';
const a = (u, t) => url(u) ? `<a href="${url(u)}" target="_blank" rel="noopener">${t}</a>` : '';
const DAY = 864e5;
const day = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
const md = d => `${d.getMonth() + 1}月${d.getDate()}日`;
const ymd = d => `${d.getFullYear()}年${md(d)}`;
const get = async p => { const r = await fetch(p); if (!r.ok) throw new Error(p + ' ' + r.status); return r.json(); };

const TIERS = [['core', '四大顶会'], ['robotics', '机器人会议'], ['related', 'AI 与视觉']];
let C = [], J = [], IX = {venues: {}, topics: []};

/* ---------- 会议日期 ---------- */
// 截止时刻：有时区用 UTC，没有则按当天结束计
const at = v => v.utc ? new Date(v.utc) : new Date(day(v.date).getTime() + DAY - 1000);
const left = v => Math.ceil((at(v) - Date.now()) / DAY);
const range = e => {
  if (!e.start) return '';
  const s = day(e.start), t = day(e.end);
  return s.getMonth() === t.getMonth() ? `${md(s)}–${t.getDate()}日` : `${md(s)}–${md(t)}`;
};
const third = d => `${d.getMonth() + 1}月${d.getDate() <= 10 ? '上旬' : d.getDate() <= 20 ? '中旬' : '下旬'}`;

function next(c) {
  const eds = c.editions.filter(e => e.deadline);
  const open = eds.find(e => at(e.deadline) > Date.now());
  const last = eds[eds.length - 1];
  const cur = eds.find(e => at(e.deadline) <= Date.now() && e.end && day(e.end).getTime() + DAY > Date.now());
  if (open) return {c, e: open, when: at(open.deadline), cur};
  const step = c.every || 1;
  let d = day(last.deadline.date), y = last.year;
  while (d < Date.now()) { d = new Date(d.getFullYear() + step, d.getMonth(), d.getDate()); y += step; }
  return {c, est: true, year: y, when: d, last, cur};
}

function hero() {
  const n = C.filter(c => c.tier === 'core').map(next).filter(x => !x.est).sort((p, q) => p.when - q.when)[0];
  if (!n) { $('#hero').innerHTML = '<p class="kicker">四大顶会</p><h1>下一届日期尚未公布</h1>'; return; }
  const {c, e} = n, v = e.deadline;
  const local = v.utc ? at(v).toLocaleString('zh-CN', {month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false}) : '';
  $('#hero').innerHTML = `<p class="kicker">下一场顶会截稿</p><h1>${esc(c.abbr)} ${e.year}</h1>
    <p class="big">${left(v)}<small>天</small></p>
    <p class="when">${ymd(day(v.date))}${v.time ? ` ${v.time}（${esc(e.tz)}）` : ''}截稿</p>
    <p class="fine">${local ? `你的本地时间 ${esc(local)}。` : ''}会议 ${range(e)}，${esc(e.place)}</p>
    ${e.note ? `<p class="fine">${esc(e.note)}</p>` : ''}
    <div class="act">${a(e.link, '会议官网')}<a href="#timeline">历年时间线</a></div>`;
}

function seg(el, key, cb, all) {
  const opts = all ? [['all', '全部'], ...TIERS] : TIERS;
  let cur = opts[0][0];
  const draw = () => { el.innerHTML = opts.map(([i, n]) => `<button type="button" data-k="${i}" aria-pressed="${i === cur}">${n}</button>`).join(''); };
  el.addEventListener('click', ev => { const b = ev.target.closest('button'); if (b) { cur = b.dataset.k; draw(); cb(cur); } });
  draw(); cb(cur);
}

function list(k) {
  $('#list').innerHTML = C.filter(c => k === 'all' || c.tier === k).map(next).sort((p, q) => p.when - q.when).map(n => {
    const {c, e} = n, days = Math.ceil((n.when - Date.now()) / DAY);
    const now = n.cur ? `<p class="mute">${n.cur.year} 届已截稿${n.cur.decision && at(n.cur.decision) > Date.now() ? `，${md(day(n.cur.decision.date))}通知` : ''}${n.cur.final && at(n.cur.final) > Date.now() ? `，受邀者 ${md(day(n.cur.final.date))}前交全文` : ''}，${range(n.cur)}开会</p>` : '';
    if (n.est) return `<div class="row est"><div><h3>${esc(c.abbr)} ${n.year}</h3><p class="mute">${esc(c.field)}</p></div>
      <div><p class="due">预计 ${n.when.getFullYear()}年${third(n.when)}</p>${now}</div><div class="left">待公布</div></div>`;
    const ab = e.abstract ? `<p class="mute">摘要 ${md(day(e.abstract.date))}${at(e.abstract) < Date.now() ? '（已过）' : ''}</p>` : '';
    return `<div class="row"><div><h3>${a(e.link, esc(c.abbr) + ' ' + e.year)}</h3><p class="mute">${esc(c.field)}</p></div>
      <div><p class="due">${ymd(day(e.deadline.date))}${e.deadline.time ? ` ${e.deadline.time} ${esc(e.tz)}` : ''}</p>${ab}
      <p class="mute">${range(e)}，${esc(e.place)}</p>${e.note ? `<p class="mute">${esc(e.note)}</p>` : ''}${now}</div>
      <div class="left">${days} 天</div></div>`;
  }).join('');
}

/* ---------- 五年时间线 ---------- */
// 每届以“会议前一年 1 月 1 日”为零点，换算成月数，历届即可对齐
const off = (s, y) => { const d = day(s); return (d.getFullYear() - y + 1) * 12 + d.getMonth() + (d.getDate() - 1) / 31; };

function timeline(k) {
  $('#time').innerHTML = C.filter(c => c.tier === k).map(c => {
    const eds = c.editions.filter(e => e.deadline && e.start).slice(-6);
    const xs = eds.flatMap(e => [off(e.deadline.date, e.year), off(e.end, e.year)]);
    const lo = Math.floor(Math.min(...xs)) - 1, hi = Math.ceil(Math.max(...xs)) + 1, X = v => (v - lo) / (hi - lo) * 100;
    // 截稿日在一年中的漂移范围
    const ds = eds.map(e => ({e, v: off(e.deadline.date, e.year)})).sort((p, q) => p.v - q.v);
    const f = md(day(ds[0].e.deadline.date)), t = md(day(ds[ds.length - 1].e.deadline.date));
    const gap = Math.round(eds.reduce((s, e) => s + (day(e.start) - day(e.deadline.date)) / DAY / 30.4, 0) / eds.length);
    const side = p => p < 9 ? 's' : p > 91 ? 'e' : '';
    const rows = eds.slice().reverse().map(e => {
      const p = X(off(e.deadline.date, e.year)), s = X(off(e.start, e.year)), z = X(off(e.end, e.year) + 1 / 31);
      const m = [esc(e.place.replace(/\s*\((Hybrid|Virtual)\)/, '')), e.rate ? `录用 ${(e.rate[0] / e.rate[1] * 100).toFixed(1)}%（${e.rate[0]}/${e.rate[1]}）` : ''].filter(Boolean).join('<br>');
      return `<div class="y">${a(e.link, e.year)}</div><div class="tk"><i style="left:${p}%;width:${s - p}%"></i><b style="left:${p}%"></b><u style="left:${s}%;width:${z - s}%"></u>
        <span class="${side(p)}" style="left:${p}%">${md(day(e.deadline.date))}</span><span class="${side(s)}" style="left:${s}%">${range(e)}</span></div><div class="m">${m}</div>`;
    }).join('');
    const step = hi - lo > 13 ? 3 : 2;
    let ax = '';
    for (let i = Math.ceil(lo / step) * step; i < hi; i += step) ax += `<span style="left:${X(i)}%">${i % 12 + 1}月</span>`;
    const lib = IX.venues[c.id] ? ` <a href="#papers-${c.id}">浏览论文</a>` : '';
    const notes = eds.filter(e => e.note).map(e => `${e.year}：${esc(e.note)}`).join('；');
    return `<section class="conf"><h2>${esc(c.abbr)}<small>${esc(c.name)}</small></h2>
      <p class="mute">近 ${eds.length} 届截稿在 ${f === t ? f : `${f}至${t}`}之间，截稿到开会平均约 ${gap} 个月。${lib}</p>
      <div class="chart tl">${rows}<div></div><div class="ax">${ax}</div><div class="m"></div></div>
      ${notes ? `<p class="fine" style="margin-bottom:24px">${notes}。</p>` : ''}</section>`;
  }).join('');
}

/* ---------- 期刊 ---------- */
const total = v => (IX.venues[v] || []).reduce((s, e) => s + e.n, 0);
function journals() {
  $('#journals').innerHTML = J.map(g => `<section class="grp"><h2>${esc(g.field)}</h2>${g.journals.map(j => {
    const n = total(j.id);
    return `<div class="jr"><h3>${esc(j.abbr)}</h3><div><p>${j.name === j.abbr ? '' : esc(j.name) + '，'}${esc(j.publisher)}</p><p class="mute">${esc(j.scope)}</p></div>
      <div class="go">${a(j.link, '官网')}${n ? `<a href="#papers-${esc(j.id)}">论文 ${n}</a>` : ''}</div></div>`;
  }).join('')}</section>`).join('');
  $('#jtopics').innerHTML = IX.topics.map(([i, n]) => `<a href="#papers-journals-all-${esc(i)}">${esc(n)}</a>`).join('');
}

/* ---------- 论文 ---------- */
const files = {};   // 已下载的 venue/year
const S = {venue: 'confs', year: '', topic: '', link: '', q: '', n: 40};
let hits = [], run = 0;
const names = () => Object.fromEntries([...C.map(c => [c.id, c.abbr]), ...J.flatMap(g => g.journals.map(j => [j.id, j.abbr]))]);
const members = v => {
  const js = J.flatMap(g => g.journals.map(j => j.id)), all = Object.keys(IX.venues);
  return v === 'confs' ? all.filter(x => !js.includes(x)) : v === 'journals' ? all.filter(x => js.includes(x)) : [v];
};
const yearsOf = v => [...new Set(members(v).flatMap(m => (IX.venues[m] || []).map(e => e.y)))].sort((p, q) => q - p);

function selects() {
  const N = names(), opt = (v, t, c) => `<option value="${esc(v)}"${v == c ? ' selected' : ''}>${esc(t)}</option>`;
  const has = v => IX.venues[v];
  $('#f-venue').innerHTML = opt('confs', '全部会议', S.venue) + members('confs').map(v => opt(v, N[v] || v, S.venue)).join('') +
    opt('journals', '全部期刊', S.venue) + J.map(g => g.journals.some(j => has(j.id)) ? `<optgroup label="${esc(g.field)}">${g.journals.filter(j => has(j.id)).map(j => opt(j.id, j.abbr, S.venue)).join('')}</optgroup>` : '').join('');
  const ys = yearsOf(S.venue);
  if (S.year !== 'all' && !ys.includes(+S.year)) S.year = String(ys[0] ?? 'all');
  $('#f-year').innerHTML = ys.map(y => opt(y, y + ' 年', S.year)).join('') + opt('all', '全部年份', S.year);
  $('#f-topic').innerHTML = opt('', '全部方向', S.topic) + IX.topics.map(([i, n]) => opt(i, n, S.topic)).join('');
  $('#f-link').value = S.link;
}

async function papers() {
  const id = ++run;
  selects();
  const want = members(S.venue).flatMap(v => (IX.venues[v] || []).filter(e => S.year === 'all' || e.y == S.year).map(e => `${v}/${e.y}`));
  const miss = want.filter(k => !files[k]);
  let done = 0;
  if (miss.length) $('#count').textContent = `正在载入 0 / ${miss.length}`;
  const bad = [];
  await Promise.all(miss.map(async k => {
    try {
      const [v, y] = k.split('/');
      const rows = await get(`data/papers/${k}.json`);
      rows.forEach(r => { r.v = v; r.y = +y; r.s = (r.t + ' ' + r.a).toLowerCase(); });
      files[k] = rows;
    } catch { bad.push(k); }
    if (id === run) $('#count').textContent = `正在载入 ${++done} / ${miss.length}`;
  }));
  if (id !== run) return;
  const words = S.q.toLowerCase().split(/\s+/).filter(Boolean);
  hits = want.flatMap(k => files[k] || []).filter(r => (!S.topic || (r.d || []).includes(S.topic)) &&
    (S.link !== 'code' || r.g) && (S.link !== 'pdf' || r.p || r.x) && words.every(w => r.s.includes(w)));
  // 新年份在前；同年内有代码、有 PDF 的在前
  const w = r => (r.o ? 4 : 0) + (r.g ? 2 : 0) + (r.p || r.x ? 1 : 0);
  hits.sort((p, q) => q.y - p.y || w(q) - w(p));
  const part = want.some(k => { const [v, y] = k.split('/'); return IX.venues[v].find(e => e.y == y).src === 'arxiv'; });
  $('#count').textContent = `${hits.length.toLocaleString('zh-CN')} 篇` + (part ? '。其中部分年份的正式论文集尚未收录，暂列作者在 arXiv 注明已录用的论文' : '') + (bad.length ? `。${bad.length} 个文件载入失败，请刷新重试` : '');
  S.n = 40; draw();
}

function draw() {
  const N = names(), T = Object.fromEntries(IX.topics);
  $('#papers').innerHTML = hits.slice(0, S.n).map(r => {
    const abs = r.x ? 'https://arxiv.org/abs/' + r.x : '', pdf = r.p || (r.x ? 'https://arxiv.org/pdf/' + r.x : ''), main = r.l || abs;
    const ln = [main && main !== abs ? a(main, '论文页') : '', a(pdf, 'PDF'), r.g ? a('https://github.com/' + r.g, 'GitHub') : '', a(r.j, '项目主页'), a(abs, 'arXiv'),
      pdf ? '' : a('https://scholar.google.com/scholar?q=' + encodeURIComponent('"' + r.t + '"'), '查找 PDF')].filter(Boolean).join('');
    return `<article class="pp"><h3>${a(main || pdf, esc(r.t)) || esc(r.t)}</h3><p>${esc(r.a)}</p>
      <p>${esc(N[r.v] || r.v)} ${r.y}${r.o ? '，口头报告' : ''}${(r.d || []).length ? '，' + r.d.map(d => esc(T[d] || d)).join('、') : ''}</p><div class="ln">${ln}</div></article>`;
  }).join('') || '<p class="empty">没有符合条件的论文。可以换一个年份，或减少筛选条件。</p>';
  $('#more').hidden = hits.length <= S.n;
}

const setHash = () => {
  const h = '#papers-' + [S.venue, S.year, S.topic].filter(Boolean).join('-');
  if (location.hash !== h) history.replaceState(null, '', h);
};
for (const [id, k] of [['venue', 'venue'], ['year', 'year'], ['topic', 'topic'], ['link', 'link']])
  $('#f-' + id).addEventListener('change', e => { S[k] = e.target.value; papers(); setHash(); });
let timer;
$('#q').addEventListener('input', e => { clearTimeout(timer); timer = setTimeout(() => { S.q = e.target.value; papers(); }, 180); });
$('#filters').addEventListener('submit', e => e.preventDefault());
$('#more').addEventListener('click', () => { S.n += 40; draw(); });

/* ---------- 路由与启动 ---------- */
function route() {
  const [v, ...rest] = (location.hash.slice(1) || 'deadlines').split('-');
  const view = ['deadlines', 'timeline', 'journals', 'papers'].includes(v) ? v : 'deadlines';
  document.querySelectorAll('.view').forEach(s => { s.hidden = s.id !== 'v-' + view; });
  document.querySelectorAll('.tabs a').forEach(t => t.getAttribute('href') === '#' + view ? t.setAttribute('aria-current', 'page') : t.removeAttribute('aria-current'));
  if (view === 'papers') {
    if (rest[0] && (IX.venues[rest[0]] || ['confs', 'journals'].includes(rest[0]))) { S.venue = rest[0]; S.year = rest[1] || ''; S.topic = rest[2] || ''; }
    papers();
  }
  scrollTo(0, 0);
}

(async () => {
  try {
    const [c, j, ix] = await Promise.all([get('data/conferences.json'), get('data/journals.json'), get('data/papers/index.json')]);
    C = c.conferences; J = j; IX = ix;
    const n = Object.keys(IX.venues).reduce((s, v) => s + total(v), 0), code = Object.values(IX.venues).flat().reduce((s, e) => s + e.code, 0);
    $('#p-sum').textContent = `收录 ${n.toLocaleString('zh-CN')} 篇，其中 ${code.toLocaleString('zh-CN')} 篇附 GitHub 代码。`;
    $('#stamp').textContent = `会议日期更新于 ${c.updated}，论文更新于 ${ix.updated}。`;
    hero(); seg($('#seg-list'), 'list', list, true); seg($('#seg-time'), 'time', timeline); journals();
    addEventListener('hashchange', route); route();
  } catch (e) {
    $('#hero').innerHTML = '<p class="kicker">载入失败</p><h1>请刷新页面重试</h1>';
    console.error(e);
  }
})();
}

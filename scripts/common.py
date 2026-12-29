"""公共工具：下载、标题归一化、主题分类、代码链接提取。"""
import json, os, re, time, unicodedata, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {'User-Agent': 'anyanet.top paper index (https://anyanet.top)'}


def path(*p):
    return os.path.join(ROOT, *p)


def fetch(url, tries=4, wait=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:
            if getattr(e, 'code', None) == 404:
                raise
            if k == tries - 1:
                raise
            time.sleep(wait * (k + 1))


def load(p, default=None):
    try:
        with open(path(p), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_rows(p, rows):
    """每行一条记录，便于 git 做增量。"""
    os.makedirs(os.path.dirname(path(p)), exist_ok=True)
    body = ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows)
    with open(path(p), 'w', encoding='utf-8') as f:
        f.write('[\n' + body + '\n]\n')


def save(p, obj):
    with open(path(p), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def clean(s):
    s = re.sub(r'<[^>]+>', '', s or '')
    for a, b in (('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'), ('&#x2013;', '–'), ('&quot;', '"')):
        s = s.replace(a, b)
    return re.sub(r'\s+', ' ', s).strip()


def key(title):
    """用于跨数据源匹配的标题键。"""
    t = unicodedata.normalize('NFKD', clean(title)).lower()
    t = re.sub(r'\$|\\[a-z]+', '', t)
    return re.sub(r'[^a-z0-9]+', '', t)


BAD_OWNERS = {'features', 'topics', 'orgs', 'about', 'sponsors', 'login', 'marketplace'}


def github(text):
    """取文本中第一个完整的 GitHub 仓库地址，返回 owner/repo。"""
    for m in re.finditer(r'github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+)', text or ''):
        o, r = m.group(1), re.sub(r'(\.git)?[.\-_]*$', '', m.group(2))
        if o.lower() not in BAD_OWNERS and r:
            return f'{o}/{r}'
    return ''


def project(text):
    """项目主页：github.io、Google Sites 等。"""
    m = re.search(r'https?://(?:[A-Za-z0-9-]+\.github\.io|sites\.google\.com/(?:view|[a-z.]+/)[A-Za-z0-9._-]*|[A-Za-z0-9-]+\.(?:cs|ri|csail)\.[a-z]+\.edu)(?:/[A-Za-z0-9._~/-]*)?', text or '')
    return m.group(0).rstrip('.,;)') if m else ''


# 顺序即优先级；一篇论文最多取 3 个主题
TOPICS = [
    ('humanoid', '人形与足式', r'humanoid|legged|quadruped|biped|locomotion|\bgait|walking robot|parkour'),
    ('manip', '操作与抓取', r'manipulat|grasp|dexter|bimanual|gripper|pick[- ]and[- ]place|in-hand|pushing|insertion|assembly|deformable object|cloth'),
    ('learning', '机器人学习', r'reinforcement learning|imitation|diffusion polic|vision-language-action|\bvla\b|foundation model|\bpolic(?:y|ies)\b|sim-?to-?real|sim2real|demonstration|world model|offline rl|language model|\bllms?\b|robot learning|behaviou?r cloning'),
    ('slam', '定位与建图', r'\bslam\b|odometry|locali[sz]ation|\bmapping\b|place recognition|pose graph|loop closure|bundle adjustment|calibration|state estimation|gaussian splatting|lidar-inertial|visual-inertial'),
    ('nav', '导航与规划', r'navigat|motion planning|path planning|trajectory (?:planning|optimi[sz]ation|generation)|exploration|obstacle avoidance|collision avoidance|\brrt|planner|task and motion|traversab'),
    ('percep', '感知与视觉', r'object detection|segmentation|point cloud|pose estimation|depth estimation|tracking|perception|scene (?:graph|understanding|flow|completion)|\blidar\b|event camera|optical flow|3d reconstruction|occupancy'),
    ('drive', '自动驾驶', r'autonomous driving|self-driving|autonomous vehicle|automated vehicle|trajectory prediction|\bdriving\b|motion forecasting|autonomous racing|intelligent vehicle|vehicles?\b.*\b(?:lane|traffic|road)'),
    ('aerial', '空中机器人', r'quadrotor|\buavs?\b|\bdrones?\b|aerial|multirotor|unmanned aer|flapping|micro air'),
    ('control', '控制与动力学', r'model predictive|\bmpc\b|\bcontrol(?:ler|lers)?\b|impedance|admittance|dynamics|stability|control barrier|whole-body|inverse kinematics|kinematic'),
    ('hri', '人机交互', r'human-robot|human robot|\bhri\b|teleoperat|shared autonomy|social robot|human intent|collaborative robot|cobot|human-in-the-loop|gesture|children|older adults|\btrust\b'),
    ('soft', '软体与仿生', r'\bsoft (?:robot|actuator|gripper|finger|sensor|continuum|pneumatic)|soft robotic|continuum|bio-?inspired|biomimetic|pneumatic|origami|artificial muscle|tendon-driven|fish|insect'),
    ('medical', '医疗与康复', r'surg|medical|exoskeleton|rehabilit|prosthe|endoscop|catheter|ultrasound|needle|orthosis|capsule robot|clinical|patient'),
    ('tactile', '触觉与传感', r'tactile|haptic|force sens|\btouch\b|proprioceptive sens|e-skin|electronic skin|contact-rich'),
    ('multi', '多机器人', r'multi-robot|multi robot|multi-agent|swarm|\bfleet|formation control|cooperative robots|decentrali[sz]ed'),
    ('field', '水下与野外', r'underwater|marine|\bauv\b|agricultur|harvest|orchard|forest|planetary|space robot|subterranean|off-road|mining|construction|crop|field robot'),
    ('mech', '机构与驱动', r'actuator|mechanism design|parallel (?:robot|mechanism|manipulator)|modular robot|cable-driven|exosuit|variable stiffness|micro-?robot|magnetic|mechatronic|reconfigurable'),
]
_T = [(i, re.compile(r, re.I)) for i, _, r in TOPICS]


def topics(title, extra=''):
    hit = [i for i, r in _T if r.search(title)]
    if len(hit) < 3 and extra:
        hit += [i for i, r in _T if i not in hit and (r.search(extra) if len(extra) < 300 else len(r.findall(extra)) >= 2)]
    return hit[:3]


def authors(names):
    out = []
    for n in names:
        n = clean(n)
        if n and n not in out:
            out.append(n)
    return ', '.join(out[:6]) + (' 等' if len(out) > 6 else '')

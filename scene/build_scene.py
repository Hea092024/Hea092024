#!/usr/bin/env python3
"""No Small Scene: the living GitHub profile scene.

Builds one animated SVG from pre-rendered pixel pieces (assets/*.json) and live data:
  - GitHub contribution calendar (streak, the last 14 days = the game's rooftops)
  - Bergen weather (MET Norway Locationforecast) and Bergen local time / sun height
Standard library only. usage: python3 build_scene.py out.svg
env: STATS_TOKEN (GitHub token that can read the user's contribution calendar), GITHUB_USER
"""
import os, sys, json, math, random, datetime, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
A_DIR = os.path.join(HERE, 'assets')
USER = os.environ.get('GITHUB_USER', 'Hea092024')
TOKEN = os.environ.get('STATS_TOKEN', '')
LAT, LON, TZ = 60.39, 5.32, ZoneInfo('Europe/Oslo')
UA = f'nosmallscene-profile/1.0 (+https://github.com/{USER})'
FPS, NF1, NF2 = 12, 330 * 12, 60 * 12
C = json.load(open(os.path.join(A_DIR, 'common.json')))
CX, CY, CW, CH = C['crop']; PXW, PXH = C['px']; SC = PXW / CW
FONT, MONO = C['font'], C['mono']

# ---------------------------------------------------------------- live data
def http_json(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=dict({'User-Agent': UA}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def github_days_public(today):
    """No token: read the public contribution calendar (same numbers the profile page shows)."""
    import re
    req = urllib.request.Request(f'https://github.com/users/{USER}/contributions', headers={'User-Agent': UA, 'X-Requested-With': 'XMLHttpRequest'})
    h = urllib.request.urlopen(req, timeout=30).read().decode()
    tips = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', h))
    days = []
    for tag in re.findall(r'<td[^>]*data-date="[^"]+"[^>]*>', h):
        d, i, l = (re.search(p, tag).group(1) for p in (r'data-date="([^"]+)"', r'id="([^"]+)"', r'data-level="(\d)"'))
        m = re.match(r'(\d[\d,]*) contribution', tips.get(i, ''))
        days.append({'date': d, 'count': int(m.group(1).replace(',', '')) if m else 0, 'level': int(l)})
    return days

def github_days(today):
    if not TOKEN:
        days = github_days_public(today)
        return finish_days(days, today)
    q = ('query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays'
         '{date contributionCount contributionLevel}}}}}}')
    d = http_json('https://api.github.com/graphql', json.dumps({'query': q, 'variables': {'u': USER}}).encode(),
                  {'Authorization': f'Bearer {TOKEN}', 'Content-Type': 'application/json'})
    lv = {'NONE': 0, 'FIRST_QUARTILE': 1, 'SECOND_QUARTILE': 2, 'THIRD_QUARTILE': 3, 'FOURTH_QUARTILE': 4}
    days = [{'date': x['date'], 'count': x['contributionCount'], 'level': lv[x['contributionLevel']]}
            for w in d['data']['user']['contributionsCollection']['contributionCalendar']['weeks'] for x in w['contributionDays']]
    return finish_days(days, today)

def finish_days(days, today):
    days = sorted((x for x in days if x['date'] <= today.isoformat()), key=lambda x: x['date'])
    done = [x for x in days if x['date'] < today.isoformat()]
    streak = 0
    for x in reversed(days):                       # today with 0 does not break it yet
        if x['count'] > 0: streak += 1
        elif x['date'] == today.isoformat(): continue
        else: break
    return done[-14:], streak

def bergen_weather(now_utc):
    d = http_json(f'https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={LAT}&lon={LON}')
    ts = d['properties']['timeseries']
    cur = ts[0]
    for t in ts:
        if datetime.datetime.fromisoformat(t['time'].replace('Z', '+00:00')) <= now_utc: cur = t
        else: break
    sym = (cur['data'].get('next_1_hours') or cur['data'].get('next_6_hours') or {}).get('summary', {}).get('symbol_code', 'cloudy')
    return sym.split('_')[0], round(cur['data']['instant']['details']['air_temperature'])

def sun_elevation(now_utc):
    n = now_utc.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1 + (now_utc.hour - 12) / 24)
    decl = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    tst = now_utc.hour * 60 + now_utc.minute + eqt + 4 * LON
    ha = math.radians(tst / 4 - 180)
    lat = math.radians(LAT)
    return math.degrees(math.asin(math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(ha)))

def weather_kind(sym):
    if 'thunder' in sym: return 'storm', 'storm'
    if 'snow' in sym: return 'cloudy', 'snow'
    if 'rain' in sym or 'sleet' in sym or 'drizzle' in sym: return 'rain', 'rain'
    if sym in ('clearsky', 'fair'): return 'clear', 'clear'
    return 'cloudy', 'cloudy'

# ---------------------------------------------------------------- lines
EXCHANGES = {   # (mum, brother): first exchange A, later exchange B
    'night':     [('Bed. Save the city tomorrow.', 'Five more minutes!'), ('That was five.', None)],
    'morning':   [('Did you sleep?', 'My character did.'), ('Morning, love.', 'That feels premature.')],
    'lunch':     [('Soup’s ready.', 'Does it pause?'), ('Come eat while it’s hot.', 'Can you talk to this drone?')],
    'afternoon': [('Been outside today?', 'Three rooftops.'), ('Your shoes are by the door.', 'Stealth build.')],
    'dinner':    [('Dinner. Bring both hands.', 'I need one here.'), ('I’ve set you a place.', 'Can you set a checkpoint?')],
    'evening':   [('Supper’s on the table.', 'I’m on the last roof.'), ('Toast?', 'Yes.')],
}
WEATHER_LINES = {'rain': ('Your window’s leaking.', 'Inside?'), 'storm': ('That one was outside.', 'Good. I was out of excuses.'),
                 'snow': ('It’s snowing.', 'Proper snow?'), 'clear': ('You can see the mountains.', 'From this chair?')}

def bucket(h):
    return ('night' if h >= 22 or h < 5 else 'morning' if h < 11 else 'lunch' if h < 13 else
            'afternoon' if h < 16 else 'dinner' if h < 19 else 'evening')

# ---------------------------------------------------------------- the game level
ROOF_W, GAP, STREET = 120, 46, 236
LEVEL_H = [11, 35, 59, 84, 108]
rx = lambda n: 40 + n * (ROOF_W + GAP)

class Level:
    def __init__(s, days):
        s.days = days
        s.miss = max(range(1, len(days)), key=lambda n: (days[n]['level'], days[n]['count']))
        s.last_x = rx(len(days) - 1) + ROOF_W
    def top(s, n): return STREET - LEVEL_H[s.days[n]['level']]

class TL:
    def __init__(s, n, keys):
        s.n = n
        for a in ('bro', 'mum', 'run', 'drone', 'laser', 'boom'): setattr(s, a, [None] * n)
        s.shake = [(0, 0)] * n
        for a in ('flash', 'gl', 'glowR', 'glowC', 'panel', 'light'): setattr(s, a, [0] * n)
        s.say = {k: [0] * n for k in keys}
    def put(s, arr, f0, vals):
        for k, v in enumerate(vals):
            if 0 <= f0 + k < s.n: arr[f0 + k] = v
    def fill(s, arr, f0, nf, v): s.put(arr, f0, [v] * nf)

def build_timelines(L, lines, night, storm):
    top, MISS = L.top, L.miss
    keys = list(lines)

    def run_on(t, n, xa, xb, f0, nf):
        y = top(n) - 8
        t.put(t.run, f0, [(rx(n) + xa + (xb - xa) * k / max(1, nf - 1), y - 3 * abs(math.sin(k * 1.6)), 0) for k in range(nf)]); return f0 + nf
    def idle(t, n, xr, f0, nf):
        y = top(n) - 8
        t.put(t.run, f0, [(rx(n) + xr, y - (4 if k % 8 < 2 else 0), 0) for k in range(nf)]); return f0 + nf
    def jump(t, n, f0, ok=True):
        x0, y0 = rx(n) + 112, top(n) - 8
        if ok:
            x1, y1 = rx(n + 1) + 16, top(n + 1) - 8
            pk = 40 + max(0, y0 - y1) * 0.6
            t.put(t.run, f0, [(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u - 4 * pk * u * (1 - u), 0) for u in [k / 5 for k in range(1, 7)]]); return f0 + 6
        xe, ye = rx(n + 1) - 6, top(n + 1) + 10
        t.put(t.run, f0, [(x0 + (xe - x0) * u, ye * u + y0 * (1 - u) - 160 * u * (1 - u), 28 * u * u) for u in [k / 5 for k in range(1, 6)]])
        t.put(t.run, f0 + 5, [(xe - 3 * k, ye + 9 * k ** 1.7, 28 + 22 * k) for k in range(1, 6)]); return f0 + 10
    def fall_far(t, n, f0):
        x0, y0 = rx(n) + ROOF_W - 4, top(n) - 8
        t.put(t.run, f0, [(x0 + 4 * k, y0 + 8 * k ** 1.6, -18 * k) for k in range(1, 8)]); return f0 + 7
    def drone(t, f0, nf, xa, xb, y):
        t.put(t.drone, f0, [(xa + (xb - xa) * k / max(1, nf - 1), y + 4 * math.sin(k * 0.5)) for k in range(nf)])
    def zap(t, f0, dx, dy):
        r = t.run[f0] or (dx - 80, dy, 0)
        ln, ang = math.hypot(dx - r[0], dy - (r[1] - 50)), math.degrees(math.atan2(dy - (r[1] - 50), dx - r[0]))
        t.fill(t.laser, f0, 2, (r[0] + 12, r[1] - 50, ang, ln))
        t.put(t.boom, f0 + 2, [(dx, dy, 0.4 + 0.25 * k, max(0, 1 - 0.17 * k)) for k in range(6)]); t.fill(t.glowC, f0 + 1, 5, 0.22)
    def glitch(t, f, long=24):
        t.put(t.shake, f, [(-9, 4), (8, -5), (-5, 3), (3, -2)]); t.put(t.flash, f, [0.5, 0.4, 0.3, 0.2])
        t.put(t.gl, f + 1, [0.6 if k % 5 == 0 else 1 for k in range(1, long)]); t.put(t.glowR, f, [0.38] * 4 + [0.2] * (long // 2))
    def talk_len(text): return max(14, min(30, 10 + int(len(text) * 0.6)))
    def say(t, key, f0, who, base=None):
        nf = talk_len(lines[key]); t.fill(t.say[key], f0, nf, 1)
        if who == 'mum':
            t.put(t.mum, f0, [['talk1', 'talk2', 'gest'][(k // 2) % 3] for k in range(nf - 2)] + ['gest', 'gest'])
        else:
            a, b, c = ('smugT1', 'smugT2', 'smug') if base == 'smug' else ('restT1', 'restT2', 'play0')
            t.put(t.bro, f0, [[a, b, c][(k // 2) % 3] for k in range(nf - 2)] + [c, c])
        return f0 + nf + 2
    def mum_in(t, f0): t.put(t.mum, f0, ['walk%02d' % k for k in range(23)] + ['gest'] * 3); return f0 + 26
    def mum_out(t, f0): t.put(t.mum, f0, ['gest', 'gestHalf'] + ['out%02d' % k for k in range(23)]); return f0 + 25
    def mum_hold(t, f0, f1):
        for f in range(f0, f1):
            if t.mum[f] is None: t.mum[f] = 'gest'
        for b in range(f0 + 30, f1 - 4, 47): t.put(t.mum, b, ['gestHalf', 'gestBlink', 'gestHalf'])
    def shout(t, f0, nf): t.put(t.bro, f0, ['shoutA' if (k // 2) % 2 == 0 else 'shoutB' for k in range(nf)])
    def miss_and_react(t, f0, check=False):
        f = run_on(t, MISS - 1, 20, 104, f0, 7); f = jump(t, MISS - 1, f, ok=False); hit = f - 6
        glitch(t, hit, 20); t.put(t.bro, hit, ['surprised'] * 3); g = hit + 3
        if check: t.put(t.bro, g, ['frontRest'] * 8 + ['frontRestBlink'] + ['frontRest'] * 8); g += 17
        shout(t, g, 18); t.fill(t.glowR, g, 10, 0.2); t.fill(t.bro, g + 18, 7, 'angry'); return g + 25, hit
    def play_block(t, f0, f1, seed, end_with_miss=True):
        rnd = random.Random(seed); f = idle(t, 0, 20, f0, 10); n = 0
        while n < MISS - 1 and f < f1 - 120:
            f = run_on(t, n, 20, 104, f, rnd.randint(8, 16))
            if rnd.random() < 0.35: f = idle(t, n, 104, f, rnd.randint(6, 18))
            if n == min(2, MISS - 2) and rnd.random() < 0.8:
                y = top(n) - 70; drone(t, f - 14, 22, rx(n) + 330, rx(n) + 200, y); zap(t, f + 6, rx(n) + 205, y)
                t.put(t.bro, f + 8, ['happy'] * 8 + ['smug'] * 10); f = idle(t, n, 104, f, 26)
            f = jump(t, n, f); n += 1
        rest = f1 - f
        if end_with_miss and rest > 70:
            f = idle(t, n, 40, f, rest - 70); f, _ = miss_and_react(t, f, check=True)
        else:
            f = idle(t, n, 40, f, max(0, rest - 12)); f = run_on(t, n, 40, 104, f, 6)
            f = jump(t, n, f, ok=False) if n == MISS - 1 else jump(t, n, f)
        return f
    def lightning(t, every, seed):
        rnd = random.Random(seed); f = rnd.randint(60, 200)
        while f < t.n - 6:
            t.put(t.light, f, [0.55, 0.15, 0.45, 0.1]); f += rnd.randint(every // 2, every)

    A = TL(NF1, keys)
    f = run_on(A, MISS - 1, 10, 100, 0, 6); f = jump(A, MISS - 1, f, ok=False); glitch(A, 10)
    A.put(A.bro, 10, ['surprised'] * 3); shout(A, 13, 18); A.fill(A.bro, 31, 7, 'angry')
    mum_in(A, 42)
    t = say(A, 'mA', 68, 'mum')
    five_at = t; t = say(A, 'bA', t, 'bro')
    t = say(A, 'mTall', t + 2, 'mum')
    A.put(A.panel, t - 4, [0.35, 0.7] + [1] * NF1)
    A.fill(A.bro, t, 4, 'smug'); t = say(A, 'bLot', t + 4, 'bro', base='smug'); A.fill(A.bro, t - 2, 6, 'smug')
    idle(A, MISS - 1, 30, 36, t + 4 - 36)
    f = run_on(A, MISS - 1, 30, 104, t + 4, 6); f = jump(A, MISS - 1, f, ok=False); g2 = f - 6; glitch(A, g2, 12)
    A.put(A.bro, g2, ['surprised'] * 3); A.fill(A.bro, g2 + 3, 13, 'angry')
    mum_hold(A, 68, g2 + 18); A.put(A.mum, g2 + 14, ['gestHalf', 'gestBlink', 'gestHalf'])
    f = mum_out(A, g2 + 20)
    f = idle(A, 0, 20, g2 + 18, 10)
    for n in range(0, min(4, MISS - 1)):
        f = run_on(A, n, 20, 104, f, 12)
        if n == min(2, MISS - 2):
            y = top(n) - 70; drone(A, f - 10, 24, rx(n) + 330, rx(n) + 196, y); zap(A, f + 12, rx(n) + 200, y)
            A.put(A.bro, f + 14, ['happy'] * 10 + ['smug'] * 8 + ['frontSmug'] * 26); f = idle(A, n, 104, f, 52)
        f = jump(A, n, f)
    n = min(4, MISS - 1)
    while n < MISS - 1:
        f = idle(A, n, 30, f, 30); f = run_on(A, n, 30, 104, f, 8); f = jump(A, n, f); n += 1
    f = idle(A, MISS - 1, 30, f, 30)
    f, hit3 = miss_and_react(A, f, check=True)
    idle(A, MISS - 1, 30, hit3 + 14, 140)
    m0 = f + 4; mum_in(A, m0)
    say(A, 'mHeard', m0 + 28, 'mum'); say(A, 'bDrone', m0 + 46, 'bro')
    drone(A, m0 + 20, 60, rx(MISS - 1) + 260, rx(MISS - 1) + 250, top(MISS - 1) - 80)
    drone(A, m0 + 66, 24, rx(MISS - 1) + 250, rx(MISS - 1) + 420, top(MISS - 1) - 90)
    mum_hold(A, m0 + 26, m0 + 92); A.put(A.mum, m0 + 70, ['shakeL', 'shakeL', 'shakeR', 'shakeR'] * 2)
    f = mum_out(A, m0 + 92)
    f = play_block(A, f + 6, 118 * FPS, seed=3, end_with_miss=False)
    f = max(f, 119 * FPS); f = idle(A, MISS - 1, 30, f + 1, 24)
    f = run_on(A, MISS - 1, 30, 104, f, 7); f = jump(A, MISS - 1, f, ok=True)
    A.put(A.bro, f, ['surprised'] * 2 + ['happy'] * 22 + ['frontHappy'] * 20 + ['smug'] * 20)
    f = idle(A, MISS, 16, f, 40); f = run_on(A, MISS, 16, 100, f, 14)
    drone(A, f - 14, 16, rx(MISS) + 300, rx(MISS) + 112, top(MISS) - 40)
    f = fall_far(A, MISS, f); A.put(A.bro, f - 6, ['surprised'] * 4 + ['sad'] * 40); f += 30
    f = play_block(A, f, 200 * FPS, seed=5, end_with_miss=True)
    f = play_block(A, f + 10, 255 * FPS, seed=8, end_with_miss=False)
    f = play_block(A, f + 10, 300 * FPS, seed=13, end_with_miss=True)
    v3 = five_at + 300 * FPS          # 5 minutes after his first reply
    idle(A, 0, 30, v3 - 40, 80); mum_in(A, v3 - 26)
    t = say(A, 'm3', v3, 'mum')
    if night:      # "That was five." He stops. The drone waits. Both start again.
        A.fill(A.bro, t, 14, 'play0')
        drone(A, v3 - 10, 28, rx(0) + 300, rx(0) + 230, top(0) - 70); A.fill(A.drone, t, 14, (rx(0) + 230, top(0) - 70))
        drone(A, t + 14, 30, rx(0) + 230, rx(0) + 120, top(0) - 70); zap(A, t + 32, rx(0) + 150, top(0) - 70); t += 22
    else:
        t = say(A, 'b3', t, 'bro')
    mum_hold(A, v3 - 1, t + 8); f = mum_out(A, t + 8)
    play_block(A, f + 4, NF1 - 2, seed=21, end_with_miss=False); A.fill(A.run, NF1 - 2, 2, None)

    B = TL(NF2, keys)
    play_block(B, 0, NF2 - 24, seed=34, end_with_miss=True); B.fill(B.run, NF2 - 2, 2, None)
    for T in (A, B):
        for i in range(T.n):
            if T.bro[i] is None: T.bro[i] = 'play%d' % (i % 3)
        if storm: lightning(T, 300, 7 if T is A else 9)
        s, T.scroll = rx(MISS) - 210, []
        for i in range(T.n):
            r = T.run[i]
            if r: s += (min(max(r[0] - 150, 0), L.last_x - 400) - s) * 0.35
            T.scroll.append(round(s))
    return A, B

# ---------------------------------------------------------------- svg parts (our own code)
def bubble(text, x, y, tail_to, size=74):
    size = 66 if len(text) > 24 else size
    w = int(len(text) * size * 0.56 + 90); h = int(size * 1.7); tx, ty = tail_to; bx = x + w * 0.5
    return (f'<path d="M{bx - 34},{y + h - 4} L{tx},{ty} L{bx + 34},{y + h - 4} Z" fill="#FFFDF6" stroke="#0A0A0C" stroke-width="7" stroke-linejoin="round"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h * 0.45:.0f}" fill="#FFFDF6" stroke="#0A0A0C" stroke-width="7"/>'
            f'<path d="M{bx - 30},{y + h - 6} L{bx + 30},{y + h - 6}" stroke="#FFFDF6" stroke-width="10"/>'
            f'<text x="{x + w / 2}" y="{y + h * 0.66:.0f}" text-anchor="middle" font-family="{FONT}" font-weight="700" font-size="{size}" fill="#0A0A0C">{esc(text)}</text>')

def bubble_for(key, text):
    size = 66 if len(text) > 24 else 74
    w = int(len(text) * size * 0.56 + 90)
    if key.startswith('m'):
        return bubble(text, max(580, min(700, 2150 - w)), 220, (1880, 690))
    return bubble(text, max(580, min(1280, 2160 - w)), 220, (2170, 700))

def esc(s): return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def panel(L, streak, x=600, y=1090):
    W = 1120
    o = [f'<rect x="{x}" y="{y}" width="{W}" height="380" rx="26" fill="#0E1116" opacity="0.92"/>',
         f'<text x="{x + 44}" y="{y + 104}" font-family="{MONO}" fill="#FBA94A" font-size="92" font-weight="700">{streak}-day streak</text>']
    bx, by, bw = x + 44, y + 330, (W - 88) / 14
    for n, d in enumerate(L.days):
        hgt = [14, 46, 78, 110, 142][d['level']]
        o.append(f'<rect x="{bx + n * bw + 4:.0f}" y="{by - hgt}" width="{bw - 10:.0f}" height="{hgt}" fill="{"#FFE24A" if n == L.miss else "#3FE6FF"}" opacity="0.9"/>')
    d = L.days[L.miss]; dt = datetime.date.fromisoformat(d['date'])
    lab = f"{dt.strftime('%b')} {dt.day} · {d['count']} contribution{'s' if d['count'] != 1 else ''}"
    # Over the tall bar, but kept inside the panel: a bar near either end would push the words past its edge.
    half = len(lab) * 52 * 0.62 / 2
    cx = min(max(bx + L.miss * bw + bw / 2, x + 44 + half), x + W - 44 - half)
    o.append(f'<text x="{cx:.0f}" y="{by - 164}" text-anchor="middle" font-family="{MONO}" fill="#FFE24A" font-size="52" font-weight="700">{lab}</text>')
    return '\n'.join(o)

def game(L):
    top, MISS = L.top, L.miss
    g = ['<rect width="400" height="250" fill="#140A2E"/>', '<rect y="120" width="400" height="130" fill="#3A0F4A" opacity="0.7"/>',
         '<circle cx="330" cy="58" r="30" fill="#FF7AC0" opacity="0.8"/>', '<g class="shake"><g class="scroll">']
    for n, d in enumerate(L.days):
        x, t = rx(n), top(n)
        g.append(f'<rect x="{x}" y="{t}" width="{ROOF_W}" height="{STREET - t + 20}" fill="#170F2C" stroke="#0A0A0C" stroke-width="3"/>')
        for wy in range(t + 14, STREET - 6, 16):
            for wx in range(x + 12, x + ROOF_W - 10, 20):
                if (wx // 20 + wy // 16 + n) % 3: g.append(f'<rect x="{wx}" y="{wy}" width="8" height="6" fill="#3FE6FF" opacity="0.55"/>')
        g.append(f'<line x1="{x}" y1="{t}" x2="{x + ROOF_W}" y2="{t}" stroke="{"#FFE24A" if n == MISS else "#3FE6FF"}" stroke-width="6" stroke-linecap="square"/>')
    g.append('<g class="drone"><ellipse rx="18" ry="8" fill="#14101E" stroke="#FF2E4D" stroke-width="2.5"/><circle cy="1" r="3.5" fill="#FF2E4D"/>'
             '<line x1="-22" y1="-9" x2="22" y2="-9" stroke="#FF2E4D" stroke-width="2"/></g>')
    g.append('<g class="laser"><line x1="0" y1="0" x2="1" y2="0" stroke="#3FE6FF" stroke-width="5" vector-effect="non-scaling-stroke"/></g>')
    g.append('<g class="boom">' + ''.join(f'<circle cx="{math.cos(a * 0.63) * 26:.0f}" cy="{math.sin(a * 0.63) * 26:.0f}" r="5" fill="{"#FFE24A" if a % 2 else "#FF3D9A"}"/>' for a in range(10))
             + '<circle r="16" fill="#FFF6C8" opacity="0.9"/></g>')
    g.append('<g class="runner"><path d="M-6,-2 L-12,8 M6,-2 L12,8" stroke="#0A0A0C" stroke-width="9" stroke-linecap="round"/>'
             '<path d="M-17,-4 C-19,-36 -14,-56 0,-61 C14,-56 19,-36 17,-4 Z" fill="#1B1530" stroke="#3FE6FF" stroke-width="3"/>'
             '<path d="M-12,-61 C-12,-80 12,-80 14,-61 Z" fill="#1B1530" stroke="#3FE6FF" stroke-width="3"/>'
             '<rect x="-5" y="-68" width="19" height="6" rx="2" fill="#3FE6FF"/></g></g>')
    g.append(f'<rect x="0" y="{STREET}" width="400" height="20" fill="#0A0618"/></g>')
    g.append('<rect class="flash" width="400" height="250" fill="#FF2E4D"/>')
    g.append('<g class="gl"><rect width="400" height="250" fill="#0A0618" opacity="0.5"/>' + C['glitched'] + '</g>')
    g.append('<g opacity="0.1">' + ''.join(f'<rect y="{y}" width="400" height="1.5" fill="#000"/>' for y in range(0, 250, 5)) + '</g>')
    return '\n'.join(g)

def inset(game_inner, x=2190, y=190, w=800):
    sc = w / 400; h = 250 * sc
    return (f'<rect x="{x - 14}" y="{y - 14}" width="{w + 28}" height="{h + 28}" rx="22" fill="#0A0A0C"/>'
            f'<clipPath id="insetclip"><rect width="400" height="250" rx="6"/></clipPath>'
            f'<g transform="translate({x},{y}) scale({sc:.4f})"><g clip-path="url(#insetclip)">{game_inner}</g></g>'
            f'<rect x="{x - 14}" y="{y - 14}" width="{w + 28}" height="{h + 28}" rx="22" fill="none" stroke="#3FE6FF" stroke-width="6"/>'
            f'<rect x="{x + 18}" y="{y + 18}" width="170" height="62" rx="12" fill="#E3131B"/><circle cx="{x + 50}" cy="{y + 49}" r="13" fill="#FFFFFF"/>'
            f'<text x="{x + 72}" y="{y + 66}" font-family="{FONT}" font-weight="700" font-size="44" fill="#FFFFFF">LIVE</text>'
            f'<rect x="{x + 204}" y="{y + 18}" width="{w - 222}" height="62" rx="12" fill="#0A0A0C" opacity="0.75"/>'
            f'<text x="{x + 204 + (w - 222) / 2}" y="{y + 64}" text-anchor="middle" font-family="{FONT}" font-weight="700" font-size="46" fill="#FFFFFF">MY GITHUB ACTIVITY</text>')

def img(cls, b64, x0, y0, w, h, mime='webp'):
    return (f'<image class="{cls}" x="{CX + x0 / SC:.2f}" y="{CY + y0 / SC:.2f}" width="{w / SC:.2f}" height="{h / SC:.2f}" '
            f'href="data:image/{mime};base64,{b64}"/>')

# ---------------------------------------------------------------- main
def main(out_path):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    if os.environ.get('TEST_LOCAL_TIME'):     # testing only: pretend it is this Bergen time
        now_utc = datetime.datetime.fromisoformat(os.environ['TEST_LOCAL_TIME']).replace(tzinfo=TZ).astimezone(datetime.timezone.utc)
    now = now_utc.astimezone(TZ)
    days, streak = github_days(now.date())
    if len(days) < 14 or sum(d['count'] for d in days) == 0:
        raise SystemExit('suspicious calendar data; keeping the last good scene')
    sym, temp = bergen_weather(now_utc)
    sym = os.environ.get('TEST_SYMBOL', sym)       # testing only
    plate_w, wkind = weather_kind(sym)
    elev = sun_elevation(now_utc)
    light = 'night' if elev < -6 else ('day' if elev > 4 else ('dawn' if now.hour < 12 else 'dusk'))
    S = json.load(open(os.path.join(A_DIR, f'{light}-{plate_w}.json')))
    b = bucket(now.hour)
    (mA, bA), (mB, bB) = EXCHANGES[b]
    night = b == 'night'
    m3, b3 = (mB, None) if night else (WEATHER_LINES.get(wkind) if wkind in ('rain', 'storm', 'snow') or (wkind == 'clear' and light == 'day') else (mB, bB))
    lines = {'mA': mA, 'bA': bA, 'mTall': 'Why’s that one so tall?', 'bLot': 'Did a lot that day.',
             'mHeard': 'I heard that.', 'bDrone': 'So did the drone.', 'm3': m3}
    if b3: lines['b3'] = b3
    L = Level(days)
    A, B = build_timelines(L, lines, night, plate_w == 'storm')

    css = []
    def track(cls, one, loop=None, fmt=None, forwards=False):
        def kf(name, vals):
            keys, prev = [], object()
            for i, v in enumerate(vals):
                if v != prev: keys.append((i, v)); prev = v
            n = len(vals)
            return f'@keyframes {name}{{' + ' '.join(f'{100 * i / n:.4f}%{{{fmt(v)}}}' for i, v in keys) + f' 100%{{{fmt(vals[-1])}}}}}'
        an = [f'a_{cls} {NF1 // FPS}s step-end 0s 1 {"forwards" if forwards else "none"}']; css.append(kf(f'a_{cls}', one))
        if loop is not None: css.append(kf(f'b_{cls}', loop)); an.append(f'b_{cls} {NF2 // FPS}s step-end {NF1 // FPS}s infinite')
        css.append(f'.{cls}{{animation:{",".join(an)}}}')
    op = lambda v: f'opacity:{v}'
    for name in S['bro']:
        track('b_' + name, [int(x == name) for x in A.bro], [int(x == name) for x in B.bro], op)
    mum_used = sorted(set(m for m in A.mum if m and S['mum'].get(m)))
    for name in mum_used:
        track('m_' + name, [int(x == name) for x in A.mum], None, op)
    track('runner', A.run, B.run, lambda v: 'opacity:0' if v is None else f'opacity:1;transform:translate({v[0]:.1f}px,{v[1]:.1f}px) rotate({v[2]:.0f}deg)')
    track('drone', A.drone, B.drone, lambda v: 'opacity:0' if v is None else f'opacity:1;transform:translate({v[0]:.0f}px,{v[1]:.0f}px)')
    track('laser', A.laser, B.laser, lambda v: 'opacity:0' if v is None else f'opacity:1;transform:translate({v[0]:.0f}px,{v[1]:.0f}px) rotate({v[2]:.0f}deg) scaleX({v[3]:.0f})')
    track('boom', A.boom, B.boom, lambda v: 'opacity:0' if v is None else f'opacity:{v[3]:.2f};transform:translate({v[0]:.0f}px,{v[1]:.0f}px) scale({v[2]:.2f})')
    track('scroll', A.scroll, B.scroll, lambda v: f'transform:translate({-v}px,0px)')
    track('shake', A.shake, B.shake, lambda v: f'transform:translate({v[0]}px,{v[1]}px)')
    for k in ('flash', 'gl', 'glowR', 'glowC', 'light'):
        track(k, getattr(A, k), getattr(B, k), op)
    track('panel', A.panel, None, op, forwards=True)
    for k in lines:
        track('s_' + k, A.say[k], None, op)

    parts = [img('plate', S['plate'], 0, 0, PXW, PXH)]
    wx0, wy0, wx1, wy1 = S['wreg']
    for k, w in enumerate(S['win']):       # rain on the glass, 6 frames on a 0.5 s loop
        parts.append(img(f'win w{k}', w, wx0, wy0, wx1 - wx0, wy1 - wy0))
        css.append(f'@keyframes wk{k}{{0%{{opacity:0}} {100 * k / 6:.2f}%{{opacity:1}} {100 * (k + 1) / 6:.2f}%{{opacity:0}}}} .w{k}{{animation:wk{k} 0.5s step-end infinite}}')
    if S['bolt']:
        parts.append(img('light boltw', S['bolt'], wx0, wy0, wx1 - wx0, wy1 - wy0))
    bx0, by0, bx1, by1 = C['bro_region']
    for name, b64 in S['bro'].items():
        parts.append(img('b_' + name, b64, bx0, by0, bx1 - bx0, by1 - by0))
    for name in mum_used:
        p = S['mum'][name]; parts.append(img('m_' + name, p[0], p[1], p[2], p[3], p[4]))
    parts.append(C['monitor'].replace('@@GAME@@', game(L)))
    parts.append('<ellipse class="glowR" cx="2300" cy="900" rx="330" ry="300" fill="#FF2E4D" style="mix-blend-mode:screen"/>')
    parts.append('<ellipse class="glowC" cx="2300" cy="900" rx="300" ry="280" fill="#3FE6FF" style="mix-blend-mode:screen"/>')
    if plate_w == 'storm':
        parts.append(f'<rect class="light" x="{CX}" y="{CY}" width="{CW}" height="{CH}" fill="#DDE8FF" style="mix-blend-mode:screen"/>')
    parts.append(f'<g class="panel">{panel(L, streak)}</g>')
    parts.append(inset(game(L)).replace('insetclip', 'insetclip2'))
    for k, text in lines.items():
        parts.append(f'<g class="s_{k}">{bubble_for(k, text)}</g>')
    cond = sym.replace('clearsky', 'clear')
    for w in ('heavy', 'light', 'partly', 'rain', 'sleet', 'snow', 'showers', 'and', 'thunder', 'cloudy', 'fog'):
        cond = cond.replace(w, f' {w} ')
    cond = ' '.join(cond.split())
    parts.append(f'<text x="2980" y="1395" text-anchor="end" font-family="{MONO}" fill="#FAF2E0" opacity="0.6" font-size="34">'
                 f'Bergen · {now.strftime("%a %H:%M")} · {esc(cond)} {temp}°C · weather: MET Norway</text>')
    parts.append(f'<text x="2980" y="1450" text-anchor="end" font-family="{MONO}" fill="#FAF2E0" opacity="0.6" font-size="40">&#169; No Small Scene</text>')

    hidden = ','.join(['.b_' + n for n in S['bro']] + ['.m_' + n for n in mum_used] + ['.s_' + k for k in lines]
                      + ['.panel', '.flash', '.gl', '.glowR', '.glowC', '.drone', '.laser', '.boom', '.light', '.win'])
    still = ('@media (prefers-reduced-motion: reduce){*{animation:none!important}.b_play0,.panel{opacity:1!important}.runner{opacity:0}'
             f'.scroll{{transform:translate({-(rx(L.miss) - 210)}px,0px)}}}}')
    title = (f'No Small Scene, live: a gamer keeps falling off the tallest rooftop of a city built from my last 14 days of GitHub '
             f'activity while Mum checks on him. Bergen {now.strftime("%H:%M")}, {cond}. Current streak: {streak} days.')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{CX} {CY} {CW} {CH}" width="{PXW}" height="{PXH}" role="img">\n'
           f'<title>{esc(title)}</title>\n<defs><filter id="blur50"><feGaussianBlur stdDeviation="50"/></filter></defs>\n'
           f'<style>{hidden}{{opacity:0}} .glowR,.glowC{{filter:url(#blur50)}} {" ".join(css)} {still}</style>\n'
           + '\n'.join(parts) + '\n</svg>\n')
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    open(out_path, 'w').write(svg)
    print(f'{now:%Y-%m-%d %H:%M} {light}-{plate_w} ({sym}, {temp}C, sun {elev:.0f} deg) bucket={b} streak={streak} '
          f'tallest={L.days[L.miss]["date"]} bytes={len(svg.encode())}')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'dist/scene.svg')

"""Three vector covers derived from first answers. The question index is shared with the appendix."""
from math import ceil, cos, exp, pi, sin, tau
from statistics import fmean

from ..layout import folio as f
from ..layout.folio import L, R, SPAN
from .book_graphics import dot, mix, tone as hue_tone
from .industry_plate import stroke
from .report_colors import readable
from .whitepaper import metric, value


def tone(color, lightness, saturation):
    # Preserve neutral swatches. Applying saturation to a grey generates red.
    rgb = bytes.fromhex(color)
    return hue_tone(color, lightness, saturation if max(rgb)-min(rgb) > 7 else 0.)


def observations(d):
    """Group and order marks exactly like whitepaper.strip, without filling missing replies."""
    groups = d['groups']
    step = max(1, ceil(len(groups) / 42))
    key = metric(d)[0]
    channels = d['platforms']
    split = len(channels) <= 5 and len('  /  '.join(channels)) <= 26
    bins = []
    for i in range(0, len(groups), step):
        rows = [a for g in groups[i:i+step] for a in g]
        bands = [[a for a in rows if a['name'] == m] for m in channels] if split else [rows]
        bins.append(dict(qid=rows[0]['qid'], index=i + 1, last=min(i+step, len(groups)),
                         size=fmean(value(a, d['plan']) for a in rows),
                         share=fmean(a[key] for a in rows),
                         dots=[any(a[key] for a in band) if band else None for band in bands]))
    return step, bins, split


def _profile(bins, samples, width, circular):
    # Smooth in question order, never in value order. The data edge and the dot
    # of a question use the same angle or abscissa throughout the drawing.
    numbers = [a['size'] for a in bins]
    n = len(numbers)
    if n == 1:
        return [.5] * len(samples)
    # In a linear plot reflect only for filtering, to avoid an artificial
    # cliff at the two margins. No extra dot or sample enters the totals.
    if not circular:
        period = 2 * (n-1)
        numbers = [numbers[n-1-abs(i % period-(n-1))] for i in range(-n, 2*n)]
    profile = []
    for p in samples:
        if circular:
            distances = [min(abs(p-i), n-abs(p-i)) for i in range(n)]
        else:
            distances = [p-i for i in range(-n, 2*n)]
        weights = [exp(-.5 * (x/width)**2) for x in distances]
        profile.append(sum(a*w for a,w in zip(numbers, weights)) / sum(weights))
    lo, hi = min(profile), max(profile)
    scale = max(hi - lo, .18 * hi, 1.e-8)
    middle = (lo + hi) / 2
    return [.5 + (p - middle) / scale for p in profile]


def _mark(b, x, y, present, ink, accent):
    if present is not None:
        dot(b, x, y, 3.05 if present else 1.38, accent if present else ink)


def _orbit(b, bins, sw, accent, phase, weight):
    n = len(bins)
    cx, cy = f.W/2, 421
    ink, paper = sw['ink'], sw['paper']
    inner = tone(sw['field'], .66 if sw['dark'] else .37, .58)
    outer = tone(sw['field'], .71, .70) if sw['dark'] else accent
    waist = mix(inner, ink, .44)
    # The outer edge is the smoothed mean. Interior linework folds
    # and twists inside that envelope. No fictitious observations at the seam.
    count = 224
    angles = [tau*i/count for i in range(count)]
    samples = [n*i/count for i in range(count)]
    z = _profile(bins, samples, max(.60, n/23), True)
    rim = [132 + 47*v for v in z]
    throat = [53 + 13*sin(3*a + phase) + 6*cos(5*a - phase) for a in angles]
    rays = [(sin(a), -cos(a)) for a in angles]
    for i in range(145):
        t = i / 144
        h = .5 - .5*cos(pi*t)
        amplitude = min(3.85*h*(1-h), 2.8*min(h, 1-h))
        pts = []
        for j, (u, v) in enumerate(rays):
            a = angles[j]
            wave = (sin(3*a + phase + tau*t) * .20
                    + cos(5*a - phase - tau*t) * .092
                    + sin(4*a + 2*tau*t) * .052)
            k = h + amplitude * wave
            r = throat[j] + k * (rim[j] - throat[j])
            pts.append((cx + r*u, cy + r*v))
        c = mix(inner, waist, t*2) if t < .5 else mix(waist, outer, 2*t-1)
        stroke(b, pts, .39 * weight, mix(c, paper, .09 + .23*sin(t*pi)), True)
    # Thin reference arcs also make all-zero samples visible. On the same ray
    # arcs encode a fraction of observed replies, dots retain platform identity.
    stride = max(1, ceil(n / 9))
    for i, record in enumerate(bins):
        a = tau*i/n - pi/2
        da = .419*tau/n
        b.arc(cx, cy, 198, .82, a-da, a+da, mix(ink, paper, .55))
        if record['share']:
            b.arc(cx, cy, 198, 11*record['share'], a-da, a+da, accent)
        u, v = cos(a), sin(a)
        for j, point in enumerate(record['dots']):
            r = 208 + j * min(10, 28/max(1, len(record['dots'])-1))
            _mark(b, cx+r*u, cy+r*v, point, ink, accent)
        if i % stride == 0:
            b.label(cx+248*u, cy+248*v-5, '%02d'%record['index'], 8.8, ink, True, 'center')
        # Include the arc and every platform mark in one PDF link per group.
        xs = [cx + r*u for r in (193, 236)]
        ys = [cy + r*v for r in (193, 236)]
        box = min(xs)-5, min(ys)-5, max(xs)+5, max(ys)+5
        b.map_links.append((box, record['qid']))


def _ridge(b, bins, sw, accent, phase, weight, plan, step):
    n = len(bins)
    ink, paper = sw['ink'], sw['paper']
    pitch = SPAN / n
    samples = [f.W*i/224 for i in range(225)]
    coords = [(x-L) / pitch - .5 for x in samples]
    z = _profile(bins, coords, max(.76, n/24), False)
    relief = _profile(bins, coords, max(.61, n/29), False)
    base = [586 - 29*v for v in relief]
    crest = [446 - 196*v for v in z]
    # The crest is a single profile. Receding, offset traces of that same
    # profile create the folds without implying additional series or dates.
    high = tone(sw['field'], .65 if sw['dark'] else .49, .68)
    low = mix(tone(sw['field'], .77 if sw['dark'] else .30, .74), ink, .62)
    for i in range(143):
        t = i/142
        band = []
        for j, x in enumerate(samples):
            a = tau*x/f.W
            bend = (z[j]-.5)*.26*sin(phase + tau*t + a)
            fold = (.105*sin(5*a + phase + 5*t) + .049*cos(9*a - phase - 3*t)
                    + .118*cos(2*a - phase + 6*t) + bend)
            h = t + 2.35*t*(1-t)*fold
            band.append((x, crest[j] + (base[j]-crest[j])*h))
        stroke(b, band, (.45 + .36*t)*weight, mix(paper, mix(high, low, t), .48 + .52*t))
    # The sun singles out the largest measured mean, not a constructed peak.
    peak = max(range(n), key=lambda i: bins[i]['size'])
    x = L + pitch*(peak+.5)
    dot(b, x, 207, 15.5, accent)
    q = bins[peak]
    number = ('%.1f'%q['size']).removesuffix('.0')
    interval = '%02d'%q['index']
    if q['last'] != q['index']:
        interval += '–%02d'%q['last']
    tag = '单题最高' if step == 1 else '分组最高'
    if sum(a['size'] == q['size'] for a in bins) > 1:
        tag = '并列最高'
    lead = tag+'   ·   ' if n > 1 else ''
    sentence = lead+'第 '+interval+' 题均值 '+number+(' 个域名' if plan else ' 字')
    left = x < f.W/2
    b.label(x + (26 if left else -26), 200, sentence,
            min(10.2, 247/f.measure(sentence, 1, True)), ink, True, 'left' if left else 'right')
    for j, item in enumerate(bins):
        x = L + pitch*(j+.5)
        y = base[round(x*224/f.W)] + 19
        for k, point in enumerate(item['dots']):
            _mark(b, x, y + 10*k, point, ink, accent)
        if j % max(1, ceil(n/9)) == 0:
            b.label(x, y + len(item['dots'])*10 + 1, '%02d'%item['index'], 8.8, ink, True, 'center')
        box = x-pitch/2, 191 if j == peak else 244, x+pitch/2, 665
        b.map_links.append((box, item['qid']))


def _tide(b, bins, sw, accent, phase, weight):
    n = len(bins)
    paper, ink = sw['paper'], sw['ink']
    pitch = 476 / n
    samples = [476*i/216 for i in range(217)]
    z = _profile(bins, [y / pitch - .5 for y in samples], max(.75, n/20), False)
    # Both banks move with the same centreline. The cross-section between
    # them, measured horizontally at each question, carries the observed mean.
    middle = [f.W/2 + 22 + 43*sin(tau*y/476 + phase) + 13*sin(tau*y/238)
              for y in samples]
    width = [137 + 186*v for v in z]
    high = tone(sw['field'], .75 if sw['dark'] else .37, .58)
    low = tone(sw['accent'], .71 if sw['dark'] else .43, .69)
    for i in range(156):
        t = i/155
        centre = .5 - .5*cos(pi*t)
        amplitude = min(sin(t*pi)**2, 2.8*min(centre, 1-centre))
        band = []
        for j, y in enumerate(samples):
            a = tau*y/476
            wave = (.21*sin(2*a + phase + 7*t) + .077*cos(4*a - phase - 8*t)
                    + .063*sin(3*a + 5*t))
            h = centre + amplitude * wave
            band.append((middle[j] + (h-.5)*width[j], 181 + y))
        stroke(b, band, .47 * weight, mix(mix(high, low, t), ink, .26*sin(t*pi)))
    for i, item in enumerate(bins):
        y = (i+.5) * pitch
        j = round(y*216/476)
        x = middle[j] - width[j]/2 - 14
        for k, point in enumerate(reversed(item['dots'])):
            _mark(b, x - k*10, 181+y, point, ink, accent)
        if i % max(1, ceil(n/9)) == 0:
            b.label(x - len(item['dots'])*10 - 7, 176+y, '%02d'%item['index'], 8.8, ink, True, 'right')
        box = min(L, x-73), 181+i*pitch, max(R, middle[j]+width[j]/2), 181+(i+1)*pitch
        b.map_links.append((box, item['qid']))


def draw(b, d, art):
    b.page('')
    b.map_links = []
    step, bins, split = observations(d)
    plan = d['plan']
    plate = art.get('plates', {}).get(art.get('edition'), {})
    mode = plate.get('projection', 'ridge' if plan else 'orbit')
    if mode not in ('orbit', 'ridge', 'tide'):
        mode = 'ridge' if plan else 'orbit'
    b.cover_mode = mode
    sw = art['coverColors']
    ink, paper = sw['ink'], sw['paper']
    text = readable(mix(ink, paper, .19), paper)
    field = readable(sw['field'], paper)
    accent = readable(tone(sw['accent'], .69 if sw['dark'] else .41, .77), paper, 3.4)
    rule = mix(ink, paper, .69)
    b.rect(0, 0, f.W, f.H, paper)
    label = 'S T R A T E G Y    02' if plan else 'I N S I G H T    01'
    b.label(L, 36, 'G E O      /      ' + label, 9.6, ink, True)
    b.label(R, 36, b.date, 9.6, ink, True, 'right')
    b.rect(L, 61, SPAN, .68, rule)
    size = 37
    while size > 16 and f.measure(b.brand, size, True) > SPAN:
        size -= 1
    b.label(L, 72, f.shorten(b.brand, SPAN, size, True), size, ink, True)
    details = '%d 道原问    /    %d 份首答' % (len(d['groups']), len(d['first']))
    b.label(L, 126, b.title, 18, ink)
    b.label(R, 133, details, 11.2, field, True, 'right')
    # A project-specific twist changes the folds, never the samples, envelope
    # sizes, or order. The identical data always reproduce the same artwork.
    phase = tau * (sum((i+1)*ord(c) for i, c in enumerate(b.brand)) % 997) / 997
    weight = {'bold':1.18, 'thin':.84, 'space':.90}.get(art.get('adjustment'), 1.)
    key = metric(d)[0]
    unit = '随答域名数' if plan else '首答字数'
    if mode == 'orbit':
        _orbit(b, bins, sw, accent, phase, weight)
        feature, direction = '外轮廓半径', '由内向外'
    elif mode == 'ridge':
        _ridge(b, bins, sw, accent, phase, weight, plan, step)
        feature, direction = '山脊高度', '由上至下'
    else:
        _tide(b, bins, sw, accent, phase, weight)
        feature, direction = '流线宽度', '从左到右'
    title_size = 17
    while title_size > 13 and len(f.lines(b.subtitle, SPAN, title_size, True)) > 2:
        title_size -= .5
    title = f.lines(b.subtitle, SPAN, title_size, True)
    for i, t in enumerate(title[:2]):
        b.label(L, (698 if len(title) == 1 else 687) + 22*i, t, title_size, ink, True)
    count = sum(a[key] for a in d['first'])
    phrase = '有可定位引用' if plan else '写出品牌全名'
    all_rows = '图中共 %d 份首答，%d 份%s。' % (len(d['first']), count, phrase)
    note = '能定位不代表来源支持该说法。' if plan else '出现全名不代表推荐。'
    b.label(L, 734, all_rows + note, 10.25, text)
    scope = '每题' if step == 1 else '组内'
    end = '，弧宽表示' + ('可定位' if plan else '全名出现') + '比例' if mode == 'orbit' else ''
    jump = '点击查原问。' if step == 1 else '每组最多 %d 题，点击查首题。' % step
    guide = feature + '按' + scope + '平均' + unit + '平滑绘制' + end + '。' + jump
    b.label(L, 752, guide, min(9.75, SPAN/f.measure(guide, 1)), text)
    b.rect(L, 777, SPAN, .66, rule)
    _mark(b, L+3, 798, True, ink, accent)
    b.label(L+14, 792, phrase, 9.3, ink)
    _mark(b, L+98, 798, False, ink, accent)
    b.label(L+109, 792, '未定位' if plan else '未写出', 9.3, ink)
    names = direction+'    '+ '  /  '.join(d['platforms']) if split else '合并各平台首答'
    if any(None in item['dots'] for item in bins):
        names = '缺答留白    ' + names
    if step > 1 or not split:
        names = '任一命中记大点    ' + names
    b.label(R, 792, names, min(9.3, (SPAN-155)/f.measure(names, 1)), ink, False, 'right')
    b.page('阅读目录')

"""The scenes of the film of the year. Each one is a metaphor that fits many lives, never one person's story.

A visual gets `S`, the moments when each text of its scene comes in, and drives its own turns from them: so the picture
turns when the words turn. It draws below y=790; the words live above. It draws on any of the three tones.
"""
from .draw import *

TOP, FLOOR = 790, 1800  # the area of a visual


class Tone:
    def __init__(s, name, bg, fg, soft, body, alt, dim, acc, eye):
        s.name, s.bg, s.fg, s.soft, s.body, s.alt, s.dim, s.acc, s.eye = name, bg, fg, soft, body, alt, dim, acc, eye


TONES = {
    "blue": Tone("blue", BLUE, CREAM, PALE, CREAM, DEEP, "#0F55D6", CREAM, BLUE),
    "navy": Tone("navy", NAVY, CREAM, SKY, CREAM, BLUE, "#0E2C78", SKY, NAVY),
    "cream": Tone("cream", CREAM, NAVY, DEEP, BLUE, NAVY, PALE, BLUE, CREAM),
}


def backdrop(c, t, tone):
    if tone.name == "cream":
        c.clear(C(CREAM))
    else:
        water(c, t, tone.name)
        bubbles(c, t, a=.28)


def beat(t):
    """1 on the beat, with a short attack, so that nothing jumps in one frame."""
    p = t % .5
    return max(math.exp(-p / .13), io((p - .43) / .07))


def step(S, i, late=0.):
    """When the text `i` comes in. A scene with fewer texts makes its later turns by itself."""
    return S[i] if i < len(S) else S[-1] + late


def pop(c, x, y, k, fn, rot=0):
    if k <= 0:
        return
    c.save(); c.translate(x, y); c.scale(k, k); c.rotate(rot); fn(); c.restore()


def pill(c, name, x, y, k, tone, rot=0):
    size = min(58, fit(name, 235, "B600"))

    def draw():
        w = width(name, size, "B600")
        rr(c, -w / 2 - 38, -52, w + 76, 104, 52, paint(tone.alt))
        text(c, name, 0, 20, size, CREAM, align="c", face="B600")
    pop(c, x, y, k, draw, rot)


CONF = [(r.uniform(-1, 1), r.uniform(.5, 1.25), r.uniform(0, 6), r.uniform(10, 24), int(r.integers(0, 4))) for r in [np.random.default_rng(3)] for _ in range(110)]


def confetti(c, t, t0, x0, y0, tone):
    d = t - t0
    if not 0 < d < 2.2:
        return
    colors = (CREAM, SKY, PALE, DEEP) if tone.name != "cream" else (BLUE, SKY, NAVY, "#B9D1FF")
    for vx, vy, ph, s, i in CONF:
        x = x0 + vx * 620 * (1 - math.exp(-d * 2.2)); y = y0 - vy * 620 * (1 - math.exp(-d * 2.6)) + 260 * d * d
        a = (1 - lin(d, 1.5, 2.2)) * lin(y, TOP - 20, TOP + 90)
        if a > 0:
            c.save(); c.translate(x, y); c.rotate(ph * 60 + d * 260 * (1 if vx > 0 else -1)); c.scale(1, math.cos(d * 7 + ph))
            c.drawRect(skia.Rect.MakeXYWH(-s / 2, -s * .35, s, s * .7), paint(colors[i], a)); c.restore()


# ---- the scenes -------------------------------------------------------------------------------------------

def swim(c, t, S, end, p, T):
    q = outc(lin(t, S[0], S[0] + 1.5)); turn = 1.
    for s in S[1:]:
        turn *= math.cos(2 * math.pi * io(lin(t, s, s + .8)))
    c.save(); c.translate(lerp(1500, 550, q), 1290); c.scale(turn if abs(turn) > .03 else .03, 1)
    horse(c, 0, 0, 820, t, T.body, eye=T.eye, sway=1.4, rot=-5 + 4 * math.sin(t * 1.6), blink=1 if 1.9 < (t - S[0]) % 3 < 2.0 else 0); c.restore()


def number(c, t, S, end, p, T):
    """The user swims until the last text brings the number."""
    full = str(p["value"]); digits = re_digits(full); at = S[-1]; q = lin(t, at, at + .9)
    if len(S) > 1 and t < at + .3:
        swim(c, t, S[:-1], end, p, T) if t < at else horse(c, 550, 1290, 820 * (1 - inx(lin(t, at, at + .25))) + 1, t, T.body, eye=T.eye)
    shown = full if q >= 1 or digits is None or digits > 99999 else full.replace(str(digits), str(int(digits * outc(q))), 1)
    size = min(860, fit(full, 900, cap=1200)); k = spring(t - at - (.12 if len(S) > 1 else 0), 1.6, .55) * (1 + .014 * beat(t) * (q >= 1))
    pop(c, 540, 1290, k, lambda: text(c, shown, 0, size * .35, size, T.body, align="c"))


def re_digits(s):
    import re
    found = re.findall(r"\d+", s)
    return int(found[0]) if len(found) == 1 else None


def heart_path(c, x, y, s, p):
    pa = skia.Path(); pa.moveTo(x, y + s * .9); pa.cubicTo(x - s * 1.5, y - s * .05, x - s * .95, y - s * 1.05, x, y - s * .38)
    pa.cubicTo(x + s * .95, y - s * 1.05, x + s * 1.5, y - s * .05, x, y + s * .9); pa.close(); c.drawPath(pa, p)


def heart(c, t, S, end, p, T):
    k = spring(t - S[0], 1.6, .5) * (1 + .05 * beat(t))
    pop(c, 540, 1290, k, lambda: heart_path(c, 0, 0, 330, paint(T.body)))
    if t > S[0] + .5:
        horse(c, lerp(1500, 545, outc(lin(t, S[0] + .5, S[0] + 1.7))), 1345, 270, t, T.bg if T.name == "cream" else T.eye, eye=T.body, sway=1.3)
    for s in S:
        for i in range(2):
            u = lin(t, s + i * .15, s + 1.4 + i * .15)
            if 0 < u < 1:
                c.drawCircle(540, 1290, 330 + 330 * outc(u), paint(T.acc, .4 * (1 - u), 8 * (1 - u) + 1))


def days(c, t, S, end, p, T):
    """One mark for each day of the diary, lit on the days that count."""
    marks = p["marks"]; n = len(marks); cols = max(7, math.ceil(math.sqrt(n * .92))) if n > 110 else 13 if n > 48 else 7
    rows = math.ceil(n / cols); st = 900 / cols; sy = min(st * 1.75, 930 / rows); t0 = S[0] + .15; each = min(.02, 1.3 / n); lit = S[p.get("at", 0)] + (.3 if p.get("at") else .15)
    for i, on in enumerate(marks):
        q = spring(t - t0 - i * each, 2.4, .5)
        if q <= 0:
            continue
        x, y = 90 + st * (i % cols + .5), 850 + sy * (i // cols + .3)
        if on:
            g = spring(t - lit - i * each, 2.4, .5); r = min(st, sy) * (.14 * q + .30 * g) * (1 + .10 * beat(t - (i % cols + i // cols) * .012) * (t > lit + 1.6))
            heart_path(c, x, y, r, paint(T.body, .38 + .62 * min(1, g))) if p.get("shape") == "heart" else c.drawCircle(x, y, r * .85, paint(T.body, .38 + .62 * min(1, g)))
        else:
            c.drawCircle(x, y, min(st, sy) * .14 * q, paint(T.acc, .38))


def calendar(c, t, S, end, p, T):
    """Up to 6 weeks, day by day, with the days that count lit."""
    cells = p["cells"]; rows = math.ceil(len(cells) / 7); sy = min(150, 960 / rows); k = 0
    for i, (d, on) in enumerate(cells):
        q = spring(t - S[0] - .1 - i * .016, 2.2, .6); x, y = 90 + (i % 7) * 130.5 + 58, 850 + (i // 7) * sy + 58
        g = spring(t - S[p.get("at", 0)] - (.3 if p.get("at") else .8) - k * .05, 2.6, .5) if on else 0; k += on
        def draw():
            rr(c, -58, -58, 116, 116, 26, paint(T.dim, .9))
            if g > 0:
                pop(c, 0, 0, g, lambda: rr(c, -58, -58, 116, 116, 26, paint(T.body)))
            col = (T.eye if g > .5 else T.acc) if on else T.acc
            text(c, str(d), 0, 19, 54 if on else 46, col, align="c", face="B800" if on else "B600", a=1 if on else .5)
        pop(c, x, y, q, draw)


def window(c, t, S, end, p, T):
    w, h = 570, 760; x, y = 540 - w / 2, TOP + 80; q = spring(t - S[0], 1.5, .62)
    c.save(); c.translate(540, y + h / 2 + (1 - min(1.03, q)) * 1300); c.scale(.8 + .2 * q, .8 + .2 * q); c.rotate(1.6 * math.sin(t * 1.3)); c.translate(-540, -(y + h / 2))
    rr(c, x - 46, y - 46, w + 92, h + 92, 310, paint(PALE)); rr(c, x - 14, y - 14, w + 28, h + 28, 290, paint("#B9D1FF"))
    c.save(); pa = skia.Path(); pa.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), 276, 276)); c.clipPath(pa, skia.ClipOp.kIntersect, True)
    g = skia.Paint(); g.setShader(skia.GradientShader.MakeLinear([skia.Point(0, y), skia.Point(0, y + h)], [C("#0F55D6"), C(BLUE), C(SKY)], [0, .45, 1])); c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), g)
    c.drawCircle(690, y + 200, 62, paint(CREAM)); c.drawCircle(690, y + 200, 108, paint(CREAM, .18)); d = t - S[0]
    for cx, cy, s, v, a in ((300, 330, .8, 70, .55), (720, 420, .7, 80, .55), (420, 530, 1.25, 190, 1), (980, 600, 1.5, 210, 1), (150, 670, 1.7, 260, 1), (1250, 700, 1.6, 260, 1)):
        cloud(c, (cx - d * v) % 1300 - 150, y + cy + 14 * math.sin(t * 1.2 + cx), s, CREAM, a)
    b = y - 800; m = skia.Path(); m.moveTo(x + w + 20, 1350 + b)
    for px, py in ((x + 120, 1455), (x + 92, 1390), (x + 128, 1388), (x + 168, 1432), (x + w + 20, 1235)):
        m.lineTo(px, py + b)
    m.close(); c.save(); c.translate(0, 6 * math.sin(t * 2.1)); c.drawPath(m, paint(NAVY)); c.drawLine(x + 168, 1434 + b, x + w + 20, 1296 + b, paint(BLUE, 1, 5)); c.restore()
    up = ioq(lin(t, S[0] + .5, S[0] + 1.2)); c.drawRect(skia.Rect.MakeXYWH(x, y - up * h * 1.02, w, h), paint("#EAF1FF")); c.drawRect(skia.Rect.MakeXYWH(x + w / 2 - 70, y + h - 90 - up * h * 1.02, 140, 16), paint("#B9D1FF"))
    c.restore(); c.restore()


def cloud(c, x, y, s, col, a=1):
    p = paint(col); c.saveLayerAlpha(skia.Rect.MakeXYWH(x - 120 * s, y - 120 * s, 360 * s, 220 * s), int(a * 255)) if a < 1 else c.save()
    for dx, dy, r in ((0, 0, 60), (62, -26, 74), (132, -6, 58), (-52, 14, 40), (188, 16, 38)):
        c.drawCircle(x + dx * s, y + dy * s, r * s, p)
    rr(c, x - 92 * s, y + 6 * s, 318 * s, 50 * s, 25 * s, p); c.restore()


def _city(c, x0, G, t, t0, seed, T, clear):
    r = np.random.default_rng(seed); x = x0 - 620; i = 0; cols = (NAVY, DEEP, "#0A2C78") if T.name != "navy" else ("#0A2160", "#0E2C78", "#123A9C")
    while x < x0 + 620:
        w, h = int(r.integers(80, 140)), int(r.integers(240, 640)); q = spring(t - t0 - .045 * ((i * 7) % 11), 1.5, .62); y = G - h * q
        if q > 0:
            c.drawRect(skia.Rect.MakeLTRB(x, y, x + w, G + 60), paint(cols[i % 3]))
            if i % 3 == 1:
                c.drawLine(x + w / 2, y, x + w / 2, y - 70 * q, paint(cols[1], 1, 6))
            for a in range(int(h * q / 46) - 1):
                for b in range(max(2, w // 34)):
                    z = (i * 31 + a * 17 + b * 7) % 10; wx, wy = x + 14 + b * (w - 20) / max(2, w // 34), y + 24 + a * 46
                    if z < 4 and not (abs(wx - x0) < 200 and clear[0] < wy < clear[1]):
                        c.drawRect(skia.Rect.MakeXYWH(wx, wy, 13, 20), paint(CREAM if z < 2 else SKY, lin(t, t0 + .5 + z * .12, t0 + .6 + z * .12) * (.95 if z < 2 else .55)))
        x += w + int(r.integers(-8, 12)); i += 1


def _hill(c, x, w, h, G, col):
    p = skia.Path(); b = G + 190; p.moveTo(x, b); p.cubicTo(x + w * .25, b, x + w * .28, G - h, x + w * .5, G - h); p.cubicTo(x + w * .72, G - h, x + w * .78, b, x + w, b); p.close(); c.drawPath(p, paint(col))


def _land(c, kind, x0, G, t, t0, seed, T, clear):
    a, b = ("#0B3690", DEEP) if T.name != "navy" else ("#0A2160", "#123A9C")
    if kind == "city":
        return _city(c, x0, G, t, t0, seed, T, clear)
    up = spring(t - t0, 1.3, .7); c.save(); c.translate(0, (1 - up) * 700)
    if kind == "beach":
        c.drawCircle(x0 + 270, G - 330, 120, paint(CREAM if T.name != "cream" else SKY)); _hill(c, x0 - 640, 620, 240, G, a)
        for i in range(3):
            y = G - 130 + i * 62; p = skia.Path(); p.moveTo(x0 - 700, G + 300); p.lineTo(x0 - 700, y)
            for x in range(-700, 721, 20):
                p.lineTo(x0 + x, y + 12 * math.sin(x * .02 + t * (2 + i * .5) + i * 2))
            p.lineTo(x0 + 720, G + 300); p.close(); c.drawPath(p, paint((SKY, "#4C8DFF", b)[i]))
        palm(c, x0 - 330, G + 40, 470, .95, t, NAVY if T.name != "navy" else "#030A22")
    else:  # hills, country
        _hill(c, x0 - 640, 560, 260, G, a); _hill(c, x0 - 110, 700, 300, G, a); _hill(c, x0 - 470, 640, 430, G, b)
        if kind == "country":
            for i, x in enumerate((-380, 250, 420)):
                c.drawLine(x0 + x, G + 30, x0 + x, G - 130, paint(NAVY, 1, 16)); c.drawCircle(x0 + x, G - 170 - i * 14, 74, paint("#0A2C78"))
    c.restore()


def palm(c, x, y, h, s, t, col):
    b = 18 * math.sin(t * 1.2 + x); p = paint(col); pa = skia.Path(); pa.moveTo(x - 16 * s, y); pa.quadTo(x + 30 * s, y - h * .5, x + b - 7 * s, y - h); pa.lineTo(x + b + 7 * s, y - h); pa.quadTo(x + 58 * s, y - h * .5, x + 18 * s, y); pa.close(); c.drawPath(pa, p)
    for a in (-175, -150, -118, -62, -30, -5, 20, 200):
        r = math.radians(a + 4 * math.sin(t * 2 + a)); L = 210 * s; ex, ey = x + b + L * math.cos(r), y - h + L * math.sin(r) * .62 + 70 * s; mx, my = x + b + L * .55 * math.cos(r), y - h + L * .8 * math.sin(r) - 20 * s
        f = skia.Path(); f.moveTo(x + b, y - h); f.quadTo(mx, my - 22 * s, ex, ey); f.quadTo(mx, my + 26 * s, x + b, y - h + 8 * s); f.close(); c.drawPath(f, p)


def journey(c, t, S, end, p, T):
    """From one place to another. The trip starts when the first text leaves."""
    go = step(S, 1, 1.1) - .9; k = ioq(lin(t, go, go + 1.5)); G = 1620; far = 1500; hx = lerp(540, 540 - far, k); cam = 540 - hx
    hy = 1090 - 250 * math.sin(math.pi * k) - 900 * (1 - outx(lin(t, S[0], S[0] + .9))) * (t < go)
    c.save(); c.clipRect(skia.Rect(0, TOP - 40, W, H))
    for i in range(9):
        c.drawOval(skia.Rect.MakeXYWH(i * 330 - 400 + cam * .35, G - 150 - 60 * (i % 3), 460, 520), paint(T.dim, .55))
    c.save(); c.translate(cam, 0); clear = (900, 1290)
    _land(c, p.get("from", "hills"), 540, G, t, S[0], 4, T, clear); _land(c, p.get("to", "city"), 540 - far, G, t, go + .75, 11, T, clear); c.restore()
    c.drawRect(skia.Rect(0, G + 30, W, H), paint(NAVY if T.name != "navy" else "#030A22")); c.save(); c.translate(cam, 0)
    for i in range(45):
        u = i / 44
        if u < min(k - .02, .84) and k > 0:
            c.drawCircle(lerp(540, 540 - far, u), 1090 - 250 * math.sin(math.pi * u), 6, paint(T.fg, .85))
    horse(c, hx, hy, 330, t, T.fg, eye=T.bg, sway=1.5 + 1.2 * math.sin(math.pi * k), rot=-24 * math.sin(math.pi * k)); c.restore(); c.restore()
    if p.get("sign"):
        text(c, p["sign"], 90, 1790, min(120, fit(p["sign"], 900)), CREAM, t, go + 1.9, end - .3)


def stage(c, t, S, end, p, T):
    on = t >= step(S, 1, 1.4); q = spring(t - S[0], 1.4, .62)
    for i, (x, ph) in enumerate(((160, 0), (920, 2.1), (540, 4.))):
        if i == 2 and not on:
            continue
        a = (-1) ** i * 13 * math.sin(t * 1.7 + ph) + (9 if i == 0 else -9 if i == 1 else 0); c.save(); c.translate(x, -60); c.rotate(-a if i < 2 else 0); pa = skia.Path(); pa.moveTo(-26, 0); pa.lineTo(26, 0); pa.lineTo(330, 1900); pa.lineTo(-330, 1900); pa.close()
        g = skia.Paint(AntiAlias=True); g.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, 1800)], [C(SKY, (.34 if on else .20) + .12 * beat(t)), C(BLUE, 0)])); c.drawPath(pa, g); c.restore()
    for i in range(18):
        h = 60 + 330 * abs(math.sin(i * 1.7 + t * 5.1) * math.sin(i * .6 - t * 3.3)) * (.45 + .55 * beat(t)); rr(c, 30 + i * 57.5, 1560 - h, 42, h + 60, 10, paint(BLUE if i % 2 else "#2F7DFF", .5))
    c.drawOval(skia.Rect.MakeXYWH(240, 1500, 600, 90), paint(DEEP))
    horse(c, 590, 1200 - 24 * beat(t) + (1 - q) * 900, 640, t * 1.25, CREAM, eye=NAVY, sway=1.7, rot=5 * math.sin(t * 2 * math.pi) - 4 * on, blink=1 if t % 1.9 < .09 else 0)
    c.save(); c.translate(300, 1560 + (1 - q) * 900); c.rotate(-7 + 3 * math.sin(t * math.pi * 2)); c.drawLine(0, 0, 0, -540, paint(SKY, 1, 13)); c.drawLine(-80, 6, 80, 6, paint(SKY, 1, 16)); c.translate(0, -545); c.rotate(38); rr(c, -22, -10, 44, 120, 18, paint(SKY)); c.drawCircle(0, -34, 46, paint(PALE))
    for j in (-20, 0, 20):
        c.drawLine(-38, -34 + j, 38, -34 + j, paint(DEEP, .5, 4))
    c.restore(); dark = "#030A22"
    for i in range(11):
        x = -10 + i * 110; y = 1800 - 30 * beat(t + .06 * (i % 3)) - (i % 3) * 26; c.drawCircle(x, y, 62, paint(dark)); rr(c, x - 92, y + 50, 184, 400, 80, paint(dark))
        if i % 4 == 1:
            c.drawLine(x + 66, y + 100, x + 92, y - 130 + 16 * math.sin(t * 6.28 + i), paint(dark, 1, 38))


def versus(c, t, S, end, p, T):
    """Two sides. The first text shows both, the second makes its side grow, the last one makes the winner win."""
    right = p.get("winner", "right") == "right"; mid, last = (S[1], S[-1]) if len(S) > 2 else (S[0] + .9, step(S, 1, 2.)); base = 1690
    ap = [spring(t - S[0] - .2 - i * .12, 1.7, .6) for i in (0, 1)]; win = spring(t - last + .15, 1.4, .78)
    second = p.get("second", "both"); g = ioq(lin(t, mid - .1, mid + 1.1)); side = "right" if right else "left"; a, b = {"both": (420, 420)}.get(second, (170, 520) if second == side else (520, 170))
    lose = lerp(40, a, g) - max(0, a - 330) * min(1, max(0, win)); won = lerp(40, b, g) + (590 - b) * win
    hs = (lose, won) if right else (won, lose); xs = (90, 560); w = 1 if right else 0; light = T.name == "cream"
    for i in (0, 1):
        col = (T.body if not light else BLUE) if i == w and t > last - .15 else (SKY if i == w else (DEEP if not light else "#9DBDF5"))
        if ap[i] > 0:
            rr(c, xs[i], base - hs[i] * ap[i], 430, hs[i] * ap[i] + 400, 34, paint(col))
    c.drawRect(skia.Rect(0, base + 40, W, H), paint(NAVY if T.name != "navy" else "#030A22"))
    for i, name in enumerate((p["left"], p["right"])):
        text(c, name, xs[i] + 215, base + 125, min(58, fit(name, 420, "B600")), CREAM, t, S[0] + .25 + i * .12, face="B600", align="c")
    if ap[1] > 0:
        j = io(lin(t, last - .6, last - .1)); a, b = 540, xs[w] + 215
        y = lerp(base - max(hs) * ap[0] - 50 + 14 * math.sin(t * 3), base - hs[w], j) - 120 * math.sin(math.pi * j) - (60 * abs(math.sin((t - last) * math.pi)) * math.exp(-(t - last) * .9) if t > last else 0)
        horse(c, lerp(a, b, j), y - 160, 310 * min(1, ap[0]), t, T.fg, eye=T.bg, sway=1.4, flip=(j > .5) == right, rot=(18 if right else -18) * math.sin(math.pi * j))
    confetti(c, t, last, xs[w] + 215, base - hs[w] - 40, T)


def sunset(c, t, S, end, p, T):
    sy = lerp(1560, 1190, outc(lin(t, S[0] - .2, S[0] + 1.3))); R = 390; c.save(); pa = skia.Path(); pa.addCircle(540, sy, R + 10 * beat(t)); c.clipPath(pa, skia.ClipOp.kIntersect, True)
    g = skia.Paint(); g.setShader(skia.GradientShader.MakeLinear([skia.Point(0, sy - R), skia.Point(0, sy + R)], [C(CREAM), C(SKY), C(BLUE)], [0, .45, 1])); c.drawPaint(g)
    for i in range(9):
        y = sy - 20 + i * 52 + ((t * 26) % 52); c.drawRect(skia.Rect.MakeXYWH(0, y, W, 6 + (y - sy) * .085), paint("#0A2360"))
    c.restore(); horse(c, lerp(1300, 540, outc(lin(t, S[0] + .3, S[0] + 2))), sy - 60, 380, t, NAVY, eye=CREAM, sway=1.4)
    G = 1600; c.drawRect(skia.Rect(0, G, W, H), paint("#050F33"))
    for i in range(-9, 10):
        c.drawLine(540 + i * 40, G, 540 + i * 330, H, paint(BLUE, .55, 3))
    for i in range(9):
        u = ((i + t * 1.3) % 9) / 9; c.drawLine(0, G + (H - G) * u ** 2.4, W, G + (H - G) * u ** 2.4, paint(BLUE, .15 + .5 * u, 3))
    palm(c, 120, G + 20, 600, 1.1, t, "#030A22"); palm(c, 985, G + 30, 500, .92, t + 2, "#030A22")


def paper(c, t, S, end, p, T):
    q = spring(t - S[0], 1.7, .62); c.save(); c.translate(540, 1300 + (1 - q) * 1100); c.rotate(-6 + (1 - q) * 25 + 1.2 * math.sin(t * 2)); rr(c, -286, -350, 600, 760, 22, paint("#020823", .35, blur=18)); rr(c, -300, -380, 600, 760, 22, paint(CREAM if T.name != "cream" else "#FFFFFF"))
    text(c, p["title"], 0, -245, min(104, fit(p["title"], 500)), NAVY, align="c"); c.drawLine(-220, -200, 220, -200, paint(BLUE, 1, 6))
    for j, w in enumerate((450, 410, 450, 280)):
        rr(c, -225, -140 + j * 66, w, 20, 10, paint("#C4D6F8"))
    k = spring(t - S[0] - .65, 2.6, .55)
    if k > 0 and p.get("stamp"):
        c.translate(90, 235); c.rotate(-12); s = lerp(2.6, 1, min(1, k)); c.scale(s, s); c.drawCircle(0, 0, 100, paint(BLUE, min(1, k), 9)); z = min(64, fit(p["stamp"], 160)); text(c, p["stamp"], 0, z * .34, z, BLUE, align="c", a=min(1, k))
    c.restore()


def clock(c, t, S, end, p, T):
    hours = p["hours"]; turn_h = 15 if hours > 12 else 30; a0 = math.radians(p.get("start", 12) * turn_h - 90); R = 320; q = spring(t - S[0] - .1, 1.5, .62); turn = step(S, 1, 1.6); hr = hours * io(lin(t, S[0] + .5, turn + .3)); cy = 1290
    def draw():
        c.drawCircle(0, 0, R, paint(T.dim, 1, 56))
        for i in range(12):
            a = math.radians(i * 30); c.drawLine(math.cos(a) * (R - 60), math.sin(a) * (R - 60), math.cos(a) * (R - 84), math.sin(a) * (R - 84), paint(T.fg, .35, 7))
        if hr > 0:
            c.drawArc(skia.Rect(-R, -R, R, R), math.degrees(a0), min(359.9, hr * turn_h), False, paint(T.body, 1, 56))
        a = a0 + math.radians(hr * turn_h); horse(c, math.cos(a) * R, math.sin(a) * R, 150, t, T.alt if T.name != "navy" else SKY, sway=1.4, flip=math.sin(a) < 0); n = f"{'~' if p.get('about') else ''}{int(hr + .02)}h"; text(c, n, 0, 84, min(250, fit(("~" if p.get("about") else "") + f"{hours}h", 400)), T.body, align="c")
    pop(c, 540, cy, q, draw)
    for i, name in enumerate(p.get("names", [])[:4]):
        w = width(name, min(58, fit(name, 235, "B600")), "B600") / 2 + 40; x = 90 + w if i % 2 == 0 else 990 - w; pill(c, name, x, ((870, 890), (1710, 1690))[i // 2][i % 2] + 10 * math.sin(t * 2 + i), spring(t - S[0] - .6 - i * .5, 2.1, .5), T, (-4, 4, 3, -3)[i])


def voice(c, t, S, end, p, T):
    """The voice of the user: it dies at the last text, or with `grow` it wakes up."""
    last = S[-1] + .6; n = 41; g = lin(t, S[0], S[0] + .5)
    for i in range(n):
        talk = abs(math.sin(i * .9 + t * 9) * math.sin(i * .37 - t * 5.3)); v = 1 - ioq((t - last - i * .012) / .8); v = 1 - v if p.get("grow") else v
        h = 26 + 640 * talk * v * g + 150 * (1 - v) * sum(math.exp(-((t - last - a) / .09) ** 2 - ((i - 20) / 9) ** 2) * abs(math.sin(i * 2.3 + t * 20)) * b for a, b in ((1.3, 1), (1.65, .55)))
        rr(c, 83 + i * 22.5, 1290 - h / 2, 14, h, 7, paint(mix("#8FB0F0" if T.name == "cream" else "#5E95F5", T.body, v), spring(t - S[0] - abs(i - 20) * .012, 2, .7)))


def bubbles_(c, t, S, end, p, T):
    """What people say about the user: the same words, many times, then once and big."""
    line = p["text"]; big = spring(t - S[0] - 1.6, 1.8, .55); words = line.split(); best = min(range(1, len(words) + 1), key=lambda i: max(width(" ".join(words[:i]), 100), width(" ".join(words[i:]) or " ", 100))); rows = [r for r in (" ".join(words[:best]), " ".join(words[best:])) if r]
    z = min(66, fit(line, 410, "B600"))
    def bub(x, y, w, h, k, col, left, r=54):
        ax = x + 40 if left else x + w - 40; c.save(); c.translate(ax, y + h); c.scale(k, k); c.translate(-ax, -(y + h)); rr(c, x, y, w, h, r, paint(col)); s = 1 if left else -1; pa = skia.Path(); pa.moveTo(ax - 6 * s, y + h - 60); pa.lineTo(ax - 34 * s, y + h + 34); pa.lineTo(ax + 64 * s, y + h - 6); pa.close(); c.drawPath(pa, paint(col))
    for i, (x, y, left) in enumerate(((90, 830, 1), (520, 1010, 0), (90, 1190, 1), (520, 1370, 0), (90, 1550, 1))):
        k = spring(t - S[0] - .4 - i * .25, 2.2, .6)
        if k > 0:
            c.save(); c.translate(big * (-120 if left else 120), 0); bub(x, y, 470, 130, k, DEEP if T.name != "cream" else BLUE, left); text(c, line, x + 235, y + 86, z, CREAM, align="c", face="B600", a=1 - .75 * min(1, big)); c.restore(); c.restore()
    if big > 0:
        c.save(); c.translate(540, 1270); c.rotate(-3 + 1.2 * math.sin(t * 2)); c.translate(-540, -1270); size = min(230, *(fit(r, 760) for r in rows)); h = 150 + len(rows) * size * 1.05; y = 1270 - h / 2; bub(90, y, 900, h, big * (1 + .012 * beat(t)), CREAM if T.name != "cream" else NAVY, True, 90)
        for i, r in enumerate(rows):
            text(c, r, 160, y + 75 + size * (.80 + i * 1.02), size, (NAVY, BLUE)[i] if T.name != "cream" else (CREAM, PALE)[i])
        c.restore(); c.restore()


def page(c, t, S, end, p, T):
    """Pages of a book, a thesis, a course. With two texts the writing stops and starts again at the second."""
    q = spring(t - S[0], 1.1, .78); c.save(); c.translate(540, 1310 + (1 - q) * 1200); c.rotate(-3 + math.sin(t * 1.1))
    for k in (3, 2, 1):
        c.save(); c.rotate(k * 1.5); rr(c, -330, -430, 660, 860, 18, paint(mix(PALE, DEEP, k * .18))); c.restore()
    rr(c, -330, -430, 660, 860, 18, paint(CREAM if T.name != "cream" else "#FFFFFF")); text(c, p["title"], -262, -325, min(64, fit(p["title"], 524)), NAVY); c.drawLine(-262, -290, 262, -290, paint("#C4D6F8", 1, 4))
    ws = (524, 490, 524, 460, 510, 300, 524, 500, 524, 410); again = S[1] + .3 if len(S) > 1 else 1e9; cur = None
    for i, w in enumerate(ws):
        a, b = (S[0] + .4 + i * .14, S[0] + .54 + i * .14) if i < 6 else (again + (i - 6) * .4, again + (i - 5) * .4); g = lin(t, a, b); y = -235 + i * 63
        if g > 0:
            rr(c, -262, y, max(20, w * g), 22, 11, paint("#A9C2F2" if i < 6 else BLUE)); cur = (-262 + w * g + 16, y - 14)
    if cur and (0 < t - S[0] < 1.3 or 0 < t - again < 1.6 or (t * 2) % 1 < .5):
        rr(c, cur[0], cur[1], 9, 50, 4, paint(NAVY))
    c.restore()


def flips(c, t, S, end, p, T):
    """A calendar that flips once for each time, then shows the last page."""
    total = int(p["count"]); n = min(6, total); turn = S[-1] + .1 if len(S) > 1 else S[0] + .9 + n * .25; times = [S[0] + .6 + i * .25 for i in range(n)]; last = max(turn, times[-1] + .4) if times else turn; times.append(last); X, Y, w, h = 200, 850, 680, 720
    q = spring(t - S[0], 1.3, .72); sh = sum(9 * math.exp(-(t - a - .12) * 9) * math.sin((t - a) * 60) for a in times if t > a + .12)
    c.save(); c.translate(540, Y + h / 2 + (1 - q) * 1300); c.rotate(2 + sh * .25); c.translate(-540, -(Y + h / 2)); rr(c, X + 18, Y + 30, w, h, 44, paint("#041033", .35, blur=22)); cur = sum(t >= a for a in times)
    def pg(j):
        rr(c, X, Y, w, h, 44, paint(CREAM if T.name != "cream" else "#FFFFFF")); c.save(); c.clipRect(skia.Rect.MakeXYWH(X, Y, w, 150)); rr(c, X, Y, w, 300, 44, paint(BLUE if j > n else DEEP)); c.restore()
        lab = (p.get("last_label") or "") if j > n else p["label"]; text(c, lab, 540, Y + 102, min(72, fit(lab or " ", 580, "B600")), CREAM, align="c", face="B600")
        big = str(p.get("last", "")) if j > n else f"{math.ceil(j * total / n)}×" if j else ""; size = min(430, fit(big, 580, cap=600)) if big else 1; text(c, big, 540, Y + 435 + size * .35, size, BLUE if j > n else NAVY, align="c") if big else None
    pg(cur)
    if cur > 0 and (g := lin(t, times[cur - 1], times[cur - 1] + .2)) < 1:
        c.save(); c.translate(0, Y + 14); c.scale(1, max(.001, math.cos(g * math.pi / 2))); c.translate(0, -(Y + 14)); pg(cur - 1); rr(c, X, Y, w, h, 44, paint(NAVY, .35 * g)); c.restore()
    for x in (X + 150, X + w - 150):
        rr(c, x - 13, Y - 44, 26, 96, 13, paint(PALE if T.name != "cream" else SKY))
    c.restore()


def people(c, t, S, end, p, T):
    names = p["names"][:6]; q = spring(t - S[0], 1.4, .65); turn = 1.
    for s in S[1:]:
        turn *= math.cos(2 * math.pi * io(lin(t, s, s + .8)))
    c.save(); c.translate(580, 1290 + (1 - q) * 900); c.scale(turn if abs(turn) > .03 else .03, 1); horse(c, 0, 0, 560, t, T.body, eye=T.eye, sway=1.3); c.restore()
    ys = (860, 920, 1200, 1300, 1620, 1690); when = people_at(S, len(names))
    for i, name in enumerate(names):
        w = width(name, min(58, fit(name, 235, "B600")), "B600") / 2 + 40; pill(c, name, 60 + w if i % 2 == 0 else 1020 - w, ys[i] + 12 * math.sin(t * 2 + i), spring(t - when[i], 2.1, .5), T, (-4, 4, 3, -3, -2, 2)[i])


def people_at(S, n):
    """When each name comes in: they are spread over the texts."""
    return [S[i * len(S) // n] + .5 + .3 * (i - math.ceil(i * len(S) // n * n / len(S))) for i in range(n)]


def rise(c, t, S, end, p, T):
    """Values that grow through the year, with the user on top of the last one."""
    vals = [float(v) for v in p["values"]][:6]; labs = [str(v) for v in p.get("labels", [])]; n = len(vals); w = 900 / n; base = 1640; top = max(vals); t0 = S[0] + .3; gap = .32; at = [t0 + i * gap for i in range(n - 1)] + [max(t0 + (n - 1) * gap, S[-1] + .2 if len(S) > 1 else 0)]
    for i, v in enumerate(vals):
        h = 620 * v / top * spring(t - at[i], 1.5, .62)
        if t > at[i]:
            rr(c, 90 + i * w + 9, base - h, w - 18, h, 24, paint(T.body if i == n - 1 else (SKY if T.name != "cream" else "#9DBDF5"), 1)); num = str(p["values"][i]); inside = 620 * v / top > 110; text(c, num, 90 + (i + .5) * w, base - (h - 74 if inside else h + 22), min(64, fit(num, w - 40)), (T.eye if i == n - 1 else NAVY) if inside else T.fg, align="c", a=lin(t, at[i] + .2, at[i] + .4))
            if i < len(labs):
                text(c, labs[i], 90 + (i + .5) * w, base + 76, min(50, fit(labs[i], w - 14, "B600")), T.fg, align="c", face="B600", t=t, t0=at[i])
    pos = 0.; y = base
    for i, v in enumerate(vals):
        k = io(lin(t, at[i] - .1, at[i] + .3)); pos = lerp(pos, i, k) if i else 0; y = lerp(y, base - 620 * v / top, k)
    horse(c, 90 + (pos + .5) * w, y - 120 - 74 * (max(vals[min(n - 1, round(pos))], 0) * 620 / top <= 110), 230, t, T.fg, eye=T.bg, sway=1.4, flip=True, a=lin(t, t0, t0 + .2))


def check(c, t, S, end, p, T):
    at = S[-1] + .35; k = spring(t - S[0] - .1, 1.6, .6); q = lin(t, at, at + .4)
    def draw():
        c.drawCircle(0, 0, 330 if t >= at else 300, paint(T.dim if t < at else T.body)); t < at and c.drawArc(skia.Rect(-300, -300, 300, 300), -90, 359.9 * ioq(lin(t, S[0] + .2, at)), False, paint(T.body, 1, 44)); pts = ((-150, 10), (-45, 118), (165, -112)); d = q * 451; pa = skia.Path(); pa.moveTo(*pts[0]); a = min(1, d / 151); pa.lineTo(-150 + 105 * a, 10 + 108 * a)
        if d > 151:
            b = (d - 151) / 311; pa.lineTo(-45 + 210 * b, 118 - 230 * b)
        if q > 0:
            c.drawPath(pa, paint(T.eye, 1, 66))
    pop(c, 540, 1290, k * (1 + .08 * math.exp(-abs(t - at) * 7) * (t > at)), draw); confetti(c, t, at + .1, 540, 1150, T)


def party(c, t, S, end, p, T):
    j = 150 * abs(math.sin((t % 1.) * math.pi)); horse(c, 545, 1370 - j + (1 - spring(t - S[0], 1.4, .65)) * 900, 700, t * 1.3, T.body, eye=T.eye, sway=1.7, rot=6 * math.sin(t * math.pi))
    for s in [S[0] + .4, *[x + .1 for x in S[1:]], S[-1] + 1.4]:
        confetti(c, t, s, 540, 1290, T)


def finish(c, t, S, end, p, T):
    """The finish line: a race, a course, a long project. The user crosses it at the last text."""
    at = S[-1] + .5; G = 1600; k = spring(t - S[0], 1.4, .7)
    for x in (610, 1000):
        k > .02 and c.drawLine(x, G + 40, x, G - 700 * k, paint(T.soft, 1, 20))
    for i in range(12):
        for j in range(3):
            if (i + j) % 2 == 0 and k > .1:
                c.drawRect(skia.Rect.MakeXYWH(600 + i * 34.2, G - 700 * k + j * 34.2, 34.2, 34.2), paint(T.fg))
    u = lin(t, at, at + .5); run = t if t < at + .4 else at + .4
    if u < 1 and k > .5:
        c.drawLine(610, G - 290 + 260 * u, 1000, G - 290 + 200 * u, paint(T.acc, 1 - u, 14))
    c.drawRect(skia.Rect(0, G, W, H), paint(T.alt if T.name != "blue" else NAVY))
    for i in range(9):
        x = (i * 160 - (run * 420) % 160) - 40; rr(c, x, G + 120, 90, 14, 7, paint(CREAM, .4))
    x = lerp(-250, 330, outc(lin(t, S[0] + .1, S[0] + 1.1))) + 470 * io(lin(t, at - .45, at + .35)); horse(c, x, G - 215 - 34 * abs(math.sin(t * math.pi * 2)), 430, t * 1.4, T.body, eye=T.eye, sway=1.7, flip=True, rot=12)
    confetti(c, t, at, 800, G - 420, T)


def punch(c, t, S, end, p, T):
    """No picture: the turn of a story, in words that fill the screen (see `film.words_big`). The user swims by."""
    x = lerp(-260, 700, outc(lin(t, S[0], S[0] + 1.6))) + 34 * (t - S[0]); y = 1530 - 40 * abs(math.sin((t - S[0]) * math.pi * 2)); horse(c, x, y, 380, t * 1.2, T.alt if T.name == "cream" else T.body, eye=T.bg, sway=1.5, flip=True, rot=8)
    if p.get("carry") == "work":
        c.save(); c.translate(x + 122, y + 86); c.rotate(7 * math.sin(t * 12.5)); rr(c, -70, 0, 140, 96, 16, paint(T.acc if T.name == "cream" else SKY)); c.drawArc(skia.Rect(-30, -26, 30, 26), 180, 180, False, paint(T.acc if T.name == "cream" else SKY, 1, 11)); c.drawLine(-70, 44, 70, 44, paint(T.bg, 1, 5)); c.restore()


VISUALS = {"swim": swim, "number": number, "heart": heart, "days": days, "calendar": calendar, "window": window, "journey": journey, "stage": stage, "versus": versus, "sunset": sunset, "paper": paper, "clock": clock, "voice": voice, "bubbles": bubbles_, "page": page, "flips": flips, "people": people, "rise": rise, "check": check, "party": party, "finish": finish, "punch": punch}
ONLY = {"stage": "navy", "sunset": "navy", "punch": "cream"}  # visuals made for one tone
HOLD = {"days": 2.0, "calendar": 2.2, "number": 1.8, "flips": 1.3, "bubbles": 3.0, "clock": 1.6, "page": 1.7, "journey": 1.5, "rise": 1.6, "finish": 1.9, "check": 1.9, "voice": 2.2, "versus": 1.8}  # the least seconds that a picture needs
LATE = ("days", "calendar", "number", "flips", "rise", "page", "journey", "finish", "check", "voice", "versus")  # they turn at the last text: the seconds count from it


def sounds(kind, S, end, p):
    """The effects of a visual, on its turns: (second, name, loudness)."""
    a, z = S[0], S[-1]; out = [(a + .05, "swim", .4)]
    n = S[p.get("at", 0)]
    if kind in ("heart", "punch"): out = [(a, "hit", .9)]
    if kind == "number": out = [(a, "swim", .4)] * (len(S) > 1) + [(z + .12, "hit", .9)]
    if kind == "punch": out.append((a + .25, "boom", .9))
    if kind in ("days", "calendar"): out += [(n + .3 + i * .1, "tick", .35) for i in range(14)] + [(n + 1.8, "ding", .7)]
    if kind == "window": out += [(a + .55, "slide", .7), (z + .6, "ding", .7)]
    if kind == "journey": out += [(step(S, 1, 1.1) - .9, "whoosh", .8), (step(S, 1, 1.1) + .3, "hit", .7)]
    if kind == "stage": out += [(step(S, 1, 1.4), "boom", .8), (step(S, 1, 1.4), "crowd", .7)]
    if kind == "versus": out += [(a + .25, "pop", .5), (a + .4, "pop", .5), (z, "boom", .8), (z + .05, "win", .9)]
    if kind == "paper": out = [(a, "slide", .6)] + [(a + .7, "stamp", .9)] * bool(p.get("stamp"))
    if kind == "clock": out += [(a + .6 + i * .5, "pop", .5) for i in range(len(p.get("names", [])[:4]))]
    if kind == "people": out += [(at, "pop", .5) for at in people_at(S, len(p["names"][:6]))]
    if kind == "voice": out.append((z + .6, "rise" if p.get("grow") else "fall", .7))
    if kind == "bubbles": out += [(a + .4 + i * .25, "pop", .5) for i in range(5)] + [(a + 1.6, "hit", .9)]
    if kind == "flips": out += [(a + .6 + i * .25, "flip", .8) for i in range(min(6, int(p["count"])))] + [(z + .15 if len(S) > 1 else a + .9 + min(6, int(p["count"])) * .25, "ding", .6)]
    if kind == "rise": out += [(a + .3 + i * .32, "pop", .6) for i in range(len(p["values"]) - 1)] + [(max(z + .2 if len(S) > 1 else 0, a + .3 + (len(p["values"]) - 1) * .32) + .1, "win", .7)]
    if kind in ("check", "finish"): out += [(z + .45, "ding" if kind == "check" else "boom", .9), (z + .5, "win", .8)]
    if kind == "party": out.append((a + .4, "win", .8))
    return out

"""The film of the year: a checked script becomes scenes on a timeline, and frames.

What an editor would fix by hand is a rule here:
- each text stays long enough to be read once it has stopped moving, and longer when its picture needs time;
- a text comes in only after the one before it is gone, and nothing is drawn over the words;
- a scene lasts whole bars of the music, and its turns land on the beat;
- each line fits the width, and two scenes in a row never have the same background.
"""
from datetime import date

from . import draw
from .draw import *
from .visuals import HOLD, LATE, ONLY, TONES, VISUALS, backdrop, confetti, sounds

FPS, BAR, BEAT, TURN = 30, 2., .5, .72  # TURN: seconds of a transition between two scenes
LEFT, WIDE, HEAD, FOOT = 90, 900, 285, 770  # the area of the words
KINDS = ("wave", "iris", "drop")
LEAST = 40  # the smallest letters, in pixels of a canvas 1080 wide


# ---- words ------------------------------------------------------------------------------------------------

def split(words, n):
    """`n` lines of about the same width, never with a short word left at the end of one when it can go down."""
    if n == 1:
        return [" ".join(words)]
    best, cost = None, 1e18
    for i in range(1, len(words) - n + 2):
        rest = split(words[i:], n - 1); lines = [" ".join(words[:i]), *rest]; ws = [width(x, 100) for x in lines]
        c = max(ws) + (40 if len(words[i - 1]) < 3 else 0) + (200 if min(ws) < .3 * max(ws) else 0)
        if c < cost:
            best, cost = lines, c
    return best


def layout(line, big=150, small=80, room=FOOT - HEAD, face="B600"):
    """The lines of a text: (words, size, strong). The words between two * are the big ones."""
    parts = [(p.strip(), i % 2 == 1) for i, p in enumerate(line.split("*")) if p.strip()] if line.count("*") == 2 else [(line, True)]
    if len(parts) > 1 and not parts[-1][1] and not re_word(parts[-1][0]):  # a full stop alone goes with the word before it
        parts = [*parts[:-2], (parts[-2][0] + parts[-1][0], parts[-2][1])]
    if len(parts) > 1 and not parts[0][1] and len(parts[0][0]) < 4:  # "O", "Mas": too short for a line of its own
        parts = [(f"{parts[0][0]} {parts[1][0]}", True), *parts[2:]]
    rows = []
    for words, strong in parts:
        words = words.split(); most, f = (big, "B800") if strong else (small, face); options = []
        for n in range(1, min(3, len(words)) + 1):
            lines = split(words, n); size = min(most, *(fit(x, WIDE, f, cap=most) for x in lines)); lone = n > 1 and min(width(x, 100) for x in lines) < .3 * max(width(x, 100) for x in lines); options.append((size * (.6 if lone else 1), -n, lines))
        _, _, lines = max(options, key=lambda o: (min(o[0], most * .84), o[1])); size = min(most, *(fit(x, WIDE, f, cap=most) for x in lines))
        rows += [(x, size, strong) for x in lines]
    k = min(1, room / sum(s * 1.12 for _, s, _ in rows))
    return [(x, s * k, strong) for x, s, strong in rows]


def re_word(s):
    return any(ch.isalnum() for ch in s)


def seconds(line):
    """How long a text stays: the time to come in, then the time to read it once it stands still."""
    clean = line.replace("*", "")
    return .42 + .014 * len(clean) + max(1.1, .5 + .19 * len(clean.split()))


def words_at(c, line, t, t0, t1, tone, top=HEAD):
    y = top
    for i, (x, size, strong) in enumerate(layout(line)):
        y += size * (.86 if i == 0 else 1.10); text(c, x, LEFT, y, size, (tone.acc if tone.name == "cream" and i and strong and "*" in line else tone.fg) if strong else tone.soft, t, t0 + i * .07, t1, face="B800" if strong else "B600")


def words_big(c, line, t, t0, t1, tone):
    rows = layout(line, big=300, small=230, room=900, face="B800"); y = 420
    for i, (x, size, strong) in enumerate(rows):
        y += size * (.86 if i == 0 else 1.0); text(c, x, LEFT, y, size, tone.acc if strong and "*" in line else tone.fg, t, t0 + i * .08, t1)


# ---- timeline ---------------------------------------------------------------------------------------------

class Scene:
    """One scene. Its times count from its own start."""
    def __init__(s, draw, bars, kind="", turn="wave", hits=(), mood="full"):
        s.draw, s.bars, s.kind, s.turn, s.hits, s.mood, s.start = draw, bars, kind, turn, list(hits), mood, 0.

    @property
    def length(s):
        return s.bars * BAR


def moment(item, tone, words):
    """The scene of one moment: when each of its texts comes in, and how many bars it lasts."""
    kind, texts, show = item["picture"], item["texts"], item["show"]; S = [.5]; need = [seconds(x) for x in texts]; hold = HOLD.get(kind, 0.)
    if kind in LATE:  # the picture turns at the last text, or at the first one
        need[show.get("at", -1)] = max(need[show.get("at", -1)], hold)
    if kind == "flips":  # its count ends before the second text
        show = {**show, "count": show["times"]}; need[0] = max(need[0] + (hold if len(texts) == 1 else 0), .9 + .25 * min(6, show["times"]) + (hold if len(texts) == 1 else 0))
    if kind == "clock" and len(texts) == 1:
        need[0] = max(need[0], 3.4)
    for n in need[:-1]:
        S.append(math.ceil((S[-1] + n + .35) / BEAT) * BEAT)
    bars = max(2, math.ceil((max(S[-1] + need[-1], S[0] + hold + .4) + .35) / BAR)); end = bars * BAR - .3
    if len(S) > 1 and (spare := math.floor((end - S[-1] - need[-1]) / BEAT / 2)) > 0:  # what is left goes to all of them
        S = [S[0]] + [x + spare * BEAT * i / (len(S) - 1) // BEAT * BEAT for i, x in enumerate(S[1:], 1)]
    picture = VISUALS[kind]

    def draw(c, t):
        backdrop(c, t + 5, tone); picture(c, t, S, end, show, tone)
        for i, line in enumerate(texts):
            (words_big if kind == "punch" else words_at)(c, line, t, S[i], S[i + 1] - .38 if i + 1 < len(S) else None, tone)
        if item["part"] == "missed":
            text(c, words["missed"], LEFT, 205, 60, tone.acc, t, .15, face="B600")
        if show.get("span"):
            first, last = (words["months"][m - 1] for m in show["span"]); line = words["span"].format(first=first, last=last) if first != last else first
            text(c, line, LEFT, 1800, min(48, fit(line, WIDE, "B600")), tone.soft, t, S[0] + .4, face="B600")
    hits = sounds(kind, S, end, show); scene = Scene(draw, bars, kind, hits=hits, mood="break" if item["part"] == "missed" else "drive" if kind in ("calendar", "punch", "party", "finish") else "full")
    scene.tone, scene.month = tone, int(item["when"][5:]) if item["part"] == "year" and item["when"] else None
    return scene


def tones(items):
    """A background for each scene, never the same twice in a row."""
    out, order = [], ("cream", "blue", "navy")
    for i, item in enumerate(items):
        fixed = ONLY.get(item["picture"]); after = ONLY.get(items[i + 1]["picture"]) if i + 1 < len(items) else "blue"; last = out[-1] if out else "blue"
        free = [n for n in order if n not in (last, after)] or [n for n in order if n != last]
        out.append(fixed or min(free, key=lambda n: (out.count(n), order.index(n))))
    return [TONES[n] for n in out]


YS = fit("20", 900, cap=1200)


def digits(c, t, t0, old, new, col, middle=None):
    """The year in two rows, each digit turning from the old one to the new one."""
    for i in range(4):
        row = new[:2] if i < 2 else new[2:]; x = LEFT + (shape(row, YS)[0][1][1] if i % 2 else 0); y = 800 if i < 2 else 1440
        if i == 2 and middle:
            middle()
        q = spring(t - t0 - i * .25, 1.7, .62) if old[i] != new[i] else 1; c.save(); c.clipRect(skia.Rect(x - 30, y - YS * .78, x + YS * .8, y + YS * .06))
        if q < 1.2 and old[i] != new[i]:
            text(c, old[i], x, y - q * YS * .98, YS, col)
        text(c, new[i], x, y + (1 - q) * YS * .98, YS, col); c.restore()


def opening(year, line):
    """The logo draws itself, fills with water, and the film goes in through its eye."""
    def inside(c, t):
        water(c, t + 3, "blue"); bubbles(c, t, a=.4)
        if t > 3.9:
            hx = lerp(1560, 700, outc(lin(t, 4.5, 6.6))) - 40 * lin(t, 6.6, 8.2)
            digits(c, t, 4., "1" + "0" * 3 if year[0] != "1" else "2000", year, CREAM, lambda: horse(c, hx, 960, 1040, t, DEEP, eye=CREAM, sway=1.3, rot=-6 + 4 * math.sin(t * 1.6), blink=1 if 6.5 < t < 6.62 else 0))
            text(c, line, LEFT, 1690, min(96, fit(line, WIDE)), CREAM, t, 5.3)

    def draw(c, t):
        if t >= 4.02:
            return inside(c, t)
        water(c, t + 3, "mid"); bubbles(c, t + 2, a=.55 * lin(t, .2, 1.2), burst=.6); k0 = 1050 / 397; cx, cy = 540, 930
        z = math.exp(math.log(75) * inx(lin(t, 3.2, 4.02))) * (1 - .05 * math.sin(math.pi * lin(t, 2.95, 3.4))); sw = io(lin(t, 2.7, 3.3)) * .8
        ec = horse_pts(t, sw, lin(t, 2.7, 3.2))[3].mean(0) * k0 + [cx, cy]; kz = ioq(lin(t, 3.2, 3.95)); px, py = lerp(ec[0], 540, kz), lerp(ec[1], 960, kz)
        c.save(); c.translate(px, py); c.scale(z, z); c.translate(-ec[0], -ec[1])
        if t < 2.95:
            c.save(); c.translate(cx, cy); c.scale(k0, k0); al = 1 - lin(t, 2.5, 2.95)
            for i, (P, a, b) in enumerate(zip(LOGO, (.15, 1.05, .55, 1.7), (1.95, 2., 2.05, 2.2))):
                q = io(lin(t, a, b)); T = trim(np.roll(P, -(len(P) // 3 if i == 0 else 0), 0), 0, q)
                if T is not None:
                    pa = poly(T, False); c.drawPath(pa, paint(SKY, .55 * al, 9, blur=6)); c.drawPath(pa, paint(CREAM, al, 2.6))
                    if q < 1:
                        c.drawCircle(*map(float, T[-1]), 4.2, paint(CREAM)); c.drawCircle(*map(float, T[-1]), 11, paint(SKY, .7, blur=7))
            c.restore()
        if t > 1.85:
            lv = lerp(1500, 330, io(lin(t, 1.85, 2.8))); pa = skia.Path(); pa.moveTo(-200, 2200); pa.lineTo(-200, lv)
            for x in range(-200, 1300, 20):
                pa.lineTo(x, lv + 26 * math.sin(x * .011 + t * 9) + 12 * math.sin(x * .023 - t * 7))
            pa.lineTo(1300, 2200); pa.close(); c.save()
            if t < 2.85:
                c.clipPath(pa, skia.ClipOp.kIntersect, True)
            horse(c, cx, cy, 1050, t, CREAM, sway=sw, flut=lin(t, 2.7, 3.2)); c.restore()
        c.restore()
        if t > 3.2:
            c.save(); pa = skia.Path(); pa.addCircle(px, py, 8.9 * k0 * z); c.clipPath(pa, skia.ClipOp.kIntersect, True); inside(c, t); c.restore()
    return Scene(draw, 4, "opening", "", [(.15, "draw", .7), (1.85, "fill", .9), (2.8, "pop", .8), (3.3, "whoosh", 1.), (4., "boom", 1.), *((4.25 + i * .25, "tick", .8) for i in range(3)), (4.9, "swim", .6)], "intro")


def coming(old, new, items):
    """The year turns, goes up, and what comes in the next one is listed."""
    gap = 1.5; first = 2.; lists = [(i["small"], layout(i["big"], big=128, room=250)) for i in items]; bars = math.ceil((first + gap * len(items) + 1.2) / BAR)

    def draw(c, t):
        water(c, t, "blue"); bubbles(c, t, a=.4, burst=.8); z = ioq(lin(t, 1.2, 1.9)); s = lerp(1, .32, z); c.save(); c.translate(lerp(0, 61, z), lerp(0, 84, z)); c.scale(s, s)
        digits(c, t, -.4 if t < 0 else 0., old, new, CREAM) if z < .02 else (text(c, new[:2], 90, 800, YS, CREAM), text(c, new[2:], lerp(90, 90 + width(new[:2], YS) + YS * .03, z), lerp(1440, 800, z), YS, CREAM)); c.restore()
        horse(c, lerp(lerp(1400, 870, outc(lin(t, .4, 1.3))), 900, z), lerp(1120, 370, z), lerp(700, 330, z), t, mix(DEEP, CREAM, z), eye=CREAM if z < .5 else BLUE, sway=1.4, rot=-5)
        y = 640 + (3 - len(items)) * 130
        for i, (small, rows) in enumerate(lists):
            t0 = first + i * gap; size = min(x[1] for x in rows); lead = min(88, size / 1.2, fit(small, WIDE, "B600")); text(c, small, LEFT, y, lead, "#EAF1FF", t, t0, face="B600")
            for line, _, _ in rows:
                y += size * 1.0 if line == rows[0][0] else size * 1.02; text(c, line, LEFT, y, size, CREAM, t, t0 + .1)
            y += 74
            if i < len(items) - 1:
                c.drawLine(LEFT, y, LEFT + WIDE * outx(lin(t, t0, t0 + .7)), y, paint(CREAM, .35, 4))
            y += 130
    return Scene(draw, bars, "coming", "cut", [(0., "boom", 1.), (.02, "win", .7), *((first + i * gap, "pop", .6) for i in range(len(items)))], "finale")


def goodbye(line):
    def draw(c, t):
        c.clear(C(CREAM)); q = spring(t - .1, .9, .74); y = lerp(2300, 800, q)
        for i in range(3):
            k = lin(t, 2. + i * .13, 3.6 + i * .13)
            if 0 < k < 1:
                c.drawCircle(540, 800, 300 + 720 * outc(k), paint(BLUE, .35 * (1 - k), 10 * (1 - k) + 1))
        horse(c, 545, y, 900 * (1 + .012 * math.sin(t * 2.4)) * (1 + .05 * math.exp(-abs(t - 2) * 6) * (t > 2)), t, BLUE, eye=CREAM, sway=1.1 * (1 - .55 * lin(t, 3, 5)), rot=8 * (1 - min(1, q)), blink=1 if 3.9 < t < 4.02 else 0)
        text(c, line, 540, 1500, min(110, fit(line, WIDE)), NAVY, t, 2., align="c"); text(c, "seahorse", 540, 1690, 64, BLUE, t, 3., align="c")
    return Scene(draw, 3, "goodbye", "wave", [(.3, "swim", .6), (2., "hit", .9)], "out")


class Film:
    def __init__(s, script, words):
        """`words`: the few texts that are the same in each film: opening, missed, goodbye, months."""
        year = str(script["year"]); after = str(script["year"] + 1); s.words = words; items = script["scenes"]
        body = [moment(item, tone, words) for item, tone in zip(items, tones(items))]
        for i, scene in enumerate(body):
            scene.turn = KINDS[i % len(KINDS)]
            scene.item = items[i]
        s.scenes = [opening(year, words["opening"]), *body, coming(year, after, script["next"]), goodbye(words["goodbye"])]; t = 0.
        for scene in s.scenes:
            scene.start = t; t += scene.length
        s.total = t; s.body = body
        s.events = [(scene.start + at, name, loud) for scene in s.scenes for at, name, loud in scene.hits] + [(x.start - .36, "whoosh", .75) for x in s.scenes[1:] if x.turn != "cut"]

    # ---- the line of the months ----
    def months(s, c, t, tone):
        dated = [x for x in s.body if x.month]
        if not dated:
            return
        end = dated[-1].start + dated[-1].length - .3; m = v = 0.; name = dated[0].month
        if not dated[0].start < t < end + .5:
            return
        for x in dated:
            k = lin(t, x.start, x.start + .95)
            if k > 0:
                m = lerp(m, x.month - .5, io(k)); v = math.sin(math.pi * k); name = x.month if k > .5 else name
        a = outx(lin(t, dated[0].start + .1, dated[0].start + 1)); y = 150; X = lambda q: LEFT + q * 75; fg, acc = tone.fg, BLUE if tone.name == "cream" else CREAM
        c.save(); c.translate(0, -inx(lin(t, end, end + .4)) * 260); c.drawLine(X(0), y, X(12 * a), y, paint(fg, .25, 5)); c.drawLine(X(0), y, X(m * a), y, paint(acc, 1, 5))
        for i in range(13):
            if a * 12 >= i - .01:
                c.drawCircle(X(i), y, 5.5 if i <= m else 4, paint(acc if i <= m else fg, 1 if i <= m else .35))
        horse(c, X(m), y - 52, 88, t + m * 2, acc, sway=1.6, flip=True, rot=v * 14, a=lin(t, dated[0].start + .2, dated[0].start + .4))
        label = s.words["months"][name - 1]; w = width(label, 44, "B600", -.01); text(c, label, cl(X(m) - w / 2, LEFT, 990 - w), y + 62, 44, acc, face="B600", track=-.01); c.restore()

    def _one(s, c, scene, t):
        scene.draw(c, t - scene.start)
        if getattr(scene, "month", None):
            s.months(c, t, scene.tone)

    def frame(s, c, t):
        i = max(j for j, x in enumerate(s.scenes) if t >= x.start); turn = None
        for j in range(1, len(s.scenes)):
            if s.scenes[j].turn != "cut" and abs(t - s.scenes[j].start) < TURN / 2:
                i, turn = j, s.scenes[j].turn
                break
        if not turn:
            return s._one(c, s.scenes[i], t)
        old, new = s.scenes[i - 1], s.scenes[i]; k = lin(t, new.start - TURN / 2, new.start + TURN / 2)
        if turn.startswith("push"):
            e = ioq(k); d = -1 if turn == "push" else 1
            for x, off in ((old, d * e * W), (new, -d * (1 - e) * W)):
                c.save(); c.translate(off, 0); c.clipRect(skia.Rect(0, 0, W, H)); s._one(c, x, t); c.restore()
            return
        s._one(c, old, t); c.save()
        if turn == "wave":
            for q, col in ((k * 1.28, SKY), (k * 1.28 - .10, BLUE)):
                c.drawPath(_wave(io(cl(q)), t), paint(col))
            c.clipPath(_wave(io(cl(k * 1.28 - .22)), t), skia.ClipOp.kIntersect, True)
        elif turn == "drop":
            y = lerp(-300, H + 300, io(k)); pa = skia.Path(); pa.moveTo(-10, -400); pa.lineTo(-10, y)
            for x in range(-10, W + 31, 20):
                pa.lineTo(x, y + 150 * math.sin(math.pi * k) * (1 - ((x - 540) / 540) ** 2) + 30 * math.sin(x * .012 + t * 8))
            pa.lineTo(W + 10, -400); pa.close(); pb = skia.Path(pa); pb.offset(0, 90 * math.sin(math.pi * k)); c.drawPath(pb, paint(SKY)); c.clipPath(pa, skia.ClipOp.kIntersect, True)
        else:
            r = 1750 * io(k) ** 1.5; c.drawCircle(540, 1200, r * 1.12 + 26 * (k > 0), paint(SKY)); pa = skia.Path(); pa.addCircle(540, 1200, r); c.clipPath(pa, skia.ClipOp.kIntersect, True)
        s._one(c, new, t); c.restore()

    def fast(s, t):
        """The moments with motion blur: the transitions and the dive through the eye."""
        return 3.25 <= t < 4.35 or any(x.turn != "cut" and abs(t - x.start) < TURN / 2 for x in s.scenes[1:])


def _wave(k, t, amp=70):
    y = lerp(H + 240, -260, k); pa = skia.Path(); pa.moveTo(-10, H + 400); pa.lineTo(-10, y)
    for x in range(-10, W + 31, 20):
        pa.lineTo(x, y + amp * math.sin(x * .0062 + t * 5) + amp * .4 * math.sin(x * .017 - t * 7))
    pa.lineTo(W + 10, H + 400); pa.close()
    return pa


class Painter:
    """Draws frames of a film as RGBA pixels, `wide` pixels wide."""
    def __init__(s, film, wide=1080, blur=8):
        s.film, s.blur, s.k = film, blur, wide / W; s.wide, s.high = wide, wide * 16 // 9; s.px = np.zeros((s.high, wide, 4), np.uint8); s.surface = skia.Surface(s.px)

    def draw(s, t):
        c = s.surface.getCanvas(); c.save(); c.scale(s.k, s.k); s.film.frame(c, t); c.restore()

    def at(s, t):
        if s.blur < 2 or not s.film.fast(t):
            s.draw(t); return s.px
        total = np.zeros(s.px.shape, np.uint16)
        for j in range(s.blur):
            s.draw(t + (j / s.blur - .5) * .6 / FPS); total += s.px
        return (total // s.blur).astype(np.uint8)


def proof(script, words):
    """Draws each scene in small before the film is made. What it finds goes back to the writer of the script."""
    bad, film = [], Film(script, words)
    for a, b in zip(film.body, film.body[1:]):
        if a.tone is b.tone:
            bad.append(f"`{a.kind}` and `{b.kind}` have the same background: put another scene between them.")
    px = np.zeros((160, 90, 4), np.uint8); c = skia.Surface(px).getCanvas()
    for scene in film.scenes[1:]:
        draw.SEEN = set()
        try:
            for i in range(int(scene.length * 4)):
                c.save(); c.scale(90 / W, 90 / W); scene.draw(c, i / 4); c.restore()
            small = {x for x, size in draw.SEEN if size < LEAST and x.strip()}; strange = {ch for x, _ in draw.SEEN for ch in missing(x)}
            bad += [f"`{scene.kind}`: \"{x}\" is too long, and its letters come out too small. Make it shorter." for x in sorted(small)]
            if strange:
                bad.append(f"`{scene.kind}`: the film cannot draw {' '.join(sorted(strange))}. Write it with other letters.")
        except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, AttributeError) as error:
            bad.append(f"`{scene.kind}` cannot be drawn with this `show` ({error}).")
        finally:
            draw.SEEN = None
    return bad

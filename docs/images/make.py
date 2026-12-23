"""Draws the pictures of the documentation, each for a light and a dark page.   python docs/images/make.py   (numpy only)
data.json: samples of public tables: NASA/JPL small bodies, AME2020 nuclear masses, Torres et al. 2010 binary stars, CDC NHANES blood counts."""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = dict(light=dict(bg="#ffffff", ink="#191919", soft="#666666", line="#d9d9d9", card="#f5f6f8", c1="#257de0", c2="#f47230", c3="#00b894", tint="#e8f1fc", warm="#fdeee6", good="#00795f", bad="#c2470d"),
             dark=dict(bg="#0d1117", ink="#efefef", soft="#a0a4aa", line="#363b42", card="#171c23", c1="#338ced", c2="#e76624", c3="#00a888", tint="#14263b", warm="#33201a", good="#00a888", bad="#e76624"))
esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Pic:
    def __init__(s, w, h, c, title):
        s.w, s.h, s.c, s.title, s.o = w, h, c, title, []

    def text(s, x, y, t, size=14, fill="ink", bold=False, at="start", mono=False):
        s.o.append('<text x="%.1f" y="%.1f" font-size="%g" fill="%s"%s text-anchor="%s"%s>%s</text>' % (x, y, size, s.c[fill], ' font-weight="600"' if bold else "", at, ' font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"' if mono else "", esc(t)))

    def box(s, x, y, w, h, fill="card", r=8, edge=None):
        s.o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%g" fill="%s"%s/>' % (x, y, w, h, r, s.c[fill], ' stroke="%s"' % s.c[edge] if edge else ""))

    def line(s, x1, y1, x2, y2, col="line", w=1, dash=False, head=False):
        s.o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%g"%s%s/>' % (x1, y1, x2, y2, s.c[col], w, ' stroke-dasharray="6 4"' if dash else "", ' marker-end="url(#a)"' if head else ""))

    def dot(s, x, y, r=4, col="c1", op=1.0):
        s.o.append('<circle cx="%.1f" cy="%.1f" r="%g" fill="%s"%s/>' % (x, y, r, s.c[col], ' fill-opacity="%g"' % op if op < 1 else ""))

    def save(s, name, mode):
        head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">' % (s.w, s.h, s.w, s.h, esc(s.title).replace('"', "&quot;"))
        arrow = '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="%s"/></marker></defs>' % s.c["soft"]
        open(os.path.join(HERE, "%s-%s.svg" % (name, mode)), "w", encoding="utf8", newline="\n").write("\n".join([head, "<title>%s</title>" % esc(s.title), arrow, '<rect width="100%%" height="100%%" fill="%s"/>' % s.c["bg"]] + s.o + ["</svg>", ""]))


def laws(c):
    """four laws the program found, on the numbers themselves"""
    p = Pic(920, 660, c, "Four laws found by the program, drawn on the data"); D = {k: np.array(v) for k, v in json.load(open(os.path.join(HERE, "data.json"))).items()}
    k, n, t, b = D["kepler"], D["nuclei"], D["torres"], D["blood"]; tick = lambda v: ("%g" % v) if abs(v) < 1e3 else format(int(v), ",")
    panels = [
        ("Asteroids: Kepler's third law", "a = per_y^0.6666666667", "period, years", "distance a, AU", k[:, 1], k[:, 0], True, [1, 10, 100, 1000, 10000], [1, 10, 100, 1000], lambda x: x ** (2 / 3)),
        ("Stars: radius, temperature, power", "ln|Rad| = -2 ln|Teff| + 1.151292546 logL + 17.3233", "10^(logL / 2) / Teff^2, scaled", "radius, suns", np.exp(1.151292546 * t[:, 2] - 2 * np.log(t[:, 1]) + 17.3233), t[:, 0], True, [0.3, 1, 3, 10], [0.3, 1, 3, 10], lambda x: x),
        ("Atomic nuclei: binding energy", "binding_per_A = 782.347 N/A - mass_excess/A + 7288.97106", "neutrons per nucleon, N / A", "binding + mass excess per A, keV", n[:, 1] / n[:, 0], n[:, 3] + n[:, 4] / n[:, 0], False, [0.2, 0.4, 0.6, 0.8], [7400, 7600, 7800, 8000], lambda x: 782.347 * x + 7288.97106),
        ("Blood: haematocrit", "HCT = 0.1 * RBC * MCV", "red cells x cell volume / 10", "haematocrit, %", b[:, 0] * b[:, 1] / 10, b[:, 2], False, [30, 35, 40, 45, 50], [30, 35, 40, 45, 50], lambda x: x)]
    for i, (name, law, xl, yl, x, y, lg, xt, yt, f) in enumerate(panels):
        ox, oy = 20 + 455 * (i % 2), 14 + 325 * (i // 2); p.box(ox, oy, 435, 305); p.text(ox + 18, oy + 28, name, 16, bold=True); p.text(ox + 18, oy + 49, law, 12, "soft", mono=True)
        x0, y0, w, h = ox + 66, oy + 80, 345, 170; tr = np.log10 if lg else (lambda v: np.asarray(v, float)); lo, hi = tr(min(x.min(), xt[0])), tr(max(x.max(), xt[-1])); bo, to = tr(min(y.min(), yt[0])), tr(max(y.max(), yt[-1])); X = lambda v: x0 + w * (tr(v) - lo) / (hi - lo); Y = lambda v: y0 + h - h * (tr(v) - bo) / (to - bo)
        for v in yt: p.line(x0, Y(v), x0 + w, Y(v)); p.text(x0 - 8, Y(v) + 4, tick(v), 11, "soft", at="end")
        for v in xt: p.text(X(v), y0 + h + 17, tick(v), 11, "soft", at="middle")
        p.text(x0 + w / 2, y0 + h + 37, xl, 12, "soft", at="middle"); p.text(ox + 18, y0 - 14, yl, 12, "soft"); e = np.array([x.min(), x.max()]); p.line(X(e[0]), Y(f(e[0])), X(e[1]), Y(f(e[1])), "c2", 2)
        for u, v in zip(x, y): p.dot(X(u), Y(v), 2.6, "c1", 0.45)
    return p


def how(c):
    """the way of a table through the program"""
    p = Pic(920, 520, c, "How the program works: read the rounding, build formulas, quick screen, strict judge, remove repeats"); W, H = 164, 138
    steps = [("1  Read the numbers", ["How was each column", "rounded? 43.1 means", "43.05 to 43.15"]), ("2  Build formulas", ["Sums, products, powers,", "roots, logs, angles;", "simple shapes first"]), ("3  Quick screen", ["Millions of formulas,", "each tried on a few", "random rows"]),
             ("4  Strict judge", ["Evidence in bits,", "minus every cost;", "at least 10 must be left"]), ("5  Remove repeats", ["What follows from", "simpler laws is", "left out"])]
    p.text(20, 34, "From a table to its laws", 20, bold=True)
    for i, (a, b) in enumerate(steps):
        x = 20 + i * 179; p.box(x, 60, W, H, "tint" if i == 3 else "card", edge="c1" if i == 3 else None); p.text(x + 14, 88, a, 14, bold=True)
        for j, l in enumerate(b): p.text(x + 14, 116 + 20 * j, l, 12.5, "soft")
        if i < 4: p.line(x + W + 1, 129, x + 178, 129, "soft", 1.5, head=True)
    p.text(20, 244, "Guards against false laws", 16, bold=True)
    for i, (a, b) in enumerate([("A twin table", ["The same search runs on a copy whose", "numbers were moved by 2 to 6 last digits.", "No exact law should be there; what is", "found there raises the bar."]),
                                ("An ordinary rival", ["Is a smooth relation with free errors", "a better description? Then the formula", "is not accepted."]),
                                ("Every part must pay", ["Each column, each digit of a constant and", "each formula tried costs bits. A part that", "does not earn them is dropped, or the", "whole law is."])]):
        x = 20 + i * 300; p.box(x, 260, 280, 128); p.text(x + 14, 286, a, 14, bold=True)
        for j, l in enumerate(b): p.text(x + 14, 310 + 19 * j, l, 12.5, "soft")
    p.text(20, 430, "What comes out", 16, bold=True); p.box(20, 446, 880, 54)
    p.text(36, 478, "a = per_y^0.6666666667", 14, mono=True, bold=True); p.text(250, 478, "[power; 99.99 % of 400000 rows; 2771 bits]", 13, "soft", mono=True); p.text(884, 478, "formula, share of rows, evidence", 12.5, "soft", at="end"); return p


def rounding(c):
    """a law is asked only what the printed digits can answer"""
    p = Pic(920, 330, c, "A printed number is an interval; a row agrees when the formula's interval and the printed one touch"); p.text(20, 34, "A printed number is an interval", 20, bold=True); p.text(20, 58, "HCT = 0.1 * RBC * MCV, three made-up rows. A row agrees when the two bars overlap.", 13.5, "soft")
    rows = [("RBC 4.86,  MCV 88.7", 0.1 * 4.86 * 88.7, 0.1 * (0.005 * 88.7 + 0.05 * 4.86), 43.1), ("RBC 5.02,  MCV 90.1", 0.1 * 5.02 * 90.1, 0.1 * (0.005 * 90.1 + 0.05 * 5.02), 45.3), ("RBC 4.41,  MCV 92.3", 0.1 * 4.41 * 92.3, 0.1 * (0.005 * 92.3 + 0.05 * 4.41), 41.2)]; mid, s = 470, 420
    p.box(560, 74, 14, 10, "c1", 3); p.text(580, 84, "printed HCT, half a digit each way", 12.5, "soft"); p.box(560, 92, 14, 10, "c2", 3); p.text(580, 102, "formula, with the rounding of its inputs", 12.5, "soft")
    for i, (name, v, e, h) in enumerate(rows):
        y = 128 + 62 * i; X = lambda q: mid + s * (q - h); ok = abs(v - h) <= e + 0.05; p.line(20, y - 12, 900, y - 12); p.text(20, y + 22, name, 13, mono=True); p.box(X(h - 0.05), y + 2, 0.1 * s, 10, "c1", 4); p.box(X(v - e), y + 20, 2 * e * s, 10, "c2", 4)
        p.text(X(h) + 30, y + 11, "%.1f" % h, 11.5, "soft"); p.text(X(v + e) + 8, y + 29, "%.2f +/- %.2f" % (v, e), 11.5, "soft"); p.text(900, y + 22, "agrees" if ok else "misses", 13.5, bold=True, at="end")
    p.text(20, 316, "Misses are allowed on some rows (typing errors, exceptions); the share of rows that agree is printed with every law.", 12.5, "soft"); return p


def judge(c):
    """evidence minus costs, a real case: 20 nuclei"""
    p = Pic(920, 330, c, "The judge's account for one law on 20 rows: 122.9 bits of evidence, 49.8 left after all costs, 10 needed"); p.text(20, 34, "The judge keeps an account in bits", 20, bold=True); p.text(20, 58, "binding_per_A = 782.347 * N / A - mass_excess / A + 7288.97106, found in 20 rows of the table of nuclei", 13, "soft")
    q = [("Evidence: 20 of 20 rows agree", 0, 122.9, "c1", "122.9"), ("Constants and functions", 64.8, 122.9, "c2", "-58.1"), ("2,299 formulas tried so far", 53.6, 64.8, "c2", "-11.2"), ("Ways to write and to read it", 49.7, 53.6, "c2", "-3.9"), ("Left: accepted", 0, 49.8, "c1", "49.8")]; x0, s = 260, 4.6
    for i, (name, a, b, col, v) in enumerate(q):
        y = 84 + 42 * i; p.text(244, y + 16, name, 13, bold=i in (0, 4), at="end"); p.box(x0 + s * a, y, max(s * (b - a), 3), 22, col, 4); p.text(x0 + s * b + 9, y + 16, v, 13, bold=i in (0, 4))
        if i < 4: e = q[i + 1]; xx = x0 + s * (b if i == 0 else a); p.line(xx, y + 22, xx, y + 42, "line", 1)
    p.line(x0, 78, x0, 280); p.line(x0 + 10 * s, 78, x0 + 10 * s, 290, "soft", 1.5, dash=True); p.text(x0 + 10 * s + 6, 296, "10 bits needed", 12, "soft")
    p.text(20, 320, "Each bit halves the probability of such agreement under a simple model of chance. The real rate of false laws was measured.", 12.5, "soft"); return p


def rivals(c, ours=None):
    """tables no program had seen"""
    p = Pic(920, 230, c, "Known laws named in 14 tables none of the programs had seen, of 89: ours 52, Virtual 16, TaCLe 13"); p.text(20, 34, "Known laws found in 14 tables the program had never seen", 20, bold=True); p.text(20, 58, "Laws named with their columns, of 89 in the documentation of the tables. First run of the program on them.", 13, "soft")
    for i, (n, v, col) in enumerate([("mlcodec-auto", 52, "c1"), ("Virtual 0.2.2", 16, "soft"), ("TaCLe 1.2.2", 13, "soft")]):
        y = 84 + 42 * i; p.text(134, y + 16, n, 13.5, bold=not i, at="end"); p.box(146, y, 7.6 * v, 22, col, 4); p.text(146 + 7.6 * v + 9, y + 16, v, 14, bold=not i)
    p.line(146, 78, 146, 196); p.text(20, 218, "Virtual is made for compression and TaCLe for spreadsheets. On spreadsheets a fourth program, Auto-Relate, is ahead of this one.", 12.5, "soft"); return p


def search(c):
    """the search at work, animated: three formulas tried on the same asteroids, those with a period below 10 years; every number is worked out here from data.json"""
    a, t = np.array(json.load(open(os.path.join(HERE, "data.json")))["kepler"]).T; a, t = a[t < 10], t[t < 10]; ha, ht = 0.0005, 0.005; k, m = np.polyfit(t, a, 1); r = (a / np.sqrt(t)).mean()
    tries = [("a = %.3f * per_y + %.3f" % (k, m), k * t + m, k * ht), ("a = %.3f * sqrt(per_y)" % r, r * np.sqrt(t), r * ht / (2 * np.sqrt(t))), ("a = per_y^(2/3)", t ** (2 / 3), 2 / 3 * t ** (-1 / 3) * ht)]
    hit = [np.abs(a - y) <= ha + h for _, y, h in tries]; rows = [0, 1, 2, 3, 4, 5, 6, 9]; n = [int(h.sum()) for h in hit]
    p = Pic(920, 400, c, "The search at work on %d asteroids: a straight line agrees with %d rows, a square root with %d, a = per_y^(2/3) with %d" % (len(a), *n)); p.text(20, 34, "The search at work: which formula can be exactly true?", 20, bold=True)
    p.text(20, 58, "Orbits of %d asteroids with periods below 10 years (NASA/JPL): period per_y in years, mean distance a in astronomical units." % len(a), 13, "soft")
    for x, s in ((90, "per_y"), (190, "a, printed"), (330, "a, by the formula")): p.text(x, 128, s, 13, "soft", at="end")
    for i, j in enumerate(rows): p.text(90, 154 + 26 * i, "%.2f" % t[j], 14, at="end", mono=True); p.text(190, 154 + 26 * i, "%.3f" % a[j], 14, at="end", mono=True)
    p.line(20, 136, 400, 136); p.text(480, 128, "rows that agree, of %d" % len(a), 13, "soft")
    for q, (name, y, h) in enumerate(tries):
        p.o.append('<g class="s%d">' % q); p.text(20, 96, name, 19, "c1" if q == 2 else "ink", bold=True, mono=True)
        for i, j in enumerate(rows): ok = hit[q][j]; p.text(330, 154 + 26 * i, "%.3f" % y[j], 14, "ink" if ok else "soft", at="end", mono=True); p.text(352, 154 + 26 * i, "agrees" if ok else "no", 13, "good" if ok else "bad", bold=True)
        p.o.append("</g>"); Y = 146 + 62 * q; p.o.append('<g class="b%d">' % q); p.text(480, Y + 12, name, 13.5, mono=True); p.box(480, Y + 20, 340, 14, "card", 4); p.box(480, Y + 20, max(340 * n[q] / len(a), 2), 14, "c3" if q == 2 else "c2", 4); p.text(830, Y + 32, n[q], 14, bold=q == 2); p.o.append("</g>")
    p.o.append('<g class="b2">'); p.text(480, 352, "Kept: Kepler's third law", 15, "good", bold=True); p.o.append("</g>")
    p.text(20, 386, "A row agrees when both numbers can be the same before rounding. The program sees only the numbers; of millions of formulas tried, three are shown.", 12.5, "soft")
    p.o.append("""<style>.s1,.s2,.b1,.b2{opacity:0}.s0{animation:s0 11s linear infinite}.s1{animation:s1 11s linear infinite}.s2{animation:s2 11s linear infinite}.b1{animation:b1 11s linear infinite}.b2{animation:b2 11s linear infinite}
@keyframes s0{0%,24%{opacity:1}25%,99%{opacity:0}100%{opacity:1}}@keyframes s1{0%,25%{opacity:0}26%,48%{opacity:1}49%,100%{opacity:0}}@keyframes s2{0%,49%{opacity:0}50%,97%{opacity:1}99%,100%{opacity:0}}
@keyframes b1{0%,26%{opacity:0}29%,96%{opacity:1}98%,100%{opacity:0}}@keyframes b2{0%,50%{opacity:0}53%,96%{opacity:1}98%,100%{opacity:0}}
@media (prefers-reduced-motion:reduce){.s0,.s1,.s2,.b1,.b2{animation:none}.s0,.s1{opacity:0}.s2,.b1,.b2{opacity:1}}</style>"""); return p


if __name__ == "__main__":
    for f in (laws, search, how, rounding, judge, rivals):
        for mode, c in MODES.items(): f(c).save(f.__name__, mode)

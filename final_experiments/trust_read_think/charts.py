"""Shared inline-SVG chart helpers and palette for the Trust/Read/Think HTML reports."""


INK, MUTED, FAINT, GRID = "#13233A", "#56677F", "#8794A8", "#E2E8F0"
NAVY, BLUE, SKY, PALE, GRAY = "#0B2545", "#1F5FAD", "#5B9BE0", "#B9D3F2", "#A3ADBB"



def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tx(x, y, s, size=12, color=MUTED, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{esc(s)}</text>')


def legend(items, x, y, w=680):
    out, cx, cy = [], x, y
    for name, col, kind in items:
        wd = 30 + 6.6 * len(name)
        if cx + wd > w - 8:
            cx, cy = x, cy + 18
        if kind == "line":
            out.append(f'<line x1="{cx}" x2="{cx + 18}" y1="{cy - 4}" y2="{cy - 4}" stroke="{col}" stroke-width="2.5"/>')
        elif kind == "dash":
            out.append(f'<line x1="{cx}" x2="{cx + 18}" y1="{cy - 4}" y2="{cy - 4}" stroke="{col}" stroke-width="2" '
                       f'stroke-dasharray="4 3"/>')
        else:
            out.append(f'<rect x="{cx}" y="{cy - 10}" width="12" height="12" rx="2" fill="{col}"/>')
        out.append(tx(cx + (24 if kind != "box" else 18), cy, name, 12, INK))
        cx += wd
    return "".join(out), cy


def bars(labels, series, lo, hi, ticks, h=290, w=680, sub=None, fmt="{:.2f}", ref=None):
    leg, ly = legend([(n, c, "box") for n, c, _ in series] + ([(ref[1], FAINT, "dash")] if ref else []), 52, 16, w)
    two = any(str(l).startswith("RewardBench 2 ") for l in labels)
    L, Rr, T, B = 52, 10, ly + 22, 58 if two else 46
    h = h + (12 if two else 0)
    pw, ph = w - L - Rr, h - T - B
    y = lambda v: T + ph * (1 - (v - lo) / (hi - lo))
    out = [leg]
    for t in ticks:
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/>')
        out.append(tx(L - 8, y(t) + 4, fmt.format(t), 11, FAINT, "end"))
    gw = pw / len(labels)
    bw = min(30, (gw - 20) / len(series) - 3)
    for i, lab in enumerate(labels):
        gx = L + gw * i + (gw - (bw + 3) * len(series)) / 2
        for k, (n, col, vals) in enumerate(series):
            v = vals[i]
            x0, top = gx + k * (bw + 3), y(max(min(v, hi), lo))
            out.append(f'<rect x="{x0:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(y(lo) - top, 1):.1f}" rx="3" '
                       f'fill="{col}"><title>{esc(n)} · {esc(lab)}: {fmt.format(v)}</title></rect>')
            out.append(tx(x0 + bw / 2, top - 5, fmt.format(v), 10, INK, "middle"))
        lines = ["RewardBench 2", lab[14:]] if str(lab).startswith("RewardBench 2 ") else [lab]
        for li, line in enumerate(lines):
            out.append(tx(L + gw * i + gw / 2, h - B + 18 + 14 * li, line, 12.5 if li == len(lines) - 1 else 11,
                          INK if li == len(lines) - 1 else MUTED, "middle", 500 if li == len(lines) - 1 else 400))
        if sub:
            out.append(tx(L + gw * i + gw / 2, h - B + 33 + (12 if two else 0), sub[i], 11, FAINT, "middle"))
    if ref:
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(ref[0]):.1f}" y2="{y(ref[0]):.1f}" stroke="{FAINT}" '
                   f'stroke-width="1.5" stroke-dasharray="4 3"/>')
    out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{y(lo):.1f}" y2="{y(lo):.1f}" stroke="{FAINT}"/>')
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'


def lines(xs, series, lo, hi, ticks, h=320, w=680, fmt="{:.2f}", xlab=""):
    """series: (name, color, kind 'line'|'dash', values per x). x in [0, 1]."""
    leg, ly = legend([(n, c, k) for n, c, k, _ in series], 52, 16, w)
    L, Rr, T, B = 52, 14, ly + 22, 48
    pw, ph = w - L - Rr, h - T - B
    X = lambda v: L + pw * v
    Y = lambda v: T + ph * (1 - (v - lo) / (hi - lo))
    out = [leg]
    for t in ticks:
        out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{GRID}"/>')
        out.append(tx(L - 8, Y(t) + 4, fmt.format(t), 11, FAINT, "end"))
    for v in (0, .25, .5, .75, 1):
        out.append(tx(X(v), h - B + 18, f"{v:.0%}", 11, FAINT, "middle"))
    out.append(tx(L + pw / 2, h - 10, xlab, 12, MUTED, "middle"))
    for n, col, kind, vals in series:
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(v):.1f}" for i, (x, v) in enumerate(zip(xs, vals)))
        dash = ' stroke-dasharray="5 4"' if kind == "dash" else ""
        out.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.2"{dash}/>')
        for x, v in zip(xs, vals):
            out.append(f'<circle cx="{X(x):.1f}" cy="{Y(v):.1f}" r="7" fill="transparent"><title>{esc(n)} · '
                       f'{x:.0%} of items: {fmt.format(v)}</title></circle>')
    out.append(f'<line x1="{L}" x2="{w - Rr}" y1="{Y(lo):.1f}" y2="{Y(lo):.1f}" stroke="{FAINT}"/>')
    return f'<svg viewBox="0 0 {w} {h}" role="img">{"".join(out)}</svg>'

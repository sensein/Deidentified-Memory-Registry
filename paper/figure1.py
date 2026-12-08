"""Generate figure1.svg (Figure 1 of the paper). Run: python3 paper/figure1.py"""
from pathlib import Path
W, H = 960, 470
boxes = [(13, 170), (239, 135), (430, 135), (621, 135), (812, 135)]   # x, width
ROW1_Y, ROW1_H, ROW2_Y, ROW2_H = 66, 170, 330, 92
BOUND = 402
cx = [x + w / 2 for x, w in boxes]
gap = [(boxes[i][0] + boxes[i][1] + boxes[i + 1][0]) / 2 for i in range(4)]
I = lambda s: f'<tspan font-style="italic" font-family="Georgia, serif">{s}</tspan>'
out = []
a = out.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" font-size="14" fill="#1a1a1a">')
a('  <title>Figure 1. From a photographic memory state to a shared, de-identified memory state, with the clinical parallel</title>')
a('''  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#444"/></marker>
    <style>
      .priv { fill: #f7e8dc; stroke: #b07a4f; stroke-width: 1.5; }
      .share { fill: #e2eef7; stroke: #4a79a3; stroke-width: 1.5; }
      .clin { fill: #f3f3f1; stroke: #9a9a94; stroke-width: 1.2; }
      .mini { fill: #ffffff; stroke: #8a8a8a; stroke-width: 1; }
      .vec { fill: #4a79a3; }
      .title { font-weight: bold; font-size: 14px; }
      .sym { font-family: Georgia, serif; font-style: italic; font-weight: bold; font-size: 18px; }
      .note { font-size: 12.5px; fill: #333; }
      .small { font-size: 11.5px; fill: #333; }
      .ctx { font-size: 11.5px; fill: #c0661f; font-weight: bold; }
      .lab { font-size: 13px; font-style: italic; fill: #222; paint-order: stroke; stroke: #fff; stroke-width: 4px; }
      .row { font-size: 12.5px; font-weight: bold; fill: #555; letter-spacing: 0.04em; }
      .ok { fill: none; stroke: #2f7d4f; stroke-width: 2; }
      .arr { stroke: #444; stroke-width: 1.6; fill: none; marker-end: url(#arrow); }
      .bound { stroke: #555; stroke-width: 1.4; stroke-dasharray: 6 5; }
    </style>
  </defs>''')
a(f'  <line class="bound" x1="{BOUND}" y1="14" x2="{BOUND}" y2="458"/>')
a(f'  <text x="{BOUND - 10}" y="28" text-anchor="end" class="row">PRIVATE: STAYS WITH THE OWNER</text>')
a(f'  <text x="{BOUND + 10}" y="28" class="row">SHAREABLE</text>')
a(f'  <text x="13" y="54" class="row">MEMORY MODEL</text>')
a(f'  <text x="13" y="318" class="row">CLINICAL PARALLEL</text>')

def box(i, cls, sym, title):
    x, w = boxes[i]
    a(f'  <rect class="{cls}" x="{x}" y="{ROW1_Y}" width="{w}" height="{ROW1_H}" rx="8"/>')
    if sym:
        a(f'  <text x="{x + 12}" y="{ROW1_Y + 25}"><tspan class="sym">{sym}</tspan><tspan class="title" dx="6">{title}</tspan></text>')
    else:
        a(f'  <text x="{x + 12}" y="{ROW1_Y + 25}" class="title">{title}</text>')

def notes(i, lines, y_last=ROW1_Y + ROW1_H - 14):
    for k, line in enumerate(reversed(lines)):
        a(f'  <text x="{cx[i]}" y="{y_last - 16 * k}" class="note" text-anchor="middle">{line}</text>')

def mini(i, y, h=26, pad=12):
    x, w = boxes[i]
    a(f'  <rect class="mini" x="{x + pad}" y="{y}" width="{w - 2 * pad}" height="{h}" rx="4"/>')
    return x + pad

# P
box(0, "priv", "P", "photographic state")
for k, ctx in enumerate(["who, when", "who, where", "who, when"]):
    y = ROW1_Y + 36 + 30 * k
    mx = mini(0, y)
    a(f'  <text x="{mx + 8}" y="{y + 17}" class="small">e<tspan font-size="9" dy="3">{k + 1}</tspan><tspan dy="-3"> event</tspan></text>')
    a(f'  <text x="{mx + 146 - 8}" y="{y + 17}" class="ctx" text-anchor="end">{ctx}</text>')
notes(0, ["every experience,", "verbatim"])
# G
box(1, "priv", "G", "gist state")
for k in range(2):
    y = ROW1_Y + 46 + 34 * k
    mx = mini(1, y)
    a(f'  <text x="{mx + 8}" y="{y + 17}" class="small">general statement</text>')
notes(1, ["many become one;", "no context"])
# S
box(2, "share", "S", "shared state")
y = ROW1_Y + 62
mx = mini(2, y)
a(f'  <text x="{mx + 8}" y="{y + 17}" class="small">cleared rule</text>')
a(f'  <path class="ok" d="M{mx + 90},{y + 13} l5,5 l9,-11"/>')
notes(2, ["the de-identified", "memory"])
# F
box(3, "share", "F", "file")
y = ROW1_Y + 40
mx = mini(3, y, h=24)
a(f'  <text x="{mx + 8}" y="{y + 16}" class="small">shared text {I("S")}</text>')
y2 = ROW1_Y + 70
mx = mini(3, y2, h=48)
a(f'  <text x="{mx + 8}" y="{y2 + 16}" class="small">index from {I("S")} only</text>')
for k, hgt in enumerate([12, 18, 8, 15, 10]):
    a(f'  <rect class="vec" x="{mx + 10 + 19 * k}" y="{y2 + 42 - hgt}" width="14" height="{hgt}"/>')
notes(3, ["text plus its", "search index"])
# readers
box(4, "share", None, "any reader")
for k, r in enumerate(["a", "b"]):
    y = ROW1_Y + 38 + 36 * k
    mini(4, y)
    a(f'  <text x="{cx[4]}" y="{y + 17}" class="small" text-anchor="middle">reader {I(r)}</text>')
notes(4, [f"same cue {I('q')},", "same items", "(Proposition 1a)"])

# arrows, row 1
mid1 = ROW1_Y + 85
for i, lab in enumerate(["gist", "clear", "build", "recall"]):
    x0 = boxes[i][0] + boxes[i][1] + 2
    x1 = boxes[i + 1][0] - 3
    a(f'  <path class="arr" d="M{x0},{mid1} L{x1},{mid1}"/>')
    a(f'  <text x="{gap[i]}" y="{mid1 - 9}" class="lab" text-anchor="middle">{lab}</text>')
a(f'  <text x="{gap[1]}" y="{ROW1_Y + ROW1_H + 20}" class="small" text-anchor="middle">the owner decides</text>')
a(f'  <text x="{cx[3]}" y="{ROW1_Y + ROW1_H + 20}" class="small" text-anchor="middle">{I("F")} depends on {I("P")} only through {I("S")} (Proposition 1b)</text>')

# clinical row
clin = [("patient records", ["complete, dated,", "identifying"]),
        ("illness scripts", ["learned from", "many patients"]),
        ("decision rules", ["de-identified;", "name no patient"]),
        ("guideline", ["same text for", "every clinic"]),
        ("diagnosis", ["recall, with the", "patient as cue"])]
for i, (title, lines) in enumerate(clin):
    x, w = boxes[i]
    a(f'  <rect class="clin" x="{x}" y="{ROW2_Y}" width="{w}" height="{ROW2_H}" rx="8"/>')
    a(f'  <text x="{cx[i]}" y="{ROW2_Y + 32}" class="title" text-anchor="middle">{title}</text>')
    for k, line in enumerate(lines):
        a(f'  <text x="{cx[i]}" y="{ROW2_Y + 54 + 16 * k}" class="note" text-anchor="middle">{line}</text>')
mid2 = ROW2_Y + ROW2_H / 2
for i, lab in enumerate(["learn", None, "publish", "apply"]):
    x0 = boxes[i][0] + boxes[i][1] + 2
    x1 = boxes[i + 1][0] - 3
    a(f'  <path class="arr" d="M{x0},{mid2} L{x1},{mid2}"/>')
    if lab:
        a(f'  <text x="{gap[i]}" y="{mid2 - 9}" class="lab" text-anchor="middle">{lab}</text>')
a(f'  <text x="{gap[1]}" y="{ROW2_Y + ROW2_H + 20}" class="small" text-anchor="middle">de-identification (HIPAA)</text>')
a('</svg>')
open(Path(__file__).with_name("figure1.svg"), "w").write("\n".join(out) + "\n")
print("written")

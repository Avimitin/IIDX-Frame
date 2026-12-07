"""Generate 2-page A3 landscape visual installation and wiring diagram for 12V 8mm WS2815 wing lighting."""
from pathlib import Path
import html
import json

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
R4_SCRIPTS = ROOT / '05_cad_source' / 'scripts'
cfg = json.loads((R4_SCRIPTS / '轮廓_mm.json').read_text())

ink = '#182128'
muted = '#4e6673'
cyan = '#229da2'
cyan_dark = '#147780'
orange = '#c86424'
red = '#d14334'
green = '#2e8b57'
blue = '#2b6cb0'
purple = '#7c3aed'
card_bg = '#f6f8fa'
border = '#c7d3db'

CHANNEL_XZ = [
    (-2.85, 0.00),
    (7.95, 0.00),
    (7.95, 5.00),
    (5.85, 7.10),
    (5.85, 15.00),
    (4.55, 15.00),
    (3.90, 13.00),
    (4.15, 7.50),
    (6.65, 5.00),
    (6.65, 1.80),
    (-1.75, 1.80),
    (-1.75, 5.00),
    (-0.08, 6.67),
    (-0.08, 15.00),
    (-2.85, 15.00),
]

slot = [(-10, -10), (-3.1, -10), (-3.1, -8), (-5.5, -8), (-5.5, -6.4), (-3.3, -4), (3.3, -4), (5.5, -6.4), (5.5, -8), (3.1, -8), (3.1, -10)]
PROF_2020 = []
for k in range(4):
    for sx, sy in slot:
        px, py = sx, sy
        for _ in range(k):
            px, py = -py, px
        PROF_2020.append((px, py))

a = []


def new_page(title, num):
    global a
    a = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297">',
        '<rect width="420" height="297" fill="white"/>',
    ]
    text(15, 15.5, title, 6.6, ink, bold=True)
    line(15, 20.5, 405, 20.5, muted, w=0.30)
    line(15, 282, 405, 282, muted, w=0.30)
    text(15, 288.5, 'IIDX LIGHTNING MODEL R4  ·  12V 8mm WS2815 幻彩灯带卡槽安装 · 极简免焊电路与 YD-RP2040 固件调试', 3.4, muted)
    text(405, 288.5, f'装机实操指南  ·  {num} / 2', 3.4, muted, 'end')


def write_svg(num):
    (D / f'安装图解_{num}.svg').write_text(''.join(a) + '</svg>')


def text(x, y, s, size=4.0, color=ink, align='start', bold=False, halo=False):
    st = ' style="paint-order:stroke;stroke:#ffffff;stroke-width:1.4px;stroke-linejoin:round"' if halo else ''
    a.append(
        f'<text x="{x:.3f}" y="{y:.3f}" font-family="Noto Sans CJK SC" font-size="{size}" '
        f'fill="{color}" text-anchor="{align}" font-weight="{700 if bold else 400}"{st}>{html.escape(s)}</text>'
    )


def line(x1, y1, x2, y2, col=muted, w=0.35, dash=''):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    a.append(f'<path d="M{x1:.3f},{y1:.3f} L{x2:.3f},{y2:.3f}" fill="none" stroke="{col}" stroke-width="{w}"{da} stroke-linecap="round"/>')


def poly(pts, fill, stroke=ink, w=0.30, dash='', opacity=1.0):
    cc = ' '.join(f'{px:.3f},{py:.3f}' for px, py in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    a.append(f'<polygon points="{cc}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"{da}{op} stroke-linejoin="round"/>')


def rrect(x, y, w, h, fill=card_bg, stroke=border, sw=0.35, rx=2.5, opacity=1.0, dash=''):
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    da = f' stroke-dasharray="{dash}"' if dash else ''
    a.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{op}{da}/>')


def circle(cx, cy, r, fill=ink, stroke=ink, sw=0.25):
    a.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def dim_h(x1, x2, y, lbl, col=orange, text_y=None):
    line(x1, y, x2, y, col, w=0.30)
    line(x1, y - 1.5, x1, y + 1.5, col, w=0.30)
    line(x2, y - 1.5, x2, y + 1.5, col, w=0.30)
    text(0.5 * (x1 + x2), (y - 1.6 if text_y is None else text_y), lbl, 3.2, col, 'middle', bold=True)


def dim_v(x, y1, y2, lbl, col=orange, tx_off=2.2, align='start'):
    line(x, y1, x, y2, col, w=0.30)
    line(x - 1.5, y1, x + 1.5, y1, col, w=0.30)
    line(x - 1.5, y2, x + 1.5, y2, col, w=0.30)
    text(x + tx_off, 0.5 * (y1 + y2) + 1.2, lbl, 3.2, col, align, bold=True)


def path_rings(rings, xf_fn, fill, stroke='none', w=0.0):
    parts = []
    for r in rings:
        if len(r) < 3:
            continue
        pts = [xf_fn(px, py) for px, py in r]
        parts.append('M' + ' L'.join(f'{px:.3f},{py:.3f}' for px, py in pts) + ' Z')
    if parts:
        a.append(f'<path d="{" ".join(parts)}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round"/>')


def ortho_wire(pts, col, w=0.55, dash='', dot_start=False, dot_end=False):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        line(x1, y1, x2, y2, col, w=w, dash=dash)
    if dot_start:
        circle(pts[0][0], pts[0][1], max(0.55, w * 0.9), col, col, 0.1)
    if dot_end:
        circle(pts[-1][0], pts[-1][1], max(0.55, w * 0.9), col, col, 0.1)


# ==============================================================================
# PAGE 1: Mechanical Mounting of 8mm WS2815 Strip onto 4mm PMMA Wing
# ==============================================================================
new_page('侧翼灯带怎么装进遮光卡槽 C？（2 条 2m 裸板 WS2815 免焊剪尾安装图）', 1)

rrect(15, 25, 390, 27, '#edf7f8', cyan_dark, sw=0.55, rx=3)
text(21, 32.5, '核心安装原理（别把灯带直接往亚克力正反面贴！）', 4.6, cyan_dark, bold=True)
text(21, 39.5, '1. 买 2 条独立的 2m「12V · 8mm 宽 · 96灯/米 3535 WS2815 裸板」，撕开背胶贴进黑色遮光卡槽 C 内底；直接保留原厂底端焊好的进线头，全程零焊接！', 3.55, ink)
text(21, 46.0, '2. 顶部超出 1062.5mm（102 颗灯珠）的尾巴沿铜点直接剪掉；将整条卡槽从亚克力 x=60 钻石抛光面一推卡紧，120° 发光面正好对着 4mm 板厚灌光。', 3.55, ink)

rrect(15, 57, 195, 219, '#fafcfd', border, sw=0.35, rx=3)
text(22, 66, '① 真实比例 4∶1 断面结构图（从翼板顶/底朝里剖视）', 4.5, ink, bold=True)
text(22, 72.5, '严格贴合现有 V43 框架 3mm 间隙：8mm 裸板恰好放进 8.4mm 内槽，不碰型材与螺丝！', 3.3, muted)

k = 3.85
ox = 115.0
oy = 236.0


def cs_pt(dx, xw):
    return (ox + dx * k, oy - (xw - 52.5) * k)


p2020 = [cs_pt(-13.0 + px, 75.0 + py) for px, py in PROF_2020]
poly(p2020, '#cfd8de', '#546570', w=0.45)
text(*cs_pt(-13.0, 75.2), '2020 翼后缘梁', 3.4, '#3b4a54', 'middle', bold=True)
text(*cs_pt(-13.0, 71.2), '(现有铝型材)', 2.9, muted, 'middle')

x_sp1, y_sp1 = cs_pt(-3.0, 79.5)
x_sp2, y_sp2 = cs_pt(0.0, 70.5)
rrect(x_sp1, y_sp1, x_sp2 - x_sp1, y_sp2 - y_sp1, '#98a6af', ink, 0.3, rx=0.4)
x_b1, y_b1 = cs_pt(-8.0, 77.6)
x_b2, y_b2 = cs_pt(4.0, 72.4)
x_h1, y_h1 = cs_pt(4.0, 79.8)
x_h2, y_h2 = cs_pt(6.2, 70.2)
text(ox + 9.0 * k, cs_pt(0, 76.5)[1], 'M5 沉头螺丝＋3mm 隔垫', 3.25, ink, bold=True)
text(ox + 9.0 * k, cs_pt(0, 72.8)[1], '(x=75 处共 5 颗固定翼板)', 2.95, muted)

ax1, ay_top = cs_pt(0.0, 86.0)
ax2, ay_bot = cs_pt(4.0, 60.0)
rrect(ax1, ay_top, ax2 - ax1, ay_bot - ay_top, '#d4f3f7', cyan_dark, 0.50, rx=0.2, opacity=0.88)
hx1, hy1 = cs_pt(0.0, 78.2)
hx2, hy2 = cs_pt(4.0, 71.8)
rrect(hx1, hy1, hx2 - hx1, hy2 - hy1, '#e8eef2', cyan_dark, 0.25, rx=0.1)
rrect(x_b1, y_b1, x_b2 - x_b1, y_b2 - y_b1, '#61717b', ink, 0.3, rx=0.4)
rrect(x_h1, y_h1, x_h2 - x_h1, y_h2 - y_h1, '#4b5a63', ink, 0.3, rx=0.6)
line(*cs_pt(0.0, 60.0), *cs_pt(4.0, 60.0), orange, w=1.3)
text(cs_pt(2.0, 88.2)[0], cs_pt(2.0, 88.2)[1], '4mm 亚克力（侧翼本体）', 3.3, cyan_dark, 'middle', bold=True)

poly([cs_pt(px, 52.5 + pz) for px, pz in CHANNEL_XZ], '#2b363e', '#11161a', w=0.50, opacity=0.93)

tx1, ty1 = cs_pt(-1.55, 54.7)
tx2, ty2 = cs_pt(6.45, 54.3)
rrect(tx1, ty1, tx2 - tx1, ty2 - ty1, red, red, 0.2, rx=0.2)
px1, py1 = cs_pt(-1.55, 55.9)
px2, py2 = cs_pt(6.45, 54.7)
rrect(px1, py1, px2 - px1, py2 - py1, '#eef2f5', '#6c7a84', 0.25, rx=0.2)
lx1, ly1 = cs_pt(0.70, 57.5)
lx2, ly2 = cs_pt(4.20, 55.9)
rrect(lx1, ly1, lx2 - lx1, ly2 - ly1, '#f7cf39', orange, 0.3, rx=0.4)

for ray_x, tx_top in [(1.2, 0.5), (2.4, 2.0), (3.6, 3.5)]:
    x_s, y_s = cs_pt(ray_x, 57.7)
    x_e, y_e = cs_pt(tx_top, 63.0)
    line(x_s, y_s, x_e, y_e, '#f29f05', w=0.50)
    poly([(x_e, y_e - 1.1), (x_e - 0.8, y_e + 0.7), (x_e + 0.8, y_e + 0.7)], '#f29f05', '#f29f05', w=0.1)

l_rail = cs_pt(-3.0, 62.0)
line(l_rail[0], cs_pt(-3.0, 54.5)[1], l_rail[0], cs_pt(-3.0, 65.0)[1], cyan_dark, w=0.3, dash='1.0 0.8')
text(ox - 5.8 * k, cs_pt(0, 60.8)[1], '与 2020 型材零碰撞', 3.25, cyan_dark, 'end', bold=True)
text(ox - 5.8 * k, cs_pt(0, 57.6)[1], '(留 0.15 mm 避让隙)', 2.95, muted, 'end')
line(ox - 5.5 * k, cs_pt(0, 60.2)[1], cs_pt(-3.0, 60.2)[0], cs_pt(0, 60.2)[1], cyan_dark, w=0.35)

text(ox - 5.8 * k, cs_pt(0, 53.5)[1], '3M 背胶贴卡槽内底', 3.25, red, 'end', bold=True)
line(ox - 5.5 * k, cs_pt(0, 54.5)[1], cs_pt(-1.55, 54.5)[0], cs_pt(0, 54.5)[1], red, w=0.35)

text(ox + 9.0 * k, cs_pt(0, 55.6)[1], '8mm WS2815 裸板 (3535)', 3.2, ink, bold=True)
text(ox + 9.0 * k, cs_pt(0, 52.3)[1], '(120° 聚光正对 4mm 板厚)', 2.95, orange)
line(cs_pt(6.45, 55.2)[0], cs_pt(0, 55.2)[1], ox + 8.7 * k, cs_pt(0, 55.2)[1], ink, w=0.35)

text(ox + 9.0 * k, cs_pt(0, 61.3)[1], 'x=60 钻石抛光面止位台', 3.25, orange, bold=True)
text(ox + 9.0 * k, cs_pt(0, 58.3)[1], '(留 2.9mm 空气隙防压灯珠)', 2.95, muted)
line(cs_pt(4.15, 60.0)[0], cs_pt(0, 60.0)[1], ox + 8.7 * k, cs_pt(0, 60.0)[1], orange, w=0.35)

text(ox + 9.0 * k, cs_pt(0, 67.5)[1], '弹性双唇抓紧 4mm 亚克力', 3.25, ink, bold=True)
text(ox + 9.0 * k, cs_pt(0, 64.5)[1], '(卡深 7.5mm · 黑墙挡漏光)', 2.95, muted)
line(cs_pt(5.85, 65.5)[0], cs_pt(0, 65.5)[1], ox + 8.7 * k, cs_pt(0, 65.5)[1], ink, w=0.35)

dim_h(cs_pt(-2.85, 48.0)[0], cs_pt(7.95, 48.0)[0], cs_pt(0, 48.5)[1], '卡槽总宽 10.80 mm（内槽 8.4 mm）', col=ink, text_y=cs_pt(0, 45.2)[1])
dim_v(cs_pt(-2.85, 52.5)[0] - 3.5, cs_pt(0, 67.5)[1], cs_pt(0, 52.5)[1], '高 15 mm', col=ink, tx_off=-2.0, align='end')

text(22, 268, '打印提示：C_侧翼灯带遮光卡槽_8件.stl（每根 270mm）背面平贴热床，哑光黑 PETG 零支撑打印即可直接适配！', 3.05, cyan_dark, bold=True)

rrect(218, 57, 187, 133, '#fafcfd', border, sw=0.35, rx=3)
text(225, 66, '② 整翼后侧排灯位置（4 根 270mm 卡槽＋底端原厂头出线）', 4.35, ink, bold=True)
text(225, 72.5, '有效直边总长 1197 mm：4 根卡槽覆盖 y=45..1125 mm，贴入 102 颗 WS2815（1062.5 mm）。', 3.25, muted)

kw = 0.068
wx0 = 252.0
wy0 = 171.5


def wpt(x, y):
    return (wx0 + x * kw, wy0 - y * kw)


poly([wpt(x, y) for x, y in cfg['wing'][0]], '#e5ecef', ink, w=0.35, opacity=0.9)
for h in cfg['wing'][1:6]:
    poly([wpt(x, y) for x, y in h], '#ffffff', muted, w=0.25)
for g in cfg['wing'][6:]:
    poly([wpt(x, y) for x, y in g], cyan_dark, cyan_dark, w=0.1)
for g in cfg['accents']:
    poly([wpt(x, y) for x, y in g], cyan, cyan, w=0.1)
for it in cfg['deco_R']:
    path_rings([it['ext'], *it['holes']], wpt, '#147780')

for seg in range(4):
    yb = 45.0 + seg * 270.0
    yt = yb + 269.0
    cx1, cy_t = wpt(54.0, yt)
    cx2, cy_b = wpt(67.5, yb)
    rrect(cx1, cy_t, cx2 - cx1, cy_b - cy_t, '#2b363e', '#11161a', 0.25, rx=0.2)

sx1, sy_t = wpt(55.5, 1107.5)
sx2, sy_b = wpt(58.5, 45.0)
rrect(sx1, sy_t, sx2 - sx1, sy_b - sy_t, '#f7cf39', orange, 0.15, rx=0.1)
# Bottom factory soldered lead exit
line(*wpt(59.0, 45.0), *wpt(59.0, -55.0), green, w=0.65)
line(*wpt(57.2, 45.0), *wpt(57.2, -55.0), orange, w=0.55)
line(*wpt(60.8, 45.0), *wpt(60.8, -55.0), ink, w=0.55)

lx_lbl = 292.0
text(lx_lbl, 91.0, '• 4 根卡槽 C（各 270 mm）顺排', 3.4, ink, bold=True)
text(lx_lbl, 96.5, '  先用背胶粘上 102 颗（1062.5mm）', 3.1, muted)
text(lx_lbl, 102.0, '  WS2815，顶部多出的尾巴直接剪掉', 3.1, muted)
line(wpt(67.5, 1060.0)[0], 93.0, lx_lbl - 2.0, 93.0, ink, w=0.3)

text(lx_lbl, 119.0, '• 底端直接用「出厂原焊头线」进 DF', 3.4, green, bold=True)
text(lx_lbl, 124.5, '  方向箭头朝上（信号从底角流入！）', 3.1, ink, bold=True)
text(lx_lbl, 130.0, '  彻底省掉水晶头，0 焊点！', 3.1, muted)
line(wpt(66.0, 35.0)[0], wpt(66.0, 35.0)[1], lx_lbl - 2.0, 120.0, green, w=0.35)

text(lx_lbl, 148.0, '• 防滑小技巧（可选）', 3.4, cyan_dark, bold=True)
text(lx_lbl, 153.5, '  卡槽夹紧力已够；若常搬动机器，', 3.1, muted)
text(lx_lbl, 159.0, '  两端头缠一圈黑色电工胶带更稳', 3.1, muted)

text(225, 184.5, '剪裁注意：96灯/米 WS2815 每颗（10.42mm）都有铜盘剪口，在箭头末端剪断不影响前段亮灯！', 3.05, red, bold=True)

rrect(218, 195, 187, 81, '#fafcfd', border, sw=0.35, rx=3)
text(225, 204, '③ 「两条 2 米 WS2815」剪尾用法 ＋ 280×120 试光样片', 4.35, ink, bold=True)

bx0 = 226.0
bw = 170.0
by1 = 211.0
by2 = 223.5
bh = 8.5
s_keep = bw * (1062.5 / 2000.0)
s_tail = bw - s_keep
s_c0 = bw * (125.0 / 2000.0)

rrect(bx0, by1, s_keep, bh, '#27a6b0', ink, 0.3, rx=0.5)
text(bx0 + 0.5 * s_keep, by1 + 5.5, '左翼用 102颗 (1062.5mm) · 保留出厂头', 2.8, 'white', 'middle', bold=True)
rrect(bx0 + s_keep, by1, s_tail, bh, '#dfe7eb', ink, 0.3, rx=0.5)
text(bx0 + s_keep + 0.5 * s_tail, by1 + 5.5, '剪下尾料 937.5mm', 2.75, muted, 'middle')

rrect(bx0, by2, s_keep, bh, '#187c86', ink, 0.3, rx=0.5)
text(bx0 + 0.5 * s_keep, by2 + 5.5, '右翼用 102颗 (1062.5mm) · 保留出厂头', 2.8, 'white', 'middle', bold=True)
rrect(bx0 + s_keep, by2, s_c0, bh, '#f29f05', ink, 0.3, rx=0.5)
rrect(bx0 + s_keep + s_c0, by2, s_tail - s_c0, bh, '#dfe7eb', ink, 0.3, rx=0.5)
text(bx0 + s_keep + s_c0 + 0.5 * (s_tail - s_c0), by2 + 5.5, '余料 ~812mm (含125mm小样)', 2.5, ink, 'middle')

ks = 0.21
sx_c, sy_c = 240.0, 265.0
rrect(sx_c, sy_c - 120 * ks, 280 * ks, 120 * ks, '#e6ecee', ink, 0.35, rx=0.3)
rrect(sx_c - 6.0 * ks, sy_c - 118 * ks, 13.5 * ks, 116 * ks, '#2b363e', ink, 0.3, rx=0.2)
rrect(sx_c - 4.0 * ks, sy_c - 116 * ks, 3.0 * ks, 112 * ks, '#f7cf39', orange, 0.15, rx=0.1)
text(sx_c + 280 * ks + 6.0, 244.0, '桌面先测（不用等剪尾巴也能测！）：', 3.3, ink, bold=True)
text(sx_c + 280 * ks + 6.0, 250.0, '• 还没剪尾巴前就能先把整条 2m 灯带接上 RP2040 + 电源试光；', 3.0, muted)
text(sx_c + 280 * ks + 6.0, 255.5, '• 剪完后可拿其中一段 12 颗 (125mm) 尾料焊线进 C0 测 280×120 样片，', 3.0, muted)
text(sx_c + 280 * ks + 6.0, 261.0, '  或者直接先把一整条 1062.5mm 卡边上用 USR 7 档看 280×120 样片！', 3.0, cyan_dark, bold=True)

write_svg(1)


# ==============================================================================
# PAGE 2: Ultra-Clean WS2815 End-to-End Wiring Schematic + Pinout & Firmware
# ==============================================================================
new_page('WS2815 极简免焊 End-to-End 接线总图（含 SN74LV4T125 5V 电平转换 · 0 焊点）', 2)

# Top Legend Strip (y=22.5..31.5)
rrect(15, 22.5, 390, 9.0, '#f4f7f9', border, sw=0.35, rx=1.8)
leg = [
    (20, red, '', 0.85, '+12V 红线 (DC ➔ SPL-82)'),
    (88, orange, '', 0.85, '+12V 经 2A 保险进灯带'),
    (158, ink, '', 0.85, 'GND 黑线 (电源/灯带/RP2040/4T125 共地)'),
    (266, purple, '', 0.70, 'USB 5V VBUS (仅给4T125)'),
    (340, green, '', 0.70, '左翼 DI'),
    (374, blue, '', 0.70, '右翼 DI'),
]
for lx, lcol, ldash, lw, ltxt in leg:
    line(lx, 27.0, lx + 7.5, 27.0, lcol, w=lw, dash=ldash)
    text(lx + 9.2, 28.0, ltxt, 2.35, ink, bold=True)

# ------------------------------------------------------------------------------
# TOP SCHEMATIC AREA (y=34..188)
# ------------------------------------------------------------------------------
# 1. Top-Left: PC + YD-RP2040 (x=15..140, y=34..111)
rrect(15, 34, 125, 77, '#f4fafb', cyan_dark, sw=0.45, rx=2.5)
text(20, 40.5, '1. 电脑 ＋ YD-RP2040（放手台正后方）', 3.2, cyan_dark, bold=True)

rrect(19, 51, 24, 24, '#e5edf2', muted, 0.35, rx=1.8)
text(31.0, 60.2, '游戏电脑', 2.7, ink, 'middle', bold=True)
text(31.0, 65.8, 'spicecfg', 2.3, muted, 'middle')
text(31.0, 70.5, '→ Lights', 2.3, muted, 'middle')
line(43, 63, 50, 63, ink, w=0.8)
text(46.5, 60.2, 'USB', 1.9, ink, 'middle', bold=True)

rrect(50, 45, 45, 62, '#1b6b46', '#0d3d27', 0.45, rx=2.0)
text(72.5, 52.5, 'YD-RP2040', 2.85, 'white', 'middle', bold=True)
text(72.5, 58.2, '仅 USB 5V 供电', 2.25, '#c7f5dc', 'middle')
text(72.5, 63.4, '内置 neopixel', 2.2, '#fff2a6', 'middle', bold=True)
rrect(53.5, 68.5, 38, 22, '#6b1d19', '#ffb3ad', 0.3, rx=1.2)
text(72.5, 75.0, '[禁] 严禁接 +12V!', 2.1, '#ffd6d3', 'middle', bold=True)
text(72.5, 80.5, 'VBUS 仅给 4T125', 2.05, '#fff2a6', 'middle', bold=True)
text(72.5, 86.2, '3V3 / VSYS 全空', 2.05, '#ffd6d3', 'middle', bold=True)
text(72.5, 100.2, '共插 7 根杜邦线', 2.25, '#b8f0cf', 'middle', bold=True)

# 5 Right-Side Output Pin Tabs cleanly aligned to SN74LV4T125 & SPL-82
rrect(99, 44.5, 37.5, 7.6, '#f6f0ff', purple, 0.38, rx=1.0)
text(117.8, 49.6, 'Pin40 VBUS(5V)', 2.15, purple, 'middle', bold=True)

rrect(99, 56.5, 37.5, 7.6, '#ffffff', green, 0.38, rx=1.0)
text(117.8, 61.6, 'Pin4 · GP2', 2.25, green, 'middle', bold=True)

rrect(99, 68.5, 37.5, 7.6, '#ffffff', blue, 0.38, rx=1.0)
text(117.8, 73.6, 'Pin5 · GP3', 2.25, blue, 'middle', bold=True)

rrect(99, 80.5, 37.5, 7.6, '#f0f3f5', ink, 0.35, rx=1.0)
text(117.8, 85.6, 'Pin8/13/18 GND', 2.1, ink, 'middle', bold=True)

rrect(99, 93.0, 37.5, 7.6, '#f0f3f5', ink, 0.35, rx=1.0)
text(117.8, 98.1, 'Pin3 · GND(共地)', 2.05, ink, 'middle', bold=True)

# 1.5 Top-Center: SN74LV4T125 Level Shifter Module (x=154..268, y=34..89)
rrect(154, 34, 114, 55, '#f8f5ff', purple, sw=0.45, rx=2.5)
text(211, 40.2, 'SN74LV4T125 5V 电平转换（已焊 7+7 排针）', 2.95, purple, 'middle', bold=True)

# Inner PCB body (x=172..250, y=44..86)
rrect(172, 44, 78, 42, '#23282e', ink, 0.38, rx=1.5)
text(211, 49.5, 'VCC (右排顶脚 · 接5V)', 2.1, '#d8b4fe', 'middle', bold=True)
text(211, 61.0, '1A (3.3V) ➔ 1Y (5.0V)', 2.25, '#86efac', 'middle', bold=True)
text(211, 73.0, '2A (3.3V) ➔ 2Y (5.0V)', 2.25, '#93c5fd', 'middle', bold=True)
text(211, 83.2, '1OE# + 2OE# + GND (左排3脚共接GND使能)', 1.95, '#fde68a', 'middle', bold=True)

# Input pins (Left) -> Output pins (Right) on 4T125 card
ortho_wire([(136.5, 48.3), (172, 48.3)], purple, w=0.65, dot_start=True, dot_end=True)
ortho_wire([(136.5, 60.3), (172, 60.3)], green, w=0.70, dot_start=True, dot_end=True)
ortho_wire([(136.5, 72.3), (172, 72.3)], blue, w=0.70, dot_start=True, dot_end=True)
ortho_wire([(136.5, 84.3), (172, 84.3)], ink, w=0.65, dot_start=True, dot_end=True)
text(163, 47.0, 'VCC', 1.9, purple, 'middle', bold=True)
text(163, 59.0, '1A', 1.9, green, 'middle', bold=True)
text(163, 71.0, '2A', 1.9, blue, 'middle', bold=True)
text(163, 83.0, 'OE/G', 1.85, ink, 'middle', bold=True)
text(259, 59.0, '1Y(5V)', 1.9, green, 'middle', bold=True)
text(259, 71.0, '2Y(5V)', 1.9, blue, 'middle', bold=True)
text(259, 48.5, 'LED1亮', 1.85, purple, 'middle', bold=True)
text(259, 83.0, '3/4路空', 1.85, muted, 'middle')

# 2. Bottom-Left: 220V + 12V 5A PSU + DC Pigtail (x=15..140, y=115..188)
rrect(15, 115, 125, 73, '#fffaf3', orange, sw=0.45, rx=2.5)
text(20, 121.5, '2. 百鼎 12V 5A 电源（60W · 已有）', 3.25, orange, bold=True)

rrect(19, 128, 22, 22, '#eef2f5', muted, 0.35, rx=1.5)
text(30, 138.0, '220V', 2.75, ink, 'middle', bold=True)
text(30, 144.0, '排插', 2.35, muted, 'middle')
line(41, 139, 47, 139, ink, w=0.8)

rrect(47, 126, 40, 26, '#2c363e', ink, 0.4, rx=1.8)
text(67, 137.0, '百鼎 12V 5A', 2.8, 'white', 'middle', bold=True)
text(67, 144.5, '60W 足功率', 2.35, '#f7cf39', 'middle', bold=True)
line(87, 139, 93, 139, ink, w=0.8)

rrect(93, 127, 43, 24, '#ffffff', ink, 0.38, rx=1.8)
text(114.5, 135.5, 'DC 5.5×2.1', 2.7, ink, 'middle', bold=True)
text(114.5, 141.5, '母头 (0.75平)', 2.25, muted, 'middle')
text(114.5, 147.2, '红+ / 黑-', 2.3, red, 'middle', bold=True)

rrect(19, 156, 117, 27, '#ffffff', '#e4cfb2', 0.35, rx=1.5)
text(23, 162.5, '• 仅用 1 只 SPL-82，且不用做 7cm 跨接桥！', 2.45, ink, bold=True)
text(23, 169.0, '• 左橙柄全正极 (+12V)，右蓝柄全负极 (GND)，', 2.35, red, bold=True)
text(23, 175.5, '  天然中间隔离墙防短路，卡扣一按 3 分钟接完。', 2.35, cyan_dark, bold=True)

# 3. Center: Single SPL-82 + Dual 2A Inline Fuse Holders (x=154..274, y=97..188)
rrect(154, 97, 120, 91, '#f8fafb', muted, sw=0.45, rx=2.5)
text(214, 103.5, '3. 电源分线盒（只用 1 只 SPL-82）', 3.2, ink, 'middle', bold=True)

# 顶左 & 顶右
rrect(175, 113, 24, 8.5, '#f59e6b', ink, 0.3, rx=1.0)
text(187, 118.8, '顶左 (+)', 2.35, ink, 'middle', bold=True)
rrect(229, 113, 24, 8.5, '#7ab0e6', ink, 0.3, rx=1.0)
text(241, 118.8, '顶右 (-)', 2.35, ink, 'middle', bold=True)

# SPL-82 body
rrect(159, 121.5, 110, 16.5, '#ffffff', ink, 0.4, rx=1.2)
rrect(161.5, 123.7, 49.0, 12.1, '#fff0ea', red, 0.3, rx=0.8)
text(186, 131.0, '左半橙排 (+12V)', 2.35, red, 'middle', bold=True)
line(214, 120, 214, 140, red, w=0.9)
rrect(206.5, 113.5, 15, 5.8, '#fff2f1', red, 0.25, rx=0.6)
text(214, 117.6, '隔离墙', 2.0, red, 'middle', bold=True)
rrect(217.5, 123.7, 49.0, 12.1, '#e9f2fc', blue, 0.3, rx=0.8)
text(242, 131.0, '右半蓝排 (GND)', 2.35, blue, 'middle', bold=True)

# 8 bottom ports
port_specs = [
    ('底1', '左+', orange, '#ffd9c8'),
    ('底2', '右+', orange, '#ffd9c8'),
    ('底3', '空', muted, '#f2f4f6'),
    ('底4', '空', muted, '#f2f4f6'),
    ('底5', '左-', ink, '#d1e5fb'),
    ('底6', '右-', ink, '#d1e5fb'),
    ('底7', '主控地', ink, '#d1e5fb'),
    ('底8', '空', muted, '#f2f4f6'),
]
p_cx = []
for bi, (pn, pl, pcol, pbg) in enumerate(port_specs):
    bx = 160.5 + bi * 13.5
    rrect(bx, 138, 12.0, 10.5, pbg, ink if pl != '空' else '#9aa6ae', 0.28, rx=0.6)
    text(bx + 6.0, 142.8, pn, 2.05, ink if pl != '空' else muted, 'middle', bold=True)
    text(bx + 6.0, 146.8, pl, 1.85, pcol, 'middle', bold=True)
    p_cx.append(bx + 6.0)

# Two 2A Inline Fuse Holders (y=155..184)
rrect(162, 155, 44, 12.5, '#fff2df', orange, 0.4, rx=1.2)
text(184, 160.5, '左翼 2A 保险座', 2.35, orange, 'middle', bold=True)
text(184, 165.3, '(超姬带线座)', 1.95, muted, 'middle')

rrect(162, 171, 44, 12.5, '#fff2df', orange, 0.4, rx=1.2)
text(184, 176.5, '右翼 2A 保险座', 2.35, orange, 'middle', bold=True)
text(184, 181.3, '(超姬带线座)', 1.95, muted, 'middle')

# DC Red -> 顶左, DC Black -> 顶右 (routed cleanly at y=109.5 / 106.8)
ortho_wire([(136, 134), (146, 134), (146, 109.5), (187, 109.5), (187, 113)], red, w=0.8, dot_end=True)
rrect(138.5, 125.5, 14, 5.2, '#ffffff', red, 0.25, rx=0.6)
text(145.5, 129.2, 'DC红+', 1.95, red, 'middle', bold=True)

ortho_wire([(136, 144), (149, 144), (149, 106.8), (241, 106.8), (241, 113)], ink, w=0.8, dot_end=True)
rrect(138.5, 142.5, 14, 5.2, '#ffffff', ink, 0.25, rx=0.6)
text(145.5, 146.2, 'DC黑-', 1.95, ink, 'middle', bold=True)

# RP2040 Pin3 GND -> SPL-82 底7 bottom cleanly along y=92.5 corridor between 4T125 and SPL-82!
ortho_wire([(136.5, 96.8), (144.5, 96.8), (144.5, 92.8), (271.5, 92.8), (271.5, 152.8), (p_cx[6], 152.8), (p_cx[6], 148.5)], ink, w=0.65, dash='1.6 1.0', dot_end=True)
rrect(176, 89.8, 66, 5.4, '#ffffff', ink, 0.28, rx=0.8)
text(209, 93.6, '必须共地：Pin3 GND ➔ 蓝柄底7', 2.05, ink, 'middle', bold=True)

# SPL-82 底1/底2 -> Left/Right 2A Fuse Holders
ortho_wire([(p_cx[0], 148.5), (p_cx[0], 151.5), (158.0, 151.5), (158.0, 161.2), (162, 161.2)], orange, w=0.75, dot_start=True, dot_end=True)
ortho_wire([(p_cx[1], 148.5), (p_cx[1], 153.2), (156.0, 153.2), (156.0, 177.2), (162, 177.2)], orange, w=0.75, dot_start=True, dot_end=True)

# 4. Right Column: Left & Right WS2815 Strips (x=290..405, y=34..188)
for wtitle, ytop, dcol, df_names, note_tail in [
    ('4A. 左翼 WS2815（102 颗 = 1062.5 mm）', 34, green, ['DF#1', 'DF#2', 'DF#3'], '保留原厂焊线 · 剪掉尾端'),
    ('4B. 右翼 WS2815（102 颗 = 1062.5 mm）', 113, blue, ['DF#4', 'DF#5', 'DF#6'], '保留原厂焊线 · 剪掉尾端'),
]:
    rrect(290, ytop, 115, 75, '#ffffff', dcol, 0.45, rx=2.5)
    text(347.5, ytop + 6.5, wtitle, 3.05, dcol, 'middle', bold=True)

    # 3 DF blocks (x=296..314)
    y_12v = ytop + 18.0
    y_di = ytop + 32.0
    y_bi = ytop + 46.0
    y_gnd = ytop + 59.0
    for dy, dfl, d_c in [(y_12v, df_names[0], orange), (y_di, df_names[1], dcol), (y_gnd, df_names[2], ink)]:
        rrect(296, dy - 4.2, 18, 8.4, '#eef3f6', ink, 0.30, rx=1.0)
        text(305, dy + 1.0, dfl, 2.25, d_c, 'middle', bold=True)

    # WS2815 strip body (x=325..400)
    rrect(325, ytop + 10.5, 75, 58, '#fbfcfd', ink, 0.40, rx=1.8)
    text(377, ytop + 22.0, '8mm 裸板', 2.75, ink, 'middle', bold=True)
    text(377, ytop + 29.0, '箭头 ➔ ➔', 2.55, dcol, 'middle', bold=True)
    text(377, ytop + 36.0, '贴入 C 卡槽', 2.25, muted, 'middle')
    for sq_i in range(3):
        rrect(363 + sq_i * 10, ytop + 41.0, 6.5, 6.5, '#fff7cc', '#d4a017', 0.25, rx=0.6)
    text(377, ytop + 56.0, '96灯/米 3535', 2.2, muted, 'middle')
    text(377, ytop + 63.0, note_tail, 2.1, red, 'middle', bold=True)

    # 4 copper pads on strip
    for pyp, plbl, pcol in [(y_12v, '+12V', red), (y_di, 'DI 数据', dcol), (y_bi, 'BI 备用', ink), (y_gnd, 'GND', ink)]:
        rrect(328, pyp - 3.8, 22, 7.6, '#ebb549', ink, 0.25, rx=0.7)
        text(339, pyp + 1.1, plbl, 2.2, pcol, 'middle', bold=True)

    # DF -> Strip pads (BI tied directly to GND at strip start!)
    line(314, y_12v, 328, y_12v, orange, w=0.75)
    line(314, y_di, 328, y_di, dcol, w=0.75)
    ortho_wire([(314, y_gnd), (328, y_gnd)], ink, w=0.75)
    ortho_wire([(320.5, y_gnd), (320.5, y_bi), (328, y_bi)], ink, w=0.65, dot_start=True)
    text(309, y_gnd + 8.0, '首端 BI 并入 GND!', 2.0, ink, 'middle', bold=True)

# Inter-block Wires routed cleanly across x=275..289 channel!
# 1. 4T125 1Y (250, 60.3) -> Left DF#2 (296, 66.0)
ortho_wire([(250, 60.3), (276.0, 60.3), (276.0, 66.0), (296, 66.0)], green, w=0.75, dot_start=True, dot_end=True)

# 2. 4T125 2Y (250, 72.3) -> Right DF#5 (296, 145.0)
ortho_wire([(250, 72.3), (281.5, 72.3), (281.5, 145.0), (296, 145.0)], blue, w=0.75, dot_start=True, dot_end=True)

# 3. Left 2A Fuse (206, 161.2) -> Left DF#1 (296, 52.0)
ortho_wire([(206, 161.2), (214, 161.2), (214, 150.5), (278.0, 150.5), (278.0, 52.0), (296, 52.0)], orange, w=0.75, dot_start=True, dot_end=True)

# 4. Right 2A Fuse (206, 177.2) -> Right DF#4 (296, 131.0)
ortho_wire([(206, 177.2), (284.5, 177.2), (284.5, 131.0), (296, 131.0)], orange, w=0.75, dot_start=True, dot_end=True)

# 5. SPL-82 底5 -> Left DF#3 (296, 93.0)
ortho_wire([(p_cx[4], 148.5), (p_cx[4], 155.5), (279.8, 155.5), (279.8, 93.0), (296, 93.0)], ink, w=0.75, dot_start=True, dot_end=True)

# 6. SPL-82 底6 -> Right DF#6 (296, 172.0)
ortho_wire([(p_cx[5], 148.5), (p_cx[5], 184.5), (287.2, 184.5), (287.2, 172.0), (296, 172.0)], ink, w=0.75, dot_start=True, dot_end=True)


# ------------------------------------------------------------------------------
# BOTTOM 3 CARDS (y=194..277): Pre-Power Checks, Firmware+USR, spicecfg+FAQ
# ------------------------------------------------------------------------------
# Card 1 (x=15..140): YD-RP2040 3-Wire & 4 Pre-Power Checks
rrect(15, 194, 125, 83, card_bg, cyan_dark, sw=0.45, rx=2.5)
text(21, 202.0, '① 通电前 4 项安全核对（打勾再插 220V）', 3.3, cyan_dark, bold=True)
checks_ws = [
    ('□ 1. 绝不碰 +12V：', 'RP2040 与 4T125 只吃 USB 5V；3V3/VSYS 全空，', '千万不要把 12V 红线或电源正极接到任何排针！', red),
    ('□ 2. 4T125 必须接使能和 5V：', 'VCC 接 Pin40 VBUS(5V)，上电亮 LED1；且必须把', '1OE#、2OE#、GND 三脚连到 RP2040 的 GND！', purple),
    ('□ 3. 电源共地 & 左橙右蓝：', 'RP2040 Pin3 连 SPL-82 蓝柄底7；橙柄只走+12V', '和 2A 保险，蓝柄只走负极黑线，左右绝不混插。', orange),
    ('□ 4. 认准箭头与 BI：', '1Y / 2Y(5V输出) 剪掉另一端杜邦头进 DF 接「DI」，', '灯带首端「BI」拧入 GND；多余尾巴沿铜盘剪掉。', ink),
]
for ci, (ch_t, ch_1, ch_2, ccol) in enumerate(checks_ws):
    yc = 211.0 + ci * 16.5
    text(21, yc, ch_t, 2.65, ccol, bold=True)
    text(25, yc + 4.8, ch_1, 2.35, ink)
    text(25, yc + 9.4, ch_2, 2.35, muted)

# Card 2 (x=147..274): Firmware Flashing & USR 8-Mode Test
rrect(147, 194, 127, 83, card_bg, orange, sw=0.45, rx=2.5)
text(153, 202.0, '② 刷固件（零外部库）＋ USR 按键 8 档自检', 3.3, orange, bold=True)
text(153, 209.2, '1. 刷入固件（先不接 12V）：按住 BOOT 插 Type-C ➔ 拖入 YD-RP2040', 2.45, ink)
text(153, 214.6, '   CircuitPython .uf2 ➔ 拷入 boot.py + code.py ➔ 完整重插 USB。', 2.45, muted)
text(153, 220.0, '   (内置 neopixel_write 直驱 WS2815，无需拷任何第三方库！)', 2.4, cyan_dark, bold=True)
text(153, 226.8, '2. 通 12V 后自动左→右扫光，短按 USR 键切 8 档（长按 0.7s 回 0）：', 2.45, orange, bold=True)

modes_ws = [
    ('0 档', 'HID 正常模式（默认，等待 spice2x）', cyan_dark),
    ('1~3', '左翼 纯红 / 纯绿 / 纯蓝 50%', red),
    ('4~6', '右翼 纯红 / 纯绿 / 纯蓝 50%', blue),
    ('7 档', '双翼 IIDX 闪电青（试 280×120 样片推荐！）', cyan_dark),
    ('8 档', '双翼 100% 满载全白（测卡槽温升不发烫）', orange),
]
for mi, (mk, md, mcol) in enumerate(modes_ws):
    ym = 230.0 + mi * 8.8
    rrect(153, ym, 115, 7.2, '#ffffff', '#dce4ea', 0.25, rx=1.0)
    text(156, ym + 4.9, f'{mk} · {md}', 2.3, mcol, bold=True)

# Card 3 (x=281..405): spicecfg Binding & Fast Troubleshooting
rrect(281, 194, 124, 83, card_bg, green, sw=0.45, rx=2.5)
text(287, 202.0, '③ spicecfg 绑定 · 改色序与排障速查', 3.3, green, bold=True)
cfg_lines = [
    ('• 打开 spicecfg.exe → Lights 标签页：', ink, True),
    ('  Left Avg R/G/B ➔ IIDX Wing RGB 通道 1/2/3', ink, False),
    ('  Right Avg R/G/B ➔ IIDX Wing RGB 通道 4/5/6', ink, False),
    ('  Options → Tape LED Avg Algorithm 选 avg', muted, False),
    ('• 发现某翼红绿颜色反了？免拆线一行秒修：', red, True),
    ('  打开 code.py 把 LEFT_COLOR_ORDER="GRB" 改为 "RGB"', red, True),
    ('• 排障：全不亮查 4T125 的 1OE#/2OE# 接地没、LED1 亮不亮、', muted, False),
    ('  以及 Pin3 共地 / 2A 保险 / 是否接进 DI 箭头起点。', muted, False),
]
for li, (lt, lcol, lbold) in enumerate(cfg_lines):
    text(287, 211.0 + li * 8.1, lt, 2.38, lcol, bold=lbold)

write_svg(2)
print('Generated WS2815 安装图解_1.svg & 安装图解_2.svg cleanly.')
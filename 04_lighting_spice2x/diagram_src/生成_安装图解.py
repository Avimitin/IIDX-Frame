"""Generate 3-page A3 landscape visual installation, wiring, and hardware detail diagram for R4 COB wing lighting."""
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
cyan_bright = '#34c9d4'
orange = '#c86424'
amber = '#f2b129'
red = '#d14334'
green = '#2e8b57'
blue = '#2b6cb0'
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

# 2020 T-slot profile matching 一体装配_R4.FCMacro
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
    text(15, 16, title, 7.0, ink, bold=True)
    line(15, 22, 405, 22, muted, w=0.30)
    line(15, 281, 405, 281, muted, w=0.30)
    text(15, 288, 'IIDX LIGHTNING MODEL R4  ·  侧翼 8mm COB 灯带卡槽安装、12 件全免焊电路与 YD-RP2040 固件调试总览', 3.5, muted)
    text(405, 288, f'装机实操指南  ·  {num} / 3', 3.5, muted, 'end')


def write_svg(num):
    (D / f'安装图解_{num}.svg').write_text(''.join(a) + '</svg>')


def text(x, y, s, size=4.0, color=ink, align='start', bold=False):
    a.append(
        f'<text x="{x:.3f}" y="{y:.3f}" font-family="Noto Sans CJK SC" font-size="{size}" '
        f'fill="{color}" text-anchor="{align}" font-weight="{700 if bold else 400}">{html.escape(s)}</text>'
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


# ==============================================================================
# PAGE 1: Mechanical Mounting of 8mm COB Strip onto 4mm PMMA Wing
# ==============================================================================
new_page('侧翼灯带怎么安装固定到亚克力发光板上？（三步卡装说明）', 1)

rrect(15, 26, 390, 27, '#edf7f8', cyan_dark, sw=0.55, rx=3)
text(21, 33.5, '核心安装原理（别把灯带直接往亚克力正反面贴！）', 4.6, cyan_dark, bold=True)
text(21, 40.5, '1. 撕开 8mm COB 灯带背后的 3M 胶，【贴进黑色 3D 打印卡槽 C 的内底】；发光黄条朝外，就像手电筒装进灯筒里。', 3.7, ink)
text(21, 47.0, '2. 把装好灯带的卡槽从亚克力靠 5 孔的长直边（x=60 钻石抛光面）一推卡紧：灯带正好对着 4mm 板厚灌光，外侧黑墙顺便把刺眼侧面漏光全部遮死。', 3.7, ink)

rrect(15, 58, 195, 217, '#fafcfd', border, sw=0.35, rx=3)
text(22, 67, '① 真实比例 4∶1 断面结构图（从翼板顶/底朝里剖视）', 4.5, ink, bold=True)
text(22, 73.5, '严格贴合现有 V43 框架 3mm 间隙：卡槽不碰 2020 后梁，也不挡 M5 安装螺丝！', 3.4, muted)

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
lx1, ly1 = cs_pt(0.45, 57.1)
lx2, ly2 = cs_pt(4.45, 55.9)
rrect(lx1, ly1, lx2 - lx1, ly2 - ly1, '#f7cf39', orange, 0.3, rx=0.5)

for ray_x, tx_top in [(1.0, 0.5), (2.2, 2.0), (3.4, 3.5)]:
    x_s, y_s = cs_pt(ray_x, 57.4)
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

text(ox + 9.0 * k, cs_pt(0, 55.6)[1], '8mm 宽 COB 裸板灯带', 3.25, ink, bold=True)
text(ox + 9.0 * k, cs_pt(0, 52.3)[1], '(3.5mm 黄条正对 4mm 板厚)', 2.95, orange)
line(cs_pt(6.45, 55.2)[0], cs_pt(0, 55.2)[1], ox + 8.7 * k, cs_pt(0, 55.2)[1], ink, w=0.35)

text(ox + 9.0 * k, cs_pt(0, 61.3)[1], 'x=60 钻石抛光面止位台', 3.25, orange, bold=True)
text(ox + 9.0 * k, cs_pt(0, 58.3)[1], '(留 2.9mm 空气隙防压灯珠)', 2.95, muted)
line(cs_pt(4.15, 60.0)[0], cs_pt(0, 60.0)[1], ox + 8.7 * k, cs_pt(0, 60.0)[1], orange, w=0.35)

text(ox + 9.0 * k, cs_pt(0, 67.5)[1], '弹性双唇抓紧 4mm 亚克力', 3.25, ink, bold=True)
text(ox + 9.0 * k, cs_pt(0, 64.5)[1], '(卡深 7.5mm · 黑墙挡漏光)', 2.95, muted)
line(cs_pt(5.85, 65.5)[0], cs_pt(0, 65.5)[1], ox + 8.7 * k, cs_pt(0, 65.5)[1], ink, w=0.35)

dim_h(cs_pt(-2.85, 48.0)[0], cs_pt(7.95, 48.0)[0], cs_pt(0, 48.5)[1], '卡槽总宽 10.80 mm', col=ink, text_y=cs_pt(0, 45.2)[1])
dim_v(cs_pt(-2.85, 52.5)[0] - 3.5, cs_pt(0, 67.5)[1], cs_pt(0, 52.5)[1], '高 15 mm', col=ink, tx_off=-2.0, align='end')

text(22, 268, '打印提示：C_侧翼灯带遮光卡槽_8件.stl（每根 270mm）背面平贴热床，建议哑光黑 PETG 零支撑打印。', 3.15, cyan_dark, bold=True)

rrect(218, 58, 187, 132, '#fafcfd', border, sw=0.35, rx=3)
text(225, 67, '② 整翼后侧排灯位置（单翼 4 根 270mm 卡槽＋下端出线）', 4.5, ink, bold=True)
text(225, 73.5, '有效直边总长 1197 mm：4 根卡槽覆盖 y=45..1125 mm，整条贴 17 格 COB（1062.5 mm）。', 3.35, muted)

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
px1, py_t = wpt(52.0, 45.0)
px2, py_b = wpt(66.0, 25.0)
rrect(px1, py_t, px2 - px1, py_b - py_t, '#ffffff', ink, 0.35, rx=0.3)
line(*wpt(59.0, 25.0), *wpt(59.0, -55.0), blue, w=0.60)
line(*wpt(57.5, 25.0), *wpt(57.5, -55.0), red, w=0.50)
line(*wpt(60.5, 25.0), *wpt(60.5, -55.0), green, w=0.50)

lx_lbl = 292.0
text(lx_lbl, 91.0, '• 4 根卡槽 C（各 270 mm）顺排', 3.4, ink, bold=True)
text(lx_lbl, 96.5, '  共 1080 mm；先拼成整条再一起贴', 3.1, muted)
text(lx_lbl, 102.0, '  入一整条 1062.5 mm（17 格）COB', 3.1, muted)
line(wpt(67.5, 1060.0)[0], 93.0, lx_lbl - 2.0, 93.0, ink, w=0.3)

text(lx_lbl, 119.0, '• 下端留空夹「4PIN-8mm 穿刺水晶头」', 3.4, orange, bold=True)
text(lx_lbl, 124.5, '  从剪刀口铜点夹死，完全不用焊锡', 3.1, muted)
text(lx_lbl, 130.0, '  四色引线从翼底角直接引入桌面/机箱', 3.1, muted)
line(wpt(66.0, 35.0)[0], wpt(66.0, 35.0)[1], lx_lbl - 2.0, 120.0, orange, w=0.35)

text(lx_lbl, 148.0, '• 防滑小技巧（可选）', 3.4, cyan_dark, bold=True)
text(lx_lbl, 153.5, '  卡槽夹紧力已够；若常搬动机器，', 3.1, muted)
text(lx_lbl, 159.0, '  两端头顺便缠一圈黑色电工胶带更稳', 3.1, muted)

text(225, 184.5, '剪裁注意：COB 灯带每 62.5 mm 有一道铜点剪刀口，务必严格沿金线中线剪断！', 3.15, red, bold=True)

rrect(218, 195, 187, 80, '#fafcfd', border, sw=0.35, rx=3)
text(225, 204, '③ 「3 米一卷 COB 灯带」裁剪分配 ＋ 试光样片用法', 4.5, ink, bold=True)

bx0 = 226.0
bw = 170.0
by = 212.0
bh = 9.0
s1 = bw * (1062.5 / 3000.0)
s2 = bw * (1062.5 / 3000.0)
s3 = bw * (125.0 / 3000.0)
s4 = bw - s1 - s2 - s3
rrect(bx0, by, s1, bh, '#27a6b0', ink, 0.3, rx=0.5)
text(bx0 + 0.5 * s1, by + 5.7, '左翼 1062.5mm (17格)', 3.0, 'white', 'middle', bold=True)
rrect(bx0 + s1, by, s2, bh, '#187c86', ink, 0.3, rx=0.5)
text(bx0 + s1 + 0.5 * s2, by + 5.7, '右翼 1062.5mm (17格)', 3.0, 'white', 'middle', bold=True)
rrect(bx0 + s1 + s2, by, s3, bh, '#f29f05', ink, 0.3, rx=0.5)
rrect(bx0 + s1 + s2 + s3, by, s4, bh, '#dfe7eb', ink, 0.3, rx=0.5)
text(bx0 + s1 + s2 + s3 + 0.5 * s4, by + 5.7, '余料 ~750mm', 3.0, ink, 'middle')
text(bx0 + s1 + s2 + 0.5 * s3, by + bh + 4.5, '先剪 125mm (2格) 测小样', 3.0, orange, 'middle', bold=True)

ks = 0.22
sx_c, sy_c = 240.0, 262.0
rrect(sx_c, sy_c - 120 * ks, 280 * ks, 120 * ks, '#e6ecee', ink, 0.35, rx=0.3)
rrect(sx_c - 6.0 * ks, sy_c - 118 * ks, 13.5 * ks, 116 * ks, '#2b363e', ink, 0.3, rx=0.2)
rrect(sx_c - 4.0 * ks, sy_c - 116 * ks, 3.0 * ks, 112 * ks, '#f7cf39', orange, 0.15, rx=0.1)
line(sx_c - 2.5 * ks, sy_c - 2 * ks, sx_c - 2.5 * ks, sy_c + 12 * ks, blue, w=0.55)
text(sx_c + 280 * ks + 6.0, 240.0, '收到寄回的 280×120 试光样片后：', 3.4, ink, bold=True)
text(sx_c + 280 * ks + 6.0, 246.0, '1. 剪 125 mm（2 格）COB，粘进 C0_试光样片灯槽_1件.stl；', 3.15, muted)
text(sx_c + 280 * ks + 6.0, 251.5, '2. 直接卡在样片左端 120mm 抛光边，接上桌面的 Pico+驱动测试；', 3.15, muted)
text(sx_c + 280 * ks + 6.0, 257.0, '3. 关灯看实心 beatmania 字标是否均匀、右边 4.5mm 线够不够亮！', 3.15, cyan_dark, bold=True)

write_svg(1)

# ==============================================================================
# PAGE 2: Corrected 12-Item Solderless Cart Wiring Diagram (3P D4184 + SPL-82 + 2A Fuse)
# ==============================================================================
new_page('已购 12 件电路组装总图（D4184 三孔端子 ＋ SPL-82 跨接桥 ＋ 2A 带线保险座）', 2)

# Top 3-Rule Warning Banner
rrect(15, 25, 390, 22, '#fff5f3', red, sw=0.55, rx=3)
text(20, 32.8, '【注意】接线前三大防呆铁律：① 优信 D4184 蓝端子三孔（+ / LOAD / -）必须全接满（「+」必须接 +12V，否则光耦不通、完全不亮！）；', 3.65, red, bold=True)
text(20, 39.2, '② 本画 SPL-82 内部左右隔离，每只须做【7cm U形跨接桥】且红黑分盒；③ 认清 COB 焊盘【+12V】印字再接进水晶头，不要盲背四色线顺序！', 3.35, ink, bold=True)
text(20, 44.5, '注：优信 D4184 默认贴片已焊、3P/2P 端子散装——手头有电烙铁先焊好端子再上电；若尚未付款不想焊接，可直接换购“已焊好 4P 端子款 D4184”。', 2.95, muted)

# 1. PC & YD-RP2040 Block (Top-Left: x=15..124, y=51..145)
rrect(15, 51, 109, 94, card_bg, cyan_dark, sw=0.5, rx=3)
text(69.5, 58.5, '1. 主控板（优信 YD-RP2040 Type-C）', 3.85, cyan_dark, 'middle', bold=True)
rrect(20, 64, 24, 24, '#dde5ea', ink, 0.35, rx=2)
text(32, 72.5, '游戏电脑', 3.2, ink, 'middle', bold=True)
text(32, 78.0, 'spicecfg', 2.8, muted, 'middle')
text(32, 83.0, 'Lights', 2.7, muted, 'middle')

line(44, 76, 56, 76, ink, w=0.9)
text(50, 73.5, 'Type-C', 2.6, ink, 'middle', bold=True)

rrect(56, 62, 63, 79, '#1f6f4a', '#103b27', 0.45, rx=2.5)
text(74.5, 69.5, 'RP2040 Type-C', 3.1, 'white', 'middle', bold=True)
text(74.5, 74.8, '已焊排针 (优信)', 2.7, '#c7f5dc', 'middle')
text(74.5, 81.0, '拷入 boot.py', 2.75, '#fff2a6', 'middle', bold=True)
text(74.5, 86.0, '与 code.py', 2.75, '#fff2a6', 'middle', bold=True)
text(74.5, 92.5, 'USR 键 (GP24)', 2.55, '#d5f5ff', 'middle', bold=True)
text(74.5, 97.2, '免电脑切 8 档', 2.45, '#d5f5ff', 'middle')
text(74.5, 104.5, '蓝灯 GP25 心跳', 2.45, '#b8f0cf', 'middle')
text(74.5, 113.0, '12 根母对母', 2.55, 'white', 'middle', bold=True)
text(74.5, 118.0, '杜邦线直插', 2.55, 'white', 'middle')

pins_txt = [
    ('Pin4 GP2 (左R)', red),
    ('Pin5 GP3 (左G)', green),
    ('Pin6 GP4 (左B)', blue),
    ('Pin7 GP5 (右R)', red),
    ('Pin9 GP6 (右G)', green),
    ('Pin10 GP7 (右B)', blue),
    ('6× GND (Pin3..28)', '#333d45'),
]
for idx, (ptxt, pcol) in enumerate(pins_txt):
    py = 96.0 + idx * 6.0
    rrect(94, py - 2.3, 27, 4.6, '#f6f8fa', pcol, 0.35, rx=1.0)
    text(107.5, py + 0.95, ptxt, 2.45, pcol, 'middle', bold=True)

# 2. 12V Power Supply & Two SPL-82 Splitters (Bottom-Left: x=15..124, y=150..275)
rrect(15, 150, 109, 125, card_bg, orange, sw=0.5, rx=3)
text(69.5, 157.5, '2. 百鼎 12V 电源 ＋ 两只 SPL-82 分线器', 3.7, orange, 'middle', bold=True)

rrect(20, 162, 39, 23, '#2e3840', ink, 0.4, rx=2)
text(39.5, 170.5, '百鼎 12V 5A', 3.15, 'white', 'middle', bold=True)
text(39.5, 176.0, '3C 认证 60W', 2.65, '#c7d3db', 'middle')
text(39.5, 181.2, '插 220V 排插', 2.55, '#f7cf39', 'middle')

rrect(68, 163, 50, 21, '#ffffff', ink, 0.35, rx=2)
text(93, 171.0, 'DC 5.5×2.1 母头', 2.95, ink, 'middle', bold=True)
text(93, 176.8, '0.75平 30cm (红/黑)', 2.55, muted, 'middle')
line(59, 173.5, 68, 173.5, ink, w=1.0)

# Splitter 1: +12V Red ONLY + 7cm Bridge
rrect(20, 192, 99, 38, '#fff7f5', red, 0.45, rx=2)
text(69.5, 199.0, '1 号 SPL-82（+12V 红专块 · 只接红线）', 2.95, red, 'middle', bold=True)
text(69.5, 205.0, '顶左=DC红线  |  顶右 ↔ 底1 = 7cm 红跨接桥', 2.6, ink, 'middle', bold=True)
text(69.5, 211.0, '底2➔2A保险➔左+12V   底5➔2A保险➔右+12V', 2.45, orange, 'middle', bold=True)
text(69.5, 217.0, '底3/4/6/7/8 ➔ 六块 D4184「+」(其中底4拧合#2+#3)', 2.45, red, 'middle')
text(69.5, 223.2, '[禁] 此盒严禁接入任何 DC 电源负黑线！', 2.45, red, 'middle', bold=True)

# Splitter 2: -12V Black ONLY + 7cm Bridge
rrect(20, 234, 99, 36, '#f2f4f6', ink, 0.45, rx=2)
text(69.5, 241.0, '2 号 SPL-82（-12V 黑专块 · 只接黑线）', 2.95, ink, 'middle', bold=True)
text(69.5, 247.0, '顶左=DC黑线  |  顶右 ↔ 底1 = 7cm 黑跨接桥', 2.6, ink, 'middle', bold=True)
text(69.5, 253.0, '底2/3/4/5/6/7 ➔ 六块 D4184「-」(20cm 黑线×6)', 2.55, ink, 'middle')
text(69.5, 259.0, '底8 空置不用；与电脑 USB 完全隔离', 2.45, muted, 'middle')
text(69.5, 265.0, '[禁] 此盒严禁接入任何红线！', 2.45, ink, 'middle', bold=True)

# DC Red -> Splitter 1, DC Black -> Splitter 2 (routed cleanly outside box edge)
line(86, 184, 86, 192, red, w=0.85)
line(113, 184, 113, 188, ink, w=0.75)
line(113, 188, 121, 188, ink, w=0.75)
line(121, 188, 121, 240, ink, w=0.75)
line(121, 240, 119, 240, ink, w=0.75)

# 3. Center: 6 x D4184 Modules with 3P (+ / LOAD / -) Blue Screw Terminals
rrect(138, 51, 134, 219, card_bg, border, sw=0.4, rx=3)
text(205, 58.5, '3. 六路 D4184 光耦驱动（用 6 块 + 留 2 块备件）', 3.9, ink, 'middle', bold=True)
text(205, 64.5, '左侧 2P 排针插杜邦线；右侧 3P 蓝端子看背面丝印【+ / LOAD / -】拧紧', 2.85, muted, 'middle')

ch_specs = [
    ('左翼 R 通道', 'GP2', red, '左 R-'),
    ('左翼 G 通道', 'GP3', green, '左 G-'),
    ('左翼 B 通道', 'GP4', blue, '左 B-'),
    ('右翼 R 通道', 'GP5', red, '右 R-'),
    ('右翼 G 通道', 'GP6', green, '右 G-'),
    ('右翼 B 通道', 'GP7', blue, '右 B-'),
]
for idx, (cname, gpin, ccol, out_lbl) in enumerate(ch_specs):
    my = 69.5 + idx * 27.2
    if idx == 3:
        line(143, my - 1.8, 267, my - 1.8, border, w=0.3, dash='1.5 1.0')
    rrect(144, my, 122, 23.8, '#ffffff', ccol, 0.45, rx=2)
    rrect(146, my + 2.3, 22, 19.2, '#eef3f6', ink, 0.25, rx=1)
    text(157, my + 9.0, 'PWM.◀', 2.55, ccol, 'middle', bold=True)
    text(157, my + 16.0, 'GND ◀', 2.55, muted, 'middle')
    text(194, my + 9.2, f'D4184 #{idx + 1}', 3.15, ink, 'middle', bold=True)
    text(194, my + 14.5, f'({cname})', 2.65, ccol, 'middle', bold=True)
    text(194, my + 19.6, 'PC817·600Hz PWM', 2.4, muted, 'middle')
    rrect(222, my + 1.4, 42, 21.0, '#e6f0fa', blue, 0.40, rx=1.2)
    text(243, my + 6.6, '+  ← +12V红线', 2.4, red, 'middle', bold=True)
    text(243, my + 13.2, f'LOAD → {out_lbl}', 2.45, ccol, 'middle', bold=True)
    text(243, my + 19.8, '-  ← -12V黑线', 2.4, ink, 'middle', bold=True)

    y_pico = 96.0 + idx * 6.0
    x_mid = 127.0 + idx * 1.3
    line(121, y_pico, x_mid, y_pico, ccol, w=0.45)
    line(x_mid, y_pico, x_mid, my + 7.8, ccol, w=0.45)
    line(x_mid, my + 7.8, 144, my + 7.8, ccol, w=0.45)
    line(121, 132.0, 135.5, 132.0, '#66747e', w=0.35, dash='1.2 0.8')
    line(135.5, 132.0, 135.5, my + 15.2, '#66747e', w=0.35, dash='1.2 0.8')
    line(135.5, my + 15.2, 144, my + 15.2, '#66747e', w=0.35, dash='1.2 0.8')

# Bottom Tip inside Center Box (ends cleanly at y=266, leaving y=271..280 for bus corridor)
rrect(144, 234.5, 122, 31.5, '#fff9eb', orange, 0.4, rx=2)
text(148, 241.5, '3P 蓝端子「+ / LOAD / -」核对（重要）：', 2.95, orange, bold=True)
text(148, 247.5, '• 【+】必须接 1 号 SPL-82 的 +12V（给光耦与 MOS 栅极供电）。', 2.6, red, bold=True)
text(148, 253.2, '• 【-】接 2 号 SPL-82 黑线；【LOAD】接向右翼 R/G/B。', 2.6, ink)
text(148, 259.0, '• 若换购已焊 4P 款：VIN+接+12V，VIN-接-12V，OUT-接灯带，OUT+空置。', 2.5, muted)

# Bus trunks cleanly routed in y=271..280 bottom corridor
line(119, 215, 131, 215, red, w=0.7)
line(131, 215, 131, 274.2, red, w=0.7)
line(131, 274.2, 277, 274.2, red, w=0.7)
line(277, 274.2, 277, 75.0, red, w=0.7)
for idx in range(6):
    y_plus = 69.5 + idx * 27.2 + 5.6
    line(266, y_plus, 277, y_plus, red, w=0.55)
    circle(277, y_plus, 0.7, red, red, 0.1)
rrect(182, 271.5, 44, 4.6, '#ffffff', '#ffffff', 0.1, rx=0.5)
text(204, 275.0, '+12V总线 (6×20cm红)', 2.4, red, 'middle', bold=True)

line(119, 255, 128, 255, ink, w=0.7)
line(128, 255, 128, 278.5, ink, w=0.7)
line(128, 278.5, 281, 278.5, ink, w=0.7)
line(281, 278.5, 281, 88.4, ink, w=0.7)
for idx in range(6):
    y_minus = 69.5 + idx * 27.2 + 18.8
    line(266, y_minus, 281, y_minus, ink, w=0.50)
    circle(281, y_minus, 0.7, ink, ink, 0.1)
rrect(230, 276.0, 44, 4.4, '#ffffff', '#ffffff', 0.1, rx=0.5)
text(252, 279.3, '-12V总线 (6×20cm黑)', 2.35, ink, 'middle', bold=True)

# 4. Right: 4-Core Extension + DF Quick Splices + 4PIN COB Clips + Wings (x=295..405)
rrect(295, 51, 110, 224, card_bg, border, sw=0.4, rx=3)
text(350, 58.5, '4. 四芯延长线 ➔ 水晶头 ➔ 灯带', 3.85, ink, 'middle', bold=True)
text(350, 64.5, '星溯源 5米四芯线对半剪（各 2.5 米）', 2.9, muted, 'middle')

for wing_idx, (wtitle, ytop) in enumerate([
    ('左翼 COB（先用 125mm 短条，正式 1062.5mm）', 72.0),
    ('右翼 COB（1062.5 mm · 17 格）', 155.0),
]):
    rrect(300, ytop, 100, 74, '#ffffff', cyan_dark, 0.45, rx=2.5)
    text(350, ytop + 8.0, wtitle, 3.1, cyan_dark, 'middle', bold=True)

    rrect(305, ytop + 15, 36, 51, '#f3f7f9', '#7b8a94', 0.35, rx=2)
    text(323, ytop + 22, 'DF 一进一出', 2.8, ink, 'middle', bold=True)
    text(323, ytop + 27.5, '快接端子×4+保险×1', 2.35, muted, 'middle')
    text(323, ytop + 35, '黑 ➔ +12V', 2.65, ink, 'middle', bold=True)
    text(323, ytop + 42, '红 ➔ R-', 2.65, red, 'middle', bold=True)
    text(323, ytop + 49, '绿 ➔ G-', 2.65, green, 'middle', bold=True)
    text(323, ytop + 56, '蓝 ➔ B-', 2.65, blue, 'middle', bold=True)

    rrect(348, ytop + 24, 21, 33, '#eaf6f7', ink, 0.35, rx=1.5)
    text(358.5, ytop + 36, '4PIN', 2.9, ink, 'middle', bold=True)
    text(358.5, ytop + 42, '8mm', 2.75, ink, 'middle', bold=True)
    text(358.5, ytop + 48, '水晶头', 2.6, orange, 'middle', bold=True)
    text(358.5, ytop + 54, '认+12V字', 2.25, red, 'middle', bold=True)

    rrect(376, ytop + 15, 18, 51, '#2b363e', ink, 0.4, rx=2)
    rrect(382, ytop + 18, 6, 45, '#f7cf39', orange, 0.2, rx=1)
    text(385, ytop + 70.5, '卡进 C 卡槽', 2.5, cyan_dark, 'middle', bold=True)

    for j, col_w in enumerate([ink, red, green, blue]):
        yw = ytop + 32.0 + j * 5.2
        line(341, yw, 348, yw, col_w, w=0.55)
        line(369, yw, 382, yw, col_w, w=0.55)

    # LOAD -> DF (R, G, B) routed cleanly between x=284..295
    for j, (col_w, ch_i) in enumerate([(red, 0), (green, 1), (blue, 2)]):
        y_from = 69.5 + (wing_idx * 3 + ch_i) * 27.2 + 12.2
        y_to = ytop + 41.0 + j * 7.0
        x_m = 285.0 + j * 2.2 + wing_idx * 1.0
        line(266, y_from, x_m, y_from, col_w, w=0.55)
        line(x_m, y_from, x_m, y_to, col_w, w=0.55)
        line(x_m, y_to, 305, y_to, col_w, w=0.55)

    # Direct +12V black 4-core lead via 2A fuse holder + DF splice from 1号 SPL-82 bottom 2/5
    y_12v = ytop + 34.0
    line(277, y_12v, 305, y_12v, orange, w=0.65, dash='2.0 1.2')
    rrect(279.0, y_12v - 3.6, 22.0, 3.6, '#fff8eb', orange, 0.3, rx=0.6)
    text(290, y_12v - 0.9, '经2A保险+DF', 2.0, orange, 'middle', bold=True)

rrect(300, 237, 100, 34, '#edf7f8', cyan_dark, 0.45, rx=2)
text(304, 244.0, '安全通电 3 步验收：', 3.1, cyan_dark, bold=True)
text(304, 250.0, '① 先只插 USB 刷固件，确认认出 IIDX Wing RGB；', 2.65, ink)
text(304, 255.8, '② 通 12V 看开机 6 路扫光，按 USR 键逐色自检；', 2.65, ink)
text(304, 261.6, '③ 正式两条灯带通全白(8/8档) 5 分钟测温不发烫。', 2.65, ink)
text(304, 267.4, '详细分步教程与排障见《LED电路组装与固件说明书.md》', 2.45, cyan_dark, bold=True)

write_svg(2)

# ==============================================================================
# PAGE 3: YD-RP2040 Top-Down Pinout, 3 Hardware Detail Zooms, USR Mode & Troubleshooting
# ==============================================================================
new_page('实操特写：YD-RP2040 引脚全图 · 三大硬件防呆放大 · USR 试光与排障指南', 3)

# Column 1 (Left: x=15..142, y=26..275): YD-RP2040 Top-Down Physical Pinout
rrect(15, 26, 127, 249, card_bg, cyan_dark, sw=0.45, rx=3)
text(78.5, 33.8, '① 优信 YD-RP2040（Type-C）实物俯视图', 4.1, cyan_dark, 'middle', bold=True)
text(78.5, 39.5, 'Type-C 口朝上放，12 根母对母杜邦线直插不分线', 2.9, muted, 'middle')

# Draw PCB body (x=55..100, y=52..186 -> 45mm wide so center USR label has clean clearance)
px, py, pw, ph = 55.0, 52.0, 45.0, 134.0
rrect(px, py, pw, ph, '#1f6f4a', '#103b27', 0.5, rx=2.5)
# Type-C metal housing at top
rrect(69.5, 46.5, 16.0, 9.5, '#c9d2d8', ink, 0.35, rx=1.5)
text(77.5, 52.5, 'Type-C', 2.45, ink, 'middle', bold=True)

# Onboard features: BOOT, RST, USR (GP24), GP25 LED
rrect(67.0, 62.0, 9.0, 6.0, '#eef2f5', ink, 0.3, rx=0.8)
text(71.5, 66.2, 'BOOT', 2.1, ink, 'middle', bold=True)
rrect(79.0, 62.0, 9.0, 6.0, '#eef2f5', ink, 0.3, rx=0.8)
text(83.5, 66.2, 'RST', 2.1, ink, 'middle', bold=True)
rrect(69.5, 92.0, 16.0, 16.0, '#2a3036', '#111', 0.35, rx=1.0)
text(77.5, 101.2, 'RP2040', 2.45, '#dfe6ec', 'middle', bold=True)
circle(68.5, 77.0, 2.2, '#47a8ff', ink, 0.25)
text(78.5, 78.0, 'GP25蓝灯', 2.3, '#d5f2ff', 'middle', bold=True)
rrect(69.0, 134.0, 17.0, 8.2, '#fff3cd', orange, 0.35, rx=1.2)
text(77.5, 139.2, 'USR(GP24)', 2.15, orange, 'middle', bold=True)
text(77.5, 148.0, '短按切8档', 2.2, '#fff2a6', 'middle', bold=True)
text(77.5, 153.2, '长按0.7s复位', 2.15, '#fff2a6', 'middle')
text(77.5, 174.0, '40 Pin 布局', 2.4, '#b8f0cf', 'middle', bold=True)

# Left 20 pins (y = 57..182, step 6.3 -> 20 pins span 119.7 mm)
left_pins = [
    (1, 'GP0', False, ''),
    (2, 'GP1', False, ''),
    (3, 'GND', True, '→ #1 GND'),
    (4, 'GP2', True, '→ #1 左R PWM'),
    (5, 'GP3', True, '→ #2 左G PWM'),
    (6, 'GP4', True, '→ #3 左B PWM'),
    (7, 'GP5', True, '→ #4 右R PWM'),
    (8, 'GND', True, '→ #2 GND'),
    (9, 'GP6', True, '→ #5 右G PWM'),
    (10, 'GP7', True, '→ #6 右B PWM'),
    (11, 'GP8', False, ''),
    (12, 'GP9', False, ''),
    (13, 'GND', True, '→ #3 GND'),
    (14, 'GP10', False, ''),
    (15, 'GP11', False, ''),
    (16, 'GP12', False, ''),
    (17, 'GP13', False, ''),
    (18, 'GND', True, '→ #4 GND'),
    (19, 'GP14', False, ''),
    (20, 'GP15', False, ''),
]
pin_col_map = {3: '#4a5560', 4: red, 5: green, 6: blue, 7: red, 8: '#4a5560', 9: green, 10: blue, 13: '#4a5560', 18: '#4a5560'}
for idx, (pnum, pname, used, dest) in enumerate(left_pins):
    yp = 57.5 + idx * 6.3
    col = pin_col_map.get(pnum, '#b8c4cc')
    circle(px + 2.3, yp, 1.35, '#f2c94c' if used else '#9aa6ae', ink, 0.2)
    text(px + 4.8, yp + 0.85, f'{pnum} {pname}', 2.1, 'white' if used else '#a3d9b8', bold=used)
    if used:
        line(18.5, yp, px + 0.9, yp, col, w=0.55)
        rrect(17.5, yp - 2.3, 35.0, 4.6, '#ffffff', col, 0.35, rx=1.0)
        text(35.0, yp + 0.95, f'Pin{pnum} {dest}', 2.15, col, 'middle', bold=True)

# Right 20 pins (Pin 40 at top .. Pin 21 at bottom)
right_pins = [
    (40, 'VBUS(空)', False, ''),
    (39, 'VSYS(空)', False, ''),
    (38, 'GND', False, ''),
    (37, '3V3_EN', False, ''),
    (36, '3V3(空)', False, ''),
    (35, 'VREF', False, ''),
    (34, 'GP28', False, ''),
    (33, 'GND', False, ''),
    (32, 'GP27', False, ''),
    (31, 'GP26', False, ''),
    (30, 'RUN', False, ''),
    (29, 'GP22', False, ''),
    (28, 'GND', True, '→ #6 GND'),
    (27, 'GP21', False, ''),
    (26, 'GP20', False, ''),
    (25, 'GP19', False, ''),
    (24, 'GP18', False, ''),
    (23, 'GND', True, '→ #5 GND'),
    (22, 'GP17', False, ''),
    (21, 'GP16', False, ''),
]
for idx, (pnum, pname, used, dest) in enumerate(right_pins):
    yp = 57.5 + idx * 6.3
    circle(px + pw - 2.3, yp, 1.35, '#f2c94c' if used else '#9aa6ae', ink, 0.2)
    text(px + pw - 4.8, yp + 0.85, f'{pname} {pnum}', 2.1, 'white' if used else '#a3d9b8', 'end', bold=used)
    if used:
        line(px + pw - 0.9, yp, 104.0, yp, '#4a5560', w=0.55)
        rrect(103.5, yp - 2.3, 35.5, 4.6, '#ffffff', '#4a5560', 0.35, rx=1.0)
        text(121.2, yp + 0.95, f'Pin{pnum} {dest}', 2.15, ink, 'middle', bold=True)

# Right side danger note box
rrect(103.5, 55.0, 35.5, 29.0, '#fff5f3', red, 0.35, rx=1.5)
text(121.2, 62.0, '[禁] 右上角三脚', 2.4, red, 'middle', bold=True)
text(121.2, 68.0, 'VBUS / VSYS / 3V3', 2.2, ink, 'middle', bold=True)
text(121.2, 74.0, '绝对禁止接 +12V', 2.2, red, 'middle', bold=True)
text(121.2, 80.0, '也不要插杜邦线！', 2.2, muted, 'middle')

# Bottom summary in Col 1
rrect(19, 195, 119, 74, '#ffffff', border, 0.35, rx=2)
text(24, 203, '主控板上 12 根杜邦线核对口诀：', 3.05, cyan_dark, bold=True)
text(24, 210, '1. 信号线全部挨在一起：左侧 Pin 4,5,6,7,9,10 共 6 根。', 2.65, ink)
text(24, 216, '2. 板自带 8 个 GND 脚，直接 1 对 1 接 6 块 D4184，免分线：', 2.65, ink)
text(24, 222, '   • 左翼 #1/#2/#3 用左侧 Pin 3 / 8 / 13 的 GND；', 2.55, muted)
text(24, 228, '   • 右翼 #4 用左侧 Pin 18；#5/#6 用右侧 Pin 23 / 28。', 2.55, muted)
text(24, 236, '3. 若买到原版绿板 Pico（无 USR 键）：引脚排列完全一致，', 2.55, ink)
text(24, 242, '   同样拷入 boot.py + code.py 直接即插即用（开机仍自动扫光）。', 2.55, muted)
text(24, 250, '4. 测试期间千万别将裸板背面向下直接放在铁桌或铝型材上！', 2.55, red, bold=True)
text(24, 258, '   建议在 Pico 与 6 块 D4184 底下铺一张硬纸板或绝缘垫。', 2.55, muted)

# Column 2 (Center: x=147..285, y=26..275): 3 Critical Hardware Detail Zooms
rrect(147, 26, 138, 249, card_bg, orange, sw=0.45, rx=3)
text(216, 33.8, '② 三大关键硬件防呆放大特写', 4.1, orange, 'middle', bold=True)

# Zoom A: Youxin D4184 33x16.5mm Front & Back Silkscreen (y=40..118)
rrect(152, 40, 128, 78, '#ffffff', blue, 0.4, rx=2)
text(157, 47.0, 'A. 优信 D4184 模块（33 × 16.5 mm）3P 端子与丝印定义', 3.15, blue, bold=True)

# Top view of D4184 PCB (left side x=158..224, y=54..88)
rrect(158, 55, 66, 31, '#22282e', ink, 0.4, rx=1.2)
# Left 2P header
rrect(159.5, 58, 7, 25, '#414b54', '#9aa6ae', 0.25, rx=0.5)
circle(163, 64, 1.5, '#d4af37', ink, 0.2)
circle(163, 77, 1.5, '#d4af37', ink, 0.2)
text(168.5, 65.2, 'PWM.', 2.35, 'white', bold=True)
text(168.5, 78.2, 'GND', 2.35, '#cfd8de', bold=True)
# PC817 + Zener + MOS
rrect(176, 61, 10, 13, '#111', '#666', 0.2, rx=0.4)
text(181, 68.5, '817', 2.0, '#ccc', 'middle')
rrect(191, 58, 16, 19, '#111', '#777', 0.2, rx=0.5)
text(199, 68.5, 'D4184', 2.15, '#eee', 'middle', bold=True)
# Right 3P Blue Terminal
rrect(211, 56.5, 12, 28, '#2b6cb0', '#1a4971', 0.3, rx=0.6)
circle(217, 62.0, 2.0, '#dce5ed', ink, 0.2)
circle(217, 70.5, 2.0, '#dce5ed', ink, 0.2)
circle(217, 79.0, 2.0, '#dce5ed', ink, 0.2)
text(217, 62.8, '+', 2.4, red, 'middle', bold=True)
text(217, 71.2, 'L', 2.2, blue, 'middle', bold=True)
text(217, 79.8, '-', 2.4, ink, 'middle', bold=True)

# Callouts to the right of PCB
text(228, 62.5, '＋ ：必须接 +12V 红线！', 2.65, red, bold=True)
text(228, 71.0, 'LOAD：接灯带 R- / G- / B-', 2.65, blue, bold=True)
text(228, 79.5, '－ ：接 -12V 黑线(功率负)', 2.65, ink, bold=True)
line(223, 61.8, 227, 61.8, red, w=0.5)
line(223, 70.5, 227, 70.5, blue, w=0.5)
line(223, 79.2, 227, 79.2, ink, w=0.5)

rrect(157, 90, 118, 24, '#fff5f3', red, 0.35, rx=1.5)
text(161, 96.5, '① 散件提醒：优信 3P 蓝端子/排针默认散装，有烙铁须先焊死再通电！', 2.45, red, bold=True)
text(161, 102.5, '② 翻面看背面丝印【+ / LOAD / -】拧线，严禁把 + 和 - 接反！', 2.45, ink)
text(161, 108.5, '③ 光耦 817 次级须从【+】取电驱动栅极；悬空时 MOS 完全不导通。', 2.45, muted)

# Zoom B: Benhua SPL-82 Internal Bus + 7cm Jumper Bridge (y=123..199)
rrect(152, 123, 128, 76, '#ffffff', red, 0.4, rx=2)
text(157, 130.0, 'B. 本画 SPL-82（二进八出）内部结构与 7cm 跨接桥', 3.15, red, bold=True)

# Top inputs (Left Orange, Right Blue)
sx0, sy0 = 166.0, 146.5
# Top Left In
rrect(sx0 + 18, sy0 - 8, 12, 8, '#f59e6b', ink, 0.3, rx=0.6)
text(sx0 + 24, sy0 - 2.8, '顶左', 2.25, ink, 'middle', bold=True)
# Top Right In
rrect(sx0 + 66, sy0 - 8, 12, 8, '#7ab0e6', ink, 0.3, rx=0.6)
text(sx0 + 72, sy0 - 2.8, '顶右', 2.25, ink, 'middle', bold=True)

# Plastic splitter body + central insulation wall
rrect(sx0, sy0, 96, 21, '#f1f4f6', ink, 0.4, rx=1.2)
rrect(sx0 + 4, sy0 + 3.5, 40, 14, '#ffe7de', red, 0.35, rx=1)
text(sx0 + 24, sy0 + 10.0, '左半铜排 (全通)', 2.45, red, 'middle', bold=True)
text(sx0 + 24, sy0 + 15.0, '橙柄 · 1进4出', 2.2, muted, 'middle')

line(sx0 + 48, sy0 + 1, sx0 + 48, sy0 + 20, ink, w=0.8)
text(sx0 + 48, sy0 - 2, '中间隔离!', 2.2, red, 'middle', bold=True)

rrect(sx0 + 52, sy0 + 3.5, 40, 14, '#e2eefb', blue, 0.35, rx=1)
text(sx0 + 72, sy0 + 10.0, '右半铜排 (全通)', 2.45, blue, 'middle', bold=True)
text(sx0 + 72, sy0 + 15.0, '蓝柄 · 1进4出', 2.2, muted, 'middle')

# Bottom 8 ports
for b_i in range(8):
    bx_p = sx0 + 4.5 + b_i * 11.2
    is_left = b_i < 4
    rrect(bx_p, sy0 + 21, 9.0, 7.0, '#ffd7c7' if is_left else '#cfe4fa', ink, 0.25, rx=0.4)
    text(bx_p + 4.5, sy0 + 25.8, f'底{b_i+1}', 2.1, ink, 'middle', bold=True)

# Draw 7cm U-bridge from 底1 to 顶右 cleanly
b1_x = sx0 + 9.0
b1_y = sy0 + 28.0
tr_x = sx0 + 78.0
tr_y = sy0 - 4.0
line(b1_x, b1_y, b1_x, b1_y + 4.2, red, w=0.95)
line(b1_x, b1_y + 4.2, sx0 + 101.0, b1_y + 4.2, red, w=0.95)
line(sx0 + 101.0, b1_y + 4.2, sx0 + 101.0, tr_y, red, w=0.95)
line(sx0 + 101.0, tr_y, tr_x, tr_y, red, w=0.95)
text(sx0 + 54.0, b1_y + 8.5, '← 7cm 线从【底1】U形跨接到【顶右】，把左右并成 7 路输出！', 2.35, red, 'middle', bold=True)

# Incoming wire at 顶左 (label cleanly to the right of the vertical incoming red wire)
line(sx0 + 24, sy0 - 12.0, sx0 + 24, sy0 - 8, red, w=0.95)
text(sx0 + 27.0, sy0 - 9.5, '← DC 进线', 2.3, red, 'start', bold=True)

text(157, 194.5, '结论：1号盒全插红线/+12V，2号盒全插黑线/-12V，红黑永不混插！', 2.6, ink, bold=True)

# Zoom C: COB Pad Silkscreen + 4PIN Piercing Clip (y=203..271)
rrect(152, 203, 128, 68, '#ffffff', cyan_dark, 0.4, rx=2)
text(157, 210.5, 'C. 皓夜 8mm COB 焊盘认字 ＋ 华连 4PIN 穿刺水晶头', 3.15, cyan_dark, bold=True)

# COB Strip graphic on left (x=159..214)
rrect(159, 221, 56, 20, '#eef2f5', ink, 0.35, rx=0.6)
rrect(159, 224.5, 40, 13, '#f7cf39', orange, 0.25, rx=0.4)
text(177, 232.3, 'COB 发光胶层', 2.45, ink, 'middle', bold=True)
# 4 copper pads at cut end
pads = [('+12V', red), ('G', green), ('R', red), ('B', blue)]
for pi, (plbl, pcol) in enumerate(pads):
    py_pad = 222.2 + pi * 4.5
    rrect(202, py_pad, 10, 3.2, '#e2a83c', ink, 0.2, rx=0.3)
    text(207, py_pad + 2.5, plbl, 2.0, ink, 'middle', bold=True)
# Scissor dashed gold line
line(214, 217, 214, 245, orange, w=0.5, dash='1.2 0.8')
text(214, 215.8, '✂ 严格沿金线剪', 2.25, orange, 'middle', bold=True)

# Crystal Clip on right (x=220..255)
rrect(222, 219, 26, 24, '#e3f5f7', cyan_dark, 0.45, rx=1.2)
text(235, 229, '华连 4PIN', 2.45, cyan_dark, 'middle', bold=True)
text(235, 235, '水晶刺针头', 2.45, ink, 'middle', bold=True)
for pi, (plbl, pcol) in enumerate(pads):
    py_pad = 223.8 + pi * 4.5
    line(248, py_pad, 275, py_pad, '#66747e', w=0.6)
text(262, 246.5, '记清哪根连+12V!', 2.35, red, 'middle', bold=True)

text(157, 255.0, '• 注意 8mm COB 焊盘常见丝印是【+12V / G / R / B】，绿常在红前！', 2.55, red, bold=True)
text(157, 261.0, '• 压紧前目视 4 枚金属刺针对准 4 块铜片正中，再按功能进 DF 端子。', 2.55, ink)
text(157, 267.0, '• 若 R/G/B 不慎对接颠倒，改 code.py 一行配置即可，无需撬开水晶头！', 2.55, muted)

# Column 3 (Right: x=292..405, y=26..275): Firmware, USR 8-Mode Check, spicecfg & FAQ
rrect(292, 26, 113, 249, card_bg, ink, sw=0.45, rx=3)
text(348.5, 33.8, '③ 刷固件 · USR 试光 · spicecfg 与排障', 4.0, ink, 'middle', bold=True)

# Block 1: Firmware Flashing
rrect(297, 39, 103, 47, '#ffffff', cyan_dark, 0.4, rx=2)
text(301, 45.8, '1. 刷入 CircuitPython 与固件（不接 12V）', 2.95, cyan_dark, bold=True)
text(301, 52.0, '① 按住 BOOT 插能传数据的 Type-C 线 ➔ 出现 RPI-RP2 盘', 2.45, ink)
text(301, 57.8, '② 拖入 YD-RP2040（或 Pico）版 CircuitPython .uf2', 2.45, ink)
text(301, 63.6, '③ 等出现 CIRCUITPY 盘后，拷入 boot.py 与 code.py', 2.45, ink)
text(301, 69.4, '④ 完整拔插一次 USB！蓝灯快闪 3 下后转 1.5s 心跳，', 2.45, red, bold=True)
text(301, 75.2, '   Windows 设备列表出现「IIDX Wing RGB」即成功！', 2.45, muted)
text(301, 81.2, '⑤ 开机自动按 30% 亮度依次闪亮 左RGB->右RGB (1.3s)', 2.45, cyan_dark, bold=True)

# Block 2: USR Button 8-Mode Test Table
rrect(297, 90, 103, 82, '#ffffff', orange, 0.4, rx=2)
text(301, 96.8, '2. 板载 USR 按键免电脑 8 档自检（固件内置）', 2.95, orange, bold=True)
text(301, 102.5, '短按 <0.7s 逐档切换；任意档长按 ≥0.7s 立刻熄灯回 0 档', 2.4, muted)

modes_tbl = [
    ('0 档', 'HID 正常模式', '等待 spice2x 游戏数据（默认）', cyan_dark),
    ('1~3', '左翼 红 / 绿 / 蓝', '单独 50% 亮度检查左三路顺序', red),
    ('4~6', '右翼 红 / 绿 / 蓝', '单独 50% 亮度检查右三路顺序', blue),
    ('7 档', '双翼 IIDX 闪电青', '免电脑插充电宝测 280×120 样片！', cyan_dark),
    ('8 档', '双翼 100% 满载全白', '装两条 1.06m 灯带后通电 5 分钟测温', orange),
]
for mi, (mk, mn, md, mcol) in enumerate(modes_tbl):
    ym = 107.0 + mi * 12.2
    rrect(301, ym, 95, 10.5, '#f8fafb', '#dce4ea', 0.25, rx=1)
    text(304, ym + 4.4, f'{mk} · {mn}', 2.55, mcol, bold=True)
    text(304, ym + 8.8, md, 2.35, muted)

# Block 3: spicecfg & Software Swap
rrect(297, 176, 103, 40, '#ffffff', green, 0.4, rx=2)
text(301, 182.8, '3. spicecfg → Lights 绑定与软件调序', 2.95, green, bold=True)
text(301, 189.0, '• Left Avg R/G/B ➔ IIDX Wing RGB 通道 1 / 2 / 3', 2.5, ink)
text(301, 194.8, '• Right Avg R/G/B ➔ IIDX Wing RGB 通道 4 / 5 / 6', 2.5, ink)
text(301, 200.6, '• Options → Tape LED Avg Algorithm 建议选 avg', 2.45, muted)
text(301, 207.0, '• 红绿亮反免拆线：改 code.py 中 LEFT_RGB_ORDER=(1,0,2)', 2.45, red, bold=True)
text(301, 212.5, '  Ctrl+S 保存立刻生效！（低亮偏色可把 600Hz 改 400Hz）', 2.35, muted)

# Block 4: Troubleshooting
rrect(297, 220, 103, 51, '#fff8f6', red, 0.4, rx=2)
text(301, 226.8, '4. 常见问题 10 秒定位速查', 2.95, red, bold=True)
text(301, 233.2, '• 灯全不亮：查 D4184「+」接了 +12V 吗？SPL-82 插跨接桥了吗？', 2.4, ink)
text(301, 239.2, '  优信散件 3P 端子是否已焊牢？（勿虚插通电）', 2.4, muted)
text(301, 245.5, '• 通 12V 就常亮白光不受控：D4184「+/-/LOAD」接反或体二极管直通', 2.4, red, bold=True)
text(301, 251.5, '• 认不出 IIDX Wing RGB：拷完 boot.py 后忘了完整拔插一次 USB', 2.4, ink)
text(301, 257.5, '• 没出现 RPI-RP2：换确认能传数据的 Type-C 线，先按 BOOT 再插线', 2.4, ink)
text(301, 263.5, '• 退出游戏灯未熄：随手关 12V 排插或长按 USR 键 0.7s 清零', 2.4, muted)

write_svg(3)
print('Generated 安装图解_1.svg, 安装图解_2.svg, 安装图解_3.svg cleanly.')

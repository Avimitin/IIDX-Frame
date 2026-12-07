"""Generate A3 landscape three-view installation & corner-bracket collision check SVG for R4 marquee."""
from pathlib import Path
import html
import json
import math

D = Path(__file__).resolve().parent
V43 = D.parents[1] / '01_frame' / 'reference' / '完整稿_V43.json'
CFG_PATH = D / '轮廓_mm.json'

ink = '#182128'
muted = '#4e6673'
cyan = '#229da2'
cyan_dark = '#147780'
orange = '#c86424'
red = '#d1342f'
green = '#1e824c'
blue = '#2463a8'
card_bg = '#f8fafb'
border = '#c7d3db'
alu_fill = '#d5dde2'
alu_stroke = '#4f606b'
plate_fill = '#cfd7dc'
plate_dark = '#3b4952'
bezel_fill = '#4a5963'

a = []


def text(x, y, s, size=3.6, color=ink, align='start', bold=False, halo=False):
    st = ' style="paint-order:stroke;stroke:#fafcfd;stroke-width:1.4px;stroke-linejoin:round"' if halo else ''
    a.append(
        f'<text x="{x:.3f}" y="{y:.3f}" font-family="Noto Sans CJK SC, Source Han Sans SC, sans-serif" '
        f'font-size="{size}" fill="{color}" text-anchor="{align}" '
        f'font-weight="{700 if bold else 400}"{st}>{html.escape(s)}</text>'
    )


def line(x1, y1, x2, y2, col=muted, w=0.32, dash=''):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    a.append(
        f'<path d="M{x1:.3f},{y1:.3f} L{x2:.3f},{y2:.3f}" fill="none" stroke="{col}" '
        f'stroke-width="{w}"{da} stroke-linecap="round"/>'
    )


def poly(pts, fill, stroke=ink, w=0.30, dash='', opacity=1.0):
    cc = ' '.join(f'{px:.3f},{py:.3f}' for px, py in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    a.append(
        f'<polygon points="{cc}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"'
        f'{da}{op} stroke-linejoin="round"/>'
    )


def rect(x, y, w, h, fill, stroke=ink, sw=0.30, dash='', opacity=1.0):
    da = f' stroke-dasharray="{dash}"' if dash else ''
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    a.append(
        f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{sw}"{da}{op}/>'
    )


def rrect(x, y, w, h, fill=card_bg, stroke=border, sw=0.35, rx=2.2, opacity=1.0):
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    a.append(
        f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{op}/>'
    )


def circle(cx, cy, r, fill, stroke=ink, sw=0.25):
    a.append(
        f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def arrow_h(x1, x2, y, lbl, col=orange, text_y=None, size=3.1, ext_y=None):
    line(x1, y, x2, y, col, w=0.30)
    for px in (x1, x2):
        if ext_y is not None:
            line(px, ext_y, px, y + (1.4 if y > ext_y else -1.4), col, w=0.20, dash='0.8 0.8')
        line(px, y - 1.3, px, y + 1.3, col, w=0.32)
    s1 = 1.6 if x2 > x1 else -1.6
    poly([(x1, y), (x1 + s1, y - 0.65), (x1 + s1, y + 0.65)], col, col, 0.1)
    poly([(x2, y), (x2 - s1, y - 0.65), (x2 - s1, y + 0.65)], col, col, 0.1)
    if lbl:
        ty = y - 1.4 if text_y is None else text_y
        text(0.5 * (x1 + x2), ty, lbl, size, col, 'middle', bold=True)


def arrow_v(x, y1, y2, lbl, col=orange, tx_off=1.8, align='start', size=3.1, ext_x=None, halo=False):
    line(x, y1, x, y2, col, w=0.30)
    for py in (y1, y2):
        if ext_x is not None:
            line(ext_x, py, x + (1.4 if x > ext_x else -1.4), py, col, w=0.20, dash='0.8 0.8')
        line(x - 1.3, py, x + 1.3, py, col, w=0.32)
    s1 = 1.6 if y2 > y1 else -1.6
    poly([(x, y1), (x - 0.65, y1 + s1), (x + 0.65, y1 + s1)], col, col, 0.1)
    poly([(x, y2), (x - 0.65, y2 - s1), (x + 0.65, y2 - s1)], col, col, 0.1)
    if lbl:
        text(x + tx_off, 0.5 * (y1 + y2) + 1.1, lbl, size, col, align, bold=True, halo=halo)


def marquee_poly_pts(half_w, half_h=130.0, cham=93.0):
    return [
        (-half_w, -half_h),
        (half_w, -half_h),
        (half_w, half_h - cham),
        (half_w - cham, half_h),
        (-half_w + cham, half_h),
        (-half_w, half_h - cham),
    ]


def build():
    global a
    v43 = json.loads(V43.read_text())
    cfg = json.loads(CFG_PATH.read_text())

    ents = v43['entities']
    def coord(p):
        return (p['x'], -p['z'], p['y'] - 90.0)
    beam = next(e for e in ents if e['name'].startswith('顶牌横梁'))
    w_rail = next(e for e in ents if e['name'].startswith('左-翼后缘梁'))
    arm = next(e for e in ents if e['name'].startswith('左-顶牌支臂'))
    p01_ent = next(e for e in ents if e['type'] == 'Panel' and '右-P01' in e['name'])

    axis = (0.0, -0.5, math.sqrt(3.0) / 2.0)
    u_vec = (0.0, -math.sqrt(3.0) / 2.0, -0.5)
    n_vec = (0.0, -math.sqrt(3.0) / 2.0, -0.5)
    b_sp = coord(beam['sp'])
    b_ep = coord(beam['ep'])
    bc = tuple(0.5 * (b_sp[k] + b_ep[k]) for k in range(3))
    surface = tuple(bc[k] + axis[k] * 90.0 + n_vec[k] * 21.0 for k in range(3))

    a = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297">',
        '<defs>',
        '  <pattern id="redHatch" width="2.2" height="2.2" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">',
        f'    <rect width="2.2" height="2.2" fill="{red}" fill-opacity="0.22"/>',
        f'    <line x1="0" y1="0" x2="0" y2="2.2" stroke="{red}" stroke-width="0.68"/>',
        '  </pattern>',
        '  <pattern id="aluHatch" width="2.5" height="2.5" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">',
        f'    <line x1="0" y1="0" x2="0" y2="2.5" stroke="#8595a0" stroke-width="0.45"/>',
        '  </pattern>',
        '</defs>',
        '<rect width="420" height="297" fill="white"/>',
    ]

    # Header & Warning Banner
    text(14, 13.5, 'R4 顶牌安装三视图（正视 / 俯视 / 侧视）与 2020 前角码干涉核查', 6.8, ink, bold=True)
    rrect(256, 7.2, 150, 8.6, '#fdeceb', red, sw=0.45, rx=1.8)
    text(331, 12.8, '注意：现 1480mm 背板左右各撞角码 13mm！请暂勿打印 P1–P5', 3.45, red, 'middle', bold=True)
    text(14, 19.5, '依据 V43 实机框架（1510mm 顶梁 · 220mm 支臂 · 30° 前倾）与 R4 生成_H2C_R4.py 实算；1280×240 PET 画片不干涉（每侧剩 87mm）', 3.4, muted)
    line(14, 22.5, 406, 22.5, muted, w=0.32)
    line(14, 283.5, 406, 283.5, muted, w=0.32)
    text(14, 289.5, 'IIDX LIGHTNING MODEL R4  ·  装配面正投影三视图（毫米 mm）  ·  仅作干涉核查与改宽确认，未修改 STL', 3.3, muted)
    text(406, 289.5, '顶牌装配三视图核查  ·  1 / 1', 3.3, muted, 'end')

    s = 1.0 / 6.0
    cx = 152.0

    def fx(x_mm):
        return cx + x_mm * s

    # ==========================================================================
    # PANEL 1 (Top-Left): FRONT VIEW (1:6)
    # ==========================================================================
    rrect(14, 25, 276, 98, '#fafcfd', border, sw=0.35, rx=2.5)
    text(19, 31.5, '① 正视图（沿顶牌正面垂直看 · 比例 1∶6 · 对齐下方俯视图）', 4.3, ink, bold=True)
    rect(164, 28.2, 4.2, 2.8, 'url(#redHatch)', red, 0.35)
    text(170, 30.7, '红斜线：撞角码干涉区', 3.0, red, bold=True)
    line(206, 29.6, 213, 29.6, green, 0.55, '2.0 1.2')
    text(214.5, 30.7, '方案A 1440', 3.0, green, bold=True)
    line(238, 29.6, 245, 29.6, blue, 0.55, '1.2 1.0')
    text(246.5, 30.7, '方案B 1316', 3.0, blue, bold=True)

    fy0 = 74.8

    def fy(y_loc):
        return fy0 - y_loc * s

    rect(fx(-755), fy(-80), 1510 * s, 20 * s, alu_fill, alu_stroke, 0.35)
    rect(fx(-775), fy(-80), 20 * s, 20 * s, '#b8c3ca', alu_stroke, 0.40)
    rect(fx(755), fy(-80), 20 * s, 20 * s, '#b8c3ca', alu_stroke, 0.40)
    rect(fx(-775), fy(-100), 20 * s, 30 * s, '#dde4e8', alu_stroke, 0.25, dash='1.2 0.8', opacity=0.7)
    rect(fx(755), fy(-100), 20 * s, 30 * s, '#dde4e8', alu_stroke, 0.25, dash='1.2 0.8', opacity=0.7)

    poly([(fx(px), fy(py)) for px, py in marquee_poly_pts(740.0, 130.0, 93.0)], plate_fill, plate_dark, 0.45, opacity=0.80)
    for sx in (-444.0, -148.0, 148.0, 444.0):
        line(fx(sx), fy(130.0), fx(sx), fy(-130.0), '#6d7c86', 0.25, '1.2 0.9')

    rect(fx(-640.9), fy(130.0), 1281.8 * s, 17.0 * s, bezel_fill, ink, 0.22, opacity=0.75)
    rect(fx(-640.9), fy(-113.0), 1281.8 * s, 18.6 * s, bezel_fill, ink, 0.22, opacity=0.75)
    rect(fx(-648.0), fy(112.7), 14.0 * s, 225.4 * s, bezel_fill, ink, 0.22, opacity=0.80)
    rect(fx(634.0), fy(112.7), 14.0 * s, 225.4 * s, bezel_fill, ink, 0.22, opacity=0.80)

    rect(fx(-640.0), fy(118.0), 1280.0 * s, 240.0 * s, '#dff3f6', cyan_dark, 0.35, dash='1.4 0.8', opacity=0.55)
    rect(fx(-634.0), fy(113.0), 1268.0 * s, 226.0 * s, '#ffffff', cyan_dark, 0.35, opacity=0.72)

    m5_xs = [-618.0, -491.0, -370.0, -222.0, -74.0, 74.0, 222.0, 370.0, 491.0, 618.0]
    for mx in m5_xs:
        circle(fx(mx), fy(-90.0), 0.75, '#eef3f5', '#2a3740', 0.25)

    rect(fx(-755), fy(-80), 28 * s, 20 * s, '#96a5ae', ink, 0.45)
    rect(fx(727), fy(-80), 28 * s, 20 * s, '#96a5ae', ink, 0.45)
    rect(fx(-740), fy(-80), 13 * s, 20 * s, 'url(#redHatch)', red, 0.55)
    rect(fx(727), fy(-80), 13 * s, 20 * s, 'url(#redHatch)', red, 0.55)

    poly([(fx(px), fy(py)) for px, py in marquee_poly_pts(720.0, 130.0, 83.0)], 'none', green, 0.45, dash='2.0 1.1')
    poly([(fx(px), fy(py)) for px, py in marquee_poly_pts(658.0, 130.0, 0.0)], 'none', blue, 0.45, dash='1.1 0.9')

    text(cx, fy(12.0), '1280 × 240 PET 画片（夹框后净可视 1268 × 226）', 3.6, cyan_dark, 'middle', bold=True)
    text(cx, fy(-18.0), '虚线圆：10 颗 M5×16 沉头锁 2020 横梁 (Y=-90，全部藏在画片背后)', 3.0, muted, 'middle')
    text(fx(-694), fy(10), 'P1', 3.2, plate_dark, 'middle', bold=True)
    text(fx(694), fy(10), 'P5', 3.2, plate_dark, 'middle', bold=True)

    # Clean interior-bound collision callouts (never reach panel borders)
    line(fx(-733.5), fy(-80), fx(-708), fy(-35), red, 0.34)
    text(fx(-707), fy(-32), '左撞13mm', 2.85, red, 'start', bold=True, halo=True)
    line(fx(733.5), fy(-80), fx(708), fy(-35), red, 0.34)
    text(fx(707), fy(-32), '右撞13mm', 2.85, red, 'end', bold=True, halo=True)

    arrow_h(fx(-640), fx(640), 48.2, '1280（PET 画片净宽 · 距角码各剩 87 mm）', cyan_dark, 47.0, 2.95, ext_y=fy(118))
    arrow_h(fx(-727), fx(727), 42.2, '1454（两前角码内净宽 · 实测基准）', red, 41.0, 2.95, ext_y=fy(-80))
    arrow_h(fx(-775), fx(775), 36.2, '1550（含左/右 2020 支臂总外宽）', alu_stroke, 35.0, 2.95, ext_y=fy(-80))

    arrow_h(fx(-740), fx(740), 102.2, '1480（现 R4 P1–P5 总宽 · 越界各 13 mm!）', red, 106.4, 3.0, ext_y=fy(-130))
    arrow_h(fx(-755), fx(755), 112.5, '1510（现有 2020 顶牌横梁净长）', alu_stroke, 116.8, 2.95, ext_y=fy(-100))

    arrow_v(fx(602), fy(130), fy(-130), '260', plate_dark, 1.5, 'start', 2.9)
    arrow_v(fx(552), fy(118), fy(-122), '240', cyan_dark, -1.5, 'end', 2.9)

    for gx, col in [(-755, '#b8c4cc'), (-727, '#e2a3a0'), (-640, '#a6d2d6'), (640, '#a6d2d6'), (727, '#e2a3a0'), (755, '#b8c4cc')]:
        line(fx(gx), 123, fx(gx), 127.5, col, 0.22, '1.0 1.0')

    # ==========================================================================
    # PANEL 2 (Middle-Left): TOP VIEW (1:6)
    # ==========================================================================
    rrect(14, 127.5, 276, 62.5, '#fafcfd', border, sw=0.35, rx=2.5)
    text(19, 134.2, '② 俯视图（沿顶牌板面朝下看 X–Z 纵深 · 比例 1∶6 · X 坐标与正视图严格对齐）', 4.3, ink, bold=True)
    text(285, 134.2, '下方 = 玩家前侧 (+Z)  ｜  上方 = 电视/后方 (-Z)', 3.1, muted, 'end')

    tz0 = 149.0

    def fz(z_loc):
        return tz0 + z_loc * s

    rect(fx(-755), fz(-31), 1510 * s, 20 * s, alu_fill, alu_stroke, 0.35)
    rect(fx(-775), fz(-36), 20 * s, 220 * s, '#c3cdd3', alu_stroke, 0.38)
    rect(fx(755), fz(-36), 20 * s, 220 * s, '#c3cdd3', alu_stroke, 0.38)
    rect(fx(-775), fz(184), 20 * s, 20 * s, '#dce3e7', alu_stroke, 0.30, dash='1.0 0.8')
    rect(fx(755), fz(184), 20 * s, 20 * s, '#dce3e7', alu_stroke, 0.30, dash='1.0 0.8')

    rect(fx(-740), fz(-2.0), 1480 * s, 2.0 * s, plate_dark, ink, 0.28)
    rect(fx(-740), fz(-3.2), 100 * s, 3.2 * s, plate_dark, ink, 0.25)
    rect(fx(640), fz(-3.2), 100 * s, 3.2 * s, plate_dark, ink, 0.25)
    for mx in m5_xs:
        rect(fx(mx - 13), fz(-11), 26 * s, 9 * s, '#85949e', ink, 0.20)
    rect(fx(-640), fz(0.0), 1280 * s, 1.5 * s, '#7bd5de', cyan_dark, 0.25)
    rect(fx(-648), fz(0.0), 14 * s, 5.6 * s, bezel_fill, ink, 0.22)
    rect(fx(634), fz(0.0), 14 * s, 5.6 * s, bezel_fill, ink, 0.22)

    rect(fx(-755), fz(-11), 28 * s, 28 * s, '#96a5ae', ink, 0.45)
    rect(fx(727), fz(-11), 28 * s, 28 * s, '#96a5ae', ink, 0.45)
    rect(fx(-740), fz(-6), 13 * s, 10 * s, 'url(#redHatch)', red, 0.55)
    rect(fx(727), fz(-6), 13 * s, 10 * s, 'url(#redHatch)', red, 0.55)

    for px, col in [(-720, green), (-658, blue), (720, green), (658, blue)]:
        line(fx(px), fz(-12), fx(px), fz(14), col, 0.40, '1.2 0.8')

    text(cx, fz(58), '← 顶牌横梁向后退让于两翼后缘梁上方（220 mm 支臂拉出空间，为电视与俯视留净空） →', 3.15, muted, 'middle')
    text(cx, fz(104), '关键尺寸关系：两支臂内距 = 1510 mm  ｜  两前角码各占 28 mm  →  角码间净空 = 1454 mm', 3.25, ink, 'middle', bold=True)
    text(cx, fz(148), '1280 PET 画片（-640..+640）＋ S 压条（-648..+648）距前角码各留 79~87 mm，完全不干涉', 3.15, cyan_dark, 'middle', bold=True)
    arrow_v(fx(775) + 4.0, fz(-36), fz(184), '220', alu_stroke, 1.5, 'start', 2.9, ext_x=fx(775))
    text(fx(-708), fz(70), '角码凸出板前 +17mm', 2.95, red, 'start', bold=True)
    line(fx(-736), fz(17), fx(-710), fz(63), red, 0.30)

    # ==========================================================================
    # PANEL 3A (Bottom-Left): ENLARGED LEFT CORNER INTERFERENCE (1:1)
    # ==========================================================================
    rrect(14, 193, 188, 88, '#fafcfd', border, sw=0.35, rx=2.5)
    text(19, 199.8, '③ 左端角码干涉局部放大（俯视 1∶1 原大实尺）', 4.15, ink, bold=True)
    text(19, 205.2, '横轴 X = -780..-605 mm  ·  纵轴 Z = -36..+24 mm（1 mm 图纸 = 1 mm 实物）', 2.95, muted)

    s_det = 1.0
    dx0 = 20.5 - (-780.0) * s_det
    dz0 = 247.5

    def det_x(xm):
        return dx0 + xm * s_det

    def det_z(zm):
        return dz0 + zm * s_det

    rect(det_x(-775), det_z(-36), 20, 58, '#c5cfd5', alu_stroke, 0.42)
    text(det_x(-765), det_z(-22), '支臂', 2.8, '#36454f', 'middle', bold=True)
    text(det_x(-765), det_z(-17), '20', 2.6, '#36454f', 'middle')
    rect(det_x(-755), det_z(-31), 150, 20, alu_fill, alu_stroke, 0.40)
    rect(det_x(-755), det_z(-31), 150, 20, 'url(#aluHatch)', 'none', 0.0, opacity=0.45)
    text(det_x(-670), det_z(-20.2), '2020 顶牌横梁（截断示意）', 3.1, '#3b4a54', 'middle', bold=True)

    rect(det_x(-740), det_z(-3.2), 100, 3.2, plate_fill, plate_dark, 0.40)
    rect(det_x(-640), det_z(-2.0), 35, 2.0, plate_fill, plate_dark, 0.35)
    rect(det_x(-631), det_z(-11.0), 26, 9.0, '#96a4ad', plate_dark, 0.30)
    line(det_x(-618), det_z(-33), det_x(-618), det_z(5), orange, 0.30, '1.2 0.8')
    text(det_x(-618), det_z(9.8), 'M5孔 -618', 2.75, orange, 'middle', bold=True)

    rect(det_x(-648), det_z(0), 14, 5.6, bezel_fill, ink, 0.32)
    text(det_x(-641), det_z(9.8), 'S压条', 2.65, bezel_fill, 'middle', bold=True)
    rect(det_x(-640), det_z(0), 35, 1.5, '#6cd3dd', cyan_dark, 0.30)
    # Place PET label cleanly below sheet to right of S strip without touching 87 dim line!
    line(det_x(-632), det_z(1.2), det_x(-628), det_z(4.2), cyan_dark, 0.25)
    text(det_x(-627), det_z(5.2), 'PET画片(-640起)', 2.65, cyan_dark, 'start', bold=True)

    rect(det_x(-755), det_z(-11), 28, 28, '#96a5ae', ink, 0.45, opacity=0.88)
    text(det_x(-741), det_z(11.5), '2020前角码', 2.95, ink, 'middle', bold=True)
    text(det_x(-741), det_z(15.2), '28×28×20', 2.6, ink, 'middle')

    rect(det_x(-740), det_z(-3.2), 13, 3.2, 'url(#redHatch)', red, 0.65)

    line(det_x(-720), det_z(-15), det_x(-720), det_z(18), green, 0.60, '1.5 1.0')
    text(det_x(-720) + 1.2, det_z(14.5), '方案A -720', 2.85, green, 'start', bold=True)
    line(det_x(-658), det_z(-15), det_x(-658), det_z(18), blue, 0.60, '1.1 0.8')
    text(det_x(-658) - 1.2, det_z(14.5), '方案B -658', 2.85, blue, 'end', bold=True)

    arrow_h(det_x(-740), det_x(-727), det_z(-15.5), '13 干涉', red, det_z(-17.0), 2.85)
    arrow_h(det_x(-727), det_x(-720), det_z(23.2), '7', green, det_z(22.0), 2.85)
    arrow_h(det_x(-727), det_x(-658), det_z(29.2), '69 (方案B 距角码净空)', blue, det_z(28.0), 2.85)
    arrow_h(det_x(-727), det_x(-640), det_z(-7.2), '87 (PET 距角码)', cyan_dark, det_z(-8.5), 2.85)
    arrow_v(det_x(-755) - 3.5, det_z(0), det_z(17), '+17', red, -1.2, 'end', 2.75)

    # ==========================================================================
    # PANEL 3B (Bottom-Middle): OPTIONS COMPARISON & CHECKLIST CARD
    # ==========================================================================
    rrect(206, 193, 84, 88, '#fffcf6', '#dfc9aa', sw=0.40, rx=2.5)
    text(210.5, 200.2, '④ 改宽方案与现场实测对照', 3.9, ink, bold=True)
    line(210.5, 203.0, 285.5, 203.0, '#e3d5c0', 0.28)

    text(210.5, 209.0, '1. 请拿卷尺实测现机架（1 处确认）：', 3.25, red, bold=True)
    text(212.5, 214.2, '• 顶牌横梁两只【前角码内沿之间】净距', 2.95, ink)
    text(214.5, 218.8, '图纸理论值 = 1454 mm (1510 - 28×2)', 2.9, muted)
    text(212.5, 223.4, '• 您手上 1280×240 PET 是否无背胶硬片', 2.95, ink)

    rrect(210.0, 227.5, 76.0, 23.0, '#eef7f1', green, sw=0.35, rx=1.8)
    text(213.0, 233.2, '改板方案 A：总宽缩为 1440×260', 3.25, green, bold=True)
    text(213.0, 238.2, '• X ∈ [-720, +720]，每侧避让角码 7 mm', 2.85, ink)
    text(213.0, 242.8, '• 保留机甲斜切端耳与暗槽风格（略窄耳）', 2.85, ink)
    text(213.0, 247.4, '• 1280×240 画片、U/B/M/S 五金全不动', 2.85, muted)

    rrect(210.0, 253.5, 76.0, 23.5, '#edf4fb', blue, sw=0.35, rx=1.8)
    text(213.0, 259.2, '改板方案 B：紧凑无耳 1316×260', 3.25, blue, bold=True)
    text(213.0, 264.2, '• X ∈ [-658, +658]，每侧离角码 69 mm', 2.85, ink)
    text(213.0, 268.8, '• 仅留 10 mm 外框包边，最省 PETG 耗材', 2.85, ink)
    text(213.0, 273.4, '• P1/P5 去掉斜角黑耳；画片/U/B/M/S 全不动', 2.85, muted)

    # ==========================================================================
    # PANEL 4A (Top-Right): SIDE VIEW (1:6)
    # ==========================================================================
    rrect(294, 25, 112, 165, '#fafcfd', border, sw=0.35, rx=2.5)
    text(299, 31.5, '⑤ 侧视图（真机 30° 前倾 · 1∶6）', 4.3, ink, bold=True)
    text(299, 37.0, '左侧 = 玩家面前  ｜  右侧 = 电视方向', 3.1, muted)

    # Map Y_fc in [-904, -365] -> shifted left slightly so right margin [378..404] is spacious for leaders!
    sy_ref_z = 2161.3
    sy_ref_px = 53.0
    sx_ref_y = -904.0
    sx_ref_px = 299.0

    def sv(y_fc, z_fl):
        return (sx_ref_px + (y_fc - sx_ref_y) * s, sy_ref_px + (sy_ref_z - z_fl) * s)

    p01_c = coord(p01_ent['position'])
    w_base = tuple(p01_c[k] - u_vec[k] * 187.5 - axis[k] * 630.0 for k in range(3))
    wing_yz = []
    for px, py in cfg['wing'][0]:
        yy = w_base[1] + u_vec[1] * px + axis[1] * py
        zz = w_base[2] + u_vec[2] * px + axis[2] * py + 750.0
        wing_yz.append((yy, zz))

    def clip_z_min(pts, zmin=1665.0):
        out = []
        for idx in range(len(pts)):
            p1 = pts[idx]
            p2 = pts[(idx + 1) % len(pts)]
            in1, in2 = p1[1] >= zmin, p2[1] >= zmin
            if in1:
                out.append(p1)
            if in1 != in2:
                t = (zmin - p1[1]) / (p2[1] - p1[1])
                out.append((p1[0] + t * (p2[0] - p1[0]), zmin))
        return out

    wing_clip = clip_z_min(wing_yz, 1665.0)
    poly([sv(y, z) for y, z in wing_clip], '#dcf3f6', cyan_dark, 0.38, opacity=0.72)
    text(*sv(-790, 1745), '侧翼亚克力', 2.85, cyan_dark, 'middle')

    ep_wr = coord(w_rail['ep'])
    wr_top = (ep_wr[1], ep_wr[2] + 750.0)
    wr_bot = (wr_top[0] + 0.5 * 291.0, wr_top[1] - 0.866025 * 291.0)
    nx_w, nz_w = -0.866025 * 10.0, -0.5 * 10.0
    wr_poly = [
        (wr_bot[0] + nx_w, wr_bot[1] + nz_w),
        (wr_top[0] + nx_w, wr_top[1] + nz_w),
        (wr_top[0] - nx_w, wr_top[1] - nz_w),
        (wr_bot[0] - nx_w, wr_bot[1] - nz_w),
    ]
    poly([sv(y, z) for y, z in wr_poly], '#cfd7dc', alu_stroke, 0.35)

    arm_sp = (coord(arm['sp'])[1], coord(arm['sp'])[2] + 750.0)
    arm_ep = (coord(arm['ep'])[1], coord(arm['ep'])[2] + 750.0)
    ax_p, az_p = -0.5 * 10.0, 0.866025 * 10.0
    arm_poly = [
        (arm_sp[0] - ax_p, arm_sp[1] - az_p),
        (arm_ep[0] - ax_p, arm_ep[1] - az_p),
        (arm_ep[0] + ax_p, arm_ep[1] + az_p),
        (arm_sp[0] + ax_p, arm_sp[1] + az_p),
    ]
    poly([sv(y, z) for y, z in arm_poly], '#c5cfd5', alu_stroke, 0.40)

    def marq_yz(yl, zl):
        return (
            surface[1] + axis[1] * yl + n_vec[1] * zl,
            surface[2] + 750.0 + axis[2] * yl + n_vec[2] * zl,
        )

    poly([sv(*p) for p in [marq_yz(-100, -31), marq_yz(-80, -31), marq_yz(-80, -11), marq_yz(-100, -11)]], alu_fill, alu_stroke, 0.45)
    poly([sv(*p) for p in [marq_yz(-100, -11), marq_yz(-80, -11), marq_yz(-80, 17), marq_yz(-100, 17)]], 'url(#redHatch)', red, 0.45)
    poly([sv(*p) for p in [marq_yz(-130, -3.2), marq_yz(130, -3.2), marq_yz(130, 0), marq_yz(-130, 0)]], plate_dark, ink, 0.35)
    poly([sv(*p) for p in [marq_yz(113, 0), marq_yz(130, 0), marq_yz(130, 5.6), marq_yz(113, 5.6)]], bezel_fill, ink, 0.25)
    poly([sv(*p) for p in [marq_yz(-131.6, 0), marq_yz(-113, 0), marq_yz(-113, 5.6), marq_yz(-131.6, 5.6)]], bezel_fill, ink, 0.25)
    poly([sv(*p) for p in [marq_yz(-122, 0), marq_yz(118, 0), marq_yz(118, 1.5), marq_yz(-122, 1.5)]], '#5dcad6', cyan_dark, 0.28)

    # Staggered, completely separated callouts around marquee in Side View!
    tv_y = sv(-365, 1890)[1]
    line(297, tv_y, 392, tv_y, blue, 0.40, '2.0 1.2')

    mb_x, mb_y = sv(*marq_yz(-131.6, 0))
    mt_x, mt_y = sv(*marq_yz(130, 0))

    # 1. Top elevation above marquee
    text(mt_x - 3, mt_y - 2.2, '顶牌上缘 Z≈2161', 2.85, ink, 'middle', bold=True)

    # 2. Angled cantilever dims on LEFT of marquee (210 & 30)
    p_top = sv(*marq_yz(130, 26))
    p_bm_t = sv(*marq_yz(-80, 26))
    p_bm_b = sv(*marq_yz(-100, 26))
    p_bot = sv(*marq_yz(-130, 26))
    line(*sv(*marq_yz(130, 5)), *p_top, orange, 0.22, '0.8 0.8')
    line(*sv(*marq_yz(-80, 5)), *p_bm_t, orange, 0.22, '0.8 0.8')
    line(*sv(*marq_yz(-130, 5)), *p_bot, orange, 0.22, '0.8 0.8')
    line(*p_top, *p_bot, orange, 0.32)
    text(0.5 * (p_top[0] + p_bm_t[0]) - 2.5, 0.5 * (p_top[1] + p_bm_t[1]), '上挑 210', 2.85, orange, 'end', bold=True)
    # Leader for 下垂 30 routed down-left cleanly into empty space above wing!
    p_mid30 = (0.5 * (p_bm_b[0] + p_bot[0]), 0.5 * (p_bm_b[1] + p_bot[1]))
    line(p_mid30[0], p_mid30[1], 338, 79, orange, 0.28)
    text(337, 79.8, '下垂 30', 2.85, orange, 'end', bold=True)

    # 3. Red bracket protrusion leader routed UP-RIGHT to empty area (y=68)
    bk_x, bk_y = sv(*marq_yz(-90, 17))
    line(bk_x, bk_y, 382, 66, red, 0.32)
    text(403, 66.8, '角码凸板前+17', 2.8, red, 'end', bold=True)

    # 4. Marquee lower edge Z≈1935 routed cleanly to y=81 on right
    line(mb_x, mb_y, 382, mb_y, muted, 0.22, '0.9 0.9')
    line(mb_x + 4, mb_y, 384, 79, ink, 0.26)
    text(403, 79.8, '顶牌下缘 Z≈1935', 2.8, ink, 'end')

    # 5. +45 clearance arrow on right (x=388)
    arrow_v(388, mb_y, tv_y, '+45', blue, 1.5, 'start', 2.85, halo=True)

    # 6. TV top label routed DOWN-RIGHT below TV dashed line (y=114)
    line(384, tv_y, 384, 112, blue, 0.26)
    text(403, 115.2, '电视上缘 Z=1890', 2.85, blue, 'end', bold=True)

    # 7. Arm 220mm label cleanly under arm
    arm_mid = sv(0.5 * (arm_sp[0] + arm_ep[0]), 0.5 * (arm_sp[1] + arm_ep[1]))
    line(arm_mid[0], arm_mid[1] + 2, 368, 125, alu_stroke, 0.26)
    text(369, 126.5, '220支臂', 2.75, alu_stroke, 'start', bold=True)

    rrect(299, 146, 102, 40, '#f1f6f9', '#cad7df', sw=0.30, rx=1.8)
    text(303, 152.8, '为什么 260 高看起来也“快满”？', 3.25, ink, bold=True)
    text(303, 158.6, '• 横梁本身仅高 20mm（Z=1981），并非画框', 2.9, ink)
    text(303, 163.8, '• 顶牌向下仅挂出 30mm（高出电视 +45mm）', 2.9, ink)
    text(303, 169.0, '• 上方 210mm 全悬挑在开放高空（无上梁）', 2.9, ink)
    text(303, 174.2, '• 后方 220mm 支臂距板背 ≥184mm 仅下端接', 2.9, muted)
    text(303, 180.0, '→ 高度 260 / 画片 240 完全安全不碰！', 3.0, green, bold=True)

    # ==========================================================================
    # PANEL 4B (Bottom-Right): Y-Z BEAM MOUNTING SECTION (1:4)
    # ==========================================================================
    rrect(294, 193, 112, 88, '#fafcfd', border, sw=0.35, rx=2.5)
    text(299, 199.8, '⑥ 横梁 M5 安装剖面（中间区无角码 · 1∶4）', 3.9, ink, bold=True)
    text(299, 205.0, '板底仅锁横梁正面 (Z=-11)，M5 沉头藏于画片背面', 2.9, muted)

    s4 = 0.25
    sx4 = 342.0
    sy4 = 242.5

    def sec_pt(zl, yl):
        return (sx4 - zl * s4, sy4 - yl * s4)

    bx1, by1 = sec_pt(-11, -80)
    bx2, by2 = sec_pt(-31, -100)
    rect(bx1, by1, bx2 - bx1, by2 - by1, alu_fill, alu_stroke, 0.40)
    px1, py1 = sec_pt(0, 130)
    px2, py2 = sec_pt(-2, -130)
    rect(px1, py1, px2 - px1, py2 - py1, plate_dark, ink, 0.25)
    for yb_t, yb_b in [(130, 124), (-124, -130)]:
        rx1, ry1 = sec_pt(-2, yb_t)
        rx2, ry2 = sec_pt(-6.4, yb_b)
        rect(rx1, ry1, rx2 - rx1, ry2 - ry1, plate_dark, ink, 0.20)
    mx1, my1 = sec_pt(-2, -81)
    mx2, my2 = sec_pt(-11, -99)
    rect(mx1, my1, mx2 - mx1, my2 - my1, '#7a8891', ink, 0.25)
    line(*sec_pt(0.3, -90), *sec_pt(-16, -90), orange, 0.70)
    ux1, uy1 = sec_pt(5.6, 130)
    ux2, uy2 = sec_pt(0, 113)
    rect(ux1, uy1, ux2 - ux1, uy2 - uy1, bezel_fill, ink, 0.25)
    bx_s1, by_s1 = sec_pt(2.4, -122)
    bx_s2, by_s2 = sec_pt(0, -130)
    rect(bx_s1, by_s1, bx_s2 - bx_s1, by_s2 - by_s1, '#95a3ac', ink, 0.20)
    mx_s1, my_s1 = sec_pt(5.6, -113)
    mx_s2, my_s2 = sec_pt(2.5, -131.6)
    rect(mx_s1, my_s1, mx_s2 - mx_s1, my_s2 - my_s1, bezel_fill, ink, 0.25)
    pt1, py_t1 = sec_pt(1.4, 118)
    pt2, py_t2 = sec_pt(0.2, -122)
    rect(pt1, py_t1, pt2 - pt1, py_t2 - py_t1, '#49c1ce', cyan_dark, 0.25)

    text(353, 265, '2020 顶梁', 2.9, alu_stroke, bold=True)
    text(353, 270, 'M5×16 锁入', 2.9, orange, bold=True)
    line(346, 265, 352, 265, orange, 0.28)
    text(336, 214, 'U 上卡槽 (+4.5余量)', 2.8, bezel_fill, 'end', bold=True)
    text(336, 239, '1280×240 PET片', 2.85, cyan_dark, 'end', bold=True)
    text(336, 244, '(压框遮边后净高 226)', 2.65, muted, 'end')
    text(336, 272, 'B 承重台 + M 磁吸条', 2.8, bezel_fill, 'end', bold=True)
    text(356, 224, 'P 主板高 260', 2.9, plate_dark, bold=True)
    text(356, 229, '(背板距梁 +210 上挑)', 2.7, muted)

    out_svg = D / '顶牌安装三视图_1.svg'
    out_svg.write_text(''.join(a) + '</svg>')
    print('Wrote', out_svg)


if __name__ == '__main__':
    build()

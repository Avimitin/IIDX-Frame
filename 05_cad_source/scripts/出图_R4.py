"""Generate 4 same-scale A3 review SVGs for R4 marquee & side wings."""
import json
import html
import math
from pathlib import Path
from shapely.geometry import Polygon, box

D = Path(__file__).resolve().parent
cfg = json.loads((D / '轮廓_mm.json').read_text())
h2c = json.loads((D / 'H2C校验_R4.json').read_text())
wcheck = json.loads((D / '纹样校核.json').read_text())

background = '#ffffff'
ink = '#172631'
navy = '#2b3d4a'
bezel_col = '#3d515f'
shelf_col = '#637885'
muted = '#4e6673'
cyan = '#229da2'
cyan_dark = '#1f7c82'
orange = '#c16c34'


def new_sheet(title, num):
    global a
    a = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297">',
        '<rect width="420" height="297" fill="white"/>',
    ]
    text(15, 17, title, 7, ink, bold=True)
    line(15, 23, 405, 23, muted, w=0.28)
    line(15, 279, 405, 279, muted, w=0.28)
    text(15, 287, 'IIDX LIGHTNING MODEL  /  R4 磁吸快拆顶牌与闪电外廓侧翼', 3.5, muted)
    text(405, 287, f'外形与工程评审   ·   毫米   ·   A3 原大打印   ·   {num} / 4', 3.5, muted, 'end')


def write_svg(num):
    (D / f'审阅图_{num}.svg').write_text(''.join(a) + '</svg>')


def text(x, y, s, size=4, color=ink, align='start', bold=False):
    a.append(
        f'<text x="{x:.3f}" y="{y:.3f}" font-family="Noto Sans CJK SC" font-size="{size}" '
        f'fill="{color}" text-anchor="{align}" font-weight="{700 if bold else 400}">{html.escape(s)}</text>'
    )


def line(x1, y1, x2, y2, col=muted, dash='', w=0.25):
    a.append(
        f'<path d="M{x1:.3f},{y1:.3f} L{x2:.3f},{y2:.3f}" fill="none" stroke="{col}" '
        f'stroke-width="{w}" stroke-dasharray="{dash or "none"}"/>'
    )


def poly_svg(points, ox, oy, scale, fill, stroke=ink, w=0.28, dash='', opacity=1.0):
    cc = ' '.join(f'{ox + px * scale:.3f},{oy - py * scale:.3f}' for px, py in points)
    op = f' fill-opacity="{opacity}"' if opacity < 1.0 else ''
    da = f' stroke-dasharray="{dash}"' if dash else ''
    sw = 0 if stroke == fill and not dash else w
    a.append(f'<polygon points="{cc}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}{op} stroke-linejoin="round"/>')


def path_rings_svg(rings, xf_fn, fill, stroke='none', w=0.0):
    d_parts = []
    for r in rings:
        if len(r) < 3:
            continue
        pts = [xf_fn(px, py) for px, py in r]
        d_parts.append('M' + ' L'.join(f'{px:.3f},{py:.3f}' for px, py in pts) + ' Z')
    if d_parts:
        a.append(
            f'<path d="{" ".join(d_parts)}" fill="{fill}" fill-rule="evenodd" '
            f'stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round"/>'
        )


def rect_svg(x1, y1, x2, y2, ox, oy, scale, fill, stroke=ink, w=0.25, dash='', opacity=1.0):
    poly_svg([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], ox, oy, scale, fill, stroke, w, dash, opacity)


def dh(x1, x2, y, label, col=muted, txt_col=ink, below=False):
    line(x1, y, x2, y, col, w=0.25)
    line(x1, y - 1.6, x1, y + 1.6, col, w=0.25)
    line(x2, y - 1.6, x2, y + 1.6, col, w=0.25)
    ty = y + 3.8 if below else y - 1.4
    text((x1 + x2) / 2.0, ty, label, 3.3, txt_col, 'middle')


def dv(x, y1, y2, label, col=muted, txt_col=ink, left=False):
    line(x, y1, x, y2, col, w=0.25)
    line(x - 1.6, y1, x + 1.6, y1, col, w=0.25)
    line(x - 1.6, y2, x + 1.6, y2, col, w=0.25)
    if left:
        text(x - 2.2, (y1 + y2) / 2.0 + 1.1, label, 3.3, txt_col, 'end')
    else:
        text(x + 2.2, (y1 + y2) / 2.0 + 1.1, label, 3.3, txt_col, 'start')


# ==============================================================================
# SHEET 1: Marquee R4 1:5 Front Orthographic + 2:1 Y-Z Section & 3-Step Swap
# ==============================================================================
new_sheet('磁吸快拆换画顶牌 R4  /  1∶5 正投影与 2∶1 竖向剖面', 1)
text(15, 34, '正投影与实际装框可视区同为 1∶5。五块一体主板（P1–P5）含端面机甲暗槽，正面由上固定卡槽（U×5）＋ 下承重磁座（B×5）＋ 磁吸压条（M×5、S×2）夹持换画片组。', 3.7, muted)

ox, oy, k = 185.0, 76.0, 0.2
outer_marquee = [(-740, -130), (740, -130), (740, 37), (647, 130), (-647, 130), (-740, 37)]
poly_svg(outer_marquee, ox, oy, k, navy, ink, w=0.35)

# Mecha chevron stripes on exposed P1 / P5 ends
for sgn in (1, -1):
    pts_g = [
        (-725.4 * sgn, -75), (-722.6 * sgn, -75), (-722.6 * sgn, 17.4),
        (-661.0 * sgn, 79.0), (-663.0 * sgn, 81.0), (-725.4 * sgn, 18.6),
    ]
    poly_svg(pts_g, ox, oy, k, '#465966', '#5c7280', w=0.18)

# 1280 x 240 sheet footprint behind bezels + visible 1268 x 226 daylight window + safe text box 1248 x 210
rect_svg(-640, -122, 640, 118, ox, oy, k, '#e8ebe3', '#7f8c7a', w=0.22, dash='1.5 1.0')
rect_svg(-634, -113, 634, 113, ox, oy, k, '#f6f7f2', '#9ea998', w=0.20)
rect_svg(-624, -105, 624, 105, ox, oy, k, 'none', cyan, w=0.22, dash='2.0 1.4')
text(ox, oy + 1.4, '可视窗口 1268 × 226 mm   ·   重要图文安全区 1248 × 210 mm   ·   片材满版裁切 1280 × 240 mm', 3.5, ink, 'middle')

# Bezels U x 5, M x 5, S x 2
for xc in (-512.8, -256.4, 0.0, 256.4, 512.8):
    rect_svg(xc - 128.1, 113.0, xc + 128.1, 130.0, ox, oy, k, bezel_col, ink, w=0.22)
    rect_svg(xc - 128.1, -131.6, xc + 128.1, -113.0, ox, oy, k, bezel_col, ink, w=0.22)
rect_svg(-648.0, -112.7, -634.0, 112.7, ox, oy, k, bezel_col, ink, w=0.22)
rect_svg(634.0, -112.7, 648.0, 112.7, ox, oy, k, bezel_col, ink, w=0.22)

# Tile seams behind bezels
for sx in (-444, -148, 148, 444):
    line(ox + sx * k, oy - 26, ox + sx * k, oy + 26, '#8897a1', dash='1.4 0.9', w=0.25)

dv(ox - 154, oy - 26, oy + 26, '260', left=True)
dv(ox + 154, oy - 113 * k, oy + 113 * k, '226 可视高')
dh(ox - 634 * k, ox + 634 * k, oy + 31.5, '1268  可视窗宽（两侧压框各压边 6 mm）', below=True)
dh(ox - 640 * k, ox + 640 * k, oy + 40.5, '1280 × 240  无背胶片材净裁切尺寸', below=True)
dh(ox - 740 * k, ox + 740 * k, oy + 49.5, '1480  顶牌总宽', below=True)
text(ox - 140, oy - 31, 'P1｜含机甲暗槽', 3.4, ink)
text(ox + 140, oy - 31, 'P5｜对称端板', 3.4, ink, 'end')
text(ox, oy - 31, 'U1–U5 上固定卡槽（各 256.2 mm）', 3.4, bezel_col, 'middle')

# Bottom half: 2:1 Enlarged Vertical Cross-Section (Y-Z)
line(15, 140, 405, 140, '#c8d2d8', w=0.25)
text(15, 149, 'Y–Z 竖向装夹剖面（2∶1 放大）', 5.0, ink, bold=True)
text(165, 149, '三步单人正面快拆换画流程与片材规格', 5.0, ink, bold=True)

# Coordinate transform for 2:1 vertical section:
# Horizontal paper X = sx0 + z * ks (front faces RIGHT), Vertical paper Y = sy_top - (Y - 130)*ks (or split top & bottom)
sx0 = 62.0
ks = 2.0
# Top edge detail: Y in [107, 130] mapped to paper y in [160, 206]
sy_top = 160.0 + 130.0 * ks


def sec_poly(yz_pts, y_origin, fill, stroke=ink, w=0.28, dash=''):
    # Map (board_Y, board_Z) -> paper (sx0 + Z*ks, y_origin - Y*ks)
    cc = ' '.join(f'{sx0 + zz * ks:.3f},{y_origin - yy * ks:.3f}' for yy, zz in yz_pts)
    da = f' stroke-dasharray="{dash}"' if dash else ''
    a.append(f'<polygon points="{cc}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"{da} stroke-linejoin="round"/>')


def sec_line(y1, z1, y2, z2, y_origin, col=muted, dash='', w=0.25):
    line(sx0 + z1 * ks, y_origin - y1 * ks, sx0 + z2 * ks, y_origin - y2 * ks, col, dash, w)


def sec_text(yy, zz, y_origin, label, size=3.2, color=ink, align='start', dx=0, dy=0):
    text(sx0 + zz * ks + dx, y_origin - yy * ks + dy, label, size, color, align)


# Top Y=[107..130] section (y_top_orig = 160 + 130*2 = 420)
yo_t = 420.0
sec_poly([(107, -2.0), (124.2, -2.0), (124.2, -6.4), (130.0, -6.4), (130.0, 0.0), (107.0, 0.0)], yo_t, navy)
sec_poly([(122.5, 0.0), (130.0, 0.0), (130.0, 5.6), (114.4, 5.6), (113.0, 4.2), (113.0, 1.9), (122.5, 1.9)], yo_t, bezel_col)
# Top sheet sandwich in slot (Y up to 118.0 nominal, dashed 122.5 push limit)
sec_poly([(107.0, 0.05), (118.0, 0.05), (118.0, 0.55), (107.0, 0.55)], yo_t, '#f7f7f2')  # White PVC 0.5
sec_poly([(107.0, 0.60), (118.0, 0.60), (118.0, 0.90), (107.0, 0.90)], yo_t, '#8cc8d6')  # Printed PVC 0.3
sec_poly([(107.0, 0.95), (118.0, 0.95), (118.0, 1.45), (107.0, 1.45)], yo_t, '#d9eef5')  # PET 0.5
sec_poly([(118.0, 0.05), (122.5, 0.05), (122.5, 1.45), (118.0, 1.45)], yo_t, 'none', orange, w=0.25, dash='1.0 0.8')
# M3 bolt & insert schematic in U
sec_poly([(124.75, -2.5), (127.75, -2.5), (127.75, 3.5), (124.75, 3.5)], yo_t, orange, ink, w=0.18)
sec_line(129.0, 1.9, 111.0, 1.9, yo_t, muted, dash='0.8 0.6')
sec_text(126.5, 5.6, yo_t, 'U 上卡槽条（M3×6 背锁铜螺母）', 3.4, ink, dx=3, dy=1)
sec_text(120.2, 5.6, yo_t, '换画时上推 +4.5 mm 顶部裕量至 Y=122.5', 3.2, orange, dx=3, dy=1)
sec_text(113.5, 5.6, yo_t, '落槽后上边吃深 5.0 mm · 前表面距 P 5.6 mm', 3.2, muted, dx=3, dy=1)

# Break zigzag between top & bottom Y sections (paper y=209..216)
line(sx0 - 15, 211, sx0 + 25, 211, muted, dash='2 1', w=0.22)
line(sx0 - 15, 214, sx0 + 25, 214, muted, dash='2 1', w=0.22)
text(sx0 - 17, 213.5, '中段略去（净可视 226 mm）', 3.0, muted, 'end')

# Bottom Y=[-132..-107] section (paper y for Y=-107 is ~219 -> yo_b = 219 + (-107)*2 = 5.0)
yo_b = 5.0
sec_poly([(-130.0, -6.4), (-124.2, -6.4), (-124.2, -2.0), (-107.0, -2.0), (-107.0, 0.0), (-130.0, 0.0)], yo_b, navy)
sec_poly([(-130.0, 0.0), (-122.0, 0.0), (-122.0, 2.4), (-130.0, 2.4)], yo_b, shelf_col)  # B shelf
# Magnets pair Ø6x2 on B & M
sec_poly([(-129.0, 0.25), (-123.0, 0.25), (-123.0, 2.40), (-129.0, 2.40)], yo_b, '#c7ccd1')
sec_poly([(-129.0, 2.65), (-123.0, 2.65), (-123.0, 4.80), (-129.0, 4.80)], yo_b, '#c7ccd1')
# M cover
sec_poly([(-131.6, -1.2), (-130.0, -1.2), (-130.0, 2.65), (-121.8, 2.65), (-121.8, 0.8), (-113.0, 0.8), (-113.0, 4.2), (-114.4, 5.6), (-131.6, 5.6)], yo_b, bezel_col)
# Bottom sheets resting on B (Y=-122.0)
sec_poly([(-121.8, 0.05), (-107.0, 0.05), (-107.0, 0.55), (-121.8, 0.55)], yo_b, '#f7f7f2')
sec_poly([(-121.8, 0.60), (-107.0, 0.60), (-107.0, 0.90), (-121.8, 0.90)], yo_b, '#8cc8d6')
sec_text(-117.5, 5.6, yo_b, '三明治片组：0.5 哑白PVC + 彩印透明片 (+ 0.5 PET)', 3.2, ink, dx=3, dy=1)
sec_text(-122.0, 5.6, yo_b, 'B 下刚性承重台（Y=-122 托死全重，不靠磁力承重）', 3.2, shelf_col, dx=3, dy=1)
sec_text(-127.0, 5.6, yo_b, 'M 磁吸压条（Ø6×2 钕铁硼对吸 · 0.25 mm 防顶死间隙）', 3.2, ink, dx=3, dy=1)
sec_text(-131.0, 5.6, yo_b, '下勾限位唇（贴合板底 Y=-130，自动对齐）', 3.2, muted, dx=3, dy=1)

# Right side cards: 3-step swap + sheet print specs
rx = 195.0
steps = [
    ('1. 取下快拆磁条（零螺钉）', '轻掰取下左右 S×2 侧压条与下缘 M×5 快拆压条；上卡槽 U×5 与下承重座 B×5 保持锁死不动。'),
    ('2. 上推 4.5 mm 取出 / 放入', '双手将 1280 × 240 片材组向上推入 U 槽底（+4.5 mm 裕量），下沿轻松越过 B 承重台前缘即可平摆抽出或放入。'),
    ('3. 落稳承重台 ＋ 磁吸扣合', '片材下沿自重落稳在 B 刚性台阶（振动不滑移），吸回 M×5（下勾自动齐边）与 S×2（定位销自动居中）。'),
]
for idx, (hdr, body_txt) in enumerate(steps):
    yy = 160.0 + idx * 24.0
    a.append(f'<rect x="{rx}" y="{yy}" width="208" height="20" rx="2" fill="#f5f8fa" stroke="#c8d3da" stroke-width="0.28"/>')
    text(rx + 4, yy + 7.2, hdr, 3.8, ink, bold=True)
    text(rx + 4, yy + 14.5, body_txt, 3.15, muted)

yy_spec = 235.0
a.append(f'<rect x="{rx}" y="{yy_spec}" width="208" height="34" rx="2" fill="#edf4f5" stroke="{cyan}" stroke-width="0.35"/>')
text(rx + 4, yy_spec + 7.5, '片材采购与印图下单基准（无背胶硬质片材组合）', 3.8, cyan_dark, bold=True)
text(rx + 4, yy_spec + 14.5, '• 定制彩印片：透明 PVC / PET 胶片 UV 正印，满版裁切 1280 × 240 mm（重要图文留中央 1248 × 210 安全区）。', 3.1, ink)
text(rx + 4, yy_spec + 21.0, '• 白色背衬片：0.5 mm 哑光白硬质 PVC 板，1280 × 240 mm（1–2 张，充当均匀底色，省去印刷白墨层）。', 3.1, ink)
text(rx + 4, yy_spec + 27.5, '• 前保护片（可选）：0.5 mm 高透 PET / PC 片，1280 × 240 mm（增加抗划伤与挺度，磁力亦可兼容压紧）。', 3.1, ink)

write_svg(1)

# ==============================================================================
# SHEET 2: Wing Design Evolution (1:6 Sheet Coordinates + 1:6 World 3D Elevation)
# ==============================================================================
new_sheet('侧翼花纹演进对照  /  1∶6 展开全形与上机世界姿态', 2)
text(15, 34, '灰虚线投影为实机后梁与下三角 2020 斜撑（宽 20 mm）。R4 定稿采用方案 3 全延底＋后背实心「beatmania IIDX」字标与机甲纹（左右内侧均正读）。', 3.45, muted)

brace_pts = [(75.0, 324.84), (85.0, 342.16), (396.8, 162.16), (386.8, 144.84)]
rear_pts = [(65.0, -29.4), (85.0, -29.4), (85.0, 1160.0), (65.0, 1160.0)]

cols = [
    (12.0, 'A  R3 旧版（短钩＋斜撑穿过）', [cfg['r3_upper'], cfg['r3_lower']], cfg['r3_accents'], []),
    (96.0, 'B  R4 方案3 纯主带（含底座）', cfg['wing'][6:], [], []),
    (180.0, 'C  R4 定稿版（全延底＋实心字标）', cfg['wing'][6:], cfg['accents'], cfg['deco_R']),
]
k_w = 1.0 / 6.0
oy_w = 253.0
for x0, lbl, cores, rings, decos in cols:
    # Subtle reference frame struts behind wing
    poly_svg(rear_pts, x0, oy_w, k_w, '#dde3e6', '#9aa6ad', w=0.2, dash='1.4 1.0')
    poly_svg(brace_pts, x0, oy_w, k_w, '#dde3e6', '#9aa6ad', w=0.2, dash='1.4 1.0')
    # Acrylic wing blank & 5 holes
    poly_svg(cfg['wing'][0], x0, oy_w, k_w, '#e6ecee', ink, w=0.30, opacity=0.88)
    for h in cfg['wing'][1:6]:
        poly_svg(h, x0, oy_w, k_w, '#ffffff', muted, w=0.24)
    for g in cores:
        poly_svg(g, x0, oy_w, k_w, cyan_dark, cyan_dark, w=0.1)
    for g in rings:
        poly_svg(g, x0, oy_w, k_w, '#26b0b6', '#26b0b6', w=0.1)
    for it in decos:
        path_rings_svg(
            [it['ext'], *it['holes']],
            lambda px, py, bx=x0: (bx + px * k_w, oy_w - py * k_w),
            '#147780',
        )
    text(x0 + 36.0, 272.0, lbl, 3.6, ink, 'middle', bold=(x0 > 150))

# Right panel: True 1:6 3D World Side Elevation (player to LEFT matching Dropped Image.png / p.174)
line(250, 42, 250, 273, '#cfd8dd', w=0.25)
text(258, 46, '上机真实侧视姿态（前倾 30° · 玩家在左侧）', 4.3, ink, bold=True)
text(258, 52.5, '对照官图与说明书 P.174：折钩下颌、中段断口与底部均严格世界水平。', 3.3, muted)

c30, s30 = math.sqrt(3.0) / 2.0, 0.5


def world_pts(pts):
    # World side view matching Dropped Image.png: player forward = -svg_x -> transform (-fwd, z)
    return [(-(c30 * px + s30 * py), -s30 * px + c30 * py) for px, py in pts]


ox_s, oy_s = 403.0, 240.0
# Deck line Z=60 (1010 mm plane) & Mid break Z=532 & Chin Z=890 placed in non-overlapping corridors
for zp, z_lbl, tx_pos, align_z in [
    (60.0, '控台面 Z=60 (离地1010)', 254.0, 'start'),
    (532.0, '中段水平断口 Z=532', 405.0, 'end'),
    (890.0, '折钩水平下颌 Z=890', 405.0, 'end'),
]:
    line(254.0, oy_s - zp * k_w, 405.0, oy_s - zp * k_w, '#d0885a', dash='2.0 1.4', w=0.25)
    text(tx_pos, oy_s - zp * k_w - 1.6, z_lbl, 3.1, orange, align_z)

poly_svg(world_pts(rear_pts), ox_s, oy_s, k_w, '#d8dfe3', '#8c9ba5', w=0.22, dash='1.4 1.0')
poly_svg(world_pts(brace_pts), ox_s, oy_s, k_w, '#d8dfe3', '#8c9ba5', w=0.22, dash='1.4 1.0')
poly_svg(world_pts(cfg['wing'][0]), ox_s, oy_s, k_w, '#26343e', ink, w=0.35, opacity=0.92)
for h in cfg['wing'][1:6]:
    poly_svg(world_pts(h), ox_s, oy_s, k_w, '#ffffff', muted, w=0.22)
for g in cfg['wing'][6:]:
    poly_svg(world_pts(g), ox_s, oy_s, k_w, '#5ce6ef', '#8cf7ff', w=0.15)
for g in cfg['accents']:
    poly_svg(world_pts(g), ox_s, oy_s, k_w, '#7ef5ff', '#a8fbff', w=0.12)
for it in cfg['deco_L']:
    path_rings_svg(
        [it['ext'], *it['holes']],
        lambda px, py: (ox_s - (c30 * px + s30 * py) * k_w, oy_s - (-s30 * px + c30 * py) * k_w),
        '#9af8ff',
        '#c4fcff',
        w=0.08,
    )

text(330.0, 271.0, 'D  R4 上机实态（左翼内侧正读 · 暗底显光）', 3.6, cyan_dark, 'middle', bold=True)
write_svg(2)

# ==============================================================================
# SHEET 3: 1:2 Nose Hook Comparison (R3 vs R4) + 1:2 Full-Width Sample Coupon
# ==============================================================================
new_sheet('机甲折钩局部 1∶2  ·  全宽试光样片 280 × 120 1∶2', 3)
text(15, 34, '上方 1∶2 原寸比较 R3 矮驼折钩与 R4 贴鼻机甲折钩；下方 1∶2 展示交板厂的 280 × 120 × 4 mm 试光样片，一片同时实测入光衰减、主光带与下游 4.5 mm 细线。', 3.6, muted)

k2 = 0.5
text(16, 46, 'R3 旧版顶部折钩（1∶2 · 多阶凸起，前缘留空过宽）', 4.1, muted, bold=True)
a.append('<defs><clipPath id="r3tip"><rect x="15" y="50" width="180" height="88"/></clipPath></defs><g clip-path="url(#r3tip)">')
rx0, ry0 = -20.0, 50.0 + 1300.0 * k2
poly_svg(cfg['wing'][0], rx0, ry0, k2, '#e8ecee', ink, w=0.30)
for g in [cfg['r3_upper'], *cfg['r3_accents']]:
    poly_svg(g, rx0, ry0, k2, '#7d929c', '#5e737d', w=0.20)
a.append('</g>')

text(212, 46, 'R4 闪电外廓版折钩（1∶2 · 贴鼻平行 ＋ 世界水平下颌）', 4.1, cyan_dark, bold=True)
a.append('<defs><clipPath id="r4tip"><rect x="210" y="50" width="194" height="88"/></clipPath></defs><g clip-path="url(#r4tip)">')
rx1, ry1 = 178.0, 50.0 + 1300.0 * k2
poly_svg(cfg['wing'][0], rx1, ry1, k2, '#e8ecee', ink, w=0.32)
for g in cfg['wing'][6:] + cfg['accents']:
    poly_svg(g, rx1, ry1, k2, cyan_dark, cyan_dark, w=0.15)
a.append('</g>')
text(212, 146, '外框线 4.5 mm（距板边 ≥20.1 mm） · 与主带间距 14.2 mm · 主带 56 / 66 mm 阶跃', 3.4, ink)

# Bottom half: 1:2 Landscape True-Scale Optical Sample Coupon (280 x 120 mm)
line(15, 152, 405, 152, '#c8d2d8', w=0.25)
text(15, 162, '全宽试光样片（280 × 120 × 4 mm · 1∶2 展开 · 含实心 beatmania 字标）', 4.5, ink, bold=True)
sx_c, sy_c = 44.0 - 60.0 * k2, 174.0 + 825.0 * k2
samp_box = box(*cfg['sample_box'])
poly_svg(list(samp_box.exterior.coords)[:-1], sx_c, sy_c, k2, '#e8ecee', ink, w=0.35)
for g in cfg['wing'][6:] + cfg['accents']:
    inter = Polygon(g).intersection(samp_box)
    polys = [inter] if inter.geom_type == 'Polygon' else list(getattr(inter, 'geoms', []))
    for gp in polys:
        if gp.area > 1e-3:
            poly_svg(list(gp.exterior.coords)[:-1], sx_c, sy_c, k2, cyan_dark, cyan_dark, w=0.15)
for it in cfg['deco_R']:
    inter = Polygon(it['ext'], it['holes']).intersection(samp_box)
    polys = [inter] if inter.geom_type == 'Polygon' else list(getattr(inter, 'geoms', []))
    for gp in polys:
        if gp.area > 1e-3:
            rings = [list(gp.exterior.coords)[:-1], *[list(r.coords)[:-1] for r in gp.interiors]]
            path_rings_svg(rings, lambda px, py: (sx_c + px * k2, sy_c - py * k2), '#147780', '#147780', w=0.10)

# Polish edge highlight & callouts cleanly inside left margin
px_edge = sx_c + 60.0 * k2
line(px_edge, sy_c - 825 * k2, px_edge, sy_c - 705 * k2, orange, w=1.5)
text(px_edge - 2.0, sy_c - 770 * k2, 'X=60', 3.4, orange, 'end', bold=True)
text(px_edge - 2.0, sy_c - 758 * k2, '抛光入光边', 3.4, orange, 'end', bold=True)
dh(sx_c + 60 * k2, sx_c + 193.75 * k2, sy_c - 705 * k2 + 8, '133.8 mm 入光与实心字标区', below=True)
dh(sx_c + 193.75 * k2, sx_c + 319.75 * k2, sy_c - 705 * k2 + 17, '含上游 4.5 mm 线 + 主光带 (+30°断口) + 下游 4.5 mm 前线', below=True)
dh(sx_c + 60 * k2, sx_c + 340 * k2, sy_c - 825 * k2 - 4, '样片全长 280 mm（等实板全宽）')
dv(sx_c + 340 * k2 + 3, sy_c - 825 * k2, sy_c - 705 * k2, '120')

text(214, 178, '为什么 R4 小样从 182 mm 扩到 280 mm 且包含字标？', 4.0, ink, bold=True)
text(214, 188, '1. 光从左侧（X=60）长直边射入，首先穿过后背实心浅雕「beatmania」字标。', 3.35, muted)
text(214, 197, '2. 前缘 4.5 mm 外廓细线（X=317.5）位于字标与主光带双重“下游”，需实测余光亮度。', 3.35, muted)
text(214, 206, '3. 实测确认字标轮廓清晰、前缘细线无暗影衰减后再切整板，一次成功零返工。', 3.35, cyan_dark)
text(214, 217, 'DXF 文件：试光样片_280x120_含字标.dxf（已含实心字标、断口与全宽边缘）。', 3.35, ink)

write_svg(3)

# ==============================================================================
# SHEET 4: Normal Line Width Audit 1.0:1 (True Scale) on R4 Nose DXF
# ==============================================================================
new_sheet('外廓灯线法向线宽检验  /  鼻部 DXF 净边界 1∶1 原寸实测', 4)
text(15, 34, '检验对象：已导出给板厂的 DXF 图层 ENGRAVE_ACCENT_FILL 实测几何边界（比例 1∶1 原寸）。', 3.9, muted)

k4 = 1.0
bx1, by1, bx2, by2 = cfg['detail_box']
dx4 = 42.0 - bx1 * k4
dy4 = 44.0 + by2 * k4

# Subtle preview frame behind nose detail
rect_svg(bx1, by1, bx2, by2, dx4, dy4, k4, '#f2f5f6', '#d0d9de', w=0.25)
for pts in cfg['detail']:
    poly_svg(pts, dx4, dy4, k4, cyan, cyan, w=0.1)

label_offsets = {'A': (-26, 2), 'B': (-18, -14), 'C': (15, -10)}
for p in cfg['probes']:
    (ux, uy), (vx, vy) = p['points']
    px1, py1 = dx4 + ux * k4, dy4 - uy * k4
    px2, py2 = dx4 + vx * k4, dy4 - vy * k4
    line(px1, py1, px2, py2, orange, w=0.75)
    cx, cy = 0.5 * (px1 + px2), 0.5 * (py1 + py2)
    odx, ody = label_offsets[p['label']]
    tx, ty = cx + odx, cy + ody
    line(cx, cy, tx + (5 if odx < 0 else -1), ty - 1, orange, w=0.25)
    text(tx, ty, f"{p['label']}  {p['width']:.2f} mm", 4.0, '#8d471d', bold=True)

sx4 = 258.0
text(sx4, 68, '中心线等宽几何法构造', 5.2, ink, bold=True)
text(sx4, 83, '• 拐角统一按 R = 5.5 mm 光顺圆弧过渡。', 3.9, ink)
text(sx4, 93, '• 沿单一闭合中心线向法向两侧各扩 2.25 mm。', 3.9, ink)
text(sx4, 103, '• 直段、30° 顶斜边与 48° 鼻尖斜边法向等宽。', 3.9, ink)

text(sx4, 126, 'DXF 成品全翼复核结果', 5.2, ink, bold=True)
text(sx4, 140, f'• 抽样步距：0.5 mm（避开断口端面 0.5 mm）', 3.8, muted)
text(sx4, 150, f"• 每翼截面：{wcheck['法向抽样截面数']} 处", 3.8, muted)
w_lo, w_hi = wcheck['DXF法向抽样宽度范围_mm']
text(sx4, 160, f'• 实测宽度范围：{w_lo:.4f} – {w_hi:.4f} mm', 4.0, cyan_dark, bold=True)
text(sx4, 174, f"• 外廓距板边与五孔最小净距：{wcheck['外廓至板边及五孔最小距离_mm']} mm", 3.8, ink)
text(sx4, 184, f"• 外廓与主光带最小间隔：{wcheck['主光带与外廓线最小间距_mm']} mm", 3.8, ink)
text(sx4, 194, f"• 入光区匀光留白宽：{wcheck['入光匀光区宽度_mm']} mm", 3.8, ink)
text(sx4, 204, f"• 后背实心字标：面积 {wcheck['后背实心字标面积_mm2']} mm² · 距孔 ≥ {wcheck['字标距五孔最小净距_mm']} mm", 3.8, ink)

text(15, 268, '注：橙线直连 DXF 净轮廓内外边界；数值为加工图矢量几何厚度，实际发光观感晕宽需结合试光样片确认激光功率与扫描间距。', 3.6, muted)

write_svg(4)
print('Generated 审阅图_1..4.svg cleanly.')

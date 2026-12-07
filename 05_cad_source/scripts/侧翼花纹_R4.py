"""Generate R4 Option 3 (full-height + diagonal-brace mecha slot) wing DXFs, optical coupon, and audits."""
from pathlib import Path
import json
import math
import ezdxf
from shapely import affinity
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union, linemerge

D = Path(__file__).resolve().parent
REPO = D.parents[1]
REF = D / 'reference'
WINGS = REPO / '02_wings_acrylic' / 'dxf'
H2C = REPO / '03_marquee_3dprint' / 'stl'
WINGS.mkdir(parents=True, exist_ok=True)
H2C.mkdir(parents=True, exist_ok=True)

source = REF / 'P01_厚4mm_数量2.dxf'
model = ezdxf.readfile(source).modelspace()
rings = [Polygon(e.get_points('xy')) for e in model]
outline, holes = rings[0], rings[1:]
plate = outline.difference(unary_union(holes))

r3_cfg = json.loads((REF / 'r3_轮廓_mm.json').read_text())

c30 = math.sqrt(3.0) / 2.0
s30 = 0.5
t30 = math.tan(math.radians(30.0))


def to_w(x, y):
    return (c30 * x + s30 * y, -s30 * x + c30 * y)


def from_w(f, z):
    return (c30 * f - s30 * z, s30 * f + c30 * z)


def f_at_xz(x, z):
    return (x + s30 * z) / c30


def iter_polys(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == 'Polygon':
        return [geom] if geom.area > 1e-6 else []
    out = []
    for g in getattr(geom, 'geoms', []):
        out.extend(iter_polys(g))
    return out


# Reference 2020 diagonal brace (20.0 mm normal width) in wing (x, y)
brace_pts = [(75.0, 324.84), (85.0, 342.16), (396.8, 162.16), (386.8, 144.84)]
brace_poly = Polygon(brace_pts)

# Full-height 4.50 mm outer perimeter centerline (22.5 mm inset on top, nose, front, and bottom; x=196 on rear)
ins225_xy = outline.buffer(-22.5, join_style='mitre', mitre_limit=5.0)
full_box_xy = ins225_xy.intersection(box(196.0, -100.0, 400.0, 1400.0))
smooth_full_xy = (
    full_box_xy
    .buffer(-5.5, join_style='round', quad_segs=48)
    .buffer(11.0, join_style='round', quad_segs=48)
    .buffer(-5.5, join_style='round', quad_segs=48)
)

# Split into 6 balanced segments at world Z=800, Z=532, and the 2020 diagonal brace (+-26.3 mm Y cut)
cuts = []
for zp in (800.0, 532.0):
    yr = (0.5 * 196.0 + zp) / c30
    yf = (0.5 * 317.5 + zp) / c30
    cuts.append(box(150.0, yr - 7.0, 255.0, yr + 7.0))
    cuts.append(box(255.0, yf - 7.0, 360.0, yf + 7.0))

yr_b = 333.5 - (196.0 - 80.0) * t30
yf_b = 333.5 - (317.5 - 80.0) * t30
cuts.append(box(150.0, yr_b - 26.3, 255.0, yr_b + 26.3))
cuts.append(box(255.0, yf_b - 26.3, 360.0, yf_b + 26.3))

centres = list(linemerge(smooth_full_xy.exterior.difference(unary_union(cuts))).geoms)
pieces = sorted(
    [ln.buffer(2.25, cap_style='flat', join_style='round', quad_segs=48) for ln in centres],
    key=lambda p: (p.centroid.y, p.centroid.x),
)
assert len(pieces) == 6 and all(len(p.interiors) == 0 for p in pieces)

# 1) Upper 7-hook core built in true 3D World Side-View coordinates (fwd, z)
outline_w = Polygon([to_w(x, y) for x, y in list(outline.exterior.coords)[:-1]])
p39 = list(outline_w.buffer(-39.0, join_style='mitre', mitre_limit=5.0).exterior.coords)[:-1]
z_chin = 890.0
f_out = p39[2][0] + (z_chin - p39[2][1]) * (p39[3][0] - p39[2][0]) / (p39[3][1] - p39[2][1])
upper_w = Polygon([
    (f_at_xz(214.0, 540.0), 540.0),
    (f_at_xz(270.0, 540.0), 540.0),
    (f_at_xz(270.0, 874.0), 874.0),
    (f_at_xz(270.0, z_chin) + 12.0, z_chin),
    (f_out, z_chin),
    p39[2],
    p39[1],
    (f_at_xz(214.0, p39[0][1]), p39[0][1]),
]).buffer(-2.2, join_style='round', quad_segs=32).buffer(2.2, join_style='round', quad_segs=32)
upper_xy = Polygon([from_w(f, z) for f, z in upper_w.exterior.coords])

# 2) Middle blade: world-horizontal top at Z=524, bottom parallel +16.0 mm clear above 2020 diagonal brace
def y_mid_lo(x):
    return (0.5 * x + 524.0) / c30


def y_above_b(x):
    return 333.5 - (x - 80.0) * t30 + 11.55 + 16.0 / c30


lower_v2 = Polygon([
    (214.0, y_above_b(214.0)),
    (280.0, y_above_b(280.0)),
    (280.0, y_mid_lo(280.0)),
    (214.0, y_mid_lo(214.0)),
]).buffer(-2.2, join_style='round', quad_segs=32).buffer(2.2, join_style='round', quad_segs=32)

# 3) Option 3 Lower Base Foot: -16.0 mm below 2020 diagonal brace, 39.0 mm parallel inside bottom edge V6->V5
def y_below_b(x):
    return 333.5 - (x - 80.0) * t30 - 11.55 - 16.0 / c30


def y_bot_39(x):
    return -32.3102540378444 + (x - 60.0) * t30 + 39.0 / c30


foot_v3 = Polygon([
    (214.0, y_bot_39(214.0)),
    (280.0, y_bot_39(280.0)),
    (280.0, y_below_b(280.0)),
    (214.0, y_below_b(214.0)),
]).buffer(-2.2, join_style='round', quad_segs=32).buffer(2.2, join_style='round', quad_segs=32)

motifs = [upper_xy, lower_v2, foot_v3]


def section_widths(centre_lines, region):
    widths = []
    for ln in centre_lines:
        length = ln.length
        for i in range(1, math.floor(length * 2)):
            t = i * 0.5
            if t > length - 0.5:
                continue
            a, b = ln.interpolate(t - 0.04), ln.interpolate(t + 0.04)
            dx, dy = b.x - a.x, b.y - a.y
            norm = math.hypot(dx, dy)
            if norm < 1e-8:
                continue
            nx, ny = -dy / norm, dx / norm
            v = ln.interpolate(t)
            cross = LineString([(v.x - 4.5 * nx, v.y - 4.5 * ny), (v.x + 4.5 * nx, v.y + 4.5 * ny)])
            hit = region.intersection(cross)
            matches = [
                h for h in getattr(hit, 'geoms', [hit])
                if h.geom_type == 'LineString' and h.distance(v) < 1e-6
            ]
            if len(matches) == 1:
                widths.append(matches[0].length)
    return widths


band = unary_union(pieces)
core = unary_union(motifs)
widths = section_widths(centres, band)

assert all(plate.contains(p) for p in [*pieces, *motifs])
min_edge_dist = min(p.distance(plate.boundary) for p in [*pieces, *motifs])
min_ring_core_dist = band.distance(core)
mid_break_dist = upper_xy.distance(lower_v2)
min_ring_brace = band.distance(brace_poly)
min_core_brace = core.distance(brace_poly)
assert min_edge_dist > 20.0
assert min_ring_core_dist > 14.0
assert mid_break_dist >= 15.8
assert min_ring_brace >= 11.5
assert min_core_brace >= 15.9
assert len(widths) > 4500 and 4.490 <= min(widths) and max(widths) <= 4.510

# Remove superseded DXFs in 侧翼给板厂/ to prevent shop confusion
for old_dxf in (
    'L_闪电外廓版_内侧面_1比1.dxf',
    'R_闪电外廓版_内侧面_1比1.dxf',
    'L_闪电全延底版_内侧面_1比1.dxf',
    'R_闪电全延底版_内侧面_1比1.dxf',
    '试光样片_280x120_非整板.dxf',
):
    (WINGS / old_dxf).unlink(missing_ok=True)

deco_cfg = json.loads((REF / '字标对比数据.json').read_text())
deco_audit = json.loads((REF / '字标对比校核.json').read_text())
deco_polys_by_hand = {
    'R': [Polygon(it['ext'], it['holes']) for it in deco_cfg['deco_B_R']],
    'L': [Polygon(it['ext'], it['holes']) for it in deco_cfg['deco_B_L']],
}


def add_poly_with_holes(msp, poly, layer):
    msp.add_lwpolyline(list(poly.exterior.coords)[:-1], close=True, dxfattribs={'layer': layer})
    for interior in poly.interiors:
        msp.add_lwpolyline(list(interior.coords)[:-1], close=True, dxfattribs={'layer': layer})


for hand, mirror in [('R', False), ('L', True)]:
    def orient(g):
        return affinity.scale(g, xfact=-1, origin=(217.5, 0)) if mirror else g

    doc = ezdxf.new('R2010')
    doc.units = ezdxf.units.MM
    for layer, col in [
        ('CUT_OUTER', 1),
        ('CUT_INNER', 3),
        ('ENGRAVE_FILL', 5),
        ('ENGRAVE_ACCENT_FILL', 4),
        ('ENGRAVE_DECO_FILL', 6),
    ]:
        doc.layers.add(layer, color=col)
    entities = (
        [(outline, 'CUT_OUTER')]
        + [(p, 'CUT_INNER') for p in holes]
        + [(p, 'ENGRAVE_FILL') for p in motifs]
        + [(p, 'ENGRAVE_ACCENT_FILL') for p in pieces]
    )
    for g, layer in entities:
        add_poly_with_holes(doc.modelspace(), orient(g), layer)
    deco_count = 0
    for g in deco_polys_by_hand[hand]:
        add_poly_with_holes(doc.modelspace(), orient(g), 'ENGRAVE_DECO_FILL')
        deco_count += 1 + len(g.interiors)

    out_path = WINGS / f'{hand}_全延底_实心字标_内侧面_1比1.dxf'
    doc.saveas(out_path)

    restored = ezdxf.readfile(out_path)
    assert not restored.audit().has_errors
    assert all(e.closed for e in restored.modelspace())
    base_ents = [e for e in restored.modelspace() if e.dxf.layer != 'ENGRAVE_DECO_FILL']
    deco_ents = [e for e in restored.modelspace() if e.dxf.layer == 'ENGRAVE_DECO_FILL']
    assert len(base_ents) == 15 and len(deco_ents) == deco_count == 28
    for ent, (orig, layer) in zip(base_ents, entities, strict=True):
        assert ent.dxf.layer == layer
        rp = Polygon(ent.get_points('xy'))
        if mirror:
            rp = affinity.scale(rp, xfact=-1, origin=(217.5, 0))
        assert rp.hausdorff_distance(orig) < 1e-7

    actual_accent = unary_union([
        Polygon(e.get_points('xy'))
        for e in restored.modelspace()
        if e.dxf.layer == 'ENGRAVE_ACCENT_FILL'
    ])
    if mirror:
        actual_accent = affinity.scale(actual_accent, xfact=-1, origin=(217.5, 0))
    dxf_widths = section_widths(centres, actual_accent)
    assert len(dxf_widths) == len(widths) and max(abs(a - b) for a, b in zip(dxf_widths, widths)) < 1e-7

# Full-width optical test coupon (280 x 120 x 4 mm) including upstream wordmark (R orientation)
sample = box(60.0, 705.0, 340.0, 825.0)
sample_doc = ezdxf.new('R2010')
sample_doc.units = ezdxf.units.MM
sample_entities = []
for layer, col, parts in [
    ('CUT_OUTER', 1, [sample]),
    ('ENGRAVE_FILL', 5, motifs),
    ('ENGRAVE_ACCENT_FILL', 4, pieces),
    ('ENGRAVE_DECO_FILL', 6, deco_polys_by_hand['R']),
]:
    sample_doc.layers.add(layer, color=col)
    for p in parts:
        for poly in iter_polys(p.intersection(sample)):
            add_poly_with_holes(sample_doc.modelspace(), poly, layer)
            sample_entities.append((poly, layer))
sample_path = WINGS / '试光样片_280x120_含字标.dxf'
sample_doc.saveas(sample_path)
sample_check = ezdxf.readfile(sample_path)
assert not sample_check.audit().has_errors and all(e.closed for e in sample_check.modelspace())
(WINGS.parent / '发给板厂的加工及询价话术.txt').write_text(
    (REF / '加工及询价.txt').read_text()
)

# Normal width measurement probes A, B, C on DXF ring
probes = []
for name, xy in [('A', (196.0, 1120.0)), ('B', (245.0, 1246.0)), ('C', (320.0, 1259.0))]:
    pt = Point(xy)
    ln = min(centres, key=lambda line: line.distance(pt))
    t = ln.project(pt)
    v = ln.interpolate(t)
    a, b = ln.interpolate(t - 0.03), ln.interpolate(t + 0.03)
    dx, dy = b.x - a.x, b.y - a.y
    n = math.hypot(dx, dy)
    nx, ny = -dy / n, dx / n
    cross = LineString([(v.x - 5.0 * nx, v.y - 5.0 * ny), (v.x + 5.0 * nx, v.y + 5.0 * ny)])
    hit = cross.intersection(band)
    assert hit.geom_type == 'LineString' and abs(hit.length - 4.5) < 0.01
    probes.append(dict(label=name, points=list(hit.coords), width=round(hit.length, 4)))

detail_box = box(180.0, 1080.0, 365.0, 1285.0)
detail_polys = []
for g in [upper_xy, *pieces]:
    for poly in iter_polys(g.intersection(detail_box)):
        detail_polys.append(list(poly.exterior.coords)[:-1])


def poly_pts(p):
    return [[round(x, 4), round(y, 4)] for x, y in list(p.exterior.coords)[:-1]]


contour_data = {
    'wing': [
        poly_pts(outline),
        *[poly_pts(h) for h in holes],
        poly_pts(upper_xy),
        poly_pts(lower_v2),
        poly_pts(foot_v3),
    ],
    'accents': [poly_pts(p) for p in pieces],
    'deco_R': deco_cfg['deco_B_R'],
    'deco_L': deco_cfg['deco_B_L'],
    'centres': [[[round(x, 4), round(y, 4)] for x, y in ln.coords] for ln in centres],
    'r3_upper': r3_cfg['wing'][6],
    'r3_lower': r3_cfg['wing'][7],
    'r3_accents': r3_cfg['accents'],
    'probes': probes,
    'detail': detail_polys,
    'sample_box': [60.0, 705.0, 340.0, 825.0],
    'detail_box': [180.0, 1080.0, 365.0, 1285.0],
}
(D / '轮廓_mm.json').write_text(json.dumps(contour_data, separators=(',', ':')))

audit = {
    '版本': 'R4_最终定稿_方案3全延底＋实心beatmaniaIIDX字标',
    '每翼主光带闭区数量': len(motifs),
    '每翼外廓闭区数量': len(pieces),
    '每翼后背字标与花纹多段线数': deco_count,
    '后背字标样式': '方案B_实心浅雕机甲字版（beatmania 23mm + 斜体IIDX 27mm）',
    '后背实心字标面积_mm2': deco_audit['方案B_实心全面积_mm2'],
    '字标距五孔最小净距_mm': deco_audit['距五孔最小净距_mm'],
    '字标距外廓最小净距_mm': deco_audit['距4.5mm外廓线最小净距_mm'],
    '标称外廓线宽_mm': 4.5,
    'DXF法向抽样宽度范围_mm': [round(min(widths), 4), round(max(widths), 4)],
    '法向抽样截面数': len(widths),
    '截面步距_mm': 0.5,
    '实测三处探针宽度_mm': {p['label']: p['width'] for p in probes},
    '外廓至板边及五孔最小距离_mm': round(min(p.distance(plate.boundary) for p in pieces), 2),
    '主光带至板边及五孔最小距离_mm': round(min(p.distance(plate.boundary) for p in motifs), 2),
    '主光带与外廓线最小间距_mm': round(min_ring_core_dist, 2),
    '外廓断口距2020斜撑法向净距_mm': round(min_ring_brace, 2),
    '主光带与2020斜撑最小净距_mm': round(min_core_brace, 2),
    '中段世界水平断口最小净距_mm': round(mid_break_dist, 2),
    '入光匀光区宽度_mm': round(min(p.bounds[0] for p in pieces) - 60.0, 2),
    '试光样片尺寸_mm': [280, 120, 4],
    '试光样片包含非外廓实体数': len(sample_entities) - 1,
    '试光样片含字标多段线数': sum(1 for e in sample_check.modelspace() if e.dxf.layer == 'ENGRAVE_DECO_FILL'),
}
(D / '纹样校核.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
print(json.dumps(audit, ensure_ascii=False, indent=2))

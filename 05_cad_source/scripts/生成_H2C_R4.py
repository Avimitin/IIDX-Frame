"""Generate watertight H2C STL models for R4 magnetic swappable marquee and run 3D interference checks."""
from pathlib import Path
import json
import math
import numpy as np
import manifold3d as md
import trimesh
from shapely.geometry import Polygon, Point, box

D = Path(__file__).resolve().parent
H2C = D.parents[1] / '03_marquee_3dprint' / 'stl'
H2C.mkdir(parents=True, exist_ok=True)

HALF_W = 690.0
TOP_CHAM = 38.0


def solid(geom, z, h):
    if geom.geom_type == 'Polygon':
        polys = [geom]
    else:
        polys = [g for g in getattr(geom, 'geoms', []) if g.geom_type == 'Polygon' and g.area > 1e-6]
    rings = []
    for p in polys:
        rings.append(list(p.exterior.coords)[:-1])
        rings.extend(list(r.coords)[:-1] for r in p.interiors)
    section = md.CrossSection(rings, md.FillRule.EvenOdd)
    return section.extrude(h).translate((0.0, 0.0, z))


def box3(x1, y1, x2, y2, z, h):
    return solid(box(x1, y1, x2, y2), z, h)


def cyl(x, y, z, h, r, top=None):
    return md.Manifold.cylinder(h, r, r if top is None else top, 48).translate((x, y, z))


def loft_hex_prism(pts_a, z_a, pts_b, z_b):
    """Build exact 6-vertex tapered prism solid between two congruent hexagon rings at z_a (bottom/lower) and z_b (top/upper)."""
    assert len(pts_a) == len(pts_b) == 6
    verts = np.array(
        [[x, y, z_a] for x, y in pts_a] + [[x, y, z_b] for x, y in pts_b],
        dtype=np.float32,
    )
    # Bottom (z_a) quad-fan triangles pointing -Z, Top (z_b) pointing +Z, plus 6 side quads
    # Wait: ensure outward normal orientation! Both pts_a and pts_b ordered CCW in XY.
    # For quad fan on polygon [0..5]: CCW in +Z means (0, i+1, i) on bottom (-Z) and (6, 6+i, 6+i+1) on top (+Z).
    tris = []
    # Bottom face (-Z normal)
    tris.extend([[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 5, 4]])
    # Top face (+Z normal)
    tris.extend([[6, 7, 8], [6, 8, 9], [6, 9, 10], [6, 10, 11]])
    # Side quads
    for i in range(6):
        j = (i + 1) % 6
        tris.append([i, j, 6 + j])
        tris.append([i, 6 + j, 6 + i])
    mesh = md.Mesh(vert_properties=verts, tri_verts=np.array(tris, dtype=np.uint32))
    m = md.Manifold(mesh)
    assert m.status() == md.Error.NoError and m.volume() > 0, m.status()
    return m


def chevron_groove_pts(h, sign=1):
    """CCW 6-vertex chevron profile on left (sign=1) or mirrored right (sign=-1)."""
    t225 = math.sqrt(2.0) - 1.0
    s2 = h / math.sqrt(2.0)
    # Left P1 CCW: outer-bottom -> inner-bottom -> inner-elbow -> inner-top -> outer-top -> outer-elbow
    pts_left = [
        (-676.0 - h, -75.0),
        (-676.0 + h, -75.0),
        (-676.0 + h, 78.0 - h * t225),
        (-658.0 + s2, 96.0 - s2),
        (-658.0 - s2, 96.0 + s2),
        (-676.0 - h, 78.0 + h * t225),
    ]
    if sign > 0:
        return pts_left
    return [(-x, y) for x, y in reversed(pts_left)]


def boundary_poly(inset):
    t = inset
    c = t * (math.sqrt(2.0) - 1.0)
    return Polygon([
        (-HALF_W + t, -130.0 + t),
        (HALF_W - t, -130.0 + t),
        (HALF_W - t, 130.0 - TOP_CHAM - c),
        (HALF_W - TOP_CHAM - c, 130.0 - t),
        (-HALF_W + TOP_CHAM + c, 130.0 - t),
        (-HALF_W + t, 130.0 - TOP_CHAM - c),
    ])


dims = {}


def write_stl(name, s):
    assert s.status() == md.Error.NoError
    parts = s.decompose()
    assert len(parts) == 1, f'{name} has {len(parts)} components'
    m = s.to_mesh()
    mesh = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)
    mesh.apply_translation(-mesh.bounds[0])
    out = H2C / f'{name}.stl'
    mesh.export(out)
    read = trimesh.load_mesh(out)
    assert read.is_watertight and read.is_winding_consistent and read.volume > 0
    assert np.all(read.extents <= [295.0, 310.0, 315.0]), f'{name} exceeds H2C bed: {read.extents}'
    dims[name] = dict(size_mm=np.round(read.extents, 2).tolist(), solid_cm3=round(float(read.volume) / 1000.0, 2))


boundaries = [-HALF_W, -444.0, -148.0, 148.0, 444.0, HALF_W]
bezel_x = [-604.8, -420.8, -348.4, -164.4, -92.0, 92.0, 164.4, 348.4, 420.8, 604.8]
assembled_parts = {}

# 1. Main Tiles P1..P5
outer_poly = boundary_poly(0.0)
b3 = boundary_poly(3.0)
b58 = boundary_poly(5.8)
tile_solids = []
m5_coords = []

for i, (lo, hi) in enumerate(zip(boundaries, boundaries[1:])):
    x1 = lo + (0.12 if i > 0 else 0.0)
    x2 = hi - (0.12 if i < 4 else 0.0)
    mask = box(x1, -150.0, x2, 150.0)

    def slab_in(poly, t_x, z, h):
        return solid(poly.intersection(box(x1 + t_x, -150.0, x2 - t_x, 150.0)), z, h)

    body = slab_in(outer_poly, 0.0, -2.0, 2.0)
    body += slab_in(b3, 3.0, -6.4, 4.4) - slab_in(b58, 5.8, -6.5, 4.6)
    body += box3(x1 + 6.0, 22.0, x2 - 6.0, 24.8, -6.4, 4.4)

    # End thickening on P1 / P5 for mecha groove + S magnet pockets
    if i == 0:
        end_mask = box(x1, -150.0, -640.0, 150.0)
        body += solid(outer_poly.intersection(end_mask), -3.2, 3.2)
    elif i == 4:
        end_mask = box(640.0, -150.0, x2, 150.0)
        body += solid(outer_poly.intersection(end_mask), -3.2, 3.2)

    mid = 0.5 * (lo + hi)
    holes = [-618.0, -491.0] if i == 0 else ([491.0, 618.0] if i == 4 else [mid - 74.0, mid + 74.0])
    for x in holes:
        m5_coords.append(x)
        body += box3(x - 1.5, -111.0, x + 1.5, 94.0, -6.4, 4.4)
        body += box3(x - 13.0, -99.0, x + 13.0, -81.0, -11.0, 9.0)

    # J splice bosses
    for seam, sgn in [(lo, 1.0), (hi, -1.0)]:
        if abs(seam) == HALF_W:
            continue
        for y in (-43.0, 82.0):
            xx = seam + sgn * 15.0
            body += box3(xx - 10.0, y - 8.0, xx + 10.0, y + 8.0, -8.0, 6.0)
            body -= cyl(xx, y, -8.1, 5.0, 2.05)

    # New R4 U (top) & B (bottom) mounting features on matching tiles
    for xb in bezel_x:
        if x1 + 1.0 < xb < x2 - 1.0:
            # Top U thru-hole + back counterbore (boss Y in [120.5, 130.0])
            body += box3(xb - 7.0, 120.5, xb + 7.0, 130.0, -6.4, 6.4)
            body -= cyl(xb, 126.25, -6.6, 4.1, 3.40)   # Ø6.8 counterbore z=-6.6..-2.5
            body -= cyl(xb, 126.25, -6.6, 6.8, 1.70)   # Ø3.4 thru-hole
            # Bottom B front-entry M3 brass insert boss
            body += box3(xb - 7.0, -130.0, xb + 7.0, -120.5, -6.4, 6.4)
            body -= cyl(xb, -126.0, -4.8, 5.0, 2.05)   # Ø4.1 x 4.8 blind insert hole from z=0

    # New R4 end features on P1 / P5: mecha armor groove + S magnet pockets + registration dimples
    if i in (0, 4):
        sgn = 1.0 if i == 0 else -1.0
        xs_s = -644.6 * sgn
        for ym in (-45.0, 45.0):
            # Rear-entry Ø6.25 x 2.20 mm magnet pocket (z = -3.2 .. -1.0)
            body -= cyl(xs_s, ym, -3.3, 2.30, 3.125)
        for yp in (-85.0, 85.0):
            # Front-entry Ø2.6 x 2.2 mm alignment dimple (z = -2.2 .. 0.0)
            body -= cyl(xs_s, yp, -2.2, 2.35, 1.30)
        # 0.8 mm deep 45°-walled recessed mecha armor groove
        groove = loft_hex_prism(
            chevron_groove_pts(0.6, sign=sgn), -0.80,
            chevron_groove_pts(1.42, sign=sgn), 0.02,
        )
        body -= groove

    # Cut M5 countersunk holes last
    for x in holes:
        body -= cyl(x, -90.0, -11.2, 11.4, 2.85)
        body -= cyl(x, -90.0, -2.75, 2.85, 2.85, 5.70)

    typ = '一体左端' if i == 0 else '一体右端' if i == 4 else '中板'
    name = f'P{i + 1}_{typ}_R4_1件'
    # Flip face-down onto bed and align the 296 mm edge along bed Y (~260 x 296 x 11 mm).
    write_stl(name, body.rotate((0.0, 180.0, 0.0)).rotate((0.0, 0.0, 90.0)))
    tile_solids.append((name, body))
    assembled_parts[f'P{i + 1}'] = body

# 2. Splice Bars J (8 pcs)
bridge = box3(-23.0, -7.0, 23.0, 7.0, 0.0, 3.0) - cyl(-15.0, 0.0, -0.1, 3.2, 1.8) - cyl(15.0, 0.0, -0.1, 3.2, 1.8)
write_stl('J_背面拼缝压条_8件', bridge)
for idx, seam in enumerate(boundaries[1:-1]):
    for h_idx, yj in enumerate((-43.0, 82.0)):
        assembled_parts[f'J{idx + 1}_{h_idx + 1}'] = bridge.translate((seam, yj, -11.0))

# 3. Top Fixed Captive Slot Bars U (5 identical symmetric pcs)
# Y in [113.0, 130.0], z in [0.0, 5.60], centers = [-512.8, -256.4, 0, 256.4, 512.8]
# Front inner chamfer at Y=113.0 (z=5.6 -> 4.2, Y=113.0 -> 114.4) built via 2D YZ cross-section
u_profile = Polygon([
    (122.5, 0.0),
    (130.0, 0.0),
    (130.0, 5.60),
    (114.4, 5.60),
    (113.0, 4.20),
    (113.0, 1.90),
    (122.5, 1.90),
])
# Extrude along +Z in YZ plane then rotate so YZ->local Y,Z and extrude->X
u_base = solid(u_profile, -128.1, 256.2).rotate((0.0, 0.0, 0.0))  # Wait: cross section is (u, v) = (Y, Z) extruded along W!
# Rotate: (x_new, y_new, z_new) = (z_old, x_old, y_old): rotate X +90 then Z +90:
# Wait: easier! R_y(-90): (x,y,z)->(-z, y, x); R_x(+90): (x,y,z)->(x, -z, y).
# Actually let's check: R_z(90) -> (-y, x, z), R_x(90) -> (x, -z, y). Better: transform vertices or rotate_y(+90): (z, y, -x), wait let's test explicitly!
def extrude_yz_along_x(yz_poly, x_min, x_max):
    # CrossSection is in (u, v) = (z, y) extruded along h -> rotate around Y by +90 deg: (u, v, w) -> (w, v, -u)?
    # Even simpler: CrossSection in (y, z) extruded [0, L] in W -> apply affine 3x4!
    s = solid(yz_poly, x_min, x_max - x_min)  # verts are (y, z, x)
    # Affine matrix mapping (u, v, w) -> (w, u, v):
    # det([[0,0,1],[1,0,0],[0,1,0]]) = +1! Rigid rotation!
    return s.transform([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]])


u_bar = extrude_yz_along_x(u_profile, -128.1, 128.1)
for xl in (-92.0, 92.0):
    u_bar -= cyl(xl, 126.25, -0.1, 4.30, 2.05)  # Ø4.1 x 4.2 blind insert hole from z=0 up to +4.2
# Flip z_front=+5.60 down to print bed, orient 256.2 mm long edge along bed Y
u_print = u_bar.rotate((0.0, 180.0, 0.0)).rotate((0.0, 0.0, 90.0))
write_stl('U_上固定卡槽条_5件', u_print)

u_centers = [-512.8, -256.4, 0.0, 256.4, 512.8]
for k, xc in enumerate(u_centers, 1):
    assembled_parts[f'U{k}'] = u_bar.translate((xc, 0.0, 0.0))

# 4. Bottom Rigid Weight-Bearing Magnet Shelf Bars B (5 identical pcs)
b_bar = box3(-128.1, -130.0, 128.1, -122.0, 0.0, 2.40)
for xl in (-92.0, 92.0):
    b_bar -= cyl(xl, -126.0, -0.1, 2.6, 1.70)        # Ø3.4 thru
    b_bar -= cyl(xl, -126.0, 1.40, 1.1, 3.20)        # Ø6.4 x 1.0 recess
for xm in (-46.0, 46.0):
    b_bar -= cyl(xm, -126.0, 0.25, 2.25, 3.125)      # Ø6.25 x 2.15 magnet pocket
    b_bar -= cyl(xm, -126.0, -0.1, 2.6, 1.10)        # Ø2.2 poke-out relief hole
b_print = b_bar.rotate((0.0, 0.0, 90.0))
write_stl('B_下承重磁座条_5件', b_print)
for k, xc in enumerate(u_centers, 1):
    assembled_parts[f'B{k}'] = b_bar.translate((xc, 0.0, 0.0))

# 5. Bottom Magnetic Quick-Release Trim Bars M (5 identical pcs)
m_profile = Polygon([
    (-131.6, -1.20),
    (-130.0, -1.20),
    (-130.0, 2.65),
    (-121.8, 2.65),
    (-121.8, 0.80),
    (-113.0, 0.80),
    (-113.0, 4.20),
    (-114.4, 5.60),
    (-131.6, 5.60),
])
m_bar = extrude_yz_along_x(m_profile, -128.1, 128.1)
for xm in (-46.0, 46.0):
    m_bar -= cyl(xm, -126.0, 2.60, 2.20, 3.125)      # Ø6.25 x 2.15 magnet pocket
for xl in (-92.0, 92.0):
    m_bar -= cyl(xl, -126.0, 2.60, 1.70, 4.00)       # Ø8.0 x 1.65 screw-head clearance relief
m_print = m_bar.rotate((0.0, 180.0, 0.0)).rotate((0.0, 0.0, 90.0))
write_stl('M_下磁吸快拆压条_5件', m_print)
for k, xc in enumerate(u_centers, 1):
    assembled_parts[f'M{k}'] = m_bar.translate((xc, 0.0, 0.0))

# 6. Side Magnetic Quick-Release Bezels S (2 identical symmetric pcs; Right side base + 180° Z rotation for Left)
s_xz_profile = Polygon([
    (641.2, 0.0),
    (648.0, 0.0),
    (648.0, 5.60),
    (635.4, 5.60),
    (634.0, 4.20),
    (634.0, 0.80),
    (641.2, 0.80),
])
# Extrude (x, z) profile along Y in [-112.7, +112.7]: map (x, z, y) -> (x, y, z)? Wait:
# det([[1,0,0],[0,0,1],[0,1,0]]) = -1! Flip (u, v) = (-x, z) or use +1 determinant:
# (u, v, w) -> (x=u, y=-w, z=v) has det = +1!
s_bar = solid(s_xz_profile, -112.7, 225.4).transform([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0]])
for ym in (-45.0, 45.0):
    s_bar -= cyl(644.6, ym, -0.05, 2.20, 3.125)      # Ø6.25 x 2.15 magnet pocket
for yp in (-85.0, 85.0):
    # Ø2.2 x 1.8 chamfered registration pin from z=0 down to z=-1.8
    pin = cyl(644.6, yp, -1.40, 1.45, 1.10) + cyl(644.6, yp, -1.80, 0.40, 0.70, 1.10)
    s_bar += pin
s_print = s_bar.rotate((0.0, 180.0, 0.0))
write_stl('S_侧磁吸快拆压条_2件', s_print)
assembled_parts['S_R'] = s_bar
assembled_parts['S_L'] = s_bar.rotate((0.0, 0.0, 180.0))

# 7. R4 Comprehensive First-Article Test Coupon T (68 x 30 x 11 mm)
# Wait: combine flat 11 mm beam pad + M5 countersunk (left), 6.4 mm M3 insert boss + magnet pocket (middle),
# and 1.90 mm x 9.5 mm miniature captive slot jaw (right) to test sheet slide fit!
t_base = box3(0.0, 0.0, 52.0, 30.0, 0.0, 3.0)
t_pad = box3(2.0, 5.0, 26.0, 25.0, 3.0, 8.0)          # 11 mm total height for M5x16 beam test
t_boss = box3(29.0, 5.0, 51.0, 25.0, 3.0, 3.4)        # 6.4 mm boss for M3 insert & Ø6x2 magnet
t_jaw = extrude_yz_along_x(
    Polygon([
        (20.5, 0.0),
        (30.0, 0.0),
        (30.0, 5.60),
        (11.0, 5.60),
        (11.0, 1.90),
        (20.5, 1.90),
    ]),
    52.0, 68.0,
)
coupon = t_base + t_pad + t_boss + t_jaw
coupon -= cyl(14.0, 15.0, -0.1, 11.3, 2.85)           # M5 thru
coupon -= cyl(14.0, 15.0, -0.1, 2.85, 5.70, 2.85)     # 90 deg M5 countersunk (front/bed face)
coupon -= cyl(35.0, 15.0, 1.6, 5.0, 2.05)             # M3x4xØ4.1 blind insert hole (from z=6.4 down)
coupon -= cyl(45.5, 15.0, 4.25, 2.25, 3.125)          # Ø6.25 x 2.15 magnet pocket (from z=6.4 down)
coupon -= cyl(45.5, 15.0, -0.1, 6.6, 1.10)            # Ø2.2 poke-out hole
write_stl('T_首件综合试片_R4_1件', coupon)

# 8. Strict Pairwise 3D Collision Check across ALL installed solids (except nominal 0.1 mm pin/sheet fits)
# Notice M clamps sheet stack z=0..1.30; M nominal z_back=+0.80 touches z>=0.80, which is EMPTY without sheets!
# So P1..P5, J*8, U*5, B*5, M*5, S*2 should have ZERO 3D boolean overlap (> 1e-3 mm3) with one another!
names = list(assembled_parts.keys())
overlaps = []
for idx_a in range(len(names)):
    for idx_b in range(idx_a + 1, len(names)):
        na, nb = names[idx_a], names[idx_b]
        sa, sb = assembled_parts[na], assembled_parts[nb]
        ba, bb = sa.bounding_box(), sb.bounding_box()
        if any(ba[k + 3] <= bb[k] - 1e-4 or bb[k + 3] <= ba[k] - 1e-4 for k in range(3)):
            continue
        inter = sa ^ sb
        v = inter.volume()
        if v > 1e-3:
            overlaps.append((na, nb, round(v, 4)))

assert not overlaps, f'3D collisions detected: {overlaps}'

summary = {
    '版本': 'R4_磁吸快拆换画版',
    '顶牌总外廓尺寸_mm': [int(HALF_W * 2), 260],
    '所有STL均闭合单连通且在H2C热床295x310x315内': True,
    '整机三维零件零干涉实测': True,
    '零件清单': dims,
    'P1至P5与J总实体体积_cm3': round(
        sum(dims[k]['solid_cm3'] for k in dims if k.startswith('P')) + dims['J_背面拼缝压条_8件']['solid_cm3'] * 8,
        2,
    ),
    '含快拆压框全套总体积_cm3': round(
        sum(dims[k]['solid_cm3'] for k in dims if k.startswith('P'))
        + dims['J_背面拼缝压条_8件']['solid_cm3'] * 8
        + dims['U_上固定卡槽条_5件']['solid_cm3'] * 5
        + dims['B_下承重磁座条_5件']['solid_cm3'] * 5
        + dims['M_下磁吸快拆压条_5件']['solid_cm3'] * 5
        + dims['S_侧磁吸快拆压条_2件']['solid_cm3'] * 2,
        2,
    ),
    '片材净尺寸_mm': [1280, 240],
    '装框可视窗口_mm': [1268, 226],
    '安全排版文字区_mm': [1248, 210],
    '五金总计': {
        'M5x16沉头配2020槽6槽母': 10,
        'M3x6盘头或沉头螺钉': 36,
        'M3x4xØ4.1热熔铜螺母_含试片1': 37,
        'Ø6x2圆形钕铁硼磁铁': 28,
    },
    'M5安装孔X_mm': m5_coords,
}
(D / 'H2C校验_R4.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(json.dumps(summary, ensure_ascii=False, indent=2))

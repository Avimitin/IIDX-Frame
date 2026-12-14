"""Generate watertight H2C 3D-printable STLs for Official Lightning Model (R5) Left & Right Side Wings
and verify 0.0 mm^3 collision against V43 aluminum frame + RED-LMS controller + R4 marquee."""
from __future__ import annotations

import json
import math
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely.affinity import scale, translate
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union
import trimesh

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parents[1]
OUT_DIR = REPO_DIR / "02_wings_3dprint_R5"
STL_R = OUT_DIR / "stl" / "right"
STL_L = OUT_DIR / "stl" / "left"
PREVIEW_DIR = OUT_DIR / "preview"
STL_R.mkdir(parents=True, exist_ok=True)
STL_L.mkdir(parents=True, exist_ok=True)
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Exact V43 Frame Coordinate Basis (Right Wing; Left Wing mirrors X -> -X)
# ---------------------------------------------------------------------------
BASE_3D = np.array([778.0, 53.12690528383291, 199.981500799502], dtype=np.float64)
AXIS_WY = np.array([0.0, -0.5, math.sqrt(3.0) / 2.0], dtype=np.float64)     # +wy along 1190 spine
U_WX = np.array([0.0, -math.sqrt(3.0) / 2.0, -0.5], dtype=np.float64)       # +wx forward toward player

X_ZERO = 741.0          # X_global where x_local = 0 (M/F boundary)
M_THICK = 2.4           # Stepped dark bezel: x_local in [-2.4, 0.0]
D_THICK = 1.2           # Opal-white diffuser: x_local in [0.0, 1.2]
X_SPLIT = 13.7          # Clamshell split plane: F in [0.0, 13.7], R in [13.7, 43.0]
X_OUTER = 43.0          # Outer room-facing face: X_global = 784.0 (2020 spine sits at [755, 775])

FRAME_CLEARANCE = 0.35  # Slip-fit clearance around 2020 profiles & brackets

BED_MAX = np.array([295.0, 310.0, 315.0])  # Bambu Lab H2C build volume


def fwd_z_to_w(fwd: float, z: float) -> tuple[float, float]:
    dy = -fwd - BASE_3D[1]
    dz = z - BASE_3D[2]
    return (
        float(dy * U_WX[1] + dz * U_WX[2]),
        float(dy * AXIS_WY[1] + dz * AXIS_WY[2]),
    )


def w_to_fwd_z(wx: float, wy: float) -> tuple[float, float]:
    p = BASE_3D + U_WX * wx + AXIS_WY * wy
    return float(-p[1]), float(p[2])


def w_to_world_mat(mirror_left: bool = False) -> np.ndarray:
    """4x4 homogeneous matrix mapping wing-space (wx, wy, x_local) -> global FreeCAD (X, Y_fc, Z_fc)."""
    # P_right = (X_ZERO + x_local, BASE[1] + U_WX[1]*wx + AXIS[1]*wy, BASE[2] + U_WX[2]*wx + AXIS[2]*wy)
    sx = -1.0 if mirror_left else 1.0
    m = np.eye(4, dtype=np.float64)
    m[0, :3] = [0.0, 0.0, sx]
    m[0, 3] = sx * X_ZERO
    m[1, :3] = [U_WX[1], AXIS_WY[1], 0.0]
    m[1, 3] = BASE_3D[1]
    m[2, :3] = [U_WX[2], AXIS_WY[2], 0.0]
    m[2, 3] = BASE_3D[2]
    return m


def bed_to_w_mat_r_half() -> np.ndarray:
    """Map R-half print-bed coords (wx, wy, z_bed) -> wing-space (wx, wy, x_local).
    z_bed = X_OUTER - x_local => x_local = X_OUTER - z_bed."""
    # Note: this is a reflection in Z -> keep track when applying transforms
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_OUTER],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def bed_to_w_mat_f_half() -> np.ndarray:
    """Map F-half print-bed coords (wx, wy, z_bed) -> wing-space (wx, wy, x_local).
    z_bed = X_SPLIT - x_local => x_local = X_SPLIT - z_bed."""
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_SPLIT],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def bed_to_w_mat_m_half() -> np.ndarray:
    """Map Bezel M print-bed coords (wx, wy, z_bed) -> wing-space (wx, wy, x_local).
    Front face x_local = -M_THICK on bed (z_bed=0), z_bed = x_local + M_THICK."""
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, -M_THICK],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def bed_to_w_mat_d_half() -> np.ndarray:
    """Map Diffuser D print-bed coords (wx, wy, z_bed) -> wing-space (wx, wy, x_local).
    Front face x_local = 0 on bed (z_bed=0), z_bed = x_local."""
    return np.eye(4, dtype=np.float64)


def poly_fz(pts: list[tuple[float, float]]) -> Polygon:
    return Polygon([fwd_z_to_w(f, z) for f, z in pts])


# ---------------------------------------------------------------------------
# 2. Official P.174 Silhouettes in Wing-Local (wx, wy) Coordinates
# ---------------------------------------------------------------------------
# Upper wing body (Z >= 257.0) with straight rear edge at exact wx = 58.0
p_top_rear = fwd_z_to_w(*w_to_fwd_z(58.0, 0.0))  # unused; compute intersection with Z=1179 & Z=257
# For Z = BASE_Z - 0.5*wx + (sqrt(3)/2)*wy -> wy = (Z - BASE_Z + 0.5*wx) / (sqrt(3)/2)
def wy_at_wx_z(wx: float, z: float) -> float:
    return (z - BASE_3D[2] - U_WX[2] * wx) / AXIS_WY[2]


SHELL_UP_W = Polygon([
    (58.0, wy_at_wx_z(58.0, 257.0)),                 # (58.0, 99.32) rear-bottom at Z=257
    (58.0, wy_at_wx_z(58.0, 1179.0)),                # (58.0, 1163.96) rear-top at Z=1179
    fwd_z_to_w(850.4, 1179.0),                       # (293.0, 1299.6) top-front chamfer start
    fwd_z_to_w(883.5, 1128.1),                       # (347.1, 1272.1) top leading bevel
    fwd_z_to_w(380.5, 257.0),                        # (347.0, 266.2) bottom of 30 deg leading edge
])

BEZEL_W = poly_fz([
    (850.4, 1179.0),
    (656.2, 1179.0),
    (517.8, 949.8),
    (517.8, 845.3),
    (224.0, 346.1),
    (224.0, 266.0),
    (360.0, 266.0),
    (819.3, 1066.9),
    (847.9, 1066.9),
    (883.5, 1128.1),
])

WIN_UP_W = poly_fz([
    (778.7, 1151.0),
    (726.6, 1151.0),
    (568.7, 877.2),
    (568.7, 860.6),
    (615.8, 860.6),
    (761.1, 1112.8),
    (779.3, 1120.4),
    (790.9, 1105.1),
    (835.9, 1105.1),
    (841.7, 1120.4),
    (835.4, 1128.1),
    (794.5, 1128.1),
])

WIN_LO_W = poly_fz([
    (613.4, 839.0),
    (570.4, 839.0),
    (303.0, 375.4),
    (303.0, 333.4),
    (334.0, 333.4),
    (613.4, 812.2),
])

# Front leading edge segment line along wx ~ 347.05 (from Z=275 up to Z=1112)
FIN_WY_MIN = 285.0
FIN_WY_MAX = 1255.0
FIN_WX_OUT = 347.05
FIN_WX_IN = 331.0  # 16 mm deep LED seat

# Tile splits
RF_SPLITS = [360.0, 600.0, 820.0, 1045.0]          # R1..R5 & F1..F5
M_SPLITS = [475.0, 740.0, 1005.0]                  # M1..M4 (staggered >= 40 mm from RF_SPLITS)
D_UP_SPLIT = 1070.0
D_LO_SPLITS = [510.0, 710.0]
D_FIN_SPLITS = [525.0, 770.0, 1015.0]

M5_WYS = [160.0, 390.0, 620.0, 850.0, 1080.0]


# ---------------------------------------------------------------------------
# 3. Manifold3D Helper Primitives (Always work in z >= 0 bed coords or wing coords)
# ---------------------------------------------------------------------------
def extrude_poly(geom, z: float, h: float) -> md.Manifold:
    if geom.is_empty:
        return md.Manifold()
    if geom.geom_type == "Polygon":
        polys = [geom]
    else:
        polys = [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon" and g.area > 1e-6]
    if not polys:
        return md.Manifold()
    rings = []
    for p in polys:
        rings.append(list(p.exterior.coords)[:-1])
        rings.extend(list(r.coords)[:-1] for r in p.interiors)
    cs = md.CrossSection(rings, md.FillRule.EvenOdd)
    return cs.extrude(h).translate((0.0, 0.0, z))


def box3(x1: float, y1: float, x2: float, y2: float, z: float, h: float) -> md.Manifold:
    return extrude_poly(box(x1, y1, x2, y2), z, h)


def cyl(x: float, y: float, z: float, h: float, r: float, seg: int = 36) -> md.Manifold:
    return md.Manifold.cylinder(h, r, r, seg).translate((x, y, z))


def hex_prism(x: float, y: float, z: float, h: float, af: float = 5.75) -> md.Manifold:
    """Regular hexagon across-flats = af (M3 hex nut = 5.5 mm nominal -> 5.75 mm pocket)."""
    r = af / math.sqrt(3.0)
    pts = [(x + r * math.cos(k * math.pi / 3.0), y + r * math.sin(k * math.pi / 3.0)) for k in range(6)]
    return extrude_poly(Polygon(pts), z, h)


def seq_bridge_bore_down(x: float, y: float, z0: float, z_step: float, z_top: float,
                         r_big: float = 5.2, r_small: float = 2.8) -> md.Manifold:
    """Upside-down printable sequential-bridge counterbore (prints cleanly along +Z with zero supports).
    z0..z_step: large cylindrical pocket; z_step..z_step+0.25: tangential slot bridge; z_step+0.25..z_top: r_small."""
    m = cyl(x, y, z0, z_step - z0, r_big)
    half_len = r_big * 0.92
    slot = box3(x - half_len, y - r_small, x + half_len, y + r_small, z_step - 0.02, 0.29)
    stem = cyl(x, y, z_step + 0.25, z_top - (z_step + 0.25), r_small)
    return m + slot + stem


def manifold_to_trimesh(m: md.Manifold) -> trimesh.Trimesh:
    mm = m.to_mesh()
    verts = mm.vert_properties[:, :3].astype(np.float64)
    tris = mm.tri_verts.astype(np.int64)
    tm = trimesh.Trimesh(vertices=verts, faces=tris, process=False)
    if tm.volume < 0:
        tm.faces = tm.faces[:, [0, 2, 1]]
    return tm


def normalize_bed_mesh(tm: trimesh.Trimesh) -> trimesh.Trimesh:
    """Ensure Z min = 0 and X/Y >= 0, rotating 90 deg in XY if needed to fit 295 x 310 bed."""
    ext = tm.extents
    if (ext[0] > BED_MAX[0] or ext[1] > BED_MAX[1]) and (ext[1] <= BED_MAX[0] and ext[0] <= BED_MAX[1]):
        rot = trimesh.transformations.rotation_matrix(math.pi / 2.0, [0.0, 0.0, 1.0])
        tm.apply_transform(rot)
    tm.apply_translation(-tm.bounds[0])
    return tm


def mirror_bed_mesh(tm_right: trimesh.Trimesh) -> trimesh.Trimesh:
    """Exact mirror across X_bed (preserves z_bed = 0 on PEI bed!), flipping face winding."""
    v = tm_right.vertices.copy()
    v[:, 0] = -v[:, 0]
    f = tm_right.faces[:, [0, 2, 1]].copy()
    tm_left = trimesh.Trimesh(vertices=v, faces=f, process=False)
    tm_left.apply_translation(-tm_left.bounds[0])
    return tm_left


def world_xform_bed_to_right_world(m_bed: md.Manifold, mat_bed_to_w: np.ndarray) -> md.Manifold:
    """Transform manifold in bed coords -> global right-wing V43 coordinates."""
    mat = w_to_world_mat(mirror_left=False) @ mat_bed_to_w
    mat3x4 = mat[:3, :]
    return m_bed.transform(mat3x4.tolist())


def load_v43_frame_solids() -> tuple[md.Manifold, md.Manifold, md.Manifold]:
    """Reconstruct actual aluminum extrusions & brackets from 完整稿_V43.json + RED-LMS controller + R4 Marquee."""
    v43 = json.loads((REPO_DIR / "01_frame" / "reference" / "完整稿_V43.json").read_text())
    alu_parts: list[md.Manifold] = []

    def pt_fc(p: dict[str, float]) -> np.ndarray:
        return np.array([p["x"], -p["z"], p["y"] - 90.0], dtype=np.float64)

    for e in v43["entities"]:
        if e.get("type") == "Profile":
            sp = pt_fc(e["sp"])
            ep = pt_fc(e["ep"])
            sec = 30.0 if "3030" in e.get("model", "") else 20.0
            vec = ep - sp
            length = float(np.linalg.norm(vec))
            u = vec / length
            # Pick perpendicular basis in local frame
            if abs(u[0]) < 0.9:
                ref = np.array([1.0, 0.0, 0.0])
            else:
                ref = np.array([0.0, 1.0, 0.0])
            v1 = np.cross(u, ref)
            v1 /= np.linalg.norm(v1)
            v2 = np.cross(u, v1)
            # Box from 0..length along u, [-sec/2, sec/2] along v1 and v2
            b = box3(-sec / 2, -sec / 2, sec / 2, sec / 2, 0.0, length)
            mat = np.eye(4)
            mat[:3, 0] = v1
            mat[:3, 1] = v2
            mat[:3, 2] = u
            mat[:3, 3] = sp
            alu_parts.append(b.transform(mat[:3, :].tolist()))
        elif e.get("type") == "SlotSlotConnector":
            # Corner bracket: conservatively 20x20x20 mm cube centered at pos (or 30x30x30 for 3030)
            p = pt_fc(e["position"])
            sz = 28.0 if "3030" in e.get("model", "") else 20.0
            alu_parts.append(box3(p[0] - sz / 2, p[1] - sz / 2, p[0] + sz / 2, p[1] + sz / 2, p[2] - sz / 2, sz))

    alu_union = md.Manifold.compose(alu_parts)

    # RED-LMS controller box in FreeCAD global coords:
    # X in [-729, 729], fwd in [78.5, 441.5] -> Y_fc in [-441.5, -78.5], Z_fc in [147, 257]
    controller = box3(-729.0, -441.5, 729.0, -78.5, 147.0, 110.0)

    # Narrowed R4 Marquee (X in [-690, 690], tilted marquee box near top crossbar)
    # P.174 top crossbar is centered around (Y_fc = -380.6, Z_fc = 1231.3) and marquee extends [-690, 690]
    marquee = box3(-690.0, -720.0, 690.0, -320.0, 1080.0, 340.0)

    return alu_union, controller, marquee


def alu_in_wing_space(clearance: float = FRAME_CLEARANCE, exclude: set[str] | None = None) -> md.Manifold:
    """Exact wing-local solid of all V43 profiles & brackets inside the wing envelope + radial clearance.
    Note: wing-local coords are (wx, wy, x_local), which equals (u, axis, X - 741)."""
    exclude = exclude or set()
    v43 = json.loads((REPO_DIR / "01_frame" / "reference" / "完整稿_V43.json").read_text())
    parts: list[md.Manifold] = []

    def to_wing(p_dict: dict[str, float]) -> np.ndarray:
        pf = np.array([p_dict["x"], -p_dict["z"], p_dict["y"] - 90.0], dtype=np.float64)
        wx, wy = fwd_z_to_w(float(-pf[1]), float(pf[2]))
        return np.array([wx, wy, pf[0] - X_ZERO], dtype=np.float64)

    for e in v43["entities"]:
        name = e.get("name", "")
        if any(ex in name for ex in exclude):
            continue
        if e.get("type") == "Profile" and any(k in name for k in ["右-翼后缘梁", "右-翼斜撑", "右-顶牌支臂", "右-侧翼底梁"]):
            sp = to_wing(e["sp"])
            ep = to_wing(e["ep"])
            vec = ep - sp
            length = float(np.linalg.norm(vec))
            u = vec / length
            ref = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            v1 = np.cross(u, ref)
            v1 /= np.linalg.norm(v1)
            v2 = np.cross(u, v1)
            half = 10.0 + clearance
            # Extend ends slightly cleanly for boolean cut
            b = box3(-half, -half, half, half, -clearance, length + 2 * clearance)
            mat = np.eye(4)
            mat[:3, 0] = v1
            mat[:3, 1] = v2
            mat[:3, 2] = u
            mat[:3, 3] = sp
            parts.append(b.transform(mat[:3, :].tolist()))
        elif e.get("type") == "SlotSlotConnector" and "1_顶牌支臂接翼" in name:
            c = to_wing(e["position"])
            # 2020 bracket at arm joint (X in [14, 34], wx <= 65) + 0.5mm clearance
            parts.append(box3(c[0] - 11.5, c[1] - 11.5, c[0] + 1.0, c[1] + 11.5, 14.0 - clearance, 20.0 + 2 * clearance))

    return md.Manifold.compose(parts)


# ---------------------------------------------------------------------------
# 4. Exact Fastener & Tile Partition Positions
# ---------------------------------------------------------------------------
# M3 positions joining F_i -> R_i (all in solid walls outside WIN_UP / WIN_LO and outside 2020 pockets)
M3_FR_POINTS = [
    # Tile 1 (wy 99..360)
    (93.0, 140.0), (93.0, 295.0), (155.0, 185.0), (205.0, 200.0), (318.0, 285.0), (318.0, 345.0),
    # Tile 2 (wy 360..600)
    (93.0, 415.0), (93.0, 560.0), (160.0, 480.0), (288.0, 420.0), (312.0, 520.0), (312.0, 580.0),
    # Tile 3 (wy 600..820)
    (93.0, 645.0), (93.0, 790.0), (160.0, 710.0), (298.0, 650.0), (315.0, 745.0), (315.0, 800.0),
    # Tile 4 (wy 820..1045)
    (93.0, 865.0), (93.0, 1015.0), (150.0, 945.0), (295.0, 875.0), (315.0, 970.0), (315.0, 1025.0),
    # Tile 5 (wy 1045..1300)
    (93.0, 1085.0), (110.0, 1175.0), (170.0, 1215.0), (195.0, 1230.0), (318.0, 1105.0), (322.0, 1225.0),
]

# M3 positions joining M_j Bezel -> F_i (strictly inside BEZEL_W, >= 5.5 mm away from WIN_UP / WIN_LO)
M3_MF_POINTS = [
    # M1 (wy <= 475)
    (205.0, 215.0), (305.0, 275.0), (185.0, 340.0), (295.0, 395.0), (185.0, 455.0), (295.0, 455.0),
    # M2 (wy 475..740)
    (185.0, 520.0), (295.0, 520.0), (185.0, 625.0), (295.0, 625.0), (185.0, 715.0), (300.0, 715.0),
    # M3 (wy 740..1005)
    (185.0, 780.0), (300.0, 780.0), (140.0, 920.0), (295.0, 900.0), (180.0, 985.0), (300.0, 985.0),
    # M4 (wy >= 1005)
    (165.0, 1062.0), (300.0, 1062.0), (165.0, 1150.0), (302.0, 1150.0), (285.0, 1265.0), (336.0, 1235.0),
]


def assert_fastener_clearances() -> None:
    win_u = unary_union([WIN_UP_W, WIN_LO_W])
    for name, pts, req_inside in [
        ("M3_FR", M3_FR_POINTS, SHELL_UP_W),
        ("M3_MF", M3_MF_POINTS, BEZEL_W),
    ]:
        for x, y in pts:
            p = Point(x, y)
            assert req_inside.contains(p.buffer(3.5)), f"{name} point {(x, y)} too close to outer boundary!"
            assert win_u.distance(p) >= 5.5, f"{name} point {(x, y)} too close to light window ({win_u.distance(p):.2f} mm)!"
            assert all(abs(y - s) >= 12.0 for s in RF_SPLITS), f"{name} point {(x, y)} hits RF seam!"
            if name == "M3_MF":
                assert all(abs(y - s) >= 12.0 for s in M_SPLITS), f"{name} point {(x, y)} hits M seam!"
            # Also ensure zero hit with 2020 spine (wx in [64, 86]) or marquee arm (wy in [1072, 1148], wx < 70)
            assert not (62.0 <= x <= 88.0), f"{name} point {(x, y)} hits 2020 spine!"
            assert x <= 327.0 or y >= 1230.0, f"{name} point {(x, y)} hits Zone2 trough!"


# ---------------------------------------------------------------------------
# 5. Build R1..R5 (Rear Frame-Wrapping Spine Halves)
# ---------------------------------------------------------------------------
def build_r_tiles(alu_wing: md.Manifold) -> dict[str, md.Manifold]:
    """Build R1..R5 in print-bed coordinates (wx, wy, z_bed) where z_bed = X_OUTER - x_local.
    x_local in [13.7, 43.0] => z_bed in [0.0, 29.3]. Outer face sits flat on PEI bed (z_bed=0)."""
    h_r = X_OUTER - X_SPLIT  # 29.3 mm
    bounds_y = [-10.0] + RF_SPLITS + [1400.0]

    # Convert alu_wing to R-bed coords (z_bed = X_OUTER - x_local)
    alu_r_bed = alu_wing.transform([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_OUTER],
    ])

    # R5 rear marquee-arm slip-on slot: allows sliding onto 220mm arm brackets from +X -> -X
    arm_slot_bed = box3(55.0, 1072.0, 68.0, 1148.0, 0.0, h_r + 1.0)

    # Full Z-step perimeter light-trap lip: outer shell ring (thickness 3.6 mm) rises 4.0 mm above z_bed = h_r
    # Wait: to avoid overhanging Z-step on R/F seams, keep R top flat at z_bed = h_r and raise Z-step lip ONLY around outer perimeter?
    # Better yet: R raises a 3.2 mm wide outer rim (z_bed = h_r .. h_r + 3.6) INSIDE F's recessed perimeter rabbet!
    outer_rim_2d = SHELL_UP_W.buffer(-0.3) - SHELL_UP_W.buffer(-3.5)
    # Keep rear spine rim out of arm slot & wire exit; remove front LED fin mouth (wx >= 330)
    lip_mask_2d = outer_rim_2d.intersection(box(58.0, 99.0, 329.0, 1300.0))

    # Prebuild M5 counterbored bosses along spine wx = 75.0 (outer x_local = 43.0 -> 34.35 -> z_bed = 0 .. 8.65)
    m5_cuts = [
        seq_bridge_bore_down(75.0, wy, -0.5, 4.2, 10.0, r_big=5.2, r_small=2.85)
        for wy in M5_WYS
    ]
    m5_all = md.Manifold.compose(m5_cuts)

    # Prebuild Zone 2 front neon fin channel along wx in [331.0, 348.0], wy in [285, 1255], x_local in [16.5, 30.5]
    # In R-bed coords: z_bed in [X_OUTER - 30.5, X_OUTER - 16.5] = [12.5, 26.5] (14.0 mm vertical straight slot!)
    fin_cut_r = box3(FIN_WX_IN, FIN_WY_MIN, 355.0, FIN_WY_MAX, X_OUTER - 30.5, 14.0)

    # Zone 1 -> Zone 2 wire pass-through slots (top & bottom of fin) + wire exit at R1 bottom spine
    z1_z2_pass = (
        box3(310.0, 290.0, FIN_WX_IN + 2.0, 315.0, X_OUTER - 24.0, 11.0)
        + box3(310.0, 1225.0, FIN_WX_IN + 2.0, 1245.0, X_OUTER - 24.0, 11.0)
    )
    bottom_wire_exit = box3(90.0, 95.0, 108.0, 150.0, X_OUTER - 22.0, 9.0)

    # Light-weight internal pocket inside non-structural solid zone (3.6 mm opaque outer floor)
    diag_corridor = LineString([(391.77, 153.46), (80.0, 333.46)]).buffer(16.0)
    pocket_2d = (
        SHELL_UP_W.buffer(-10.0)
        - box(50.0, 0.0, 102.0, 1400.0)     # clear spine & rear M3
        - box(308.0, 0.0, 360.0, 1400.0)    # clear front M3 & Zone 2 fin
        - diag_corridor
    )
    for px, py in M3_FR_POINTS:
        pocket_2d = pocket_2d - Point(px, py).buffer(7.0)

    r_tiles = {}
    for idx in range(5):
        y0, y1 = bounds_y[idx], bounds_y[idx + 1]
        slab_2d = SHELL_UP_W.intersection(box(0.0, y0, 400.0, y1))
        tile = extrude_poly(slab_2d, 0.0, h_r)

        # Raised 3.6 mm outer perimeter light-trap lip (clipped 2mm away from tile seam)
        lip_slab = lip_mask_2d.intersection(box(0.0, y0 + 2.0, 400.0, y1 - 2.0))
        if not lip_slab.is_empty:
            tile = tile + extrude_poly(lip_slab, h_r, 3.6)

        # Carve lightweighting pockets cleanly (leaving 10 mm solid flange at tile seams & 3.6 mm outer skin)
        pock_slab = pocket_2d.intersection(box(0.0, y0 + 10.0, 400.0, y1 - 10.0))
        if not pock_slab.is_empty:
            tile = tile - extrude_poly(pock_slab, 3.6, h_r + 1.0)

        # Direct-thread M3 PETG pilot bosses (Ø2.80 mm x 11.5 mm deep + Ø12 mm solid reinforcing boss)
        for px, py in M3_FR_POINTS:
            if y0 <= py <= y1:
                tile = tile + cyl(px, py, 3.6, h_r - 3.6, 6.0)
                tile = tile - cyl(px, py, h_r - 11.5, 12.0, 1.40)

        # Subtract aluminum frame, marquee arm slot, M5 holes, Zone 2 fin, wire channels LAST
        # so zero M3 boss cylinder can intrude into the 2020 pocket!
        tile = tile - alu_r_bed - m5_all - fin_cut_r - z1_z2_pass - bottom_wire_exit
        if idx == 4:
            tile = tile - arm_slot_bed

        name = f"R{idx + 1}_右侧背壳"
        r_tiles[name] = tile
    return r_tiles


# ---------------------------------------------------------------------------
# 6. Build F1..F5 (Front Lightbox Halves)
# ---------------------------------------------------------------------------
def build_f_tiles() -> dict[str, md.Manifold]:
    """Build F1..F5 in print-bed coordinates (wx, wy, z_bed) where z_bed = X_SPLIT - x_local.
    Chamber back wall sits flat on PEI bed (z_bed=0..1.7), Zone 1 cavities & diffuser shelves face UP."""
    h_f = X_SPLIT  # 13.7 mm (x_local = 0.0 -> z_bed = 13.7; x_local = 13.7 -> z_bed = 0.0)
    bounds_y = [-10.0] + RF_SPLITS + [1400.0]

    # Optical mixing cavity = light windows expanded +4.5 mm (clamped nicely inside SHELL_UP_W - 4mm)
    cav_up = WIN_UP_W.buffer(4.5, join_style="mitre", mitre_limit=3.0)
    cav_lo = WIN_LO_W.buffer(4.5, join_style="mitre", mitre_limit=3.0)
    cav_all = unary_union([cav_up, cav_lo])

    # Recessed diffuser shelf = light windows expanded +2.7 mm (step depth = 1.35 mm at top face z_bed = 12.35..13.7)
    reb_up = WIN_UP_W.buffer(2.7, join_style="mitre", mitre_limit=3.0)
    reb_lo = WIN_LO_W.buffer(2.7, join_style="mitre", mitre_limit=3.0)
    reb_all = unary_union([reb_up, reb_lo])

    # Perimeter outer step rabbet on BACK (z_bed = 0..4.0) to receive R's 3.6mm Z-step light-trap lip with 0.35mm slip fit!
    # Lip on R was SHELL_UP_W.buffer(-0.3) - SHELL_UP_W.buffer(-3.5), wx <= 329.
    r_lip_cut_2d = (SHELL_UP_W - SHELL_UP_W.buffer(-3.85)).intersection(box(57.0, 99.0, 329.5, 1300.0))

    # LED guide strip spine rails inside cavity bottom (1.0 mm tall thin guide borders flanking 8.4 mm LED tape)
    # Build centerline strips for WIN_UP vertical stem + top hook, and WIN_LO stem
    led_rail_parts = []
    # Main stems: shifted slightly around window centerline to create a subtle 1.0mm high twin-rail seat
    for (p0_fz, p1_fz) in [
        ((748.0, 1135.0), (590.0, 868.0)),     # WIN_UP main vertical stem
        ((752.0, 1117.0), (835.0, 1117.0)),    # WIN_UP top hook
        ((592.0, 825.0), (318.0, 355.0)),      # WIN_LO stem
    ]:
        w0 = fwd_z_to_w(*p0_fz)
        w1 = fwd_z_to_w(*p1_fz)
        ls = LineString([w0, w1])
        outer_rib = ls.buffer(5.6, cap_style="flat") - ls.buffer(4.3, cap_style="flat")
        led_rail_parts.append(outer_rib)
    led_rails_2d = unary_union(led_rail_parts).intersection(cav_all)

    # Wire notches between F tiles and wire pass-through to R1 bottom & R1/R5 Zone 2
    # Open-top support-free channel across the 21.6 mm waist bridge (fwd ~ 592, Z=837..863),
    # completely concealed from the player side by M3 solid dark Bezel!
    mid_wire_2d = LineString([fwd_z_to_w(592.0, 836.0), fwd_z_to_w(592.0, 864.0)]).buffer(6.0)
    mid_wire_slot = extrude_poly(mid_wire_2d, 1.7, h_f + 1.0)
    z1_to_r1_wire = box3(180.0, 285.0, 225.0, 315.0, -0.5, 4.0)  # wire drop out back of F1 into R1 wire channel
    z1_z2_wire_f = (
        box3(270.0, 290.0, 350.0, 310.0, -0.5, 5.0)
        + box3(292.0, 1234.0, 350.0, 1250.0, -0.5, 5.0)
    )

    f_tiles = {}
    for idx in range(5):
        y0, y1 = bounds_y[idx], bounds_y[idx + 1]
        slab_2d = SHELL_UP_W.intersection(box(0.0, y0, 400.0, y1))
        tile = extrude_poly(slab_2d, 0.0, h_f)
        lip_cut = r_lip_cut_2d.intersection(box(0.0, y0 + 1.5, 400.0, y1 - 1.5))
        if not lip_cut.is_empty:
            tile = tile - extrude_poly(lip_cut, -0.5, 4.5)

        cav_inner = unary_union([
            WIN_UP_W.buffer(1.6, join_style="mitre", mitre_limit=3.0),
            WIN_LO_W.buffer(1.6, join_style="mitre", mitre_limit=3.0),
        ]).intersection(box(0.0, y0 - 1.0, 400.0, y1 + 1.0))
        reb_outer = unary_union([
            WIN_UP_W.buffer(3.6, join_style="mitre", mitre_limit=3.0),
            WIN_LO_W.buffer(3.6, join_style="mitre", mitre_limit=3.0),
        ]).intersection(box(0.0, y0 - 1.0, 400.0, y1 + 1.0))
        if not cav_inner.is_empty:
            tile = tile - extrude_poly(cav_inner, 1.7, h_f + 1.0)
        if not reb_outer.is_empty:
            tile = tile - extrude_poly(reb_outer, h_f - 1.35, 2.0)

        # Add low-profile 1.0mm LED strip guide rails inside cavity floor (z_bed = 1.7 .. 2.7)
        rails_slab = led_rails_2d.intersection(box(0.0, y0 + 2.0, 400.0, y1 - 2.0))
        if not rails_slab.is_empty:
            tile = tile + extrude_poly(rails_slab, 1.7, 1.0)

        # Cut wire routing slots
        tile = tile - mid_wire_slot - z1_z2_wire_f
        if idx == 0:
            tile = tile - z1_to_r1_wire

        # F -> R M3 screw holes (screws inserted from top face z_bed = h_f downward into R!)
        for px, py in M3_FR_POINTS:
            if y0 <= py <= y1:
                tile = tile - cyl(px, py, -0.5, h_f + 1.0, 1.75)           # Ø3.5 through-hole
                tile = tile - cyl(px, py, h_f - 3.6, 4.5, 3.3)              # Ø6.6 counterbore facing UP (zero overhang)

        # M -> F Bezel captive M3 hex-nut pockets (open at bottom z_bed = 0.0, bridged cleanly by 0.25mm slot at z_bed = 2.8)
        for px, py in M3_MF_POINTS:
            if y0 <= py <= y1:
                tile = tile - seq_bridge_bore_down(px, py, -0.5, 2.8, h_f + 1.0, r_big=3.35, r_small=1.75)
                tile = tile - hex_prism(px, py, -0.5, 3.3, af=5.75)

        name = f"F{idx + 1}_右侧灯箱"
        f_tiles[name] = tile
    return f_tiles


# ---------------------------------------------------------------------------
# 7. Build M1..M4 (Front Stepped Dark Mecha Bezel)
# ---------------------------------------------------------------------------
def build_m_tiles() -> dict[str, md.Manifold]:
    """Build M1..M4 in print-bed coords (z_bed = 0..2.4, front face down on PEI bed)."""
    bounds_y = [-10.0] + M_SPLITS + [1400.0]
    bezel_ring = BEZEL_W - unary_union([WIN_UP_W, WIN_LO_W])

    # Stepped chamfer on inner window edge: at z_bed = 0..0.9 expand window cut by +0.8 mm?
    # Wait: if front face (z_bed = 0) has a WIDER opening than z_bed = 0.9, then printing z_bed = 0->0.9 steps INWARD (45° overhang).
    # Stepped chamfer facing PLAYER on PEI bed widens OUTWARD slightly? Wait: 0.8 mm over 0.8 mm = 45°! Even upside down, 45° is printable!
    # Even simpler: keep clean vertical 2.4 mm bevel face + step bezel M3×8 screw counterbores from top (Wait: front face is z_bed=0 -> upside-down counterbore uses sequential bridge!).
    m_tiles = {}
    for idx in range(4):
        y0, y1 = bounds_y[idx], bounds_y[idx + 1]
        slab_2d = bezel_ring.intersection(box(0.0, y0, 400.0, y1))
        tile = extrude_poly(slab_2d, 0.0, M_THICK)
        for px, py in M3_MF_POINTS:
            if y0 <= py <= y1:
                tile = tile - cyl(px, py, -0.5, M_THICK + 1.0, 1.75)
        comps = sorted(tile.decompose(), key=lambda c: c.bounding_box()[0])
        if len(comps) == 1:
            m_tiles[f"M{idx + 1}_右侧装甲边框"] = comps[0]
        else:
            m_tiles[f"M{idx + 1}A_右侧装甲内条"] = comps[0]
            m_tiles[f"M{idx + 1}B_右侧装甲外条"] = comps[1]
    return m_tiles


# ---------------------------------------------------------------------------
# 8. Build Opal-White PETG Diffusers (D_up*, D_lo*, D_fin*)
# ---------------------------------------------------------------------------
def build_diffusers() -> dict[str, md.Manifold]:
    """Build all Opal-White PETG diffusers (1.2 mm thick on Z=0), with 4mm half-lap rabbet joints."""
    d_up_base = WIN_UP_W.buffer(2.4, join_style="mitre", mitre_limit=3.0)
    d_lo_base = WIN_LO_W.buffer(2.4, join_style="mitre", mitre_limit=3.0)
    d_parts: dict[str, md.Manifold] = {}

    lap = 4.0
    # D_up1 core [0, D_UP_SPLIT], bottom half-lap tab [D_UP_SPLIT, D_UP_SPLIT + lap - 0.15]
    d_up1 = (
        extrude_poly(d_up_base.intersection(box(0, 0, 400, D_UP_SPLIT)), 0.0, D_THICK)
        + extrude_poly(d_up_base.intersection(box(0, D_UP_SPLIT, 400, D_UP_SPLIT + lap - 0.15)), 0.0, 0.55)
    )
    # D_up2 core [D_UP_SPLIT + lap, 1400], top half-lap tab [D_UP_SPLIT + 0.15, D_UP_SPLIT + lap]
    d_up2 = (
        extrude_poly(d_up_base.intersection(box(0, D_UP_SPLIT + lap, 400, 1400)), 0.0, D_THICK)
        + extrude_poly(d_up_base.intersection(box(0, D_UP_SPLIT + 0.15, 400, D_UP_SPLIT + lap)), 0.65, 0.55)
    )
    d_parts["D_up1_右侧上窗导光板"] = d_up1
    d_parts["D_up2_右侧上窗导光板"] = d_up2

    # D_lo1, D_lo2, D_lo3 split at [510, 710]
    lo_b = [0.0] + D_LO_SPLITS + [1400.0]
    for i in range(3):
        y0, y1 = lo_b[i], lo_b[i + 1]
        core_y0 = y0 + (lap if i > 0 else 0.0)
        core_y1 = y1
        part = extrude_poly(d_lo_base.intersection(box(0, core_y0, 400, core_y1)), 0.0, D_THICK)
        if i > 0:
            part = part + extrude_poly(d_lo_base.intersection(box(0, y0 + 0.15, 400, y0 + lap)), 0.65, 0.55)
        if i < 2:
            part = part + extrude_poly(d_lo_base.intersection(box(0, y1, 400, y1 + lap - 0.15)), 0.0, 0.55)
        d_parts[f"D_lo{i + 1}_右侧下窗导光板"] = part

    # D_fin1..D_fin4 (Zone 2 front leading edge neon fin diffuser strips)
    # In wing space: wx in [345.6, FIN_WX_OUT] (1.45 mm thick lens) + two narrow 13.7mm side legs in wx [344.2, 345.6]?
    # Make a clean rectangular T-free 13.7 mm x 1.6 mm strip (wx in [345.45, FIN_WX_OUT], x_local in [16.65, 30.35]) that sits flush in the 14.0mm channel!
    # Print orientation for D_fin: x_local in [0, 13.7] along X_bed, length along Y_bed, thickness 1.6mm along Z_bed!
    fin_b = [FIN_WY_MIN + 0.5] + D_FIN_SPLITS + [FIN_WY_MAX - 0.5]
    for i in range(4):
        y0, y1 = fin_b[i] + (0.2 if i > 0 else 0.0), fin_b[i + 1] - (0.2 if i < 3 else 0.0)
        # Keep built directly in wing-space coordinates so transform works seamlessly, then normalize on bed!
        d_parts[f"D_fin{i + 1}_右侧前锋灯条"] = box3(345.45, y0, FIN_WX_OUT, y1, 16.65, 13.7)

    return d_parts


# ---------------------------------------------------------------------------
# 9. Build Frame-Hiding Trim Pieces (B0_rear, B0_backcap, B0_rail1..2, S_diag, A0_arm, Plug_M5)
# ---------------------------------------------------------------------------
def build_trim_pieces(alu_wing: md.Manifold, alu_world: md.Manifold) -> tuple[dict[str, md.Manifold], dict[str, np.ndarray]]:
    """Return trim manifolds in their own print-bed coordinates AND transform matrices bed -> wing/world."""
    trims: dict[str, md.Manifold] = {}
    mats_world: dict[str, np.ndarray] = {}

    # Helper: convert world (X, Y_fc, Z_fc) aluminum solid for trim subtraction
    alu_world_expanded = alu_world  # We subtract expanded extrusions directly

    # 1) B0_rear: Rear dog-leg foot below Z=257.0 (X_global in [750.0, 784.0])
    # Outer face X_global = 784.0 -> print outer face down (z_bed = 784.0 - X_global, X_global = 784 - z_bed)
    b0_poly = poly_fz([
        (46.7, 257.0), (-8.0, 232.0), (-8.0, 120.0), (68.0, 120.0), (68.0, 256.6), (46.7, 256.6)
    ])
    b0_h = 34.0  # X_global from 750.0 to 784.0
    b0_r_bed = extrude_poly(b0_poly, 0.0, b0_h)
    # Map B0 bed (wx, wy, z_bed) -> wing (wx, wy, x_local): x_local = X_OUTER - z_bed
    b0_mat_w = bed_to_w_mat_r_half()
    b0_alu_bed = alu_wing.transform([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_OUTER],
    ])
    b0_r_bed = b0_r_bed - b0_alu_bed - seq_bridge_bore_down(75.0, 45.0, -0.5, 4.2, 20.0, 5.2, 2.85)
    # Also ensure open inner slot clearance (>= 10mm from controller at fwd=78.5; B0 max fwd=68!)
    trims["B0_rear_右侧后脚包壳"] = b0_r_bed
    mats_world["B0_rear_右侧后脚包壳"] = w_to_world_mat(False) @ b0_mat_w

    # 2) World-aligned bottom rail trim pieces (B0_backcap, B0_rail1, B0_rail2) covering 510mm bottom rail:
    # 510mm profile spans X_global [755, 775], Y_fc [-435, +75] (fwd [-75, 435]), Z_fc [122, 142].
    # Keep X_global in [755.5, 781.0] (open on -X inner side so ZERO touch with 3030 crossbeam & 2020 brackets at X<=755!)
    # Print outer face X_global = 781.0 DOWN on bed: (u_bed = Y_fc, v_bed = Z_fc, z_bed = 781.0 - X_global, height = 25.5mm).
    def map_rail_bed_to_world() -> np.ndarray:
        return np.array([
            [0.0, 0.0, -1.0, 781.0],
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)

    rail_mat = map_rail_bed_to_world()
    rail_alu_bed = alu_world_expanded.transform(np.linalg.inv(rail_mat)[:3, :].tolist())
    # Expand aluminum profile cut by ~0.4 mm in YZ and keep X_global >= 754.6 (z_bed >= 6.0)
    alu_510_cut = box3(-437.0, 121.6, 77.0, 142.4, 5.6, 22.0)  # X_global [753.4 .. 775.4]

    # Cut exact 1190 spine & 360 diagonal brace in rail bed space (excluding 510mm beam so no coplanar sliver!)
    w_to_rail_bed = np.linalg.inv(rail_mat) @ w_to_world_mat(False)
    alu_no_510 = alu_in_wing_space(FRAME_CLEARANCE, exclude={"右-侧翼底梁"})
    alu_wing_in_rail = alu_no_510.transform(w_to_rail_bed[:3, :].tolist())

    for rname, fwd_a, fwd_b, m5_fwd in [
        ("B0_backcap_右侧底梁尾盖", -76.0, -8.5, -42.0),
        ("B0_rail1_右侧底梁前段1", 68.5, 252.0, 160.0),
        ("B0_rail2_右侧底梁前段2", 252.2, 436.0, 395.0),
    ]:
        # Outer C-channel envelope: Y_fc in [-fwd_b, -fwd_a], Z_fc in [118.5, 145.5], height z_bed in [0, 25.5]
        rc = box3(-fwd_b, 118.5, -fwd_a, 145.5, 0.0, 25.5)
        rc = rc - alu_510_cut - alu_wing_in_rail
        rc = rc - seq_bridge_bore_down(-m5_fwd, 132.0, -0.5, 2.8, 12.0, 4.8, 2.85)
        trims[rname] = rc
        mats_world[rname] = rail_mat

    # 3) S_diag: 28 mm angled sleeve covering lower 360 mm diagonal brace between Z_fc = 143.0 and Z_fc = 256.5
    # 360mm brace centerline: sp_w = (391.77, 153.46) -> ep_w = (80.0, 333.46), angle -30 deg in (wx, wy).
    # Build in wing coords around diagonal axis, then orient flat on bed!
    sp_d = np.array([391.77, 153.46])
    ep_d = np.array([80.0, 333.46])
    du = (ep_d - sp_d) / np.linalg.norm(ep_d - sp_d)
    dv = np.array([-du[1], du[0]])
    # Span s in [40.0, 235.0] along brace, clipped neatly by Z_fc in [145.0, 256.6]
    # Cross section: C-channel X_global in [755.5, 781.0] (open on -X inner side), width 27.6 mm perpendicular to brace!
    diag_mat_to_w = np.eye(4)
    diag_mat_to_w[:2, 0] = dv
    diag_mat_to_w[:2, 1] = du
    diag_mat_to_w[2, 2] = -1.0
    diag_mat_to_w[2, 3] = 40.0       # x_local = 40.0 (X_global = 781.0) down on bed, height 25.5mm -> X_global=755.5
    diag_mat_to_w[:2, 3] = sp_d

    s_diag_bed = box3(-13.8, 20.0, 13.8, 260.0, 0.0, 25.5)
    # Clip cleanly in world space using Z_fc in [145.5, 256.5]
    diag_world_mat = w_to_world_mat(False) @ diag_mat_to_w
    z_clip_world = box3(750.0, -500.0, 790.0, 50.0, 145.5, 256.5 - 145.5)
    z_clip_bed = z_clip_world.transform(np.linalg.inv(diag_world_mat)[:3, :].tolist())
    s_diag_bed = s_diag_bed ^ z_clip_bed
    # Subtract exact 360 diagonal brace + 510 rail via single alu_wing cut (no duplicate coplanar box!)
    alu_in_diag = alu_wing.transform(np.linalg.inv(diag_mat_to_w)[:3, :].tolist())
    s_diag_bed = s_diag_bed - alu_in_diag - seq_bridge_bore_down(0.0, 140.0, -0.5, 2.8, 12.0, 4.8, 2.85)
    trims["S_diag_右侧斜撑护套"] = s_diag_bed
    mats_world["S_diag_右侧斜撑护套"] = diag_world_mat

    # 4) A0_arm: 195 mm snap-on sleeve covering 220 mm marquee arm (wy = 1110.0, wx in [-145.0, 56.0], X_global [752, 778])
    # Arm is at wx [-155, 65], wy [1100, 1120], X_global [755, 775].
    # Open on top/rear? Open on TOP (+wy) or INNER (-X) face? Open on INNER (-X, X <= 754.5) so outer + front + rear are 100% hidden!
    a0_mat_w = bed_to_w_mat_r_half()
    a0_bed = box3(-145.0, 1096.5, 57.0, 1123.5, 3.0, 25.5)  # X_global [755.5, 781.0]
    a0_bed = a0_bed - box3(-156.0, 1099.65, 66.0, 1120.35, 8.65, 22.0)  # Subtract 2020 arm + 0.35mm
    # Shift z_bed min to 0 inside print normalize; note transform handles offsets if we export raw vs normalized
    # Wait: keep z_bed starting at 0 in bed coords! Just use X_OUTER_ARM = 781.0 -> z_bed = 40.0 - x_local!
    a0_mat_w = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, 40.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)
    a0_bed = box3(-124.0, 1096.5, 48.0, 1123.5, 0.0, 25.5)  # 172 mm long x 27 mm wide x 25.5 mm tall (clears brackets both ends)
    a0_bed = a0_bed - box3(-156.0, 1099.65, 66.0, 1120.35, 5.65, 22.0)
    a0_bed = a0_bed - seq_bridge_bore_down(-45.0, 1110.0, -0.5, 2.8, 12.0, 4.8, 2.85)
    trims["A0_arm_右侧顶臂护套"] = a0_bed
    mats_world["A0_arm_右侧顶臂护套"] = w_to_world_mat(False) @ a0_mat_w

    # 5) Plug_M5: Flush Ø10.1 mm x 4.0 mm interference press-fit cap (print flat on bed, split skirt)
    plug = cyl(0.0, 0.0, 0.0, 4.0, 5.05, seg=36) - box3(-0.6, 2.0, 0.6, 6.0, 1.2, 3.0) - box3(-0.6, -6.0, 0.6, -2.0, 1.2, 3.0)
    trims["Plug_M5_螺孔封盖"] = plug
    # Arbitrary representative world transform for Plug (placed at first M5 hole for preview completeness)
    plug_w = w_to_world_mat(False) @ np.array([
        [1.0, 0.0, 0.0, 75.0],
        [0.0, 1.0, 0.0, M5_WYS[0]],
        [0.0, 0.0, -1.0, X_OUTER],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)
    mats_world["Plug_M5_螺孔封盖"] = plug_w

    return trims, mats_world


# ---------------------------------------------------------------------------
# 10. Rendering Verification Views of Actual Generated STLs + V43 Frame
# ---------------------------------------------------------------------------
def render_stl_previews(right_world_meshes: list[tuple[str, trimesh.Trimesh, tuple[int, int, int]]],
                        left_world_meshes: list[tuple[str, trimesh.Trimesh, tuple[int, int, int]]],
                        alu_tm: trimesh.Trimesh,
                        ctrl_tm: trimesh.Trimesh,
                        marquee_tm: trimesh.Trimesh,
                        r_bed_meshes: dict[str, trimesh.Trimesh],
                        f_bed_meshes: dict[str, trimesh.Trimesh]) -> None:
    """Fast pure-NumPy Z-buffered triangle rasterizer -> PPM + ImageMagick PNG (100% actual STL meshes!)."""
    import subprocess

    def rasterize(scenes_meshes: list[tuple[trimesh.Trimesh, tuple[int, int, int]]],
                  view_mat: np.ndarray,
                  w: int, h: int, pad: float = 0.07,
                  bg: tuple[int, int, int] = (20, 23, 30),
                  depth_tint: bool = False) -> np.ndarray:
        all_pts = []
        proj_list = []
        rot = view_mat[:3, :3]
        for tm, col in scenes_meshes:
            v = tm.vertices @ rot.T
            all_pts.append(v)
            proj_list.append((v, tm.faces, tm.face_normals @ rot.T, col))
        cat = np.vstack([a[:, :2] for a in all_pts])
        mn = cat.min(axis=0)
        mx = cat.max(axis=0)
        span = np.maximum(mx - mn, 1.0)
        scale_f = min((w * (1 - 2 * pad)) / span[0], (h * (1 - 2 * pad)) / span[1])
        cx, cy = (mn + mx) / 2.0
        zmin = min(float(v[:, 2].min()) for v, _, _, _ in proj_list)
        zspan = max(max(float(v[:, 2].max()) for v, _, _, _ in proj_list) - zmin, 1.0)

        img_rgb = np.full((h, w, 3), bg, dtype=np.uint8)
        zbuf = np.full((h, w), -1e18, dtype=np.float32)

        light = np.array([0.32, 0.45, 0.83], dtype=np.float32)
        light /= np.linalg.norm(light)

        for v, faces, fn, base_col in proj_list:
            sx = (v[:, 0] - cx) * scale_f + w / 2.0
            sy = h / 2.0 - (v[:, 1] - cy) * scale_f
            sz = v[:, 2]

            f0, f1, f2 = faces[:, 0], faces[:, 1], faces[:, 2]
            x0, x1, x2 = sx[f0], sx[f1], sx[f2]
            y0, y1, y2 = sy[f0], sy[f1], sy[f2]
            z0, z1, z2 = sz[f0], sz[f1], sz[f2]

            ndotl = np.abs(fn @ light)
            shade = 0.42 + 0.58 * ndotl
            if depth_tint:
                zt = np.clip(((z0 + z1 + z2) / 3.0 - zmin) / zspan, 0.0, 1.0)
                shade = 0.35 + 0.85 * zt
            cols = np.clip(np.outer(shade, np.array(base_col, dtype=np.float32)), 0, 255).astype(np.uint8)

            bx0 = np.maximum(0, np.floor(np.minimum(x0, np.minimum(x1, x2))).astype(np.int32))
            bx1 = np.minimum(w - 1, np.ceil(np.maximum(x0, np.maximum(x1, x2))).astype(np.int32))
            by0 = np.maximum(0, np.floor(np.minimum(y0, np.minimum(y1, y2))).astype(np.int32))
            by1 = np.minimum(h - 1, np.ceil(np.maximum(y0, np.maximum(y1, y2))).astype(np.int32))

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            valid = np.abs(area) > 0.05

            for i in np.nonzero(valid)[0]:
                ax0, ax1 = bx0[i], bx1[i]
                ay0, ay1 = by0[i], by1[i]
                if ax1 < ax0 or ay1 < ay0:
                    continue
                xs = np.arange(ax0, ax1 + 1, dtype=np.float32) + 0.5
                ys = np.arange(ay0, ay1 + 1, dtype=np.float32) + 0.5
                gx, gy = np.meshgrid(xs, ys)
                inv_a = 1.0 / area[i]
                w0 = ((x1[i] - gx) * (y2[i] - gy) - (y1[i] - gy) * (x2[i] - gx)) * inv_a
                w1 = ((x2[i] - gx) * (y0[i] - gy) - (y2[i] - gy) * (x0[i] - gx)) * inv_a
                w2 = 1.0 - w0 - w1
                inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
                if not np.any(inside):
                    continue
                zz = w0 * z0[i] + w1 * z1[i] + w2 * z2[i]
                sub_z = zbuf[ay0:ay1 + 1, ax0:ax1 + 1]
                mask = inside & (zz > sub_z)
                if np.any(mask):
                    sub_z[mask] = zz[mask]
                    sub_c = img_rgb[ay0:ay1 + 1, ax0:ax1 + 1]
                    sub_c[mask] = cols[i]

        return img_rgb

    def save_png_from_rgb(rgb: np.ndarray, out_png: Path, title: str) -> None:
        h, w, _ = rgb.shape
        ppm_path = out_png.with_suffix(".ppm")
        header = f"P6\n{w} {h}\n255\n".encode("ascii")
        ppm_path.write_bytes(header + rgb.tobytes())
        subprocess.run([
            "/etc/profiles/per-user/sh1marin/bin/magick",
            str(ppm_path),
            "-gravity", "NorthWest",
            "-fill", "#e8edf5",
            "-pointsize", "24",
            "-annotate", "+20+14", title,
            str(out_png),
        ], check=True)
        ppm_path.unlink(missing_ok=True)

    COL_R = (52, 56, 66)        # Graphite black shell
    COL_F = (78, 86, 102)       # Dark steel chamber
    COL_M = (28, 30, 36)        # Matte black mecha bezel
    COL_D = (238, 170, 255)     # Lit opal-white neon diffuser
    COL_TRIM = (42, 46, 54)     # Black trim
    COL_ALU = (175, 185, 198)   # Silver 2020/3030 aluminum
    COL_CTRL = (80, 95, 118)    # RED-LMS controller
    COL_MARQ = (92, 62, 130)    # R4 marquee

    def color_for(name: str) -> tuple[int, int, int]:
        if name.startswith("R"):
            return COL_R
        if name.startswith("F"):
            return COL_F
        if name.startswith("M"):
            return COL_M
        if name.startswith("D_"):
            return COL_D
        return COL_TRIM

    full_scene = (
        [(alu_tm, COL_ALU), (ctrl_tm, COL_CTRL), (marquee_tm, COL_MARQ)]
        + [(tm, color_for(n)) for n, tm, _ in right_world_meshes]
        + [(tm, color_for(n)) for n, tm, _ in left_world_meshes]
    )

    cam_front = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float64)
    cam_side_r = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], dtype=np.float64)

    im_front = rasterize(full_scene, cam_front, 1100, 1000)
    im_side = rasterize(full_scene, cam_side_r, 900, 1000)
    combo1 = np.full((1060, 2020, 3), (16, 18, 24), dtype=np.uint8)
    combo1[50:1050, 10:1110] = im_front
    combo1[50:1050, 1120:2020] = im_side
    save_png_from_rgb(
        combo1,
        PREVIEW_DIR / "01_整机正视与侧视_STL实测.png",
        "ACTUAL STL CHECK: FRONT VIEW (L+R WINGS + V43 + RED-LMS)   |   RIGHT SIDE VIEW (Player LEFT \\, P.174 Match)",
    )

    # Player-side 3/4 isometric view seeing Right Wing bezel, 7-hook, lower window & front neon fin!
    az, el = math.radians(52.0), math.radians(22.0)
    rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.sin(el), math.cos(el)], [0, -math.cos(el), math.sin(el)]])
    cam_iso = rx @ rz
    right_only_scene = (
        [(alu_tm, COL_ALU), (ctrl_tm, COL_CTRL)]
        + [(tm, color_for(n)) for n, tm, _ in right_world_meshes]
    )
    im_iso = rasterize(right_only_scene, cam_iso, 1400, 1100)
    save_png_from_rgb(
        im_iso,
        PREVIEW_DIR / "02_右翼3_4轴测_STL实测.png",
        "RIGHT WING R5 PLAYER-SIDE 3/4 ISOMETRIC (BEZEL + 7-HOOK + LOWER WINDOW + NEON FIN)",
    )

    exploded_scene = [(alu_tm, COL_ALU)]
    for n, tm, _ in right_world_meshes:
        dx = 220.0
        if n.startswith("M"):
            dx = -300.0
        elif n.startswith("D_fin"):
            dx = 220.0
        elif n.startswith("D_"):
            dx = -200.0
        elif n.startswith("F"):
            dx = -95.0
        elif n.startswith("R"):
            dx = 135.0
        t2 = tm.copy()
        t2.apply_translation([dx, 0.0, 0.0])
        exploded_scene.append((t2, color_for(n)))

    az_e, el_e = math.radians(48.0), math.radians(20.0)
    cam_exp = (
        np.array([[1, 0, 0], [0, math.sin(el_e), math.cos(el_e)], [0, -math.cos(el_e), math.sin(el_e)]])
        @ np.array([[math.cos(az_e), -math.sin(az_e), 0], [math.sin(az_e), math.cos(az_e), 0], [0, 0, 1]])
    )
    im_exp = rasterize(exploded_scene, cam_exp, 1500, 1050)
    save_png_from_rgb(
        im_exp,
        PREVIEW_DIR / "03_五层横向爆炸图_STL实测.png",
        "5-LAYER EXPLODED ASSEMBLY: M -> D -> F -> 2020 FRAME -> R -> D_fin & TRIM",
    )

    cam_top = np.eye(3, dtype=np.float64)
    bed_tiles_scene = []
    for i in range(5):
        rm = r_bed_meshes[f"R{i + 1}_右侧背壳"].copy()
        rm.apply_translation([0.0, i * 315.0, 0.0])
        bed_tiles_scene.append((rm, (130, 155, 195)))
        fm = f_bed_meshes[f"F{i + 1}_右侧灯箱"].copy()
        fm.apply_translation([330.0, i * 315.0, 0.0])
        bed_tiles_scene.append((fm, (195, 165, 130)))
    im_bed = rasterize(bed_tiles_scene, cam_top, 950, 1550, depth_tint=True)
    save_png_from_rgb(
        im_bed,
        PREVIEW_DIR / "04_背壳R1_R5内腔总览_STL实测.png",
        "PRINT-BED TOP DEPTH MAP: R1..R5 (Left, 2020 & Ribs)  |  F1..F5 (Right, 7-Hook & LED Channels)",
    )


# ---------------------------------------------------------------------------
# 11. Main Generation & 3D Interference Verification Pipeline
# ---------------------------------------------------------------------------
def main() -> None:
    assert_fastener_clearances()
    print("[1/5] Reconstructing V43 aluminum frame + brackets + controller...")
    alu_world, ctrl_world, marquee_world = load_v43_frame_solids()
    alu_wing = alu_in_wing_space(FRAME_CLEARANCE)

    print("[2/5] Building Right Wing watertight R, F, M, D, and Trim manifolds...")
    r_manis = build_r_tiles(alu_wing)
    f_manis = build_f_tiles()
    m_manis = build_m_tiles()
    d_manis = build_diffusers()
    trim_manis, trim_mats = build_trim_pieces(alu_wing, alu_world)

    part_defs: list[tuple[str, md.Manifold, np.ndarray]] = []
    for k, m in r_manis.items():
        part_defs.append((k, m, w_to_world_mat(False) @ bed_to_w_mat_r_half()))
    for k, m in f_manis.items():
        part_defs.append((k, m, w_to_world_mat(False) @ bed_to_w_mat_f_half()))
    for k, m in m_manis.items():
        part_defs.append((k, m, w_to_world_mat(False) @ bed_to_w_mat_m_half()))
    for k, m in d_manis.items():
        part_defs.append((k, m, w_to_world_mat(False) @ bed_to_w_mat_d_half()))
    for k, m in trim_manis.items():
        part_defs.append((k, m, trim_mats[k]))

    report: dict[str, dict] = {"parts": {}, "interference_mm3": {}}
    right_world_manis: list[tuple[str, md.Manifold]] = []
    right_world_tms: list[tuple[str, trimesh.Trimesh, tuple[int, int, int]]] = []
    left_world_manis: list[tuple[str, md.Manifold]] = []
    left_world_tms: list[tuple[str, trimesh.Trimesh, tuple[int, int, int]]] = []
    r_bed_tms: dict[str, trimesh.Trimesh] = {}
    f_bed_tms: dict[str, trimesh.Trimesh] = {}

    print("[3/5] Exporting Right & exact-mirrored Left STLs + checking H2C bed fit...")
    for name, mani, world_mat in part_defs:
        # World-space manifold for exact 3D interference verification BEFORE bed normalization
        mw_r = mani.transform(world_mat[:3, :].tolist())
        # Mirror across global X = 0 for Left Wing check
        mir_x = np.diag([-1.0, 1.0, 1.0, 1.0])
        mw_l = mani.transform((mir_x @ world_mat)[:3, :].tolist())

        # Convert to printable bed mesh (if D_fin, rotate to lie flat 1.6mm tall!)
        assert len(mani.decompose()) == 1, f"{name} has {len(mani.decompose())} disconnected components!"
        tm_raw = manifold_to_trimesh(mani)
        if name.startswith("D_fin"):
            # D_fin was built in wing space: X=wx [345.45..347.05] (1.6mm), Y=wy (245mm), Z=x_local (13.7mm)
            # Rotate so 1.6mm lies along Z_bed: swap X <-> Z
            v = tm_raw.vertices[:, [2, 1, 0]].copy()
            f = tm_raw.faces[:, [0, 2, 1]].copy()
            tm_raw = trimesh.Trimesh(vertices=v, faces=f, process=False)

        tm_r = normalize_bed_mesh(tm_raw.copy())
        tm_l = mirror_bed_mesh(tm_r)

        # Mirror filenames cleanly
        lname = name.replace("右侧", "左侧")
        out_r = STL_R / f"{name}.stl"
        out_l = STL_L / f"{lname}.stl"
        tm_r.export(out_r)
        tm_l.export(out_l)

        for tag, fp in [("R", out_r), ("L", out_l)]:
            chk = trimesh.load_mesh(fp)
            assert chk.is_watertight, f"{fp} not watertight!"
            assert chk.is_winding_consistent, f"{fp} bad winding!"
            assert chk.volume > 0, f"{fp} non-positive volume!"
            assert np.all(chk.extents <= BED_MAX), f"{fp} exceeds H2C bed: {chk.extents}"

        if name.startswith("R") and "背壳" in name:
            r_bed_tms[name] = tm_r
        if name.startswith("F") and "灯箱" in name:
            f_bed_tms[name] = tm_r

        # Check world collisions against V43 aluminum, controller, marquee
        v_alu = float((mw_r ^ alu_world).volume())
        v_ctrl = float((mw_r ^ ctrl_world).volume())
        v_marq = float((mw_r ^ marquee_world).volume())
        v_alu_l = float((mw_l ^ alu_world).volume())
        v_ctrl_l = float((mw_l ^ ctrl_world).volume())
        v_marq_l = float((mw_l ^ marquee_world).volume())
        assert max(v_alu, v_ctrl, v_marq, v_alu_l, v_ctrl_l, v_marq_l) < 1e-3, (
            f"COLLISION on {name}: R(alu={v_alu}, ctrl={v_ctrl}, marq={v_marq}), "
            f"L(alu={v_alu_l}, ctrl={v_ctrl_l}, marq={v_marq_l})"
        )

        report["parts"][name] = {
            "bed_size_mm": [round(float(x), 2) for x in tm_r.extents],
            "volume_cm3": round(float(tm_r.volume) / 1000.0, 2),
            "est_petg_g": round(float(tm_r.volume) / 1000.0 * 1.27, 1),
            "left_stl": str(out_l.relative_to(REPO_DIR)),
            "right_stl": str(out_r.relative_to(REPO_DIR)),
        }
        report["interference_mm3"][name] = {
            "right_vs_v43_alu": round(v_alu, 4),
            "right_vs_controller": round(v_ctrl, 4),
            "right_vs_marquee": round(v_marq, 4),
            "left_vs_v43_alu": round(v_alu_l, 4),
            "left_vs_controller": round(v_ctrl_l, 4),
            "left_vs_marquee": round(v_marq_l, 4),
        }

        if not name.startswith("Plug_M5"):
            right_world_manis.append((name, mw_r))
            left_world_manis.append((lname, mw_l))
            right_world_tms.append((name, manifold_to_trimesh(mw_r), (0, 0, 0)))
            left_world_tms.append((lname, manifold_to_trimesh(mw_l), (0, 0, 0)))

    print("[4/5] Verifying pairwise sub-assembly non-overlap across R, F, M, D layers...")
    by_name = dict(right_world_manis)
    names_check = [k for k in by_name.keys() if not k.startswith("Plug_M5")]
    max_pair = 0.0
    for i in range(len(names_check)):
        for j in range(i + 1, len(names_check)):
            a, b = names_check[i], names_check[j]
            iv = float((by_name[a] ^ by_name[b]).volume())
            max_pair = max(max_pair, iv)
            assert iv < 0.05, f"Self-collision between {a} and {b}: {iv:.3f} mm^3!"
    report["max_pairwise_overlap_mm3"] = round(max_pair, 4)

    cal_path = SCRIPT_DIR / "R5侧翼校验.json"
    cal_path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"All assertions passed! Max pairwise overlap = {max_pair:.4f} mm^3. Saved {cal_path.name}.")

    print("[5/5] Rendering actual STL verification PNGs...")
    render_stl_previews(
        right_world_tms,
        left_world_tms,
        manifold_to_trimesh(alu_world),
        manifold_to_trimesh(ctrl_world),
        manifold_to_trimesh(marquee_world),
        r_bed_tms,
        f_bed_tms,
    )
    print("Done! Previews generated in 02_wings_3dprint_R5/preview/")


if __name__ == "__main__":
    main()

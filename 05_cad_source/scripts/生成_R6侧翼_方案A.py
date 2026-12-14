"""Generate watertight H2C STLs for R6 Option-A (Symmetric Dual-Sided Glowing Clamshell Wings,
Zero F/M intermediate layers, staggered O/I seams, white center LED spine, 0.000 mm^3 V43 collision)."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import trimesh

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parents[1]
OUT_DIR = REPO_DIR / "02_wings_3dprint_R6_方案A"
STL_R = OUT_DIR / "stl" / "right"
STL_L = OUT_DIR / "stl" / "left"
STL_R.mkdir(parents=True, exist_ok=True)
STL_L.mkdir(parents=True, exist_ok=True)

# Import V43 coordinate basis & frame loader cleanly from R5 (single source of truth)
_spec = importlib.util.spec_from_file_location("r5_cad", SCRIPT_DIR / "生成_R5侧翼_H2C.py")
r5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r5)

X_INNER = 743.0        # Player-facing outer face of Inner Half (14.0 mm clear of controller)
X_MID = 765.0          # Exact split plane through 2020 centerline (X in [755, 775])
O_HALF_T = 24.5        # Room-side Outer Half thickness (allows M5x12 + Ø10 washer + boat T-nut flush plug)
I_HALF_T = 22.0        # Player-side Inner Half thickness (keeps 14.0 mm RED-LMS controller clearance)
X_OUTER = X_MID + O_HALF_T  # 789.5 mm room-facing outer face of Outer Half
HALF_T = I_HALF_T

D_THICK = 1.2          # Opal-white PETG diffuser thickness
LIP_H = 3.2            # Z-step light-trap flange height at X_MID

# Staggered brick-wall joints between Outer Half (O1..O5) and Inner Half (I1..I5)
O_SPLITS = [360.0, 600.0, 820.0, 1045.0]
I_SPLITS = [315.0, 555.0, 775.0, 1005.0]

# M5x12 + Ø10x1 washer + pre-threaded Slot-6 boat T-nut positions along 1190 spine
# Shifted wy=390 -> 420.0 so the second bolt sits 18 mm clear above 1_BRACE_TOP 120° gusset (ends at wy=402.1)
R6_M5_WYS = [160.0, 420.0, 620.0, 850.0, 1080.0]

# 100% ruler-straight centerline LED spine track along wx=236.0 (passes straight through BOTH WIN_LO & WIN_UP!)
SPINE_WX = 236.0
SPINE_WY_MIN = 316.0
SPINE_WY_MAX = 1222.0
SPINE_JOINTS = [570.0, 830.0, 1050.0]
SPINE_PATH_FZ = [
    r5.w_to_fwd_z(SPINE_WX, SPINE_WY_MIN),
    r5.w_to_fwd_z(SPINE_WX, SPINE_WY_MAX),
]

# Protruding T-profile front neon blade D_fin1..4 (protrudes 7.0 mm past wx=347.0 leading edge!)
FIN_WY_MIN = 285.0
FIN_WY_MAX = 1248.0
FIN_WX_ROOT = 339.5
FIN_WX_NECK = 343.0
FIN_WX_TIP = 354.0
FIN_WX_IN = 329.5      # Rear continuous LED/wire runway behind T-root (wx 329.5..339.3)
FIN_WX_OUT = FIN_WX_TIP
FIN_SPLITS = [525.0, 765.0, 1005.0]

# 8 pairs (= 16 total) stand-off pillar + eyelet Y positions along LED_Spine1..4 (2 pairs per segment)
# Indices 0 (rear wy=385) and 14 (rear wy=1165) in flattened pillar_pts use desktop M3x16 spine-anchor screws
EAR_WYS = [385.0, 525.0, 625.0, 745.0, 850.0, 975.0, 1070.0, 1165.0]
SPINE_ANCHOR_INDICES = {0, 14}

# 16 internal H-dovetail dogbone key seams (8 on Outer O1..O5 + 8 on Inner I1..I5)
# Enables 100% desk pre-assembly of COMPLETE rigid O & I wing halves (with diffusers) before mounting!
DOGBONE_O_SEAMS = [
    (165.0, 360.0), (298.0, 360.0),
    (165.0, 600.0), (298.0, 600.0),
    (165.0, 820.0), (298.0, 820.0),
    (150.0, 1045.0), (298.0, 1045.0),
]
DOGBONE_I_SEAMS = [
    (175.0, 315.0), (298.0, 315.0),
    (165.0, 555.0), (298.0, 555.0),
    (165.0, 775.0), (298.0, 775.0),
    (150.0, 1005.0), (298.0, 1005.0),
]
DOGBONE_SEAMS = DOGBONE_O_SEAMS

# 13 x M3x16 clamping screws between I1..I5 and O1..O5 (including top-front corner (322, 1260))
M3_IO_POINTS = [
    (95.0, 155.0), (314.0, 285.0), (314.0, 338.0),
    (115.0, 470.0), (314.0, 470.0), (314.0, 578.0),
    (115.0, 690.0), (314.0, 690.0), (314.0, 798.0),
    (115.0, 920.0), (314.0, 1025.0), (170.0, 1210.0), (322.0, 1260.0),
]

# 9 x invisible Ø3.8 / Ø4.25 mm printed alignment dowel pins (O male -> I blind sockets)
# First two relocated to (95, 225) & (115, 425) to stay >= 27 mm clear of 1_BRACE_TOP 60°/120° gusset brackets!
PIN_IO_POINTS = [
    (95.0, 225.0), (115.0, 425.0),
    (115.0, 578.0), (115.0, 798.0),
    (314.0, 880.0), (115.0, 1025.0),
    (95.0, 1080.0), (195.0, 1230.0), (314.0, 1105.0),
]


def load_angled_brackets() -> tuple[md.Manifold, Polygon]:
    """Load exact 60° (65x15mm) & 120° (60x15mm) fixed gusset brackets + M5x12 fasteners from rev_o CAD."""
    from shapely.geometry import MultiPoint

    data = json.loads((REPO_DIR / "_legacy_archive" / "cad" / "rev_o" / "final_review" / "侧装板试样" / "60与120度成对角码试装.json").read_text())
    brk_manis: list[md.Manifold] = []
    top_2d_polys: list[Polygon] = []

    for it in data:
        nm = it["name"]
        if not any(k in nm for k in ("60度", "120度", "紧固件")):
            continue
        pts = np.array(it["positions"], dtype=np.float64)
        tris = np.array(it["triangles"], dtype=np.int32)
        # JLC coords [x, y, z] -> FreeCAD global [x, -z, y - 90.0]
        pts_fc = np.column_stack([pts[:, 0], -pts[:, 2], pts[:, 1] - 90.0])
        tm = trimesh.Trimesh(vertices=pts_fc, faces=tris, process=True)
        if tm.volume < 0:
            tm.invert()
        bm = md.Manifold(md.Mesh(tm.vertices.astype(np.float32), tm.faces.astype(np.uint32)))
        brk_manis.append(bm)
        if "1_BRACE_TOP" in nm and "-1_" not in nm:
            w_pts = np.array([r5.fwd_z_to_w(float(-p[1]), float(p[2])) for p in pts_fc])
            top_2d_polys.append(MultiPoint(w_pts).convex_hull.buffer(1.8))

    return md.Manifold.compose(brk_manis), unary_union(top_2d_polys)


def assert_r6_clearances(brk_top_2d: Polygon | None = None) -> None:
    win_u = unary_union([r5.WIN_UP_W, r5.WIN_LO_W])
    diag_line = LineString([(391.77, 153.46), (80.0, 333.46)])
    for tag, pts in [("M3_IO", M3_IO_POINTS), ("PIN_IO", PIN_IO_POINTS)]:
        for x, y in pts:
            p = Point(x, y)
            assert r5.SHELL_UP_W.contains(p.buffer(5.5)), f"{tag} {(x, y)} too close to outer shell!"
            assert win_u.distance(p) >= 8.5, f"{tag} {(x, y)} too close to window ({win_u.distance(p):.1f} mm)!"
            assert diag_line.distance(p) >= 18.0 or y > 360.0, f"{tag} {(x, y)} too close to 360mm brace!"
            assert not (62.0 <= x <= 88.0), f"{tag} {(x, y)} hits 2020 spine!"
            assert x <= 326.0, f"{tag} {(x, y)} too close to front neon blade trough!"
            assert all(abs(y - s) >= 12.0 for s in O_SPLITS), f"{tag} {(x, y)} hits O seam!"
            assert all(abs(y - s) >= 12.0 for s in I_SPLITS), f"{tag} {(x, y)} hits I seam!"
            if brk_top_2d is not None:
                assert brk_top_2d.distance(p) >= 12.0, f"{tag} {(x, y)} too close to 1_BRACE_TOP 60/120 bracket!"
    for tag, pts in [("DOGBONE_O", DOGBONE_O_SEAMS), ("DOGBONE_I", DOGBONE_I_SEAMS)]:
        for x, y in pts:
            dp = dogbone_poly_2d(x, y, 0.5)
            assert r5.SHELL_UP_W.buffer(-4.2).contains(dp), f"{tag} {(x, y)} outside safe shell rim!"
            assert win_u.distance(dp) >= 14.0, f"{tag} {(x, y)} too close to window!"
            if brk_top_2d is not None:
                assert brk_top_2d.distance(dp) >= 12.0, f"{tag} {(x, y)} too close to 1_BRACE_TOP 60/120 bracket!"


def bed_to_wing_outer() -> np.ndarray:
    """R6 Outer Half print-bed (wx, wy, z_bed) -> R5 wing-space (wx, wy, x_local = X - 741.0).
    X = X_OUTER - z_bed => x_local = (X_OUTER - r5.X_ZERO) - z_bed = 48.5 - z_bed."""
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_OUTER - r5.X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def bed_to_wing_inner() -> np.ndarray:
    """R6 Inner Half print-bed (wx, wy, z_bed) -> R5 wing-space (wx, wy, x_local = X - 741.0).
    X = X_INNER + z_bed => x_local = (X_INNER - r5.X_ZERO) + z_bed = 2.0 + z_bed."""
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, X_INNER - r5.X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def dogbone_poly_2d(cx: float, cy: float, clearance: float = 0.0) -> Polygon:
    """Symmetric H-dovetail key footprint in (wx, wy) locking O1-O2B-O3B-O4 across horizontal seams."""
    p = Polygon([
        (cx - 6.4, cy - 9.0), (cx + 6.4, cy - 9.0),
        (cx + 3.6, cy - 2.2), (cx + 3.6, cy + 2.2),
        (cx + 6.4, cy + 9.0), (cx - 6.4, cy + 9.0),
        (cx - 3.6, cy + 2.2), (cx - 3.6, cy - 2.2),
    ])
    return p.buffer(clearance, join_style="mitre", mitre_limit=3.0) if clearance > 0 else p


def build_diffuser_keepers(y0: float, y1: float) -> md.Manifold:
    """Support-free 45-deg snap-in ridges along window walls (0.30mm/side flex bite + top-hook keeper)."""
    keeper_specs = [
        (r5.WIN_LO_W, [420.0, 485.0, 655.0, 692.0, 728.0, 836.0]),
        (r5.WIN_UP_W, [925.0, 955.0, 1110.0, 1180.0]),
    ]
    pieces: list[md.Manifold] = []
    for wpoly, wys in keeper_specs:
        for wy_t in wys:
            if not (y0 + 8.0 <= wy_t <= y1 - 8.0):
                continue
            xmins, xmaxs = [], []
            for dy in (-6.0, 0.0, 6.0):
                b = wpoly.intersection(LineString([(0.0, wy_t + dy), (400.0, wy_t + dy)])).bounds
                xmins.append(b[0]); xmaxs.append(b[2])
            xmin = min(xmins)
            xmax = max(xmaxs)
            prof_r = Polygon([
                (xmin - 5.20, 1.50), (xmin - 4.05, 1.50), (xmin - 2.30, 3.25),
                (xmin - 2.30, 3.60), (xmin - 5.20, 6.50),
            ])
            prof_f = Polygon([
                (xmax + 5.20, 1.50), (xmax + 5.20, 6.50), (xmax + 2.30, 3.60),
                (xmax + 2.30, 3.25), (xmax + 4.05, 1.50),
            ])
            # Extrude (u=wx, v=z_bed, w in [0..12]) -> (wx=u, wy=wy_t + 6 - w, z_bed=v) [det=+1]
            xf = [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, -1.0, wy_t + 6.0],
                [0.0, 1.0, 0.0, 0.0],
            ]
            pieces.append(r5.extrude_poly(prof_r, 0.0, 12.0).transform(xf))
            pieces.append(r5.extrude_poly(prof_f, 0.0, 12.0).transform(xf))

    # Top 7-hook keeper along fwd in [805..817], retaining D_up2 upper hook edges (Z=1105.1..1128.1)
    if y0 <= 1225.0 and y1 >= 1265.0:
        z_min_h, z_max_h = 1105.1, 1128.1
        # Profile in (u = z_fc, v = z_bed), extruded along w = fwd in [805..817]
        # Basis: wx = 0 + 0.8660254*fwd - 0.5*z_fc, wy = 0 + 0.5*fwd + 0.8660254*z_fc (plus BASE_3D shift via w_to_fwd_z)
        wx0, wy0 = r5.fwd_z_to_w(805.0, 0.0)
        # Verify: w_p(fwd, z) = (wx0, wy0) + fwd_rel*(0.8660254, 0.5) + z*(-0.5, 0.8660254)
        e_f = (math.sqrt(3.0) / 2.0, 0.5)
        e_z = (-0.5, math.sqrt(3.0) / 2.0)
        # Map (u=z, v=z_bed, w=fwd_rel in [0..12]) -> (wx = wx0 + e_z[0]*u + e_f[0]*w, wy = wy0 + e_z[1]*u + e_f[1]*w, z_bed = v)
        # det([[e_z[0], 0, e_f[0]], [e_z[1], 0, e_f[1]], [0, 1, 0]]) = -(e_z[0]*e_f[1] - e_z[1]*e_f[0]) = +1.0!
        xf_hook = [
            [e_z[0], 0.0, e_f[0], wx0],
            [e_z[1], 0.0, e_f[1], wy0],
            [0.0,    1.0, 0.0,    0.0],
        ]
        prof_hb = Polygon([
            (z_min_h - 5.20, 1.50), (z_min_h - 4.05, 1.50), (z_min_h - 2.30, 3.25),
            (z_min_h - 2.30, 3.60), (z_min_h - 5.20, 6.50),
        ])
        prof_ht = Polygon([
            (z_max_h + 5.20, 1.50), (z_max_h + 5.20, 6.50), (z_max_h + 2.30, 3.60),
            (z_max_h + 2.30, 3.25), (z_max_h + 4.05, 1.50),
        ])
        pieces.append(r5.extrude_poly(prof_hb, 0.0, 12.0).transform(xf_hook))
        pieces.append(r5.extrude_poly(prof_ht, 0.0, 12.0).transform(xf_hook))

    return md.Manifold.compose(pieces) if pieces else md.Manifold()


def get_spine_pillar_points() -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Return 8 pairs ((px_rear, wy), (px_front, wy)) = 16 solid pillar centers outside WIN_LO/WIN_UP."""
    win_u = unary_union([r5.WIN_UP_W, r5.WIN_LO_W])
    pairs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for wy in EAR_WYS:
        inter = win_u.intersection(LineString([(0.0, wy), (400.0, wy)]))
        xmin, _, xmax, _ = inter.bounds
        pairs.append(((round(xmin - 11.5, 2), wy), (round(xmax + 11.5, 2), wy)))
    return pairs


def get_led_spine_2d() -> tuple[Polygon, Polygon, Polygon, Polygon]:
    """Return (core_2d, arms_and_pads_2d, holes_2d, rails_2d) in wing (wx, wy) coords for straight LED_Spine1..4."""
    ls = LineString([(SPINE_WX, SPINE_WY_MIN), (SPINE_WX, SPINE_WY_MAX)])
    base_2d = ls.buffer(5.6, cap_style="flat", join_style="mitre", mitre_limit=3.0)

    # Carve 2.6 mm wide x 1.2 mm deep zip-tie waist notches along clear straight spans
    notch_polys = []
    for wy_n in [420.0, 490.0, 670.0, 790.0, 940.0, 1020.0, 1125.0]:
        notch_polys.append(box(SPINE_WX - 7.0, wy_n - 1.3, SPINE_WX - 4.4, wy_n + 1.3))
        notch_polys.append(box(SPINE_WX + 4.4, wy_n - 1.3, SPINE_WX + 7.0, wy_n + 1.3))
    # Local 14 mm reinforcing collars at the 3 puzzle joints (still >= 5.9 mm clear of window walls!)
    joint_pads = unary_union([box(SPINE_WX - 7.0, yj - 2.0, SPINE_WX + 7.0, yj + 9.0) for yj in SPINE_JOINTS])
    core_2d = unary_union([base_2d, joint_pads]) - unary_union(notch_polys)

    # 8 cross-arms + 16 round Ø10.4 mm eyelets with Ø4.30 mm through-holes seated onto O/I pillars
    arm_polys = []
    hole_polys = []
    for (px_r, wy), (px_f, _) in get_spine_pillar_points():
        arm_polys.append(box(px_r, wy - 2.8, px_f, wy + 2.8))
        arm_polys.append(Point(px_r, wy).buffer(5.2))
        arm_polys.append(Point(px_f, wy).buffer(5.2))
        hole_polys.append(Point(px_r, wy).buffer(2.15))
        hole_polys.append(Point(px_f, wy).buffer(2.15))
    arms_and_pads_2d = unary_union(arm_polys)
    holes_2d = unary_union(hole_polys)

    # Raised 1.1 mm wide guide lips keeping an 8.8 mm center LED track strictly inside open window air (clear of puzzle joints)
    win_air_2d = unary_union([box(0.0, 335.0, 400.0, 855.0), box(0.0, 922.0, 400.0, 1214.0)])
    joint_keepout = unary_union([box(SPINE_WX - 7.0, yj - 1.5, SPINE_WX + 7.0, yj + 9.5) for yj in SPINE_JOINTS])
    rails_2d = (
        (ls.buffer(5.50, cap_style="flat", join_style="mitre", mitre_limit=3.0) - ls.buffer(4.40, cap_style="flat", join_style="mitre", mitre_limit=3.0))
        .intersection(win_air_2d)
        - arms_and_pads_2d.buffer(2.0)
        - unary_union(notch_polys).buffer(1.0)
        - joint_keepout
    )
    return core_2d, arms_and_pads_2d, holes_2d, rails_2d


def build_shell_halves(alu_wing: md.Manifold, is_outer: bool, brk_top_2d: Polygon | None = None) -> dict[str, md.Manifold]:
    """Build O1..O5 (Outer Half, 24.5 mm) or I1..I5 (Inner Half, 22.0 mm), 100% flat PEI surface & support-free."""
    half_t = O_HALF_T if is_outer else I_HALF_T
    splits = O_SPLITS if is_outer else I_SPLITS
    dogbone_seams = DOGBONE_O_SEAMS if is_outer else DOGBONE_I_SEAMS
    bounds_y = [-10.0] + splits + [1400.0]
    mat_bed_to_w = bed_to_wing_outer() if is_outer else bed_to_wing_inner()
    mat_w_to_bed = np.linalg.inv(mat_bed_to_w)
    alu_bed = alu_wing.transform(mat_w_to_bed[:3, :].tolist())

    # Windows (cut straight through whole z_bed 0..half_t)
    win_2d = unary_union([r5.WIN_UP_W, r5.WIN_LO_W])
    # Diffuser shelf rebate (1.4 mm step on flat FDM surface: z_bed = 1.4..half_t => zero overhang!)
    reb_2d = unary_union([
        r5.WIN_UP_W.buffer(3.0, join_style="mitre", mitre_limit=3.0),
        r5.WIN_LO_W.buffer(3.0, join_style="mitre", mitre_limit=3.0),
    ])
    # Optical mixing cavity inside baffle wall (WIN + 4.4 mm, z_bed = 2.8..half_t)
    cav_2d = unary_union([
        r5.WIN_UP_W.buffer(4.4, join_style="mitre", mitre_limit=3.0),
        r5.WIN_LO_W.buffer(4.4, join_style="mitre", mitre_limit=3.0),
    ])
    # Hollow weight pockets (preserve 4.2 rim, 8.0 baffle, 2020 spine, 360 diag tunnel, 1_BRACE_TOP pocket walls, bosses)
    diag_corridor = LineString([(391.77, 153.46), (80.0, 333.46)]).buffer(16.0)
    bay_2d = Point(150.0, 195.0).buffer(16.0)
    hollow_2d = (
        r5.SHELL_UP_W.buffer(-4.2)
        - r5.WIN_UP_W.buffer(8.0, join_style="mitre", mitre_limit=3.0)
        - r5.WIN_LO_W.buffer(8.0, join_style="mitre", mitre_limit=3.0)
        - box(50.0, 0.0, 96.0, 1400.0)      # keep 2020 spine housing + M5 bosses solid
        - diag_corridor                       # keep 360 diagonal brace tunnel solid
    )
    if brk_top_2d is not None:
        hollow_2d = hollow_2d - brk_top_2d.buffer(4.0)
    pillar_pairs = get_spine_pillar_points()
    pillar_pts = [pt for pair in pillar_pairs for pt in pair]
    for px, py in M3_IO_POINTS + PIN_IO_POINTS:
        hollow_2d = hollow_2d - Point(px, py).buffer(6.2)
    for px, py in pillar_pts:
        hollow_2d = hollow_2d - Point(px, py).buffer(5.5)
    for cx, cy in dogbone_seams:
        hollow_2d = hollow_2d - box(cx - 10.5, cy - 13.0, cx + 10.5, cy + 13.0)

    # Keep solid front blade housing cheek along wx >= 329.5 (hollow stops before 329.5)
    hollow_2d = hollow_2d - box(328.5, 0.0, 400.0, 1400.0)

    # Outer rim light-trap Z-step lip (stops at wx <= 329.0 & clears 360mm diagonal brace cleanly!)
    lip_2d = (r5.SHELL_UP_W.buffer(-0.3) - r5.SHELL_UP_W.buffer(-3.5)).intersection(box(58.0, 99.0, 329.0, 1300.0)) - diag_corridor
    rab_2d = (r5.SHELL_UP_W - r5.SHELL_UP_W.buffer(-3.85)).intersection(box(57.0, 99.0, 329.5, 1300.0)) - diag_corridor

    # Protruding T-profile front neon blade slot (snug 3.86mm T-root slip-fit) + continuous rear LED/wire runway
    fin_trough_cut = md.Manifold.compose([
        box3(339.32, FIN_WY_MIN - 0.6, 343.18, FIN_WY_MAX + 0.6, half_t - 7.15, 9.0),  # 14.3 mm X pocket for 13.6 mm T-root
        box3(343.0, FIN_WY_MIN - 0.6, 356.0, FIN_WY_MAX + 0.6, half_t - 4.10, 9.0),    # 8.2 mm neck exit trapping T-root
        box3(329.5, FIN_WY_MIN - 0.6, 339.3, FIN_WY_MAX + 0.6, half_t - 4.6, 9.0),     # 9.2 mm rear LED/wire runway
    ])
    # 8 wide internal light-bounce windows piercing straight from WIN_LO/WIN_UP to D_fin T-root (keeping >=6 mm wall around dogbones!)
    bounce_spans = [
        (374.0, 458.0), (482.0, 540.0), (614.0, 678.0), (702.0, 760.0),
        (834.0, 868.0), (892.0, 990.0), (1060.0, 1093.0), (1117.0, 1225.0),
    ]
    pillar_keepout = md.Manifold.compose([cyl(px, py, -1.0, half_t + 10.0, 6.0) for px, py in pillar_pts])
    bounce_cuts = md.Manifold.compose([
        box3(245.0, ya, 339.3, yb, half_t - 14.5, 16.0)
        for ya, yb in bounce_spans
    ]) - pillar_keepout

    # Marquee arm bracket clearance slot at wy in [1072, 1148], wx <= 68
    arm_slot_bed = box3(55.0, 1072.0, 68.0, 1148.0, -0.5, half_t + 4.5)
    # Recessed clearance pocket for real 1_BRACE_TOP 60° (65x15mm) & 120° (60x15mm) gusset brackets + M5x12 heads
    brk_top_cut = extrude_poly(brk_top_2d, half_t - 8.5, 10.0) if brk_top_2d is not None else md.Manifold()

    # Full-length internal wiring duct on O (open troughs on desk except short 10.2mm-tall bridge over 360mm brace!)
    # Front LED wire duct detours around M3[2] (314, 285) by >= 12.0 mm!
    duct_main_2d = LineString([(SPINE_WX, SPINE_WY_MIN), (215.0, 260.0), (150.0, 195.0)]).buffer(9.8)
    duct_front_2d = LineString([(333.0, 298.0), (328.0, 265.0), (288.0, 248.0), (215.0, 260.0)]).buffer(4.8)
    if is_outer:
        duct_cuts = (
            extrude_poly(duct_main_2d, 3.8, 10.2)
            + extrude_poly(duct_main_2d - diag_corridor.buffer(1.0), 13.5, half_t - 12.0)
            + extrude_poly(duct_front_2d, 14.0, half_t + 1.0)
            + extrude_poly(bay_2d, 5.0, half_t + 1.0)
        )
    else:
        duct_cuts = extrude_poly(bay_2d, 5.0, half_t + 1.0)
    # Bottom-rear centered 19x18 mm JST cable exit port out underside Z=257 ahead of 1190 post
    wire_exit = extrude_poly(LineString([(150.0, 195.0), (132.0, 128.0)]).buffer(9.5), half_t - 9.0, 10.5)

    # Straight waist wire & spine continuity tunnel across bridge between WIN_LO & WIN_UP at wx=236.0
    waist_pass = box3(SPINE_WX - 8.5, 855.0, SPINE_WX + 8.5, 922.0, half_t - 14.0, 15.0)

    # Blind H-dovetail key sockets on BOTH O (8 seams -> 7.0 mm outer PEI skin) & I (8 seams -> 4.5 mm outer PEI skin)
    # 0.09 mm snug thumb press-fit on >= 5.8 mm solid pocket walls
    dogbone_cuts = extrude_poly(
        unary_union([dogbone_poly_2d(cx, cy, 0.09) for cx, cy in dogbone_seams]),
        half_t - 17.5, 18.5,
    )

    # 8 cross-arm saddle slots + 16 pillar top shoulder seats (z_bed = half_t - 1.45 .. half_t + 1.55)
    arm_channel_2d = unary_union([
        item
        for (px_r, wy), (px_f, _) in pillar_pairs
        for item in (
            box(px_r, wy - 3.25, px_f, wy + 3.25),
            Point(px_r, wy).buffer(5.65),
            Point(px_f, wy).buffer(5.65),
        )
    ])
    spine_tab_cuts = extrude_poly(arm_channel_2d, half_t - 1.45, 3.0)

    # M5x12 + Ø10x1 washer + Slot-6 boat T-nut counterbores on O (z_step=8.10 -> 6.15 mm clamping flange -> 4.85 mm protrusion into 2020!)
    m5_cuts = md.Manifold.compose([
        r5.seq_bridge_bore_down(75.0, wy, -0.5, 8.10, 16.5, r_big=5.30, r_small=2.85)
        for wy in R6_M5_WYS
    ]) if is_outer else md.Manifold()

    tiles: dict[str, md.Manifold] = {}
    prefix = "O" if is_outer else "I"
    side_cn = "右侧外半壳" if is_outer else "右侧内半壳"

    for idx in range(5):
        y0, y1 = bounds_y[idx], bounds_y[idx + 1]
        slab_2d = r5.SHELL_UP_W.intersection(box(0.0, y0, 400.0, y1))
        tile = extrude_poly(slab_2d, 0.0, half_t)

        # Light-trap perimeter lip (O raises up; I carves receiving rabbet)
        if is_outer:
            l_slab = lip_2d.intersection(box(0.0, y0 + 2.0, 400.0, y1 - 2.0))
            if not l_slab.is_empty:
                tile = tile + extrude_poly(l_slab, half_t, LIP_H)
        else:
            r_slab = rab_2d.intersection(box(0.0, y0 - 0.5, 400.0, y1 + 0.5))
            if not r_slab.is_empty:
                tile = tile - extrude_poly(r_slab, half_t - LIP_H - 0.35, LIP_H + 1.0)

        # Windows, 1.4 mm shallow diffuser seat, optical cavity, hollow weight pockets
        for poly_2d, z0, h_c in [
            (win_2d, -0.5, half_t + 1.5),
            (reb_2d, 1.4, half_t),
            (cav_2d, 2.8, half_t),
        ]:
            sub = poly_2d.intersection(box(0.0, y0 - 1.0, 400.0, y1 + 1.0))
            if not sub.is_empty:
                tile = tile - extrude_poly(sub, z0, h_c)

        h_slab = hollow_2d.intersection(box(0.0, y0 + 4.0, 400.0, y1 - 4.0))
        if not h_slab.is_empty:
            tile = tile - extrude_poly(h_slab, 2.4, half_t)

        # Glue-free 45-deg snap-in diffuser keepers along straight baffle walls
        tile = tile + build_diffuser_keepers(y0, y1)

        # M3x16 direct-thread bosses (on O) or deep 13.5 mm M3x16 clearance counterbores (on I -> 7.75 mm thread grip!)
        for px, py in M3_IO_POINTS:
            if y0 <= py <= y1:
                if is_outer:
                    tile = tile - cyl(px, py, half_t - 14.0, 15.0, 1.40)   # Ø2.80 direct-thread pilot
                else:
                    tile = tile - r5.seq_bridge_bore_down(px, py, -0.5, 13.5, half_t + 1.0, r_big=3.2, r_small=1.75)

        # Integrated Ø3.8 / Ø4.25 mm alignment dowel pins (O raises pins, I carves blind sockets)
        for px, py in PIN_IO_POINTS:
            if y0 <= py <= y1:
                if is_outer:
                    tile = tile + cyl(px, py, half_t - 0.2, 4.8, 1.90)   # Ø3.8 x 4.6mm pin
                else:
                    tile = tile - cyl(px, py, half_t - 5.2, 5.8, 2.125)  # Ø4.25 x 5.2mm socket

        # Final aluminum + 1_BRACE_TOP + wiring duct + dogbone + slot + front blade subtractions AFTER bosses so zero intrusion
        tile = tile - alu_bed - brk_top_cut - duct_cuts - wire_exit - waist_pass - spine_tab_cuts - fin_trough_cut - bounce_cuts - dogbone_cuts
        # 16 LED_Spine stand-off pillar pins (on O) & clamping barrel sockets (on I) AFTER spine_tab_cuts/bounce_cuts
        # Pillars 0 & 14 use M3x16 desktop spine-anchor screws on O + Ø6.8mm head clearance pockets inside I barrels
        for idx_p, (px, py) in enumerate(pillar_pts):
            if y0 + 6.0 <= py <= y1 - 6.0:
                if idx_p in SPINE_ANCHOR_INDICES:
                    if is_outer:
                        tile = tile - cyl(px, py, 8.5, 17.0, 1.40)        # Ø2.80 direct-thread pilot (leaves 8.5mm outer PEI)
                    else:
                        tile = tile - cyl(px, py, half_t - 6.0, 7.0, 3.40) # Ø6.80 clearance pocket for M3 cup/pan head
                else:
                    if is_outer:
                        tile = tile + cyl(px, py, half_t - 2.0, 6.2, 1.95)   # Ø3.90 mm pin rising 3.0 mm past spine eyelet
                    else:
                        tile = tile - cyl(px, py, half_t - 5.5, 6.3, 2.20)   # Ø4.40 mm blind socket inside clamping barrel
        if is_outer:
            tile = tile - m5_cuts
        if idx == 4:
            tile = tile - arm_slot_bed

        comps = sorted(tile.decompose(), key=lambda c: c.bounding_box()[0])
        if len(comps) == 1:
            tiles[f"{prefix}{idx + 1}_{side_cn}"] = comps[0]
        else:
            tiles[f"{prefix}{idx + 1}A_{side_cn}后段"] = comps[0]
            tiles[f"{prefix}{idx + 1}B_{side_cn}前条"] = comps[1]

    return tiles


def build_led_spines() -> tuple[dict[str, md.Manifold], dict[str, np.ndarray]]:
    """Build 4-piece White Center LED Spine with 16 round mounting eyelets, zip-tie notches, and raised guide lips."""
    core_2d, arms_and_pads_2d, holes_2d, rails_2d = get_led_spine_2d()
    web_2d = unary_union([core_2d, arms_and_pads_2d]) - holes_2d

    spines: dict[str, md.Manifold] = {}
    mats: dict[str, np.ndarray] = {}
    # World transform: in bed coords z_bed = 0..2.4 maps to X_global = X_MID - 1.2 .. X_MID + 1.2
    mat_spine_w = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, (X_MID - 1.2) - r5.X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)

    seg_defs = [
        (SPINE_WY_MIN, SPINE_JOINTS[0] - 0.15, "LED_Spine1_右侧下段中脊", None, SPINE_JOINTS[0]),
        (SPINE_JOINTS[0] + 0.15, SPINE_JOINTS[1] - 0.15, "LED_Spine2_右侧中下中脊", SPINE_JOINTS[0], SPINE_JOINTS[1]),
        (SPINE_JOINTS[1] + 0.15, SPINE_JOINTS[2] - 0.15, "LED_Spine3_右侧腰部中脊", SPINE_JOINTS[1], SPINE_JOINTS[2]),
        (SPINE_JOINTS[2] + 0.15, SPINE_WY_MAX, "LED_Spine4_右侧上钩中脊", SPINE_JOINTS[2], None),
    ]
    def dovetail_tenon(yj: float, clear: float = 0.0) -> Polygon:
        p = Polygon([
            (SPINE_WX - 1.8, yj - 0.5), (SPINE_WX + 1.8, yj - 0.5),
            (SPINE_WX + 4.4, yj + 7.5), (SPINE_WX - 4.4, yj + 7.5),
        ])
        return p.buffer(clear, join_style="mitre", mitre_limit=3.0) if clear > 0 else p

    for ya, yb, sname, prev_j, next_j in seg_defs:
        sub_web = web_2d.intersection(box(0.0, ya, 400.0, yb))
        if next_j is not None:
            sub_web = unary_union([sub_web, dovetail_tenon(next_j, 0.0)])
        if prev_j is not None:
            sub_web = sub_web - dovetail_tenon(prev_j, 0.12)
        part = r5.extrude_poly(sub_web, 0.0, 2.4)
        sub_rails = rails_2d.intersection(box(0.0, ya + 2.0, 400.0, yb - 2.0))
        if not sub_rails.is_empty:
            part = part + r5.extrude_poly(sub_rails, 2.2, 1.2)
        spines[sname] = part
        mats[sname] = r5.w_to_world_mat(False) @ mat_spine_w
    return spines, mats


def build_r6_diffusers() -> dict[str, md.Manifold]:
    """Dual-sided opal-white PETG diffusers (1.2 mm thick, WIN + 2.6 mm, 4 mm half-lap)."""
    d_up_base = r5.WIN_UP_W.buffer(2.6, join_style="mitre", mitre_limit=3.0)
    d_lo_base = r5.WIN_LO_W.buffer(2.6, join_style="mitre", mitre_limit=3.0)
    d_parts: dict[str, md.Manifold] = {}
    lap = 4.0
    d_up1 = (
        r5.extrude_poly(d_up_base.intersection(box(0, 0, 400, r5.D_UP_SPLIT)), 0.0, D_THICK)
        + r5.extrude_poly(d_up_base.intersection(box(0, r5.D_UP_SPLIT, 400, r5.D_UP_SPLIT + lap - 0.15)), 0.0, 0.55)
    )
    d_up2 = (
        r5.extrude_poly(d_up_base.intersection(box(0, r5.D_UP_SPLIT + lap, 400, 1400)), 0.0, D_THICK)
        + r5.extrude_poly(d_up_base.intersection(box(0, r5.D_UP_SPLIT + 0.15, 400, r5.D_UP_SPLIT + lap)), 0.65, 0.55)
    )
    d_parts["D_up1_右侧上窗导光板"] = d_up1
    d_parts["D_up2_右侧上窗导光板"] = d_up2

    lo_b = [0.0] + r5.D_LO_SPLITS + [1400.0]
    for i in range(3):
        y0, y1 = lo_b[i], lo_b[i + 1]
        core_y0 = y0 + (lap if i > 0 else 0.0)
        part = r5.extrude_poly(d_lo_base.intersection(box(0, core_y0, 400, y1)), 0.0, D_THICK)
        if i > 0:
            part = part + r5.extrude_poly(d_lo_base.intersection(box(0, y0 + 0.15, 400, y0 + lap)), 0.65, 0.55)
        if i < 2:
            part = part + r5.extrude_poly(d_lo_base.intersection(box(0, y1, 400, y1 + lap - 0.15)), 0.0, 0.55)
        d_parts[f"D_lo{i + 1}_右侧下窗导光板"] = part

    # Protruding T-profile front neon blade D_fin1..4 (13.6 mm T-root clamped inside O+I, 7.6->4.0 mm beveled tip protruding 7.0 mm past wx=347.0!)
    x_mid_loc = X_MID - r5.X_ZERO
    fin_sec_2d = Polygon([
        (FIN_WX_ROOT, -6.8), (FIN_WX_NECK, -6.8), (FIN_WX_NECK, -3.8), (352.2, -3.8),
        (FIN_WX_TIP, -2.0), (FIN_WX_TIP, 2.0), (352.2, 3.8), (FIN_WX_NECK, 3.8),
        (FIN_WX_NECK, 6.8), (FIN_WX_ROOT, 6.8),
    ])
    fin_b = [FIN_WY_MIN + 0.5] + FIN_SPLITS + [FIN_WY_MAX - 0.5]
    for i in range(4):
        y0, y1 = fin_b[i] + (0.2 if i > 0 else 0.0), fin_b[i + 1] - (0.2 if i < 3 else 0.0)
        # Extrude (u=wx, v=dx, w=dy in [0..y1-y0]) -> (wx=u, wy=y0+w, x_local=x_mid_loc - v) [det=+1]
        m_ext = r5.extrude_poly(fin_sec_2d, 0.0, y1 - y0)
        d_parts[f"D_fin{i + 1}_右侧前锋光刃"] = m_ext.transform([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, y0],
            [0.0, -1.0, 0.0, x_mid_loc],
        ])
    return d_parts


def build_r6_trims(alu_wing: md.Manifold, alu_world: md.Manifold) -> tuple[dict[str, md.Manifold], dict[str, np.ndarray]]:
    """Emit the 5 flush 2.2mm Plug_M5 caps + internal H-dovetail Dogbone_Key lock (16x/side for O & I)."""
    trims: dict[str, md.Manifold] = {}
    mats_world: dict[str, np.ndarray] = {}
    plug = (
        r5.cyl(0.0, 0.0, 0.0, 1.95, 5.27, seg=36)
        - r5.box3(-0.6, 2.0, 0.6, 6.0, 0.65, 1.6)
        - r5.box3(-0.6, -6.0, 0.6, -2.0, 0.65, 1.6)
    )
    trims["Plug_M5_螺孔封盖"] = plug
    mats_world["Plug_M5_螺孔封盖"] = r5.w_to_world_mat(False) @ np.array([
        [1.0, 0.0, 0.0, 75.0],
        [0.0, 1.0, 0.0, R6_M5_WYS[0]],
        [0.0, 0.0, -1.0, X_OUTER - r5.X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)

    db_base = dogbone_poly_2d(0.0, 0.0, 0.0)
    db_chamf = db_base.buffer(-0.30, join_style="mitre", mitre_limit=3.0)
    key = r5.extrude_poly(db_chamf, 0.0, 0.6) + r5.extrude_poly(db_base, 0.5, 16.0)
    trims["Dogbone_Key_外壳前条锁扣"] = key
    mats_world["Dogbone_Key_外壳前条锁扣"] = r5.w_to_world_mat(False) @ np.array([
        [1.0, 0.0, 0.0, DOGBONE_O_SEAMS[0][0]],
        [0.0, 1.0, 0.0, DOGBONE_O_SEAMS[0][1]],
        [0.0, 0.0, -1.0, (X_OUTER - 7.1) - r5.X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)
    return trims, mats_world


def extrude_poly(geom, z: float, h: float) -> md.Manifold:
    return r5.extrude_poly(geom, z, h)


def box3(x1: float, y1: float, x2: float, y2: float, z: float, h: float) -> md.Manifold:
    return r5.box3(x1, y1, x2, y2, z, h)


def cyl(x: float, y: float, z: float, h: float, r: float, seg: int = 36) -> md.Manifold:
    return r5.cyl(x, y, z, h, r, seg)


def main() -> None:
    print("[1/4] Reconstructing V43 aluminum frame + 60°/120° gusset brackets + controller...")
    alu_world, ctrl_world, marquee_world = r5.load_v43_frame_solids()
    brk_world, brk_top_2d = load_angled_brackets()
    alu_world = alu_world + brk_world
    assert_r6_clearances(brk_top_2d)
    alu_wing = r5.alu_in_wing_space(r5.FRAME_CLEARANCE)

    print("[2/4] Building R6 Option-A Outer (O1..O5), Inner (I1..I5), White LED Spine, Diffusers & Trims...")
    o_manis = build_shell_halves(alu_wing, is_outer=True, brk_top_2d=brk_top_2d)
    i_manis = build_shell_halves(alu_wing, is_outer=False, brk_top_2d=brk_top_2d)
    spine_manis, spine_mats = build_led_spines()
    d_manis = build_r6_diffusers()
    trim_manis, trim_mats = build_r6_trims(alu_wing, alu_world)

    part_defs: list[tuple[str, md.Manifold, np.ndarray]] = []
    for k, m in o_manis.items():
        part_defs.append((k, m, r5.w_to_world_mat(False) @ bed_to_wing_outer()))
    for k, m in i_manis.items():
        part_defs.append((k, m, r5.w_to_world_mat(False) @ bed_to_wing_inner()))
    for k, m in spine_manis.items():
        part_defs.append((k, m, spine_mats[k]))
    # Dual-sided diffusers: register Outer (X = 789.5 - 2.7 = 786.8..788.0) & Inner (X = 743 + 1.5 = 744.5..745.7)
    d_out_mat = r5.w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, (X_OUTER - 1.5) - r5.X_ZERO], [0, 0, 0, 1]
    ], dtype=np.float64)
    d_in_mat = r5.w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, (X_INNER + 1.5) - r5.X_ZERO], [0, 0, 0, 1]
    ], dtype=np.float64)
    for k, m in d_manis.items():
        if k.startswith("D_fin"):
            part_defs.append((k, m, r5.w_to_world_mat(False) @ r5.bed_to_w_mat_d_half()))
        else:
            part_defs.append((k, m, d_out_mat))
    for k, m in trim_manis.items():
        part_defs.append((k, m, trim_mats[k]))

    for d_clean in (STL_R, STL_L):
        for old_f in d_clean.glob("*.stl"):
            old_f.unlink()

    report: dict[str, dict] = {"parts": {}, "interference_mm3": {}}
    world_check: list[tuple[str, md.Manifold]] = []

    print("[3/4] Exporting Right & exact-mirrored Left STLs + checking V43 + 60°/120° bracket collisions...")
    for name, mani, world_mat in part_defs:
        mw_r = mani.transform(world_mat[:3, :].tolist())
        mir_x = np.diag([-1.0, 1.0, 1.0, 1.0])
        mw_l = mani.transform((mir_x @ world_mat)[:3, :].tolist())

        assert len(mani.decompose()) == 1, f"{name} has {len(mani.decompose())} disconnected components!"
        tm_raw = r5.manifold_to_trimesh(mani)
        if name.startswith("D_fin"):
            v = tm_raw.vertices[:, [2, 1, 0]].copy()
            f = tm_raw.faces[:, [0, 2, 1]].copy()
            tm_raw = trimesh.Trimesh(vertices=v, faces=f, process=False)
        tm_r = r5.normalize_bed_mesh(tm_raw.copy())
        tm_l = r5.mirror_bed_mesh(tm_r)

        lname = name.replace("右侧", "左侧")
        out_r = STL_R / f"{name}.stl"
        out_l = STL_L / f"{lname}.stl"
        tm_r.export(out_r)
        tm_l.export(out_l)

        for fp in (out_r, out_l):
            chk = trimesh.load_mesh(fp)
            assert chk.is_watertight, f"{fp} not watertight!"
            assert chk.is_winding_consistent, f"{fp} bad winding!"
            assert chk.volume > 0, f"{fp} non-positive volume!"
            assert np.all(chk.extents <= r5.BED_MAX), f"{fp} exceeds H2C bed: {chk.extents}"

        v_alu = float((mw_r ^ alu_world).volume())
        v_ctrl = float((mw_r ^ ctrl_world).volume())
        v_marq = float((mw_r ^ marquee_world).volume())
        v_alu_l = float((mw_l ^ alu_world).volume())
        v_ctrl_l = float((mw_l ^ ctrl_world).volume())
        v_marq_l = float((mw_l ^ marquee_world).volume())
        assert max(v_alu, v_ctrl, v_marq, v_alu_l, v_ctrl_l, v_marq_l) < 1e-3, (
            f"COLLISION on {name}: R(alu={v_alu}, ctrl={v_ctrl}, marq={v_marq}), L(alu={v_alu_l})"
        )

        qty = 2 if (name.startswith("D_") and not name.startswith("D_fin")) else (5 if name.startswith("Plug_") else (16 if name.startswith("Dogbone_") else 1))
        report["parts"][name] = {
            "bed_size_mm": [round(float(x), 2) for x in tm_r.extents],
            "volume_cm3": round(float(tm_r.volume) / 1000.0, 2),
            "qty_per_side": qty,
            "right_stl": str(out_r.relative_to(REPO_DIR)),
            "left_stl": str(out_l.relative_to(REPO_DIR)),
        }
        report["interference_mm3"][name] = {
            "right_vs_v43_alu": round(v_alu, 4),
            "right_vs_controller": round(v_ctrl, 4),
            "right_vs_marquee": round(v_marq, 4),
        }

        if not name.startswith("Plug_M5"):
            if name.startswith("Dogbone_"):
                for db_i, (db_x, db_y) in enumerate(DOGBONE_O_SEAMS):
                    dmat = r5.w_to_world_mat(False) @ np.array([
                        [1.0, 0.0, 0.0, db_x],
                        [0.0, 1.0, 0.0, db_y],
                        [0.0, 0.0, -1.0, (X_OUTER - 7.1) - r5.X_ZERO],
                        [0.0, 0.0, 0.0, 1.0],
                    ], dtype=np.float64)
                    world_check.append((f"Dogbone_Key_O_{db_i + 1}", mani.transform(dmat[:3, :].tolist())))
                for db_i, (db_x, db_y) in enumerate(DOGBONE_I_SEAMS):
                    dmat = r5.w_to_world_mat(False) @ np.array([
                        [1.0, 0.0, 0.0, db_x],
                        [0.0, 1.0, 0.0, db_y],
                        [0.0, 0.0, 1.0, (X_INNER + 4.6) - r5.X_ZERO],
                        [0.0, 0.0, 0.0, 1.0],
                    ], dtype=np.float64)
                    world_check.append((f"Dogbone_Key_I_{db_i + 1}", mani.transform(dmat[:3, :].tolist())))
            elif name.startswith("D_") and not name.startswith("D_fin"):
                world_check.append((f"{name}_OUT", mw_r))
                world_check.append((f"{name}_IN", mani.transform(d_in_mat[:3, :].tolist())))
            else:
                world_check.append((name, mw_r))

    print("[4/4] Verifying pairwise sub-assembly non-overlap across O, I, D_out, D_in, LED_Spine & Trim...")
    max_pair = 0.0
    for i in range(len(world_check)):
        for j in range(i + 1, len(world_check)):
            a, ma = world_check[i]
            b, mb = world_check[j]
            iv = float((ma ^ mb).volume())
            max_pair = max(max_pair, iv)
            assert iv < 0.05, f"Self-collision between {a} and {b}: {iv:.3f} mm^3!"
    report["max_pairwise_overlap_mm3"] = round(max_pair, 4)

    cal_path = SCRIPT_DIR / "R6侧翼校验.json"
    cal_path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"All R6 assertions passed! Max pairwise overlap = {max_pair:.4f} mm^3. Saved {cal_path.name}.")


if __name__ == "__main__":
    main()

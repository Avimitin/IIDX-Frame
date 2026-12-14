"""Pure OpenCASCADE B-Rep refactor of R6 Option-A dual-sided IIDX wings using build123d.

Produces exact analytic B-Rep solids (.step) for all 29 Right & Left parts plus a full
named Right-wing assembly STEP, without modifying production STL/.3mf deliverables in
02_wings_3dprint_R6_方案A/. Compares runtime, validity, volume parity, and V43 frame +
60/120-deg bracket clearances against the manifold3d baseline (R6侧翼校验.json).
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any

import build123d as bd
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf
from scipy.spatial import ConvexHull

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parents[1]
OUT_DIR = REPO_DIR / "02_wings_3dprint_R6_build123d"
STEP_R = OUT_DIR / "step" / "right"
STEP_L = OUT_DIR / "step" / "left"

# Fallback convex hull for 1_BRACE_TOP 60°/120° gusset bracket in wing-plane coords (used when
# gitignored _legacy_archive/ mesh archive is absent).
BRACE_TOP_HULL_FALLBACK_W: list[tuple[float, float]] = [
    (138.292, 281.333), (141.2919, 286.5291), (139.9612, 317.3199),
    (90.9997, 402.1237), (84.9998, 402.1238), (80.0002, 384.6234),
    (79.9998, 384.5261), (79.9995, 384.0387), (79.9996, 263.4245),
    (79.9996, 262.4904), (79.9998, 261.584), (80.0001, 261.5357),
    (85.0002, 254.0291), (91.0001, 254.029),
]
INCLUDE_LEFT_WING: bool = os.environ.get("OFFSHAPE_INCLUDE_LEFT", "0") == "1"

# ---------------------------------------------------------------------------
# 1. Exact V43 Frame Coordinate Basis & R6 Option-A Parameters
# ---------------------------------------------------------------------------
BASE_3D = np.array([778.0, 53.12690528383291, 199.981500799502], dtype=np.float64)
AXIS_WY = np.array([0.0, -0.5, math.sqrt(3.0) / 2.0], dtype=np.float64)
U_WX = np.array([0.0, -math.sqrt(3.0) / 2.0, -0.5], dtype=np.float64)

X_ZERO = 741.0
X_INNER = 743.0
X_MID = 765.0
O_HALF_T = 24.5
I_HALF_T = 22.0
X_OUTER = X_MID + O_HALF_T

D_THICK = 1.2
LIP_H = 3.2
FRAME_CLEARANCE = 0.35
BED_MAX = np.array([295.0, 310.0, 315.0])

O_SPLITS = [360.0, 600.0, 820.0, 1045.0]
I_SPLITS = [315.0, 555.0, 775.0, 1005.0]
D_UP_SPLIT = 1070.0
D_LO_SPLITS = [510.0, 710.0]
R6_M5_WYS = [160.0, 420.0, 620.0, 850.0, 1080.0]

SPINE_WX = 236.0
SPINE_WY_MIN = 316.0
SPINE_WY_MAX = 1222.0
SPINE_JOINTS = [570.0, 830.0, 1050.0]

FIN_WY_MIN = 285.0
FIN_WY_MAX = 1248.0
FIN_WX_ROOT = 339.5
FIN_WX_NECK = 343.0
FIN_WX_TIP = 354.0
FIN_SPLITS = [525.0, 765.0, 1005.0]

EAR_WYS = [385.0, 525.0, 625.0, 745.0, 850.0, 975.0, 1070.0, 1165.0]
SPINE_ANCHOR_INDICES = {0, 14}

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
M3_IO_POINTS = [
    (95.0, 155.0), (314.0, 285.0), (314.0, 338.0),
    (115.0, 470.0), (314.0, 470.0), (314.0, 578.0),
    (115.0, 690.0), (314.0, 690.0), (314.0, 798.0),
    (115.0, 920.0), (314.0, 1025.0), (170.0, 1210.0), (322.0, 1260.0),
]
PIN_IO_POINTS = [
    (95.0, 225.0), (115.0, 425.0),
    (115.0, 578.0), (115.0, 798.0),
    (314.0, 880.0), (115.0, 1025.0),
    (95.0, 1080.0), (195.0, 1230.0), (314.0, 1105.0),
]


def fwd_z_to_w(fwd: float, z: float) -> tuple[float, float]:
    dy = -fwd - BASE_3D[1]
    dz = z - BASE_3D[2]
    return (
        float(dy * U_WX[1] + dz * U_WX[2]),
        float(dy * AXIS_WY[1] + dz * AXIS_WY[2]),
    )


def wy_at_wx_z(wx: float, z: float) -> float:
    return (z - BASE_3D[2] - U_WX[2] * wx) / AXIS_WY[2]


def w_to_world_mat(mirror_left: bool = False) -> np.ndarray:
    sx = -1.0 if mirror_left else 1.0
    m = np.eye(4, dtype=np.float64)
    m[0, :3] = [0.0, 0.0, sx]
    m[0, 3] = sx * X_ZERO
    m[1, :3] = [U_WX[1], AXIS_WY[1], 0.0]
    m[1, 3] = BASE_3D[1]
    m[2, :3] = [U_WX[2], AXIS_WY[2], 0.0]
    m[2, 3] = BASE_3D[2]
    return m


def bed_to_wing_outer() -> np.ndarray:
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, X_OUTER - X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def bed_to_wing_inner() -> np.ndarray:
    return np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, X_INNER - X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


# ---------------------------------------------------------------------------
# 2. Native build123d Analytic B-Rep Primitives & Transform Helpers
# ---------------------------------------------------------------------------
def b_box(x1: float, y1: float, x2: float, y2: float, z: float, h: float) -> bd.Solid:
    return bd.Pos((x1 + x2) / 2.0, (y1 + y2) / 2.0, z) * bd.Box(
        x2 - x1, y2 - y1, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )


def b_cyl(x: float, y: float, z: float, h: float, r: float) -> bd.Solid:
    return bd.Pos(x, y, z) * bd.Cylinder(
        r, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )


def b_rect(x1: float, y1: float, x2: float, y2: float) -> bd.Face:
    return bd.Pos((x1 + x2) / 2.0, (y1 + y2) / 2.0) * bd.Rectangle(x2 - x1, y2 - y1)


def b_poly_face(pts: list[tuple[float, float]]) -> bd.Face:
    return bd.make_face(bd.Wire.make_polygon(pts, close=True))


def b_slot_face(pts: list[tuple[float, float]], radius: float) -> bd.Face:
    """True analytic circular-arc slot around an open polyline."""
    w = bd.Wire.make_polygon(pts, close=False)
    return bd.make_face(bd.offset(w, amount=radius, kind=bd.Kind.ARC).edges())


def b_offset_mitre(face: bd.Face | bd.Shape, amount: float) -> bd.Shape:
    return bd.offset(face, amount=amount, kind=bd.Kind.INTERSECTION)


def b_faces_union(items: list[bd.Shape]) -> bd.Shape | None:
    valid = [x for x in items if x is not None and x.area > 1e-6]
    if not valid:
        return None
    acc = valid[0]
    for nxt in valid[1:]:
        acc = acc + nxt
    return acc


def b_cut_2d(base: bd.Shape | None, cutters: list[bd.Shape]) -> bd.Shape | None:
    if base is None or base.area < 1e-6:
        return None
    acc = base
    c_valid = [c for c in cutters if c is not None and c.area > 1e-6]
    if not c_valid:
        return acc
    res = acc - c_valid
    if res is None or res.area < 1e-6:
        return None
    return res


def b_intersect_2d(a: bd.Shape | None, b: bd.Shape | None) -> bd.Shape | None:
    if a is None or b is None or a.area < 1e-6 or b.area < 1e-6:
        return None
    abb, bbb = a.bounding_box(), b.bounding_box()
    if abb.max.X <= bbb.min.X or bbb.max.X <= abb.min.X or abb.max.Y <= bbb.min.Y or bbb.max.Y <= abb.min.Y:
        return None
    res = a & b
    if res is None or res.area < 1e-6:
        return None
    return res


def b_extrude(shape_2d: bd.Shape | None, z: float, h: float) -> bd.Shape | None:
    if shape_2d is None or shape_2d.area < 1e-6:
        return None
    sols = [bd.Pos(0.0, 0.0, z) * bd.extrude(f, amount=h) for f in shape_2d.faces() if f.area > 1e-6]
    if not sols:
        return None
    if len(sols) == 1:
        return sols[0]
    return sols[0] + sols[1:]


def b_fuse_all(items: list[bd.Shape | None]) -> bd.Shape | None:
    sols = []
    for it in items:
        if it is not None:
            sols.extend([s for s in it.solids() if s.volume > 1e-6])
    if not sols:
        return None
    if len(sols) == 1:
        return sols[0]
    return sols[0] + sols[1:]


def b_cut_3d(base: bd.Shape, cutters: list[bd.Shape | None]) -> bd.Shape:
    abb = base.bounding_box()
    active = []
    for c in cutters:
        if c is None:
            continue
        cbb = c.bounding_box()
        if (abb.max.X > cbb.min.X and cbb.max.X > abb.min.X and
                abb.max.Y > cbb.min.Y and cbb.max.Y > abb.min.Y and
                abb.max.Z > cbb.min.Z and cbb.max.Z > abb.min.Z):
            active.append(c)
    if not active:
        return base
    return base - active


def apply_mat4(shape: bd.Shape, mat4: np.ndarray) -> bd.Shape:
    """Apply arbitrary 4x4 affine matrix (including reflections det < 0) to a B-Rep solid."""
    M = np.asarray(mat4, dtype=np.float64).copy()
    s = shape
    if np.linalg.det(M[:3, :3]) < 0:
        s = bd.mirror(s, bd.Plane.XY)
        M[:, 2] *= -1.0
    trsf = gp_Trsf()
    trsf.SetValues(
        float(M[0, 0]), float(M[0, 1]), float(M[0, 2]), float(M[0, 3]),
        float(M[1, 0]), float(M[1, 1]), float(M[1, 2]), float(M[1, 3]),
        float(M[2, 0]), float(M[2, 1]), float(M[2, 2]), float(M[2, 3]),
    )
    res = BRepBuilderAPI_Transform(s.wrapped, trsf, True).Shape()
    sols = bd.Shape(res).solids()
    return sols[0] if len(sols) == 1 else bd.Compound(res)


def inter_vol(a: bd.Shape, b: bd.Shape) -> float:
    abb, bbb = a.bounding_box(), b.bounding_box()
    if (abb.max.X <= bbb.min.X or bbb.max.X <= abb.min.X or
            abb.max.Y <= bbb.min.Y or bbb.max.Y <= abb.min.Y or
            abb.max.Z <= bbb.min.Z or bbb.max.Z <= abb.min.Z):
        return 0.0
    res = a & b
    if res is None:
        return 0.0
    return float(sum(s.volume for s in res.solids()))


def seq_bridge_bore_down(x: float, y: float, z0: float, z_step: float, z_top: float,
                         r_big: float, r_small: float) -> bd.Shape:
    m = b_cyl(x, y, z0, z_step - z0, r_big)
    half_len = r_big * 0.92
    slot = b_box(x - half_len, y - r_small, x + half_len, y + r_small, z_step - 0.02, 0.29)
    stem = b_cyl(x, y, z_step + 0.25, z_top - (z_step + 0.25), r_small)
    return m + slot + stem


# Official P.174 wing & window B-Rep faces in (wx, wy) coords
SHELL_UP_F = b_poly_face([
    (58.0, wy_at_wx_z(58.0, 257.0)),
    (58.0, wy_at_wx_z(58.0, 1179.0)),
    fwd_z_to_w(850.4, 1179.0),
    fwd_z_to_w(883.5, 1128.1),
    fwd_z_to_w(380.5, 257.0),
])
WIN_UP_F = b_poly_face([fwd_z_to_w(f, z) for f, z in [
    (778.7, 1151.0), (726.6, 1151.0), (568.7, 877.2), (568.7, 860.6),
    (615.8, 860.6), (761.1, 1112.8), (779.3, 1120.4), (790.9, 1105.1),
    (835.9, 1105.1), (841.7, 1120.4), (835.4, 1128.1), (794.5, 1128.1),
]])
WIN_LO_F = b_poly_face([fwd_z_to_w(f, z) for f, z in [
    (613.4, 839.0), (570.4, 839.0), (303.0, 375.4), (303.0, 333.4),
    (334.0, 333.4), (613.4, 812.2),
]])


# ---------------------------------------------------------------------------
# 3. Frame Reconstruction, Keepouts & Mesh-Bridge for Imported Gusset Brackets
# ---------------------------------------------------------------------------
def load_v43_brep_context() -> tuple[dict[str, bd.Shape], list[bd.Shape], bd.Shape, bd.Shape, bd.Face]:
    """Load V43 aluminum extrusion keepouts and 1_BRACE_TOP B-Rep clearance using pure B-Rep deps."""
    v43 = json.loads((REPO_DIR / "01_frame" / "reference" / "完整稿_V43.json").read_text())
    alu_world_dict: dict[str, bd.Shape] = {}
    alu_wing_list: list[bd.Shape] = []

    def pt_fc(p: dict[str, float]) -> np.ndarray:
        return np.array([p["x"], -p["z"], p["y"] - 90.0], dtype=np.float64)

    def to_wing(p: dict[str, float]) -> np.ndarray:
        pf = pt_fc(p)
        wx, wy = fwd_z_to_w(float(-pf[1]), float(pf[2]))
        return np.array([wx, wy, pf[0] - X_ZERO], dtype=np.float64)

    def oriented_bar(sp: np.ndarray, ep: np.ndarray, half_w: float, ext_end: float = 0.0) -> bd.Shape:
        vec = ep - sp
        length = float(np.linalg.norm(vec))
        u = vec / length
        ref = np.array([1.0, 0.0, 0.0]) if abs(u[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        if ext_end > 0:
            ref = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        v1 = np.cross(u, ref)
        v1 /= np.linalg.norm(v1)
        v2 = np.cross(u, v1)
        b = b_box(-half_w, -half_w, half_w, half_w, -ext_end, length + 2 * ext_end)
        mat = np.eye(4)
        mat[:3, 0] = v1
        mat[:3, 1] = v2
        mat[:3, 2] = u
        mat[:3, 3] = sp
        return apply_mat4(b, mat)

    for idx, e in enumerate(v43["entities"]):
        name = e.get("name", f"entity_{idx + 1}")
        if e.get("type") == "Profile":
            sp, ep = pt_fc(e["sp"]), pt_fc(e["ep"])
            hw = 15.0 if "3030" in e.get("model", "") else 10.0
            bar = oriented_bar(sp, ep, hw)
            kname = f"V43_型材_{idx + 1:02d}_{name}"
            bar.label = kname
            alu_world_dict[kname] = bar
            if any(k in name for k in ["右-翼后缘梁", "右-翼斜撑", "右-顶牌支臂", "右-侧翼底梁"]):
                alu_wing_list.append(oriented_bar(to_wing(e["sp"]), to_wing(e["ep"]), 10.0 + FRAME_CLEARANCE, FRAME_CLEARANCE))
        elif e.get("type") == "SlotSlotConnector":
            p = pt_fc(e["position"])
            sz = 28.0 if "3030" in e.get("model", "") else 20.0
            conn = b_box(p[0] - sz / 2, p[1] - sz / 2, p[0] + sz / 2, p[1] + sz / 2, p[2] - sz / 2, sz)
            kname = f"V43_连接件_{idx + 1:02d}_{name}"
            conn.label = kname
            alu_world_dict[kname] = conn
            if "1_顶牌支臂接翼" in name:
                c = to_wing(e["position"])
                alu_wing_list.append(b_box(c[0] - 11.5, c[1] - 11.5, c[0] + 1.0, c[1] + 11.5, 14.0 - FRAME_CLEARANCE, 20.0 + 2 * FRAME_CLEARANCE))

    ctrl_box = b_box(-729.0, -441.5, 729.0, -78.5, 147.0, 110.0)
    ctrl_box.label = "V43_手台避让体_Controller"
    marq_box = b_box(-690.0, -720.0, 690.0, -320.0, 1080.0, 340.0)
    marq_box.label = "V43_R4顶牌避让体_Marquee"

    brk_json = REPO_DIR / "_legacy_archive" / "cad" / "rev_o" / "final_review" / "侧装板试样" / "60与120度成对角码试装.json"
    if brk_json.is_file():
        brk_data = json.loads(brk_json.read_text())
        top_w_pts: list[tuple[float, float]] = []
        for it in brk_data:
            nm = it["name"]
            if not any(k in nm for k in ("60度", "120度", "紧固件")):
                continue
            if "1_BRACE_TOP" in nm and "-1_" not in nm:
                pts = np.array(it["positions"], dtype=np.float64)
                pts_fc = np.column_stack([pts[:, 0], -pts[:, 2], pts[:, 1] - 90.0])
                for p in pts_fc:
                    top_w_pts.append(fwd_z_to_w(float(-p[1]), float(p[2])))
        pts_arr = np.array(top_w_pts)
        hull = ConvexHull(pts_arr)
        hull_pts = [tuple(pts_arr[i]) for i in hull.vertices]
    else:
        hull_pts = BRACE_TOP_HULL_FALLBACK_W

    hull_face = b_poly_face(hull_pts)
    brk_top_face = bd.make_face(bd.offset(hull_face, amount=1.8, kind=bd.Kind.ARC).edges())
    return alu_world_dict, alu_wing_list, ctrl_box, marq_box, brk_top_face


def _load_brackets_manifold() -> Any:
    """Lazy mesh loader for 60/120-deg bracket STL regression comparison in `main()`."""
    import manifold3d as md
    import trimesh

    brk_data = json.loads((REPO_DIR / "_legacy_archive" / "cad" / "rev_o" / "final_review" / "侧装板试样" / "60与120度成对角码试装.json").read_text())
    brk_manis: list[Any] = []
    for it in brk_data:
        nm = it["name"]
        if not any(k in nm for k in ("60度", "120度", "紧固件")):
            continue
        pts = np.array(it["positions"], dtype=np.float64)
        tris = np.array(it["triangles"], dtype=np.int32)
        pts_fc = np.column_stack([pts[:, 0], -pts[:, 2], pts[:, 1] - 90.0])
        tm = trimesh.Trimesh(vertices=pts_fc, faces=tris, process=True)
        if tm.volume < 0:
            tm.invert()
        brk_manis.append(md.Manifold(md.Mesh(tm.vertices.astype(np.float32), tm.faces.astype(np.uint32))))
    return md.Manifold.compose(brk_manis)


def load_v43_and_brackets() -> tuple[list[bd.Shape], list[bd.Shape], bd.Shape, bd.Shape, Any, bd.Face]:
    alu_world_dict, alu_wing_list, ctrl_box, marq_box, brk_top_face = load_v43_brep_context()
    return list(alu_world_dict.values()), alu_wing_list, ctrl_box, marq_box, _load_brackets_manifold(), brk_top_face


# ---------------------------------------------------------------------------
# 4. Pure B-Rep Part Builders
# ---------------------------------------------------------------------------
def slice_x_bounds_at_y(face: bd.Face, y: float) -> tuple[float, float]:
    line = bd.Edge.make_line((0.0, y, 0.0), (400.0, y, 0.0))
    res = face & line
    xs = [v.X for v in res.vertices()]
    return min(xs), max(xs)


def get_spine_pillar_points() -> list[tuple[tuple[float, float], tuple[float, float]]]:
    win_u = WIN_UP_F + WIN_LO_F
    pairs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for wy in EAR_WYS:
        xmin, xmax = slice_x_bounds_at_y(win_u, wy)
        pairs.append(((round(xmin - 11.5, 2), wy), (round(xmax + 11.5, 2), wy)))
    return pairs


def dogbone_face_2d(cx: float, cy: float, clearance: float = 0.0) -> bd.Face | bd.Shape:
    f = b_poly_face([
        (cx - 6.4, cy - 9.0), (cx + 6.4, cy - 9.0),
        (cx + 3.6, cy - 2.2), (cx + 3.6, cy + 2.2),
        (cx + 6.4, cy + 9.0), (cx - 6.4, cy + 9.0),
        (cx - 3.6, cy + 2.2), (cx - 3.6, cy - 2.2),
    ])
    return b_offset_mitre(f, clearance) if clearance > 0 else f


def build_diffuser_keepers(y0: float, y1: float) -> list[bd.Shape]:
    pieces: list[bd.Shape] = []
    for wface, wys in [(WIN_LO_F, [420.0, 485.0, 655.0, 692.0, 728.0, 836.0]),
                       (WIN_UP_F, [925.0, 955.0, 1110.0, 1180.0])]:
        for wy_t in wys:
            if not (y0 + 8.0 <= wy_t <= y1 - 8.0):
                continue
            bds = [slice_x_bounds_at_y(wface, wy_t + dy) for dy in (-6.0, 0.0, 6.0)]
            xmin = min(b[0] for b in bds)
            xmax = max(b[1] for b in bds)
            prof_r = b_poly_face([
                (xmin - 5.20, 1.50), (xmin - 4.05, 1.50), (xmin - 2.30, 3.25),
                (xmin - 2.30, 3.60), (xmin - 5.20, 6.50),
            ])
            prof_f = b_poly_face([
                (xmax + 5.20, 1.50), (xmax + 5.20, 6.50), (xmax + 2.30, 3.60),
                (xmax + 2.30, 3.25), (xmax + 4.05, 1.50),
            ])
            xf = np.array([
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, -1.0, wy_t + 6.0],
                [0.0, 1.0, 0.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ], dtype=np.float64)
            pieces.append(apply_mat4(bd.extrude(prof_r, amount=12.0), xf))
            pieces.append(apply_mat4(bd.extrude(prof_f, amount=12.0), xf))

    if y0 <= 1225.0 and y1 >= 1265.0:
        z_min_h, z_max_h = 1105.1, 1128.1
        wx0, wy0 = fwd_z_to_w(805.0, 0.0)
        e_f = (math.sqrt(3.0) / 2.0, 0.5)
        e_z = (-0.5, math.sqrt(3.0) / 2.0)
        xf_hook = np.array([
            [e_z[0], 0.0, e_f[0], wx0],
            [e_z[1], 0.0, e_f[1], wy0],
            [0.0,    1.0, 0.0,    0.0],
            [0.0,    0.0, 0.0,    1.0],
        ], dtype=np.float64)
        prof_hb = b_poly_face([
            (z_min_h - 5.20, 1.50), (z_min_h - 4.05, 1.50), (z_min_h - 2.30, 3.25),
            (z_min_h - 2.30, 3.60), (z_min_h - 5.20, 6.50),
        ])
        prof_ht = b_poly_face([
            (z_max_h + 5.20, 1.50), (z_max_h + 5.20, 6.50), (z_max_h + 2.30, 3.60),
            (z_max_h + 2.30, 3.25), (z_max_h + 4.05, 1.50),
        ])
        pieces.append(apply_mat4(bd.extrude(prof_hb, amount=12.0), xf_hook))
        pieces.append(apply_mat4(bd.extrude(prof_ht, amount=12.0), xf_hook))
    return pieces


def build_shell_halves_b123d(alu_wing_list: list[bd.Shape], is_outer: bool, brk_top_face: bd.Face) -> dict[str, bd.Shape]:
    half_t = O_HALF_T if is_outer else I_HALF_T
    splits = O_SPLITS if is_outer else I_SPLITS
    dogbone_seams = DOGBONE_O_SEAMS if is_outer else DOGBONE_I_SEAMS
    bounds_y = [-10.0] + splits + [1400.0]
    mat_bed_to_w = bed_to_wing_outer() if is_outer else bed_to_wing_inner()
    mat_w_to_bed = np.linalg.inv(mat_bed_to_w)
    alu_bed_list = [apply_mat4(a, mat_w_to_bed) for a in alu_wing_list]

    win_2d = WIN_UP_F + WIN_LO_F
    reb_2d = b_offset_mitre(WIN_UP_F, 3.0) + b_offset_mitre(WIN_LO_F, 3.0)
    cav_2d = b_offset_mitre(WIN_UP_F, 4.4) + b_offset_mitre(WIN_LO_F, 4.4)

    diag_corridor = b_slot_face([(391.77, 153.46), (80.0, 333.46)], 16.0)
    bay_2d = bd.Pos(150.0, 195.0) * bd.Circle(16.0)

    pillar_pairs = get_spine_pillar_points()
    pillar_pts = [pt for pair in pillar_pairs for pt in pair]

    hollow_cutters: list[bd.Shape] = [
        b_offset_mitre(WIN_UP_F, 8.0),
        b_offset_mitre(WIN_LO_F, 8.0),
        b_rect(50.0, 0.0, 96.0, 1400.0),
        diag_corridor,
        b_rect(328.5, 0.0, 400.0, 1400.0),
        bd.make_face(bd.offset(brk_top_face, amount=4.0, kind=bd.Kind.ARC).edges()),
    ]
    hollow_cutters += [bd.Pos(px, py) * bd.Circle(6.2) for px, py in M3_IO_POINTS + PIN_IO_POINTS]
    hollow_cutters += [bd.Pos(px, py) * bd.Circle(5.5) for px, py in pillar_pts]
    hollow_cutters += [b_rect(cx - 10.5, cy - 13.0, cx + 10.5, cy + 13.0) for cx, cy in dogbone_seams]
    hollow_2d = b_cut_2d(b_offset_mitre(SHELL_UP_F, -4.2), hollow_cutters)

    shell_zone = b_rect(58.0, 99.0, 329.0, 1300.0)
    shell_zone_r = b_rect(57.0, 99.0, 329.5, 1300.0)
    lip_2d = b_cut_2d(b_intersect_2d(b_cut_2d(b_offset_mitre(SHELL_UP_F, -0.3), [b_offset_mitre(SHELL_UP_F, -3.5)]), shell_zone), [diag_corridor])
    rab_2d = b_cut_2d(b_intersect_2d(b_cut_2d(SHELL_UP_F, [b_offset_mitre(SHELL_UP_F, -3.85)]), shell_zone_r), [diag_corridor])

    fin_trough_cuts = [
        b_box(339.32, FIN_WY_MIN - 0.6, 343.18, FIN_WY_MAX + 0.6, half_t - 7.15, 9.0),
        b_box(343.0, FIN_WY_MIN - 0.6, 356.0, FIN_WY_MAX + 0.6, half_t - 4.10, 9.0),
        b_box(329.5, FIN_WY_MIN - 0.6, 339.3, FIN_WY_MAX + 0.6, half_t - 4.6, 9.0),
    ]
    bounce_spans = [
        (374.0, 458.0), (482.0, 540.0), (614.0, 678.0), (702.0, 760.0),
        (834.0, 868.0), (892.0, 990.0), (1060.0, 1093.0), (1117.0, 1225.0),
    ]
    pillar_keepouts = [b_cyl(px, py, -1.0, half_t + 10.0, 6.0) for px, py in pillar_pts]
    bounce_cuts = [
        b_cut_3d(b_box(245.0, ya, 339.3, yb, half_t - 14.5, 16.0), pillar_keepouts)
        for ya, yb in bounce_spans
    ]

    arm_slot_bed = b_box(55.0, 1072.0, 68.0, 1148.0, -0.5, half_t + 4.5)
    brk_top_cut = b_extrude(brk_top_face, half_t - 8.5, 10.0)

    duct_main_2d = b_slot_face([(SPINE_WX, SPINE_WY_MIN), (215.0, 260.0), (150.0, 195.0)], 9.8)
    duct_front_2d = b_slot_face([(333.0, 298.0), (328.0, 265.0), (288.0, 248.0), (215.0, 260.0)], 4.8)
    diag_buf = bd.make_face(bd.offset(bd.Wire.make_polygon([(391.77, 153.46), (80.0, 333.46)], close=False), amount=17.0, kind=bd.Kind.ARC).edges())
    if is_outer:
        duct_cuts = [
            b_extrude(duct_main_2d, 3.8, 10.2),
            b_extrude(b_cut_2d(duct_main_2d, [diag_buf]), 13.5, half_t - 12.0),
            b_extrude(duct_front_2d, 14.0, half_t + 1.0),
            b_extrude(bay_2d, 5.0, half_t + 1.0),
        ]
    else:
        duct_cuts = [b_extrude(bay_2d, 5.0, half_t + 1.0)]

    wire_exit = b_extrude(b_slot_face([(150.0, 195.0), (132.0, 128.0)], 9.5), half_t - 9.0, 10.5)
    waist_pass = b_box(SPINE_WX - 8.5, 855.0, SPINE_WX + 8.5, 922.0, half_t - 14.0, 15.0)
    dogbone_cuts = [b_extrude(dogbone_face_2d(cx, cy, 0.09), half_t - 17.5, 18.5) for cx, cy in dogbone_seams]

    arm_2d = b_faces_union([
        item
        for (px_r, wy), (px_f, _) in pillar_pairs
        for item in (b_rect(px_r, wy - 3.25, px_f, wy + 3.25),
                     bd.Pos(px_r, wy) * bd.Circle(5.65),
                     bd.Pos(px_f, wy) * bd.Circle(5.65))
    ])
    spine_tab_cuts = b_extrude(arm_2d, half_t - 1.45, 3.0)
    m5_cuts = [seq_bridge_bore_down(75.0, wy, -0.5, 8.10, 16.5, r_big=5.30, r_small=2.85) for wy in R6_M5_WYS] if is_outer else []

    tiles: dict[str, bd.Shape] = {}
    prefix = "O" if is_outer else "I"
    side_cn = "右侧外半壳" if is_outer else "右侧内半壳"

    for idx in range(5):
        y0, y1 = bounds_y[idx], bounds_y[idx + 1]
        slab_2d = b_intersect_2d(SHELL_UP_F, b_rect(0.0, y0, 400.0, y1))
        tile: bd.Shape = b_extrude(slab_2d, 0.0, half_t)

        add_list: list[bd.Shape] = []
        sub_list: list[bd.Shape | None] = []
        if is_outer:
            l_slab = b_intersect_2d(lip_2d, b_rect(0.0, y0 + 2.0, 400.0, y1 - 2.0))
            if l_slab is not None:
                add_list.append(b_extrude(l_slab, half_t, LIP_H))
        else:
            r_slab = b_intersect_2d(rab_2d, b_rect(0.0, y0 - 0.5, 400.0, y1 + 0.5))
            if r_slab is not None:
                sub_list.append(b_extrude(r_slab, half_t - LIP_H - 0.35, LIP_H + 1.0))

        y_clip_w = b_rect(0.0, y0 - 1.0, 400.0, y1 + 1.0)
        for poly_2d, z0, h_c in [(win_2d, -0.5, half_t + 1.5), (reb_2d, 1.4, half_t), (cav_2d, 2.8, half_t)]:
            sub_list.append(b_extrude(b_intersect_2d(poly_2d, y_clip_w), z0, h_c))

        h_slab = b_intersect_2d(hollow_2d, b_rect(0.0, y0 + 4.0, 400.0, y1 - 4.0))
        sub_list.append(b_extrude(h_slab, 2.4, half_t))

        add_list.extend(build_diffuser_keepers(y0, y1))

        for px, py in M3_IO_POINTS:
            if y0 <= py <= y1:
                if is_outer:
                    sub_list.append(b_cyl(px, py, half_t - 14.0, 15.0, 1.40))
                else:
                    sub_list.append(seq_bridge_bore_down(px, py, -0.5, 13.5, half_t + 1.0, r_big=3.2, r_small=1.75))

        for px, py in PIN_IO_POINTS:
            if y0 <= py <= y1:
                if is_outer:
                    add_list.append(b_cyl(px, py, half_t - 0.2, 4.8, 1.90))
                else:
                    sub_list.append(b_cyl(px, py, half_t - 5.2, 5.8, 2.125))

        # Keep order parity: apply window/rebate/hollow subtractions -> add keepers/pins -> subtract bosses/alu/ducts/dogbones
        tile = b_cut_3d(tile, sub_list[:4])
        if add_list:
            tile = tile + add_list
        tail_subs: list[bd.Shape | None] = sub_list[4:] + alu_bed_list + [brk_top_cut] + duct_cuts + [
            wire_exit, waist_pass, spine_tab_cuts
        ] + fin_trough_cuts + bounce_cuts + dogbone_cuts
        tile = b_cut_3d(tile, tail_subs)

        pin_adds, pin_subs = [], []
        for idx_p, (px, py) in enumerate(pillar_pts):
            if y0 + 6.0 <= py <= y1 - 6.0:
                if idx_p in SPINE_ANCHOR_INDICES:
                    if is_outer:
                        pin_subs.append(b_cyl(px, py, 8.5, 17.0, 1.40))
                    else:
                        pin_subs.append(b_cyl(px, py, half_t - 6.0, 7.0, 3.40))
                else:
                    if is_outer:
                        pin_adds.append(b_cyl(px, py, half_t - 2.0, 6.2, 1.95))
                    else:
                        pin_subs.append(b_cyl(px, py, half_t - 5.5, 6.3, 2.20))
        if pin_adds:
            tile = tile + pin_adds
        if is_outer:
            pin_subs.extend(m5_cuts)
        if idx == 4:
            pin_subs.append(arm_slot_bed)
        tile = b_cut_3d(tile, pin_subs)

        sols = sorted(tile.solids(), key=lambda s: s.bounding_box().min.X)
        assert len(sols) in (1, 2), f"Unexpected solid count on {prefix}{idx + 1}: {len(sols)}"
        if len(sols) == 1:
            tiles[f"{prefix}{idx + 1}_{side_cn}"] = sols[0]
        else:
            tiles[f"{prefix}{idx + 1}A_{side_cn}后段"] = sols[0]
            tiles[f"{prefix}{idx + 1}B_{side_cn}前条"] = sols[1]
    return tiles


def build_led_spines_b123d() -> tuple[dict[str, bd.Shape], dict[str, np.ndarray]]:
    ls_rect = b_rect(SPINE_WX - 5.6, SPINE_WY_MIN, SPINE_WX + 5.6, SPINE_WY_MAX)
    notches = [
        r for wy_n in [420.0, 490.0, 670.0, 790.0, 940.0, 1020.0, 1125.0]
        for r in (b_rect(SPINE_WX - 7.0, wy_n - 1.3, SPINE_WX - 4.4, wy_n + 1.3),
                  b_rect(SPINE_WX + 4.4, wy_n - 1.3, SPINE_WX + 7.0, wy_n + 1.3))
    ]
    joint_pads = [b_rect(SPINE_WX - 7.0, yj - 2.0, SPINE_WX + 7.0, yj + 9.0) for yj in SPINE_JOINTS]
    core_2d = b_cut_2d(b_faces_union([ls_rect] + joint_pads), notches)

    pillar_pairs = get_spine_pillar_points()
    arm_list, hole_list = [], []
    for (px_r, wy), (px_f, _) in pillar_pairs:
        arm_list.extend([b_rect(px_r, wy - 2.8, px_f, wy + 2.8),
                         bd.Pos(px_r, wy) * bd.Circle(5.2),
                         bd.Pos(px_f, wy) * bd.Circle(5.2)])
        hole_list.extend([bd.Pos(px_r, wy) * bd.Circle(2.15),
                          bd.Pos(px_f, wy) * bd.Circle(2.15)])
    arms_2d = b_faces_union(arm_list)
    web_2d = b_cut_2d(b_faces_union([core_2d, arms_2d]), hole_list)

    win_air_2d = b_faces_union([b_rect(0.0, 335.0, 400.0, 855.0), b_rect(0.0, 922.0, 400.0, 1214.0)])
    raw_rails = b_cut_2d(
        b_rect(SPINE_WX - 5.5, SPINE_WY_MIN, SPINE_WX + 5.5, SPINE_WY_MAX),
        [b_rect(SPINE_WX - 4.4, SPINE_WY_MIN - 1.0, SPINE_WX + 4.4, SPINE_WY_MAX + 1.0)],
    )
    rail_keepouts = [
        b_rect(px_r - 2.0, wy - 7.2, px_f + 2.0, wy + 7.2) for (px_r, wy), (px_f, _) in pillar_pairs
    ] + [
        b_rect(SPINE_WX - 8.0, wy_n - 2.3, SPINE_WX + 8.0, wy_n + 2.3)
        for wy_n in [420.0, 490.0, 670.0, 790.0, 940.0, 1020.0, 1125.0]
    ] + [b_rect(SPINE_WX - 7.0, yj - 1.5, SPINE_WX + 7.0, yj + 9.5) for yj in SPINE_JOINTS]
    rails_2d = b_cut_2d(b_intersect_2d(raw_rails, win_air_2d), rail_keepouts)

    mat_spine_w = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, (X_MID - 1.2) - X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)

    def dovetail_tenon(yj: float, clear: float = 0.0) -> bd.Shape:
        f = b_poly_face([
            (SPINE_WX - 1.8, yj - 0.5), (SPINE_WX + 1.8, yj - 0.5),
            (SPINE_WX + 4.4, yj + 7.5), (SPINE_WX - 4.4, yj + 7.5),
        ])
        return b_offset_mitre(f, clear) if clear > 0 else f

    spines, mats = {}, {}
    seg_defs = [
        (SPINE_WY_MIN, SPINE_JOINTS[0] - 0.15, "LED_Spine1_右侧下段中脊", None, SPINE_JOINTS[0]),
        (SPINE_JOINTS[0] + 0.15, SPINE_JOINTS[1] - 0.15, "LED_Spine2_右侧中下中脊", SPINE_JOINTS[0], SPINE_JOINTS[1]),
        (SPINE_JOINTS[1] + 0.15, SPINE_JOINTS[2] - 0.15, "LED_Spine3_右侧腰部中脊", SPINE_JOINTS[1], SPINE_JOINTS[2]),
        (SPINE_JOINTS[2] + 0.15, SPINE_WY_MAX, "LED_Spine4_右侧上钩中脊", SPINE_JOINTS[2], None),
    ]
    for ya, yb, sname, prev_j, next_j in seg_defs:
        sub_web = b_intersect_2d(web_2d, b_rect(0.0, ya, 400.0, yb))
        if next_j is not None:
            sub_web = b_faces_union([sub_web, dovetail_tenon(next_j, 0.0)])
        if prev_j is not None:
            sub_web = b_cut_2d(sub_web, [dovetail_tenon(prev_j, 0.12)])
        part = b_extrude(sub_web, 0.0, 2.4)
        sub_rails = b_intersect_2d(rails_2d, b_rect(0.0, ya + 2.0, 400.0, yb - 2.0))
        if sub_rails is not None:
            part = part + b_extrude(sub_rails, 2.2, 1.2)
        spines[sname] = part.solids()[0]
        mats[sname] = w_to_world_mat(False) @ mat_spine_w
    return spines, mats


def build_diffusers_b123d() -> dict[str, bd.Shape]:
    d_up_base = b_offset_mitre(WIN_UP_F, 2.6)
    d_lo_base = b_offset_mitre(WIN_LO_F, 2.6)
    d_parts: dict[str, bd.Shape] = {}
    lap = 4.0

    d_up1 = b_fuse_all([
        b_extrude(b_intersect_2d(d_up_base, b_rect(0, 0, 400, D_UP_SPLIT)), 0.0, D_THICK),
        b_extrude(b_intersect_2d(d_up_base, b_rect(0, D_UP_SPLIT, 400, D_UP_SPLIT + lap - 0.15)), 0.0, 0.55),
    ])
    d_up2 = b_fuse_all([
        b_extrude(b_intersect_2d(d_up_base, b_rect(0, D_UP_SPLIT + lap, 400, 1400)), 0.0, D_THICK),
        b_extrude(b_intersect_2d(d_up_base, b_rect(0, D_UP_SPLIT + 0.15, 400, D_UP_SPLIT + lap)), 0.65, 0.55),
    ])
    d_parts["D_up1_右侧上窗导光板"] = d_up1.solids()[0]
    d_parts["D_up2_右侧上窗导光板"] = d_up2.solids()[0]

    lo_b = [0.0] + D_LO_SPLITS + [1400.0]
    for i in range(3):
        y0, y1 = lo_b[i], lo_b[i + 1]
        core_y0 = y0 + (lap if i > 0 else 0.0)
        pieces = [b_extrude(b_intersect_2d(d_lo_base, b_rect(0, core_y0, 400, y1)), 0.0, D_THICK)]
        if i > 0:
            pieces.append(b_extrude(b_intersect_2d(d_lo_base, b_rect(0, y0 + 0.15, 400, y0 + lap)), 0.65, 0.55))
        if i < 2:
            pieces.append(b_extrude(b_intersect_2d(d_lo_base, b_rect(0, y1, 400, y1 + lap - 0.15)), 0.0, 0.55))
        d_parts[f"D_lo{i + 1}_右侧下窗导光板"] = b_fuse_all(pieces).solids()[0]

    x_mid_loc = X_MID - X_ZERO
    fin_sec_2d = b_poly_face([
        (FIN_WX_ROOT, -6.8), (FIN_WX_NECK, -6.8), (FIN_WX_NECK, -3.8), (352.2, -3.8),
        (FIN_WX_TIP, -2.0), (FIN_WX_TIP, 2.0), (352.2, 3.8), (FIN_WX_NECK, 3.8),
        (FIN_WX_NECK, 6.8), (FIN_WX_ROOT, 6.8),
    ])
    fin_b = [FIN_WY_MIN + 0.5] + FIN_SPLITS + [FIN_WY_MAX - 0.5]
    for i in range(4):
        y0, y1 = fin_b[i] + (0.2 if i > 0 else 0.0), fin_b[i + 1] - (0.2 if i < 3 else 0.0)
        xf = np.array([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, y0],
            [0.0, -1.0, 0.0, x_mid_loc],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        d_parts[f"D_fin{i + 1}_右侧前锋光刃"] = apply_mat4(bd.extrude(fin_sec_2d, amount=y1 - y0), xf).solids()[0]
    return d_parts


def build_trims_b123d() -> tuple[dict[str, bd.Shape], dict[str, np.ndarray]]:
    plug = b_cut_3d(
        b_cyl(0.0, 0.0, 0.0, 1.95, 5.27),
        [b_box(-0.6, 2.0, 0.6, 6.0, 0.65, 1.6), b_box(-0.6, -6.0, 0.6, -2.0, 0.65, 1.6)],
    ).solids()[0]
    plug_mat = w_to_world_mat(False) @ np.array([
        [1.0, 0.0, 0.0, 75.0],
        [0.0, 1.0, 0.0, R6_M5_WYS[0]],
        [0.0, 0.0, -1.0, X_OUTER - X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)

    db_base = dogbone_face_2d(0.0, 0.0, 0.0)
    db_chamf = b_offset_mitre(db_base, -0.30)
    key = (b_extrude(db_chamf, 0.0, 0.6) + b_extrude(db_base, 0.5, 16.0)).solids()[0]
    key_mat = w_to_world_mat(False) @ np.array([
        [1.0, 0.0, 0.0, DOGBONE_O_SEAMS[0][0]],
        [0.0, 1.0, 0.0, DOGBONE_O_SEAMS[0][1]],
        [0.0, 0.0, -1.0, (X_OUTER - 7.1) - X_ZERO],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)
    return (
        {"Plug_M5_螺孔封盖": plug, "Dogbone_Key_外壳前条锁扣": key},
        {"Plug_M5_螺孔封盖": plug_mat, "Dogbone_Key_外壳前条锁扣": key_mat},
    )


def normalize_bed_step(shape: bd.Shape, is_fin: bool) -> tuple[bd.Shape, bd.Shape]:
    s = shape
    if is_fin:
        mat_fin_flat = np.array([
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [-1.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        s = apply_mat4(s, mat_fin_flat)
    bb = s.bounding_box()
    ex, ey = bb.max.X - bb.min.X, bb.max.Y - bb.min.Y
    if (ex > BED_MAX[0] or ey > BED_MAX[1]) and (ey <= BED_MAX[0] and ex <= BED_MAX[1]):
        s = bd.Rot(0, 0, 90) * s
        bb = s.bounding_box()
    s_r = (bd.Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * s).solids()[0]

    s_l_raw = bd.mirror(s_r, bd.Plane.YZ)
    bbl = s_l_raw.bounding_box()
    s_l = (bd.Pos(-bbl.min.X, -bbl.min.Y, -bbl.min.Z) * s_l_raw).solids()[0]
    return s_r, s_l


def to_manifold(shape: bd.Shape, tol: float = 0.05) -> Any:
    import manifold3d as md

    verts, tris = shape.tessellate(tol)
    v = np.array([[p.X, p.Y, p.Z] for p in verts], dtype=np.float32)
    f = np.array(tris, dtype=np.uint32)
    return md.Manifold(md.Mesh(v, f))


def _instantiate_world_solids(
    name: str,
    solid_r: bd.Shape,
    world_mat: np.ndarray,
    d_out_mat: np.ndarray,
    d_in_mat: np.ndarray,
) -> tuple[bd.Shape, list[bd.Shape], list[bd.Shape]]:
    """Transform a bed-space CAD part into its assembled V43 right-wing world instance(s)."""
    sw_r = apply_mat4(solid_r, world_mat)
    assy_children: list[bd.Shape] = []
    world_check: list[bd.Shape] = []

    if name.startswith("Plug_M5"):
        for idx_p, wy in enumerate(R6_M5_WYS):
            pmat = w_to_world_mat(False) @ np.array([
                [1.0, 0.0, 0.0, 75.0], [0.0, 1.0, 0.0, wy],
                [0.0, 0.0, -1.0, X_OUTER - X_ZERO], [0.0, 0.0, 0.0, 1.0],
            ], dtype=np.float64)
            ps = apply_mat4(solid_r, pmat)
            ps.label = f"Plug_M5_{idx_p + 1}"
            assy_children.append(ps)
            world_check.append(ps)
    elif name.startswith("Dogbone_"):
        for tag, seams, zoff in [
            ("O", DOGBONE_O_SEAMS, (X_OUTER - 7.1) - X_ZERO),
            ("I", DOGBONE_I_SEAMS, (X_INNER + 4.6) - X_ZERO),
        ]:
            zf = -1.0 if tag == "O" else 1.0
            for db_i, (db_x, db_y) in enumerate(seams):
                dmat = w_to_world_mat(False) @ np.array([
                    [1.0, 0.0, 0.0, db_x], [0.0, 1.0, 0.0, db_y],
                    [0.0, 0.0, zf, zoff], [0.0, 0.0, 0.0, 1.0],
                ], dtype=np.float64)
                ds = apply_mat4(solid_r, dmat)
                ds.label = f"Dogbone_Key_{tag}_{db_i + 1}"
                assy_children.append(ds)
                world_check.append(ds)
    elif name.startswith("D_") and not name.startswith("D_fin"):
        sw_out = apply_mat4(solid_r, d_out_mat)
        sw_in = apply_mat4(solid_r, d_in_mat)
        sw_out.label = f"{name}_OUT"
        sw_in.label = f"{name}_IN"
        assy_children.extend([sw_out, sw_in])
        world_check.extend([sw_out, sw_in])
    else:
        sw_r.label = name
        assy_children.append(sw_r)
        world_check.append(sw_r)

    return sw_r, assy_children, world_check


def _build_right_wing_defs(
    alu_wing: list[bd.Shape],
    brk_top_face: bd.Face,
) -> tuple[list[tuple[str, bd.Shape, np.ndarray]], np.ndarray, np.ndarray]:
    o_manis = build_shell_halves_b123d(alu_wing, is_outer=True, brk_top_face=brk_top_face)
    i_manis = build_shell_halves_b123d(alu_wing, is_outer=False, brk_top_face=brk_top_face)
    spine_manis, spine_mats = build_led_spines_b123d()
    d_manis = build_diffusers_b123d()
    trim_manis, trim_mats = build_trims_b123d()

    part_defs: list[tuple[str, bd.Shape, np.ndarray]] = []
    for k, s in o_manis.items():
        part_defs.append((k, s, w_to_world_mat(False) @ bed_to_wing_outer()))
    for k, s in i_manis.items():
        part_defs.append((k, s, w_to_world_mat(False) @ bed_to_wing_inner()))
    for k, s in spine_manis.items():
        part_defs.append((k, s, spine_mats[k]))

    d_out_mat = w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, (X_OUTER - 1.5) - X_ZERO], [0, 0, 0, 1],
    ], dtype=np.float64)
    d_in_mat = w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, (X_INNER + 1.5) - X_ZERO], [0, 0, 0, 1],
    ], dtype=np.float64)
    d_fin_mat = w_to_world_mat(False)
    for k, s in d_manis.items():
        part_defs.append((k, s, d_fin_mat if k.startswith("D_fin") else d_out_mat))
    for k, s in trim_manis.items():
        part_defs.append((k, s, trim_mats[k]))

    return part_defs, d_out_mat, d_in_mat


def build(include_left: bool | None = None) -> dict[str, dict[str, bd.Shape]]:
    """Offshape assembly entrypoint returning all assembled R6 wing solids and V43 keepouts."""
    alu_world_dict, alu_wing, ctrl_world, marq_world, brk_top_face = load_v43_brep_context()
    part_defs, d_out_mat, d_in_mat = _build_right_wing_defs(alu_wing, brk_top_face)

    parts: dict[str, bd.Shape] = {}
    for name, solid_r, world_mat in part_defs:
        _sw_r, children, _wc = _instantiate_world_solids(name, solid_r, world_mat, d_out_mat, d_in_mat)
        for child in children:
            parts[child.label] = child

    mirror_left = INCLUDE_LEFT_WING if include_left is None else include_left
    if mirror_left:
        for rname, rshape in list(parts.items()):
            lname = rname.replace("右侧", "左侧") if "右侧" in rname else f"L_{rname}"
            lshape = bd.mirror(rshape, bd.Plane.YZ)
            lshape.label = lname
            parts[lname] = lshape

    keepouts: dict[str, bd.Shape] = {
        **alu_world_dict,
        ctrl_world.label: ctrl_world,
        marq_world.label: marq_world,
    }
    return {"parts": parts, "keepouts": keepouts}


def main() -> None:
    STEP_R.mkdir(parents=True, exist_ok=True)
    STEP_L.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    print("[1/4] Building V43 B-Rep solids + 1_BRACE_TOP keepout + imported gusset mesh verifier...")
    alu_world, alu_wing, ctrl_world, marq_world, brk_mesh_world, brk_top_face = load_v43_and_brackets()

    print("[2/4] Building all 29 R6 Option-A analytic B-Rep parts (O/I/Spine/Diffusers/Trims)...")
    part_defs, d_out_mat, d_in_mat = _build_right_wing_defs(alu_wing, brk_top_face)
    t_build = time.perf_counter() - t0

    baseline = json.loads((SCRIPT_DIR / "R6侧翼校验.json").read_text())
    report: dict = {"engine": f"build123d {bd.__version__} (OpenCASCADE B-Rep)", "parts": {}, "interference_mm3": {}}
    world_check: list[tuple[str, bd.Shape]] = []
    assy_children: list[bd.Shape] = []
    max_vol_pct_diff = 0.0

    print("[3/4] Exporting Right/Left .step files + checking V43 B-Rep & 60°/120° mesh collisions...")
    for name, solid_r, world_mat in part_defs:
        s_r, s_l = normalize_bed_step(solid_r, name.startswith("D_fin"))
        lname = name.replace("右侧", "左侧")
        out_r = STEP_R / f"{name}.step"
        out_l = STEP_L / f"{lname}.step"
        bd.export_step(s_r, str(out_r))
        bd.export_step(s_l, str(out_l))

        for sp in (s_r, s_l):
            assert sp.is_valid, f"{name} invalid B-Rep solid!"
            assert len(sp.solids()) == 1 and sp.volume > 0

        bbr = s_r.bounding_box()
        ext_r = [bbr.max.X - bbr.min.X, bbr.max.Y - bbr.min.Y, bbr.max.Z - bbr.min.Z]
        assert np.all(np.array(ext_r) <= BED_MAX), f"{name} exceeds H2C bed: {ext_r}"

        sw_r = apply_mat4(solid_r, world_mat)
        v_alu = sum(inter_vol(sw_r, a) for a in alu_world)
        v_ctrl = inter_vol(sw_r, ctrl_world)
        v_marq = inter_vol(sw_r, marq_world)
        v_brk = float((to_manifold(sw_r) ^ brk_mesh_world).volume())
        assert max(v_alu, v_ctrl, v_marq, v_brk) < 1e-3, (
            f"COLLISION on {name}: alu={v_alu}, ctrl={v_ctrl}, marq={v_marq}, brk={v_brk}"
        )

        # Parity check against manifold3d JSON baseline
        vol_cm3 = round(float(s_r.volume) / 1000.0, 2)
        base_vol = baseline["parts"][name]["volume_cm3"]
        pct_diff = abs(s_r.volume / 1000.0 - base_vol) / base_vol * 100.0
        max_vol_pct_diff = max(max_vol_pct_diff, pct_diff)
        assert pct_diff < 1.0, f"Volume parity mismatch on {name}: B-Rep={vol_cm3} vs Manifold={base_vol}"

        step_txt = out_r.read_text()
        report["parts"][name] = {
            "bed_size_mm": [round(float(x), 2) for x in ext_r],
            "volume_cm3": vol_cm3,
            "manifold_vol_cm3": base_vol,
            "vol_diff_pct": round(pct_diff, 3),
            "brep_faces": len(s_r.faces()),
            "cyl_surfaces": step_txt.count("CYLINDRICAL_SURFACE"),
            "right_step": str(out_r.relative_to(REPO_DIR)),
            "left_step": str(out_l.relative_to(REPO_DIR)),
        }
        report["interference_mm3"][name] = {
            "alu_brep": round(v_alu, 4),
            "brackets_mesh": round(v_brk, 4),
            "controller_brep": round(v_ctrl, 4),
            "marquee_brep": round(v_marq, 4),
        }

        if name.startswith("Plug_M5"):
            for idx_p, wy in enumerate(R6_M5_WYS):
                pmat = w_to_world_mat(False) @ np.array([
                    [1.0, 0.0, 0.0, 75.0], [0.0, 1.0, 0.0, wy],
                    [0.0, 0.0, -1.0, X_OUTER - X_ZERO], [0.0, 0.0, 0.0, 1.0],
                ], dtype=np.float64)
                ps = apply_mat4(solid_r, pmat)
                ps.label = f"Plug_M5_{idx_p + 1}"
                assy_children.append(ps)
        elif name.startswith("Dogbone_"):
            for tag, seams, zoff in [("O", DOGBONE_O_SEAMS, (X_OUTER - 7.1) - X_ZERO),
                                     ("I", DOGBONE_I_SEAMS, (X_INNER + 4.6) - X_ZERO)]:
                zf = -1.0 if tag == "O" else 1.0
                for db_i, (db_x, db_y) in enumerate(seams):
                    dmat = w_to_world_mat(False) @ np.array([
                        [1.0, 0.0, 0.0, db_x], [0.0, 1.0, 0.0, db_y],
                        [0.0, 0.0, zf, zoff], [0.0, 0.0, 0.0, 1.0],
                    ], dtype=np.float64)
                    ds = apply_mat4(solid_r, dmat)
                    ds.label = f"Dogbone_Key_{tag}_{db_i + 1}"
                    world_check.append((ds.label, ds))
                    assy_children.append(ds)
        elif name.startswith("D_") and not name.startswith("D_fin"):
            sw_out = apply_mat4(solid_r, d_out_mat)
            sw_in = apply_mat4(solid_r, d_in_mat)
            sw_out.label = f"{name}_OUT"
            sw_in.label = f"{name}_IN"
            world_check.extend([(sw_out.label, sw_out), (sw_in.label, sw_in)])
            assy_children.extend([sw_out, sw_in])
        else:
            sw_r.label = name
            world_check.append((name, sw_r))
            assy_children.append(sw_r)

    assy = bd.Compound(label="IIDX_R6_Right_Wing_OptionA", children=assy_children)
    assy_path = OUT_DIR / "R6_右翼总成_BRep.step"
    bd.export_step(assy, str(assy_path))

    print(f"[4/4] Verifying pure B-Rep pairwise non-overlap across {len(world_check)} assembled solids...")
    t_chk0 = time.perf_counter()
    max_pair = 0.0
    for i in range(len(world_check)):
        for j in range(i + 1, len(world_check)):
            a, sa = world_check[i]
            b, sb = world_check[j]
            iv = inter_vol(sa, sb)
            max_pair = max(max_pair, iv)
            assert iv < 0.05, f"B-Rep self-collision between {a} and {b}: {iv:.3f} mm^3!"
    t_total = time.perf_counter() - t0
    report["timing_sec"] = {
        "build_sec": round(t_build, 2),
        "pairwise_brep_sec": round(time.perf_counter() - t_chk0, 2),
        "total_sec": round(t_total, 2),
    }
    report["max_pairwise_overlap_mm3"] = round(max_pair, 4)
    report["max_volume_diff_pct"] = round(max_vol_pct_diff, 3)

    cal_path = SCRIPT_DIR / "R6侧翼校验_build123d.json"
    cal_path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"ALL build123d B-Rep assertions PASSED in {t_total:.2f}s! "
          f"Max pairwise overlap={max_pair:.4f} mm^3, max vol diff={max_vol_pct_diff:.3f}% -> {cal_path.name}")


if __name__ == "__main__":
    main()

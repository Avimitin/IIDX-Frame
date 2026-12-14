"""Export 1:1 mm binary glTF 2.0 (GLB) from actual R5 STLs + V43 aluminum frame + fasteners + WS2815 LEDs,
and generate a self-contained Three.js CAD Assembly & Explosion Viewer HTML."""
from __future__ import annotations

import base64
import gzip
import importlib.util
import json
import math
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parents[1]
OUT_DIR = REPO_DIR / "02_wings_3dprint_R5"
GLB_PATH = OUT_DIR / "R5_CAD装配.glb"
HTML_PATH = OUT_DIR / "R5_CAD装配爆炸视图.html"

# Load exact single-source-of-truth geometry builders from 生成_R5侧翼_H2C.py
_spec = importlib.util.spec_from_file_location("r5_cad", SCRIPT_DIR / "生成_R5侧翼_H2C.py")
r5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r5)


# FreeCAD global (X, Y_fc, Z_fc) -> Three.js Y-up (X3, Y3, Z3)
# Proper rotation det = +1: X3 = X_fc, Y3 = Z_fc, Z3 = -Y_fc (= fwd toward player)
FC_TO_THREE = np.array([
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, 1.0, 0.0],
    [0.0, -1.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
], dtype=np.float64)


def apply_proper_transform(tm: trimesh.Trimesh, mat4: np.ndarray) -> trimesh.Trimesh:
    """Transform trimesh by mat4, preserving outward triangle winding if det < 0."""
    out = tm.copy()
    out.apply_transform(mat4)
    if np.linalg.det(mat4[:3, :3]) < 0:
        out.faces = out.faces[:, [0, 2, 1]]
    return out


def raw_bed_unnormalized(mani: md.Manifold) -> trimesh.Trimesh:
    """Return un-normalized manifold mesh in its native builder frame so bed_to_w_mat maps 1:1 to world."""
    return r5.manifold_to_trimesh(mani)


def align_mat_between_points(p0: np.ndarray, p1: np.ndarray) -> tuple[np.ndarray, float]:
    """4x4 matrix with +Z aligned along (p1 - p0) starting at p0."""
    vec = p1 - p0
    L = float(np.linalg.norm(vec))
    u = vec / L
    ref = np.array([1.0, 0.0, 0.0]) if abs(u[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    v1 = np.cross(u, ref); v1 /= np.linalg.norm(v1)
    v2 = np.cross(u, v1)
    m = np.eye(4)
    m[:3, 0] = v1; m[:3, 1] = v2; m[:3, 2] = u; m[:3, 3] = p0
    return m, L


def make_socket_screw_fc(p_head_outer: np.ndarray, dir_shank: np.ndarray,
                         shank_r: float, shank_len: float,
                         head_r: float, head_h: float, seg: int = 18) -> trimesh.Trimesh:
    """Create simplified DIN 912 socket screw (head + shank) in FreeCAD coords."""
    u = dir_shank / np.linalg.norm(dir_shank)
    # Head sits from p_head_outer to p_head_outer + u * head_h; shank continues shank_len
    m_head = md.Manifold.cylinder(head_h, head_r, head_r, seg)
    m_shank = md.Manifold.cylinder(shank_len, shank_r, shank_r, seg).translate((0.0, 0.0, head_h))
    screw = r5.manifold_to_trimesh(m_head + m_shank)
    mat, _ = align_mat_between_points(p_head_outer, p_head_outer + u)
    return apply_proper_transform(screw, mat)


def make_hex_nut_fc(center: np.ndarray, normal: np.ndarray, af: float = 5.5, thick: float = 2.4) -> trimesh.Trimesh:
    r = af / math.sqrt(3.0)
    from shapely.geometry import Polygon
    pts = [(r * math.cos(k * math.pi / 3.0), r * math.sin(k * math.pi / 3.0)) for k in range(6)]
    nut = r5.extrude_poly(Polygon(pts), -thick / 2.0, thick) - r5.cyl(0, 0, -thick, thick * 2, 1.5, 16)
    tm = r5.manifold_to_trimesh(nut)
    mat, _ = align_mat_between_points(center, center + normal / np.linalg.norm(normal))
    return apply_proper_transform(tm, mat)


def make_ribbon_fc(pts_wing: list[tuple[float, float]], width: float, x_local: float,
                   thick_x: float = 1.6) -> trimesh.Trimesh:
    """Create thin LED strip ribbon in FreeCAD global coords along (wx, wy) polyline."""
    from shapely.geometry import LineString
    ls = LineString(pts_wing).buffer(width / 2.0, cap_style="flat", join_style="mitre")
    m = r5.extrude_poly(ls, x_local - thick_x / 2.0, thick_x)
    tm = r5.manifold_to_trimesh(m)
    return apply_proper_transform(tm, r5.w_to_world_mat(False))


def make_ribbon_wx_face_fc(wx_center: float, wy0: float, wy1: float,
                           x_local_center: float, w_x: float = 8.4, thick_wx: float = 1.6) -> trimesh.Trimesh:
    """Front-facing LED ribbon facing +wx along Zone 2 trough."""
    m = r5.box3(wx_center - thick_wx / 2.0, wy0, wx_center + thick_wx / 2.0, wy1,
                x_local_center - w_x / 2.0, w_x)
    tm = r5.manifold_to_trimesh(m)
    return apply_proper_transform(tm, r5.w_to_world_mat(False))


def tile_idx_from_wy(wy: float) -> int:
    for i, s in enumerate(r5.RF_SPLITS):
        if wy < s:
            return i
    return 4


def tile_idx_from_name(name: str) -> float:
    """Longitudinal tile offset index (-2..+2) along spine +wy so parts spread symmetrically."""
    if name.startswith(("R1", "F1", "M1")):
        return -2.0
    if name.startswith(("R2", "F2", "M2")):
        return -1.0
    if name.startswith(("R3", "F3", "M3")):
        return 0.0
    if name.startswith(("R4", "F4")):
        return 1.0
    if name.startswith(("R5", "F5", "M4", "A0_")):
        return 2.0
    if name.startswith(("D_lo1", "D_fin1")):
        return -1.4
    if name.startswith(("D_lo2", "D_fin2")):
        return -0.5
    if name.startswith(("D_lo3", "D_fin3")):
        return 0.4
    if name.startswith(("D_up1",)):
        return 1.2
    if name.startswith(("D_up2", "D_fin4")):
        return 2.0
    if name.startswith(("B0_rear", "B0_backcap", "S_diag", "B0_rail1")):
        return -2.3
    if name.startswith("B0_rail2"):
        return -2.1
    return 0.0


def build_glb_and_meta() -> tuple[bytes, dict]:
    """Assemble full V43 frame + Right Wing (R,F,M,D,Trim,Fasteners,LED) into single 1:1 mm GLB."""
    v43 = json.loads((REPO_DIR / "01_frame" / "reference" / "完整稿_V43.json").read_text())
    cal = json.loads((SCRIPT_DIR / "R5侧翼校验.json").read_text())
    alu_world, _, _ = r5.load_v43_frame_solids()
    alu_wing = r5.alu_in_wing_space(r5.FRAME_CLEARANCE)

    r_manis = r5.build_r_tiles(alu_wing)
    f_manis = r5.build_f_tiles()
    m_manis = r5.build_m_tiles()
    d_manis = r5.build_diffusers()
    trim_manis, trim_mats = r5.build_trim_pieces(alu_wing, alu_world)

    scene = trimesh.Scene()
    meta: dict[str, dict] = {}

    def add_mesh(node_name: str, tm_fc: trimesh.Trimesh, group: str,
                 explode_three: list[float], split_tile: float, step: int,
                 label: str, stl_name: str = "", plate: str = "",
                 mirrorable: bool = True, **extra) -> None:
        tm_three = apply_proper_transform(tm_fc, FC_TO_THREE)
        # Merge duplicate vertices slightly only if trivial; keep crisp normals
        scene.add_geometry(tm_three, node_name=node_name, geom_name=f"g_{node_name}")
        entry = {
            "group": group,
            "explode": explode_three,
            "tile": split_tile,
            "step": step,
            "label": label,
            "stl": stl_name,
            "plate": plate,
            "mirrorable": mirrorable,
        }
        entry.update(extra)
        meta[node_name] = entry

    # --- 1. Right Wing Printed Parts (Exact CAD World Coordinates) ---
    plate_map_r = {
        "R1": "P5", "R2": "P1", "R3": "P3", "R4": "P2", "R5": "P4",
        "F1": "P10", "F2": "P6", "F3": "P8", "F4": "P7", "F5": "P9",
        "M1": "P13", "M2A": "P4", "M2B": "P3", "M3": "P12", "M4": "P11",
        "B0_rear": "P2", "B0_backcap": "P1", "B0_rail1": "P1", "B0_rail2": "P1",
        "S_diag": "P4", "A0_arm": "P3", "Plug_M5": "P1",
        "D_up1": "P14", "D_up2": "P14", "D_lo1": "P14", "D_lo2": "P14", "D_lo3": "P14",
        "D_fin1": "P15", "D_fin2": "P14", "D_fin3": "P15", "D_fin4": "P15",
    }

    def part_spec(k: str) -> dict:
        p = cal["parts"].get(k, {})
        return {"size_mm": p.get("bed_size_mm", []), "vol_cm3": p.get("volume_cm3", 0)}

    for k, m in r_manis.items():
        wmat = r5.w_to_world_mat(False) @ r5.bed_to_w_mat_r_half()
        tm_fc = apply_proper_transform(raw_bed_unnormalized(m), wmat)
        short = k.split("_")[0]
        add_mesh(short, tm_fc, "shell_r", [155.0, 0.0, 0.0], tile_idx_from_name(k), 1,
                 f"{short} 背壳（外侧包铝槽，5×M5 锁主梁）", f"{k}.stl", plate_map_r[short], **part_spec(k))

    for k, m in f_manis.items():
        wmat = r5.w_to_world_mat(False) @ r5.bed_to_w_mat_f_half()
        tm_fc = apply_proper_transform(raw_bed_unnormalized(m), wmat)
        short = k.split("_")[0]
        add_mesh(short, tm_fc, "lightbox_f", [-135.0, 0.0, 0.0], tile_idx_from_name(k), 2,
                 f"{short} 灯箱内壳（Z字止口合壳 + M3 螺母嵌槽）", f"{k}.stl", plate_map_r[short], **part_spec(k))

    for k, m in m_manis.items():
        wmat = r5.w_to_world_mat(False) @ r5.bed_to_w_mat_m_half()
        tm_fc = apply_proper_transform(raw_bed_unnormalized(m), wmat)
        short = k.split("_")[0]
        add_mesh(short, tm_fc, "bezel_m", [-420.0, 0.0, 0.0], tile_idx_from_name(k), 5,
                 f"{short} 哑光黑机甲边框（错缝 40mm 压紧导光板）", f"{k}.stl", plate_map_r[short], **part_spec(k))

    for k, m in d_manis.items():
        wmat = r5.w_to_world_mat(False) @ r5.bed_to_w_mat_d_half()
        tm_fc = apply_proper_transform(raw_bed_unnormalized(m), wmat)
        short = "_".join(k.split("_")[:2])
        if short.startswith("D_fin"):
            # Zone 2 leading-edge diffuser explodes FORWARD (+Z / +U_WX) and outward
            ex = [155.0, -70.0, 140.0]
            step_n = 6
            lbl = f"{short} 前锋匀光条（14mm 前槽卡入，Zone ②）"
            grp = "diffuser_z2"
        else:
            ex = [-305.0, 0.0, 0.0]
            step_n = 4
            lbl = f"{short} 乳白导光板（1.2mm 100% 实心，4mm 半搭接）"
            grp = "diffuser_z1"
        add_mesh(short, tm_fc, grp, ex, tile_idx_from_name(k), step_n,
                 lbl, f"{k}.stl", plate_map_r[short], **part_spec(k))

    for k, m in trim_manis.items():
        if k.startswith("Plug_M5"):
            continue
        tm_fc = apply_proper_transform(raw_bed_unnormalized(m), trim_mats[k])
        short = "_".join(k.split("_")[:2])
        ex = [220.0, -35.0, 0.0] if short != "A0_arm" else [190.0, 45.0, -25.0]
        step_n = 1
        add_mesh(short, tm_fc, "trim", ex, tile_idx_from_name(k), step_n,
                 f"{short} 铝型材隐藏护套（包覆外露 2020 型材）", f"{k}.stl", plate_map_r[short], **part_spec(k))

    # 6 x Plug_M5 instances at the 5 spine M5 holes + B0_rear M5 hole
    plug_raw = raw_bed_unnormalized(trim_manis["Plug_M5_螺孔封盖"])
    for idx_p, wy in enumerate([45.0] + r5.M5_WYS):
        pmat = r5.w_to_world_mat(False) @ np.array([
            [1.0, 0.0, 0.0, 75.0],
            [0.0, 1.0, 0.0, wy],
            [0.0, 0.0, -1.0, r5.X_OUTER],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        tm_fc = apply_proper_transform(plug_raw, pmat)
        tid = -2.3 if idx_p == 0 else float(tile_idx_from_wy(wy) - 2)
        add_mesh(f"Plug_M5_{idx_p + 1}", tm_fc, "plugs", [335.0, 0.0, 0.0], tid, 6,
                 "Plug_M5 外侧沉头孔平齐封盖", "Plug_M5_螺孔封盖.stl", "P1")

    # --- 2. Real 3D Fasteners & WS2815 LED Strips (Exact CAD Locations) ---
    wmat_r = r5.w_to_world_mat(False)
    for idx_b, wy in enumerate([45.0] + r5.M5_WYS):
        # Head outer at x_local = X_OUTER - 4.2 = 38.8, shank points -X (length 12 mm)
        p_head = wmat_r[:3, :3] @ np.array([75.0, wy, r5.X_OUTER - 0.8]) + wmat_r[:3, 3]
        #Wait: w_to_world_mat maps (wx, wy, x_local) -> (X_fc, Y_fc, Z_fc) with columns [U_WX, AXIS_WY, N_X]!
        # Let's use explicit (X_ZERO + x_local, Y_fc, Z_fc) to avoid any column-order mistake!
        fwd, z = r5.w_to_fwd_z(75.0, wy)
        p_outer = np.array([r5.X_ZERO + r5.X_OUTER - 1.0, -fwd, z])
        bolt = make_socket_screw_fc(p_outer, np.array([-1.0, 0.0, 0.0]), 2.5, 12.0, 4.25, 3.8)
        tid = -2.3 if idx_b == 0 else float(tile_idx_from_wy(wy) - 2)
        add_mesh(f"M5x12_spine_{idx_b + 1}", bolt, "fasteners_m5", [275.0, 0.0, 0.0], tid, 1,
                 "M5×12 圆柱头内六角（外侧直拧入 2020 T 型螺母）")

    # Bottom rail & diag & arm M5×10 bolts
    for idx_t, (px, py, pz, tid) in enumerate([
        (781.0 - 0.8, 42.0, 132.0, -2.3),
        (781.0 - 0.8, -160.0, 132.0, -2.3),
        (781.0 - 0.8, -395.0, 132.0, -2.1),
    ]):
        bolt = make_socket_screw_fc(np.array([px, py, pz]), np.array([-1.0, 0.0, 0.0]), 2.5, 10.0, 4.2, 3.0)
        add_mesh(f"M5x10_rail_{idx_t + 1}", bolt, "fasteners_m5", [290.0, -35.0, 0.0], tid, 1,
                 "M5×10 底梁护套外锁螺丝")

    # 30 x M3x12 (F -> R)
    for idx_m, (wx, wy) in enumerate(r5.M3_FR_POINTS):
        fwd, z = r5.w_to_fwd_z(wx, wy)
        p_outer = np.array([r5.X_ZERO + 0.8, -fwd, z])
        bolt = make_socket_screw_fc(p_outer, np.array([1.0, 0.0, 0.0]), 1.5, 12.0, 2.75, 2.8)
        add_mesh(f"M3x12_FR_{idx_m + 1}", bolt, "fasteners_m3_fr", [-210.0, 0.0, 0.0], float(tile_idx_from_wy(wy) - 2), 2,
                 "M3×12 合壳螺丝（由灯箱内向 R 背壳攻丝锁紧）")

    # 24 x M3x8 (M -> F) + 24 x M3 hex nuts inside F rear pockets
    for idx_m, (wx, wy) in enumerate(r5.M3_MF_POINTS):
        fwd, z = r5.w_to_fwd_z(wx, wy)
        p_outer = np.array([r5.X_ZERO - r5.M_THICK - 0.4, -fwd, z])
        bolt = make_socket_screw_fc(p_outer, np.array([1.0, 0.0, 0.0]), 1.5, 8.0, 2.75, 1.8)
        m_tile_idx = -2.0 if wy < 475 else (-1.0 if wy < 740 else (0.0 if wy < 1005 else 2.0))
        add_mesh(f"M3x8_MF_{idx_m + 1}", bolt, "fasteners_m3_mf", [-485.0, 0.0, 0.0], m_tile_idx, 5,
                 "M3×8 黑色平圆头螺丝（穿过装甲边框锁入 F 预埋螺母）")
        nut = make_hex_nut_fc(np.array([r5.X_ZERO + 12.2, -fwd, z]), np.array([1.0, 0.0, 0.0]))
        add_mesh(f"M3_nut_{idx_m + 1}", nut, "nuts_m3", [-75.0, 0.0, 0.0], float(tile_idx_from_wy(wy) - 2), 2,
                 "M3 六角螺母（合壳前预装入 F 背侧六角槽防转防掉）")

    # WS2815 Zone 1 & Zone 2 LED strips
    z1_pts = [
        r5.fwd_z_to_w(318.0, 355.0),
        r5.fwd_z_to_w(592.0, 825.0),
        r5.fwd_z_to_w(592.0, 868.0),
        r5.fwd_z_to_w(748.0, 1135.0),
        r5.fwd_z_to_w(752.0, 1117.0),
        r5.fwd_z_to_w(835.0, 1117.0),
    ]
    led_z1 = make_ribbon_fc(z1_pts, width=8.0, x_local=11.0, thick_x=1.6)
    add_mesh("WS2815_Zone1", led_z1, "led_strip", [-225.0, 0.0, 0.0], 0.0, 3,
             "WS2815 12V 8mm 灯带（Zone ①：单条从下窗穿过 F4 腰部过线槽直通上 7 字钩）")
    led_z2 = make_ribbon_wx_face_fc(332.2, r5.FIN_WY_MIN + 4.0, r5.FIN_WY_MAX - 4.0, 23.5, w_x=8.0, thick_wx=1.6)
    add_mesh("WS2815_Zone2", led_z2, "led_strip_z2", [155.0, -35.0, 75.0], 0.0, 3,
             "WS2815 12V 8mm 灯带（Zone ②：前锋斜槽贴灯面向玩家直出锋刃灯效）")

    # --- 3. Full V43 Aluminum Frame + Corner Brackets + Controller + Marquee ---
    def pt_fc(p: dict[str, float]) -> np.ndarray:
        return np.array([p["x"], -p["z"], p["y"] - 90.0], dtype=np.float64)

    for idx_e, e in enumerate(v43["entities"]):
        et = e.get("type")
        ename = e.get("name", f"ent_{idx_e}")
        if et == "Profile":
            sp, ep = pt_fc(e["sp"]), pt_fc(e["ep"])
            sec = 30.0 if "3030" in e.get("model", "") else 20.0
            mat, L = align_mat_between_points(sp, ep)
            # Small subtle chamfers on extrusion edges? Clean 2020/3030 bar
            bar = r5.manifold_to_trimesh(r5.box3(-sec / 2, -sec / 2, sec / 2, sec / 2, 0.0, L))
            tm_fc = apply_proper_transform(bar, mat)
            add_mesh(f"ALU_{idx_e}", tm_fc, "alu_frame", [0.0, 0.0, 0.0], 0.0, 0,
                     f"V43 铝型材：{ename}", mirrorable=False)
        elif et in ("SlotSlotConnector", "SlotEdgeConnector"):
            p = pt_fc(e["position"])
            sz = 28.0 if "3030" in e.get("model", "") else 20.0
            brk = r5.manifold_to_trimesh(r5.box3(p[0] - sz / 2, p[1] - sz / 2, p[0] + sz / 2, p[1] + sz / 2, p[2] - sz / 2, sz))
            add_mesh(f"BRK_{idx_e}", brk, "brackets", [0.0, 0.0, 0.0], 0.0, 0,
                     f"V43 紧固件/角码：{ename}", mirrorable=False)

    # RED-LMS controller (X [-729, 729], fwd [78.5, 441.5] -> Y_fc [-441.5, -78.5], Z_fc [147, 257])
    ctrl_tm = r5.manifold_to_trimesh(r5.box3(-729.0, -441.5, 729.0, -78.5, 147.0, 110.0))
    add_mesh("RED_LMS_Controller", ctrl_tm, "controller", [0.0, 0.0, 0.0], 0.0, 0,
             "RED-LMS 手台（1458×363×110 mm，已校验两侧全避让）", mirrorable=False)

    # R4 Narrowed Marquee (1380 mm tilted box matching top crossbar angle: 30° backward lean)
    marq_box = r5.manifold_to_trimesh(r5.box3(-690.0, -135.0, 690.0, 135.0, -42.0, 84.0))
    # Tilted at V43 top marquee plane centered near fwd=435, Z=1270
    rot_m = np.eye(4)
    th = math.radians(-30.0)
    rot_m[1, 1] = math.cos(th); rot_m[1, 2] = -math.sin(th)
    rot_m[2, 1] = math.sin(th); rot_m[2, 2] = math.cos(th)
    rot_m[1, 3] = -465.0; rot_m[2, 3] = 1265.0
    add_mesh("R4_Marquee_1380", apply_proper_transform(marq_box, rot_m), "marquee", [0.0, 0.0, 0.0], 0.0, 0,
             "R4 磁吸顶牌箱（已窄化 1380 mm，与左右侧翼零干涉）", mirrorable=False)

    glb_bytes = scene.export(file_type="glb")
    GLB_PATH.write_bytes(glb_bytes)
    print(f"Exported GLB: {GLB_PATH} ({len(glb_bytes) / 1024:.1f} KB, gzip={len(gzip.compress(glb_bytes)) / 1024:.1f} KB), parts={len(meta)}")
    return glb_bytes, meta


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>IIDX Lightning R5 · CAD 实测三维装配与爆炸审阅台 (Three.js + GLB 1:1 mm)</title>
<style>
  :root {
    --bg: #eef1f5;
    --panel: rgba(255, 255, 255, 0.92);
    --panel-border: rgba(15, 23, 42, 0.12);
    --text: #0f172a;
    --muted: #475569;
    --accent: #4f46e5;
    --accent-soft: rgba(79, 70, 229, 0.12);
    --chip-bg: #f1f5f9;
  }
  body.theme-dark {
    --bg: #0b0e14;
    --panel: rgba(17, 22, 33, 0.90);
    --panel-border: rgba(148, 163, 184, 0.18);
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #a855f7;
    --accent-soft: rgba(168, 85, 247, 0.20);
    --chip-bg: #1e293b;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Noto Sans SC", sans-serif;
    background: var(--bg); color: var(--text); font-size: 12px;
  }
  #canvas-wrap { position: fixed; inset: 0; }
  .hud {
    position: fixed; z-index: 10; background: var(--panel);
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    border: 1px solid var(--panel-border); border-radius: 10px;
    box-shadow: 0 8px 28px rgba(0,0,0,0.12);
  }
  #topbar {
    top: 10px; left: 10px; right: 10px; padding: 8px 12px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  }
  .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 13px; }
  .badge {
    font-size: 11px; padding: 2px 7px; border-radius: 99px;
    background: var(--accent-soft); color: var(--accent); font-weight: 600;
  }
  .btn-row { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
  button {
    border: 1px solid var(--panel-border); background: var(--chip-bg); color: var(--text);
    padding: 4px 9px; border-radius: 6px; font-size: 11.5px; cursor: pointer;
    transition: all .12s; font-weight: 500;
  }
  button:hover { border-color: var(--accent); color: var(--accent); }
  button.active { background: var(--accent); color: #fff; border-color: var(--accent); }

  #left-panel {
    top: 62px; left: 10px; bottom: 10px; width: 300px;
    padding: 10px 12px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px;
  }
  #right-panel {
    top: 62px; right: 10px; width: 276px; max-height: calc(100% - 72px);
    padding: 10px 12px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px;
  }
  .sec-title {
    font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em;
    color: var(--muted); margin: 0 0 6px; display: flex; justify-content: space-between; align-items: center;
  }
  .card {
    border: 1px solid var(--panel-border); border-radius: 8px; padding: 8px 9px;
    background: rgba(128,128,128,0.03);
  }
  label.slider-row {
    display: flex; flex-direction: column; gap: 3px; margin-bottom: 6px; font-size: 11.5px;
  }
  label.slider-row span { display: flex; justify-content: space-between; font-weight: 600; }
  input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .step-box {
    background: var(--accent-soft); border: 1px solid rgba(99,102,241,0.25);
    border-radius: 7px; padding: 8px; line-height: 1.5; font-size: 11.5px;
  }
  .layer-list { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
  .layer-item {
    display: flex; align-items: center; gap: 5px; font-size: 11.5px;
    padding: 3px 5px; border-radius: 5px; background: var(--chip-bg); cursor: pointer;
  }
  .swatch { width: 9px; height: 9px; border-radius: 2px; flex-shrink: 0; }
  .kv { display: grid; grid-template-columns: 68px 1fr; gap: 3px 6px; font-size: 11.5px; }
  .kv .k { color: var(--muted); }
  #measure-readout {
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px;
    line-height: 1.5; background: var(--chip-bg); padding: 6px 8px; border-radius: 6px;
  }
  #bottom-hint {
    bottom: 10px; left: 320px; right: 296px; padding: 6px 12px;
    display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--muted);
  }
  #loading {
    position: fixed; inset: 0; z-index: 99; display: flex; align-items: center; justify-content: center;
    background: var(--bg); font-size: 14px; font-weight: 600; gap: 10px;
  }
  @media (max-width: 960px) {
    #left-panel, #right-panel { width: 230px; }
    #bottom-hint { display: none; }
  }
</style>
<script type="importmap">
{
  "imports": {
    "three": "https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js",
    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"
  }
}
</script>
</head>
<body>
<div id="loading">正在解压并加载 1:1 mm 实测 CAD 三维模型 (Three.js + GLB)...</div>
<div id="canvas-wrap"></div>

<div id="topbar" class="hud">
  <div class="brand">
    <span>IIDX Lightning R5 · 全3D打印侧翼 CAD 装配与爆炸台</span>
    <span class="badge">Three.js 0.170 · 1 unit = 1 mm · 0.000 mm³ 实测碰撞</span>
  </div>
  <div class="btn-row">
    <button data-view="player_iso" class="active">玩家侧 3/4</button>
    <button data-view="outer_iso">外侧 3/4</button>
    <button data-view="front">正面</button>
    <button data-view="side_p174">右侧 P.174</button>
    <button data-view="top">俯视</button>
    <button data-view="zoom_arm">R5 顶臂角码</button>
    <button data-view="zoom_foot">R1 斜撑底脚</button>
    <button data-view="full">整机总览</button>
    <span style="width:1px;height:18px;background:var(--panel-border);margin:0 4px;"></span>
    <button id="btn-ortho">正交 CAD</button>
    <button id="btn-edges" class="active">实体边线</button>
    <button id="btn-theme">暗房通电模式</button>
  </div>
</div>

<div id="left-panel" class="hud">
  <div class="card">
    <div class="sec-title">双轴爆炸控制</div>
    <label class="slider-row">
      <span>横向装配爆炸（沿螺钉装入轴 ±X）<b id="val-explode">0%</b></span>
      <input id="sl-explode" type="range" min="0" max="100" value="0" />
    </label>
    <label class="slider-row">
      <span>纵向分块爆炸（沿 30° 脊柱拆缝）<b id="val-split">0%</b></span>
      <input id="sl-split" type="range" min="0" max="100" value="0" />
    </label>
    <div class="btn-row">
      <button id="btn-exp0">合拢</button>
      <button id="btn-exp60">装配爆炸 65%</button>
      <button id="btn-exp100">全拆解</button>
    </div>
  </div>

  <div class="card">
    <div class="sec-title">
      <span>免拆机架 · 6 步总装演练</span>
      <button id="btn-play" style="padding:2px 8px;">自动演示</button>
    </div>
    <div class="btn-row" id="step-btns" style="margin-bottom:6px;">
      <button data-step="6" class="active">全部完成</button>
      <button data-step="0">0 机架</button>
      <button data-step="1">1 背壳/遮丑</button>
      <button data-step="2">2 合箱锁紧</button>
      <button data-step="3">3 贴灯带</button>
      <button data-step="4">4 嵌导光板</button>
      <button data-step="5">5 锁装甲框</button>
      <button data-step="6">6 前锋/封盖</button>
    </div>
    <div id="step-desc" class="step-box"></div>
  </div>

  <div class="card">
    <div class="sec-title">实时 CAD 剖切面（看型材包夹与壁厚）</div>
    <div class="btn-row" id="clip-btns" style="margin-bottom:6px;">
      <button data-clip="none" class="active">关闭</button>
      <button data-clip="x">X 纵剖</button>
      <button data-clip="y">Y 水平剖</button>
      <button data-clip="z">Z 前后剖</button>
      <button id="btn-clip-flip">反向</button>
    </div>
    <label class="slider-row" style="margin-bottom:0;">
      <span>剖切面坐标 <b id="val-clip">0 mm</b></span>
      <input id="sl-clip" type="range" min="0" max="1000" value="500" />
    </label>
  </div>

  <div class="card">
    <div class="sec-title">图元开关与颜色</div>
    <div class="layer-list" id="layer-toggles"></div>
    <div class="btn-row" id="led-colors" style="margin-top:7px;">
      <span style="color:var(--muted);">灯色:</span>
      <button data-led="#d946ef" class="active">官机紫</button>
      <button data-led="#22d3ee">冰川蓝</button>
      <button data-led="#ef4444">绯红</button>
      <button data-led="#f8fafc">纯白</button>
    </div>
  </div>
</div>

<div id="right-panel" class="hud">
  <div class="card">
    <div class="sec-title">零件检验器（点击 3D 模型任意零件）</div>
    <div id="part-info" class="kv">
      <span class="k">选中零件</span><span>未选中（点击左侧/模型查看）</span>
    </div>
  </div>

  <div class="card">
    <div class="sec-title">
      <span>两点精确测距 (mm)</span>
      <button id="btn-measure" style="padding:2px 8px;">开启测距</button>
    </div>
    <div id="measure-readout">点击「开启测距」后，依次左键点取模型上任意两点即可测出真实毫米距离与 ΔX/ΔY/ΔZ。</div>
  </div>

  <div class="card">
    <div class="sec-title">组装合理性自检要点</div>
    <div style="font-size:11.5px;line-height:1.55;color:var(--muted);">
      1. <b>零盲拧装壳</b>：切换「外侧 3/4」查看 <b>M5×12</b> 从外侧直穿 R1–R5 沉头孔锁入 2020，拧完扣 Plug_M5。<br/>
      2. <b>错缝压光防漏</b>：切「正交 CAD + 纵向爆炸 25%」可见 M1–M4 接缝与 F1–F5 接缝错位 ≥40 mm。<br/>
      3. <b>手台与顶牌避让</b>：切「R1 斜撑底脚」和「R5 顶臂角码」或用 Y 剖切验证包夹槽。<br/>
      4. <b>单根灯带串联</b>：隐藏 M 与 D 层即可直视 WS2815 穿过 F4 腰桥通入上钩并引至 Zone ② 前槽。
    </div>
  </div>
</div>

<div id="bottom-hint" class="hud">
  <span>左键旋转 · 右键平移 · 滚轮缩放 · 左键单击选件 / 测距（1 场景单位 = 1.000 mm）</span>
  <span id="fps-meta">GLB 内置无需联网读取本地 STL</span>
</div>

<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const PART_META = __PART_META_JSON__;
const GLB_B64_GZ = "__GLB_B64_GZ__";
const AXIS_WY_THREE = new THREE.Vector3(0, Math.sqrt(3) / 2, 0.5); // FreeCAD AXIS_WY=(0,-0.5,0.866) -> Three=(0,0.866,0.5)

const STEPS = [
  { n: 0, title: "第 0 步：V43 现成铝型材机架与 RED-LMS 手台", desc: "保持原铝型材机架完全不拆。先往右/左侧翼 1190 主立柱、510 底梁、360 斜撑与 220 顶臂外侧滑槽内预置 M5 T 型螺母。" },
  { n: 1, title: "第 1 步：外侧套入 R1–R5 背壳与遮丑护套", desc: "背壳 R1→R5 从机架外侧 (+X→-X) 直接卡套上 1190/360/220 型材，使用 5 颗 M5×12 锁紧。同时装上 B0_rear、B0_rail1..2、B0_backcap、S_diag、A0_arm 彻底藏住铝型材。" },
  { n: 2, title: "第 2 步：灯箱 F1–F5 嵌 M3 螺母并用 M3×12 合壳", desc: "将 24 颗 M3 六角螺母从 F1–F5 背面压入六角嵌槽，再将 F1–F5 对准 4 mm Z 字防漏光止口扣上 R1–R5，从玩家面锁入 30 颗 M3×12 直接攻入 R 的 Ø2.80 柱。" },
  { n: 3, title: "第 3 步：贴入 WS2815 12V 8mm 灯带（Zone ① + ②）", desc: "单根 2 m WS2815 沿 F1–F5 8.4 mm 导轨槽贴入，穿过 F4 腰部敞口桥直通顶部 7 字钩，再由 F5 钩尖过线孔穿出折入 R5→R1 前端 14 mm Zone ② 锋刃灯槽。" },
  { n: 4, title: "第 4 步：嵌入 Zone ① 乳白导光板 D_lo1..3 / D_up1..2", desc: "把 5 块 1.2 mm 乳白 PETG 导光板按 4 mm 半搭接台阶平放进 F1–F5 的 1.35 mm 沉槽（仅靠后续装甲压框压紧，维修随时可拆）。" },
  { n: 5, title: "第 5 步：错缝扣锁哑光黑装甲边框 M1–M4", desc: "M1/M2A/M2B/M3/M4 接缝与 F1–F5 接缝错开 ≥40 mm，用 24 颗黑色 M3×8 拧入步骤 2 预埋在 F 内的 M3 六角螺母，压平全部导光板。" },
  { n: 6, title: "第 6 步：前锋灯条 D_fin1..4 & 拧孔封盖 Plug_M5 收尾", desc: "前端卡入 4 段 D_fin 锋刃乳白导光条覆盖 Zone ②，最后把 6 颗 Plug_M5 扣入外侧 M5 沉头孔遮平，即成 1:1 官机完整外观！" },
];

const LAYER_DEFS = [
  { id: "alu_frame", label: "V43 铝型材", color: "#94a3b8", on: true },
  { id: "brackets", label: "V43 角码", color: "#64748b", on: true },
  { id: "controller", label: "手台 RED-LMS", color: "#475569", on: true },
  { id: "marquee", label: "R4 窄顶牌", color: "#6b21a8", on: true },
  { id: "shell_r", label: "R1–R5 背壳", color: "#272b36", on: true },
  { id: "lightbox_f", label: "F1–F5 灯箱", color: "#3b4252", on: true },
  { id: "bezel_m", label: "M1–M4 装甲框", color: "#14171f", on: true },
  { id: "diffuser_z1", label: "Zone ① 导光板", color: "#e879f9", on: true },
  { id: "diffuser_z2", label: "Zone ② 前锋灯条", color: "#c026d3", on: true },
  { id: "trim", label: "B0/S/A0 遮丑套", color: "#1f2430", on: true },
  { id: "plugs", label: "Plug_M5 封盖", color: "#0f172a", on: true },
  { id: "fasteners", label: "M5/M3 螺丝螺母", color: "#e2e8f0", on: true },
  { id: "led_strip", label: "WS2815 灯带", color: "#f0abfc", on: true },
  { id: "left_wing", label: "左翼镜像整组", color: "#6366f1", on: true },
];

const wrap = document.getElementById('canvas-wrap');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(wrap.clientWidth, wrap.clientHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.localClippingEnabled = true;
wrap.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xeef1f5);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const aspect = wrap.clientWidth / wrap.clientHeight;
const perspCam = new THREE.PerspectiveCamera(36, aspect, 10, 15000);
const frustumHalf = 900;
const orthoCam = new THREE.OrthographicCamera(-frustumHalf * aspect, frustumHalf * aspect, frustumHalf, -frustumHalf, -8000, 15000);
let activeCam = perspCam;

const controls = new OrbitControls(activeCam, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;

// CAD Lighting
const hemi = new THREE.HemisphereLight(0xffffff, 0x475569, 0.75);
scene.add(hemi);
const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
keyLight.position.set(1600, 2400, 1800);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.left = -1600; keyLight.shadow.camera.right = 1600;
keyLight.shadow.camera.top = 1800; keyLight.shadow.camera.bottom = -1200;
keyLight.shadow.camera.near = 200; keyLight.shadow.camera.far = 6500;
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);
const fillLight = new THREE.DirectionalLight(0xdbeafe, 0.55);
fillLight.position.set(-1800, 1000, -1400);
scene.add(fillLight);

// Millimeter Grid Floor on Y = 115 (cabinet desk level = 120)
const gridMajor = new THREE.GridHelper(3200, 32, 0x94a3b8, 0xcbd5e1);
gridMajor.position.set(0, 114, 320);
scene.add(gridMajor);
const shadowFloor = new THREE.Mesh(
  new THREE.PlaneGeometry(5000, 5000),
  new THREE.ShadowMaterial({ opacity: 0.14 })
);
shadowFloor.rotation.x = -Math.PI / 2;
shadowFloor.position.y = 113.5;
shadowFloor.receiveShadow = true;
scene.add(shadowFloor);

// Clipping Plane
const clipPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 99999);
let clipAxis = 'none';
let clipFlip = false;
let clipVal = 0.5;
const sceneBounds = { min: new THREE.Vector3(-1200, 0, -1000), max: new THREE.Vector3(1200, 1500, 600) };

// Materials library
let currentTheme = 'cad';
let currentLedHex = '#d946ef';
const mats = {
  alu_frame: new THREE.MeshStandardMaterial({ color: 0xb8c2cf, metalness: 0.78, roughness: 0.34, side: THREE.DoubleSide }),
  brackets: new THREE.MeshStandardMaterial({ color: 0x7c8798, metalness: 0.65, roughness: 0.42, side: THREE.DoubleSide }),
  controller: new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.15, roughness: 0.68, side: THREE.DoubleSide }),
  marquee: new THREE.MeshStandardMaterial({ color: 0x581c87, metalness: 0.1, roughness: 0.55, transparent: true, opacity: 0.72, side: THREE.DoubleSide }),
  shell_r: new THREE.MeshStandardMaterial({ color: 0x262a35, metalness: 0.08, roughness: 0.52, side: THREE.DoubleSide }),
  lightbox_f: new THREE.MeshStandardMaterial({ color: 0x3f4758, metalness: 0.08, roughness: 0.48, side: THREE.DoubleSide }),
  bezel_m: new THREE.MeshStandardMaterial({ color: 0x151820, metalness: 0.12, roughness: 0.42, side: THREE.DoubleSide }),
  trim: new THREE.MeshStandardMaterial({ color: 0x1d212b, metalness: 0.1, roughness: 0.5, side: THREE.DoubleSide }),
  plugs: new THREE.MeshStandardMaterial({ color: 0x10131a, metalness: 0.05, roughness: 0.6, side: THREE.DoubleSide }),
  diffuser_z1: new THREE.MeshStandardMaterial({ color: 0xf5d0fe, emissive: 0xd946ef, emissiveIntensity: 0.35, roughness: 0.35, metalness: 0.0, side: THREE.DoubleSide }),
  diffuser_z2: new THREE.MeshStandardMaterial({ color: 0xf0abfc, emissive: 0xd946ef, emissiveIntensity: 0.45, roughness: 0.32, metalness: 0.0, side: THREE.DoubleSide }),
  fasteners_m5: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }),
  fasteners_m3_fr: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }),
  fasteners_m3_mf: new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.6, roughness: 0.35, side: THREE.DoubleSide }),
  nuts_m3: new THREE.MeshStandardMaterial({ color: 0xd4d4d8, metalness: 0.88, roughness: 0.22, side: THREE.DoubleSide }),
  led_strip: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xd946ef, emissiveIntensity: 1.15, roughness: 0.3, side: THREE.DoubleSide }),
  led_strip_z2: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xd946ef, emissiveIntensity: 1.15, roughness: 0.3, side: THREE.DoubleSide }),
};

const edgeMat = new THREE.LineBasicMaterial({ color: 0x0f172a, transparent: true, opacity: 0.28 });
const highlightMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.4, roughness: 0.3, side: THREE.DoubleSide });

const instances = []; // { mesh, side, name, basePos, meta, origMat, edges }
const layerVis = Object.fromEntries(LAYER_DEFS.map(d => [d.id, d.on]));
let showEdges = true;
let explodeFrac = 0.0;
let splitFrac = 0.0;
let currentStep = 6;
let selectedObj = null;

function mirrorGeometryX(geo) {
  const g = geo.clone();
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setX(i, -pos.getX(i));
  pos.needsUpdate = true;
  if (g.index) {
    const arr = g.index.array;
    for (let i = 0; i < arr.length; i += 3) {
      const t = arr[i + 1]; arr[i + 1] = arr[i + 2]; arr[i + 2] = t;
    }
    g.index.needsUpdate = true;
  } else {
    for (let i = 0; i < pos.count; i += 3) {
      for (let k = 0; k < 3; k++) {
        const a = pos.array[(i + 1) * 3 + k];
        pos.array[(i + 1) * 3 + k] = pos.array[(i + 2) * 3 + k];
        pos.array[(i + 2) * 3 + k] = a;
      }
    }
  }
  g.computeVertexNormals();
  return g;
}

async function decodeGlb() {
  const binStr = atob(GLB_B64_GZ);
  const gzBytes = new Uint8Array(binStr.length);
  for (let i = 0; i < binStr.length; i++) gzBytes[i] = binStr.charCodeAt(i);
  const ds = new DecompressionStream('gzip');
  const stream = new Blob([gzBytes]).stream().pipeThrough(ds);
  return await new Response(stream).arrayBuffer();
}

function registerInstance(mesh, side, name, mdata) {
  mesh.castShadow = mdata.group !== 'marquee';
  mesh.receiveShadow = true;
  const origMat = mats[mdata.group] || mats.alu_frame;
  mesh.material = origMat;
  mesh.userData = { side, name, meta: mdata };
  let edges = null;
  if (!mdata.group.startsWith('fasteners') && mdata.group !== 'nuts_m3' && mdata.group !== 'plugs') {
    const eg = new THREE.EdgesGeometry(mesh.geometry, 24);
    edges = new THREE.LineSegments(eg, edgeMat);
    mesh.add(edges);
  }
  scene.add(mesh);
  instances.push({
    mesh, side, name, basePos: mesh.position.clone(), meta: mdata, origMat, edges
  });
}

function updateTransforms() {
  for (const it of instances) {
    const sx = it.side === 'left' ? -1.0 : 1.0;
    const ex = it.meta.explode || [0, 0, 0];
    const tileOff = (it.meta.tile || 0) * 55.0 * splitFrac;
    it.mesh.position.set(
      it.basePos.x + sx * ex[0] * explodeFrac,
      it.basePos.y + ex[1] * explodeFrac + AXIS_WY_THREE.y * tileOff,
      it.basePos.z + ex[2] * explodeFrac + AXIS_WY_THREE.z * tileOff
    );
    // Layer & step visibility
    let grpKey = it.meta.group;
    if (grpKey.startsWith('fasteners') || grpKey === 'nuts_m3') grpKey = 'fasteners';
    if (grpKey === 'led_strip_z2') grpKey = 'led_strip';
    const visLayer = layerVis[grpKey] !== false;
    const visSide = it.side !== 'left' || layerVis.left_wing !== false;
    const visStep = (it.meta.step || 0) <= currentStep;
    it.mesh.visible = visLayer && visSide && visStep;
    if (it.edges) it.edges.visible = showEdges;
  }
}

function setTheme(theme) {
  currentTheme = theme;
  document.body.classList.toggle('theme-dark', theme === 'dark');
  scene.background = new THREE.Color(theme === 'dark' ? 0x0b0e14 : 0xeef1f5);
  gridMajor.visible = theme !== 'dark';
  edgeMat.color.setHex(theme === 'dark' ? 0x94a3b8 : 0x0f172a);
  edgeMat.opacity = theme === 'dark' ? 0.20 : 0.28;
  const em = theme === 'dark' ? 1.35 : 0.35;
  mats.diffuser_z1.emissiveIntensity = em;
  mats.diffuser_z2.emissiveIntensity = em * 1.1;
  mats.led_strip.emissiveIntensity = theme === 'dark' ? 2.0 : 1.15;
  mats.led_strip_z2.emissiveIntensity = theme === 'dark' ? 2.0 : 1.15;
  hemi.intensity = theme === 'dark' ? 0.35 : 0.78;
  keyLight.intensity = theme === 'dark' ? 0.85 : 1.35;
  document.getElementById('btn-theme').classList.toggle('active', theme === 'dark');
}

function setLedColor(hex) {
  currentLedHex = hex;
  const c = new THREE.Color(hex);
  const tint = c.clone().lerp(new THREE.Color(0xffffff), 0.72);
  mats.diffuser_z1.color.copy(tint);
  mats.diffuser_z1.emissive.copy(c);
  mats.diffuser_z2.color.copy(tint);
  mats.diffuser_z2.emissive.copy(c);
  mats.led_strip.emissive.copy(c);
  mats.led_strip_z2.emissive.copy(c);
}

const VIEWS = {
  player_iso: { pos: [-780, 1060, 2220], target: [360, 690, 440] },
  outer_iso:  { pos: [2150, 1080, 1820], target: [640, 690, 440] },
  front:      { pos: [0, 740, 3150], target: [0, 720, 380] },
  side_p174:  { pos: [3080, 700, 440], target: [750, 700, 440] },
  top:        { pos: [0, 3200, 440], target: [0, 680, 440] },
  zoom_arm:   { pos: [280, 1280, 980], target: [740, 1140, 560] },
  zoom_foot:  { pos: [1220, 380, 620], target: [760, 200, 220] },
  full:       { pos: [-1650, 1240, 2450], target: [0, 690, 380] },
};

function setView(name) {
  const v = VIEWS[name] || VIEWS.player_iso;
  perspCam.position.set(...v.pos);
  orthoCam.position.set(...v.pos);
  controls.target.set(...v.target);
  if (activeCam === orthoCam) {
    const d = perspCam.position.distanceTo(controls.target);
    const halfH = d * Math.tan(THREE.MathUtils.degToRad(perspCam.fov / 2));
    const asp = wrap.clientWidth / wrap.clientHeight;
    orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp;
    orthoCam.top = halfH; orthoCam.bottom = -halfH;
    orthoCam.zoom = 1.0;
    orthoCam.updateProjectionMatrix();
  }
  controls.update();
  document.querySelectorAll('#topbar [data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === name));
}

function toggleOrtho(forceOrtho = null) {
  const wantOrtho = forceOrtho !== null ? forceOrtho : (activeCam === perspCam);
  const prev = activeCam;
  const target = controls.target.clone();
  if (wantOrtho && activeCam !== orthoCam) {
    const dist = prev.position.distanceTo(target);
    const halfH = dist * Math.tan(THREE.MathUtils.degToRad(perspCam.fov / 2));
    const asp = wrap.clientWidth / wrap.clientHeight;
    orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp;
    orthoCam.top = halfH; orthoCam.bottom = -halfH;
    orthoCam.zoom = 1.0;
    orthoCam.position.copy(prev.position);
    orthoCam.quaternion.copy(prev.quaternion);
    orthoCam.updateProjectionMatrix();
    activeCam = orthoCam;
  } else if (!wantOrtho && activeCam !== perspCam) {
    perspCam.position.copy(prev.position);
    perspCam.quaternion.copy(prev.quaternion);
    activeCam = perspCam;
  }
  controls.object = activeCam;
  controls.target.copy(target);
  controls.update();
  document.getElementById('btn-ortho').classList.toggle('active', activeCam === orthoCam);
}

function updateClipping() {
  if (clipAxis === 'none') {
    clipPlane.constant = 99999;
    Object.values(mats).forEach(m => { m.clippingPlanes = []; });
    document.getElementById('val-clip').textContent = '关闭';
    return;
  }
  const n = new THREE.Vector3(
    clipAxis === 'x' ? 1 : 0,
    clipAxis === 'y' ? 1 : 0,
    clipAxis === 'z' ? 1 : 0
  );
  if (clipFlip) n.negate();
  const minV = sceneBounds.min[clipAxis];
  const maxV = sceneBounds.max[clipAxis];
  const coord = minV + (maxV - minV) * clipVal;
  clipPlane.setFromNormalAndCoplanarPoint(n, new THREE.Vector3(
    clipAxis === 'x' ? coord : 0,
    clipAxis === 'y' ? coord : 0,
    clipAxis === 'z' ? coord : 0
  ));
  Object.values(mats).forEach(m => { m.clippingPlanes = [clipPlane]; });
  document.getElementById('val-clip').textContent = `${clipAxis.toUpperCase()} = ${coord.toFixed(0)} mm`;
}

// Build Layer toggles
const layerBox = document.getElementById('layer-toggles');
for (const l of LAYER_DEFS) {
  const lbl = document.createElement('label');
  lbl.className = 'layer-item';
  lbl.innerHTML = `<input type="checkbox" ${l.on ? 'checked' : ''} data-layer="${l.id}"><span class="swatch" style="background:${l.color}"></span><span>${l.label}</span>`;
  lbl.querySelector('input').addEventListener('change', (e) => {
    layerVis[l.id] = e.target.checked;
    updateTransforms();
  });
  layerBox.appendChild(lbl);
}

// Raycasting (Inspect + Two-Point CAD Ruler)
const raycaster = new THREE.Raycaster();
const ptr = new THREE.Vector2();
let measureMode = false;
let measurePts = [];
const measureGrp = new THREE.Group();
scene.add(measureGrp);
let ptrDownPos = { x: 0, y: 0 };

renderer.domElement.addEventListener('pointerdown', e => { ptrDownPos = { x: e.clientX, y: e.clientY }; });
renderer.domElement.addEventListener('pointerup', e => {
  if (e.button !== 0) return;
  if (Math.hypot(e.clientX - ptrDownPos.x, e.clientY - ptrDownPos.y) > 4) return;
  const rect = renderer.domElement.getBoundingClientRect();
  ptr.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  ptr.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(ptr, activeCam);
  const visMeshes = instances.filter(it => it.mesh.visible).map(it => it.mesh);
  const hits = raycaster.intersectObjects(visMeshes, false);
  if (!hits.length) return;
  const hit = hits[0];

  if (measureMode) {
    if (measurePts.length >= 2) {
      measurePts = [];
      measureGrp.clear();
    }
    measurePts.push(hit.point.clone());
    const sph = new THREE.Mesh(new THREE.SphereGeometry(5, 14, 14), new THREE.MeshBasicMaterial({ color: 0xf97316, depthTest: false }));
    sph.position.copy(hit.point);
    sph.renderOrder = 999;
    measureGrp.add(sph);
    if (measurePts.length === 1) {
      document.getElementById('measure-readout').innerHTML = `点 A: (${hit.point.x.toFixed(1)}, ${hit.point.y.toFixed(1)}, ${hit.point.z.toFixed(1)}) mm<br/>请点击第 2 个点 B...`;
    } else {
      const a = measurePts[0], b = measurePts[1];
      const lineGeo = new THREE.BufferGeometry().setFromPoints([a, b]);
      const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0xf97316, depthTest: false }));
      line.renderOrder = 998;
      measureGrp.add(line);
      const dist = a.distanceTo(b);
      document.getElementById('measure-readout').innerHTML =
        `<b>直线距离 L = ${dist.toFixed(2)} mm</b><br/>` +
        `ΔX=${Math.abs(b.x - a.x).toFixed(2)}  ΔY=${Math.abs(b.y - a.y).toFixed(2)}  ΔZ=${Math.abs(b.z - a.z).toFixed(2)} mm`;
    }
    return;
  }

  // Highlight selected object
  if (selectedObj) selectedObj.mesh.material = selectedObj.origMat;
  const found = instances.find(it => it.mesh === hit.object);
  if (found) {
    selectedObj = found;
    found.mesh.material = highlightMat;
    const m = found.meta;
    const sz = m.size_mm && m.size_mm.length ? `${m.size_mm.join(' × ')} mm` : '参考/紧固件';
    document.getElementById('part-info').innerHTML = `
      <span class="k">零件名</span><span><b>${found.name}</b> (${found.side === 'left' ? '左翼镜像' : found.side === 'right' ? '右翼' : '整机'})</span>
      <span class="k">说明</span><span>${m.label}</span>
      <span class="k">安装步</span><span>第 ${m.step} 步</span>
      <span class="k">H2C 盘位</span><span>${m.plate || '-'}</span>
      <span class="k">打印尺寸</span><span>${sz}</span>
      <span class="k">实体体积</span><span>${m.vol_cm3 ? m.vol_cm3 + ' cm³' : '-'}</span>
      <span class="k">STL 文件</span><span style="word-break:break-all;">${m.stl || '-'}</span>
    `;
  }
});

// UI Wiring
document.querySelectorAll('#topbar [data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
document.getElementById('btn-ortho').addEventListener('click', () => toggleOrtho());
document.getElementById('btn-edges').addEventListener('click', (e) => {
  showEdges = !showEdges; e.target.classList.toggle('active', showEdges); updateTransforms();
});
document.getElementById('btn-theme').addEventListener('click', () => setTheme(currentTheme === 'cad' ? 'dark' : 'cad'));
document.querySelectorAll('#led-colors [data-led]').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('#led-colors [data-led]').forEach(x => x.classList.remove('active'));
  b.classList.add('active'); setLedColor(b.dataset.led);
}));

const slExp = document.getElementById('sl-explode');
const slSplit = document.getElementById('sl-split');
function applyExplode(ePct, sPct) {
  explodeFrac = ePct / 100.0; splitFrac = sPct / 100.0;
  slExp.value = ePct; slSplit.value = sPct;
  document.getElementById('val-explode').textContent = `${Math.round(ePct)}%`;
  document.getElementById('val-split').textContent = `${Math.round(sPct)}%`;
  updateTransforms();
}
slExp.addEventListener('input', () => applyExplode(Number(slExp.value), Number(slSplit.value)));
slSplit.addEventListener('input', () => applyExplode(Number(slExp.value), Number(slSplit.value)));
document.getElementById('btn-exp0').addEventListener('click', () => applyExplode(0, 0));
document.getElementById('btn-exp60').addEventListener('click', () => applyExplode(65, 25));
document.getElementById('btn-exp100').addEventListener('click', () => applyExplode(100, 75));

function setStep(st) {
  currentStep = st;
  document.querySelectorAll('#step-btns [data-step]').forEach(b => b.classList.toggle('active', Number(b.dataset.step) === st));
  const info = STEPS[st] || STEPS[6];
  document.getElementById('step-desc').innerHTML = `<b>${info.title}</b><br/>${info.desc}`;
  updateTransforms();
}
document.querySelectorAll('#step-btns [data-step]').forEach(b => b.addEventListener('click', () => setStep(Number(b.dataset.step))));

let playTimer = null;
document.getElementById('btn-play').addEventListener('click', (e) => {
  if (playTimer) {
    clearInterval(playTimer); playTimer = null; e.target.textContent = '自动演示'; return;
  }
  e.target.textContent = '暂停';
  let s = 0; setStep(0);
  playTimer = setInterval(() => {
    s = (s + 1) % 7;
    setStep(s);
  }, 1900);
});

document.querySelectorAll('#clip-btns [data-clip]').forEach(b => b.addEventListener('click', () => {
  clipAxis = b.dataset.clip;
  document.querySelectorAll('#clip-btns [data-clip]').forEach(x => x.classList.toggle('active', x === b));
  updateClipping();
}));
document.getElementById('btn-clip-flip').addEventListener('click', (e) => {
  clipFlip = !clipFlip; e.target.classList.toggle('active', clipFlip); updateClipping();
});
document.getElementById('sl-clip').addEventListener('input', (e) => {
  clipVal = Number(e.target.value) / 1000.0; updateClipping();
});
document.getElementById('btn-measure').addEventListener('click', (e) => {
  measureMode = !measureMode;
  e.target.classList.toggle('active', measureMode);
  e.target.textContent = measureMode ? '退出测距' : '开启测距';
  if (!measureMode) { measurePts = []; measureGrp.clear(); }
});

window.addEventListener('resize', () => {
  const w = wrap.clientWidth, h = wrap.clientHeight;
  renderer.setSize(w, h);
  const asp = w / h;
  perspCam.aspect = asp; perspCam.updateProjectionMatrix();
  const halfH = (orthoCam.top - orthoCam.bottom) / 2;
  orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp;
  orthoCam.updateProjectionMatrix();
});

// Load GLB & Boot
const glbBuf = await decodeGlb();
const loader = new GLTFLoader();
loader.parse(glbBuf, '', (gltf) => {
  gltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    const mdata = PART_META[obj.name];
    if (!mdata) return;
    obj.updateMatrixWorld(true);
    const geo = obj.geometry.clone();
    geo.applyMatrix4(obj.matrixWorld);
    geo.computeVertexNormals();
    const rightMesh = new THREE.Mesh(geo);
    const side = mdata.mirrorable ? 'right' : 'frame';
    registerInstance(rightMesh, side, obj.name, mdata);

    if (mdata.mirrorable) {
      const leftGeo = mirrorGeometryX(geo);
      const leftMesh = new THREE.Mesh(leftGeo);
      registerInstance(leftMesh, 'left', `L_${obj.name}`, mdata);
    }
  });

  // Read URL params (?view=...&explode=...&split=...&step=...&ortho=1&theme=dark)
  const qs = new URLSearchParams(location.search);
  setTheme(qs.get('theme') === 'dark' ? 'dark' : 'cad');
  setLedColor('#d946ef');
  setStep(qs.has('step') ? Number(qs.get('step')) : 6);
  applyExplode(
    qs.has('explode') ? Number(qs.get('explode')) * 100 : 0,
    qs.has('split') ? Number(qs.get('split')) * 100 : 0
  );
  setView(qs.get('view') || 'player_iso');
  if (qs.get('ortho') === '1') toggleOrtho(true);

  document.getElementById('loading').style.display = 'none';
  document.getElementById('fps-meta').textContent = `已加载 ${instances.length} 个实测 CAD 实体（GLB ${(glbBuf.byteLength / 1024).toFixed(0)} KB）`;

  (function animate() {
    requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, activeCam);
  })();
}, (err) => {
  document.getElementById('loading').textContent = 'GLB 解析失败: ' + err;
});
</script>
</body>
</html>
"""


def main() -> None:
    glb_bytes, meta = build_glb_and_meta()
    glb_gz_b64 = base64.b64encode(gzip.compress(glb_bytes, compresslevel=9)).decode("ascii")
    meta_json = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__PART_META_JSON__", meta_json).replace("__GLB_B64_GZ__", glb_gz_b64)
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"Generated interactive Three.js CAD viewer: {HTML_PATH} ({len(html) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()

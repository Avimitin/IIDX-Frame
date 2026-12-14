"""Export 1:1 mm binary glTF 2.0 (GLB) for R6 Option-A (Dual-Sided Glowing Symmetric Clamshell Wings)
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
OUT_DIR = REPO_DIR / "02_wings_3dprint_R6_方案A"
GLB_PATH = OUT_DIR / "R6_CAD装配.glb"
HTML_PATH = OUT_DIR / "R6_CAD装配爆炸视图.html"

_spec_r5 = importlib.util.spec_from_file_location("r5_cad", SCRIPT_DIR / "生成_R5侧翼_H2C.py")
r5 = importlib.util.module_from_spec(_spec_r5)
_spec_r5.loader.exec_module(r5)

_spec_r6 = importlib.util.spec_from_file_location("r6_cad", SCRIPT_DIR / "生成_R6侧翼_方案A.py")
r6 = importlib.util.module_from_spec(_spec_r6)
_spec_r6.loader.exec_module(r6)

_spec_w5 = importlib.util.spec_from_file_location("w5", SCRIPT_DIR / "生成_R5三维装配网页.py")
w5 = importlib.util.module_from_spec(_spec_w5)
_spec_w5.loader.exec_module(w5)

FC_TO_THREE = w5.FC_TO_THREE


def tile_idx_r6(name: str) -> float:
    for prefix, val in [
        (("O1", "I1"), -2.0),
        (("O2", "I2"), -1.0),
        (("O3", "I3"), 0.0),
        (("O4", "I4"), 1.0),
        (("O5", "I5"), 2.0),
        (("D_lo1", "D_fin1", "LED_Spine1"), -1.4),
        (("D_lo2", "D_fin2", "LED_Spine2"), -0.5),
        (("D_lo3", "D_fin3", "LED_Spine3"), 0.4),
        (("D_up1",), 1.2),
        (("D_up2", "D_fin4", "LED_Spine4"), 2.0),
    ]:
        if name.startswith(prefix):
            return val
    return 0.0


def build_r6_glb_and_meta() -> tuple[bytes, dict]:
    v43 = json.loads((REPO_DIR / "01_frame" / "reference" / "完整稿_V43.json").read_text())
    cal = json.loads((SCRIPT_DIR / "R6侧翼校验.json").read_text())
    alu_world, _, _ = r5.load_v43_frame_solids()
    brk_world, brk_top_2d = r6.load_angled_brackets()
    alu_world = alu_world + brk_world
    alu_wing = r5.alu_in_wing_space(r5.FRAME_CLEARANCE)

    o_manis = r6.build_shell_halves(alu_wing, is_outer=True, brk_top_2d=brk_top_2d)
    i_manis = r6.build_shell_halves(alu_wing, is_outer=False, brk_top_2d=brk_top_2d)
    spine_manis, spine_mats = r6.build_led_spines()
    d_manis = r6.build_r6_diffusers()
    trim_manis, trim_mats = r6.build_r6_trims(alu_wing, alu_world)

    scene = trimesh.Scene()
    meta: dict[str, dict] = {}

    def add_mesh(node_name: str, tm_fc: trimesh.Trimesh, group: str,
                 explode_three: list[float], split_tile: float, step: int,
                 label: str, stl_name: str = "", plate: str = "",
                 mirrorable: bool = True, **extra) -> None:
        tm_three = w5.apply_proper_transform(tm_fc, FC_TO_THREE)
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

    plate_map = {
        "O1": "P3", "O2A": "P4", "O2B": "P5", "O3A": "P5", "O3B": "P9", "O4": "P1", "O5": "P2",
        "I1": "P9", "I2A": "P8", "I2B": "P4", "I3A": "P10", "I3B": "P8", "I4": "P7", "I5": "P6",
        "D_up1": "P12", "D_up2": "P13", "D_lo1": "P11", "D_lo2": "P11", "D_lo3": "P12",
        "D_fin1": "P11", "D_fin2": "P11", "D_fin3": "P12", "D_fin4": "P13",
        "LED_Spine1": "P12", "LED_Spine2": "P11", "LED_Spine3": "P13", "LED_Spine4": "P13",
        "Plug_M5": "P1", "Dogbone_Key": "P10",
    }

    def pspec(k: str) -> dict:
        p = cal["parts"].get(k, {})
        return {"size_mm": p.get("bed_size_mm", []), "vol_cm3": p.get("volume_cm3", 0)}

    # 1) Outer Half O (step 1: desk pre-assembled wing half -> mounted upright in Step 2)
    for k, m in o_manis.items():
        wmat = r5.w_to_world_mat(False) @ r6.bed_to_wing_outer()
        tm_fc = w5.apply_proper_transform(r5.manifold_to_trimesh(m), wmat)
        short = k.split("_")[0]
        add_mesh(short, tm_fc, "shell_o", [235.0, 0.0, 0.0], tile_idx_r6(short), 1,
                 f"{short} 外半壳（24.5 mm 加厚槽口边 + 避让60°/120°长角码 + 8颗工字扣盲槽 + 45°免胶卡扣 + M5×12沉孔）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))

    # 2) Inner Half I (step 3: desk pre-assembled rigid inner half wing)
    for k, m in i_manis.items():
        wmat = r5.w_to_world_mat(False) @ r6.bed_to_wing_inner()
        tm_fc = w5.apply_proper_transform(r5.manifold_to_trimesh(m), wmat)
        short = k.split("_")[0]
        add_mesh(short, tm_fc, "shell_i", [-285.0, 0.0, 0.0], tile_idx_r6(short), 3,
                 f"{short} 内半壳（22 mm 错缝对扣 + 8颗工字扣盲槽 + 45°免胶卡扣 + 16只套筒 + 13.5mm深沉孔×13颗M3×16）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))

    # 3) White Center LED Spine (step 1: snapped onto O & locked with 2x M3x16 on desk!)
    for k, m in spine_manis.items():
        tm_fc = w5.apply_proper_transform(r5.manifold_to_trimesh(m), spine_mats[k])
        short = "_".join(k.split("_")[:2])
        add_mesh(short, tm_fc, "led_spine", [-25.0, 0.0, 0.0], tile_idx_r6(short), 1,
                 f"{short} 白色纯直拼图灯脊（wx=236 0°零侧弯 + 3处拼图燕尾扣 + 14销定位 + 2颗M3×16桌面防脱锁紧）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))

    # 4) Dual-sided Opal Diffusers: Outer (step 1), Inner (step 3) + 7mm Protruding T-Blade D_fin1..4 (step 2)
    d_out_mat = r5.w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, (r6.X_OUTER - 1.5) - r5.X_ZERO], [0, 0, 0, 1]
    ], dtype=np.float64)
    d_in_mat = r5.w_to_world_mat(False) @ np.array([
        [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, (r6.X_INNER + 1.5) - r5.X_ZERO], [0, 0, 0, 1]
    ], dtype=np.float64)
    for k, m in d_manis.items():
        short = "_".join(k.split("_")[:2])
        if k.startswith("D_fin"):
            tm_fin = w5.apply_proper_transform(r5.manifold_to_trimesh(m), r5.w_to_world_mat(False))
            add_mesh(short, tm_fin, "diffuser_fin", [0.0, -70.0, 165.0], tile_idx_r6(short), 2,
                     f"{short} 前锋 7mm 凸出 T 字导光刃（第2步外翼上架后卡入前槽，靠主腔 8 窗余光即亮）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))
            continue
        tm_out = w5.apply_proper_transform(r5.manifold_to_trimesh(m), d_out_mat)
        add_mesh(f"{short}_OUT", tm_out, "diffuser_out", [145.0, 0.0, 0.0], tile_idx_r6(short), 1,
                 f"{short} 外侧导光板（1.2mm 实心乳白 PETG，第1步桌面按入45°免胶卡扣）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))
        tm_in = w5.apply_proper_transform(r5.manifold_to_trimesh(m), d_in_mat)
        add_mesh(f"{short}_IN", tm_in, "diffuser_in", [-180.0, 0.0, 0.0], tile_idx_r6(short), 3,
                 f"{short} 内侧导光板（1.2mm 实心乳白 PETG，第3步桌面直接按入I壳45°免胶卡扣）", f"{k}.stl", plate_map.get(short, ""), **pspec(k))

    # 5) WS2815 Dual-sided Ribbon (folded at top 7-hook, X=765-2.4 & X=765+2.4) + Optional Front Ribbon
    spine_pts_w = [r5.fwd_z_to_w(f, z) for f, z in r6.SPINE_PATH_FZ]
    led_in = w5.make_ribbon_fc(spine_pts_w, width=8.0, x_local=(r6.X_MID - 2.4) - r5.X_ZERO, thick_x=1.4)
    add_mesh("WS2815_Inner", led_in, "led_strip", [-85.0, 0.0, 0.0], 0.0, 1,
             "WS2815 灯带内面（纯直 0.906 m 零侧弯，距内导光板 16.5 mm）")
    led_out = w5.make_ribbon_fc(spine_pts_w, width=8.0, x_local=(r6.X_MID + 2.4) - r5.X_ZERO, thick_x=1.4)
    add_mesh("WS2815_Outer", led_out, "led_strip", [65.0, 0.0, 0.0], 0.0, 1,
             "WS2815 灯带外面（顶端对折纯直 0.906 m，总长 1.82 m ≤ 2m 整条免焊，距外导光板 19.0 mm）")
    led_front = w5.make_ribbon_wx_face_fc(
        r6.FIN_WX_IN + 1.0, r6.FIN_WY_MIN + 5.0, r6.FIN_WY_MAX - 5.0,
        r6.X_MID - r5.X_ZERO, w_x=8.0, thick_wx=1.4,
    )
    add_mesh("WS2815_Front_Opt", led_front, "led_front_opt", [0.0, -40.0, 100.0], 0.0, 2,
             "WS2815 前锋补灯（选配，约 0.95 m 接主灯尾，贴入预留前槽即三面同等爆亮）")

    # 6) Internal Wiring Harness Visualization + 16x Dogbone Keys (O:8 + I:8) + Flush M5 Plugs (5x)
    def wing_pt_fc(wx: float, wy: float, x_global: float) -> np.ndarray:
        p4 = r5.w_to_world_mat(False) @ np.array([wx, wy, x_global - r5.X_ZERO, 1.0])
        return p4[:3]

    wire_parts: list[trimesh.Trimesh] = []
    for chain in [
        [
            (236.0, 316.0, r6.X_INNER + 6.8),
            (215.0, 260.0, r6.X_INNER + 6.8),
            (150.0, 195.0, r6.X_INNER + 6.8),
            (150.0, 195.0, r6.X_MID),
            (132.0, 122.0, r6.X_MID),
            (82.0, 95.0, r6.X_MID),
        ],
        [
            (333.0, 298.0, r6.X_INNER + 6.8),
            (328.0, 265.0, r6.X_INNER + 6.8),
            (288.0, 248.0, r6.X_INNER + 6.8),
            (215.0, 260.0, r6.X_INNER + 6.8),
        ],
    ]:
        pts_fc = [wing_pt_fc(*pt) for pt in chain]
        for pa, pb in zip(pts_fc[:-1], pts_fc[1:]):
            mat_seg, L_seg = w5.align_mat_between_points(pa, pb)
            seg_tm = w5.apply_proper_transform(r5.manifold_to_trimesh(md.Manifold.cylinder(L_seg, 2.3, 2.3, 14)), mat_seg)
            wire_parts.append(seg_tm)
        for pj in pts_fc:
            sph_tm = r5.manifold_to_trimesh(md.Manifold.sphere(2.3, 12).translate(pj.tolist()))
            wire_parts.append(sph_tm)
    add_mesh("Wire_Harness", trimesh.util.concatenate(wire_parts), "wire_harness", [-45.0, -25.0, 0.0], -2.0, 1,
             "内部贯通走线束示意（跨越360斜撑过线桥 → 底部JST插头收纳仓 → 底面后口引出）")

    key_raw = r5.manifold_to_trimesh(trim_manis["Dogbone_Key_外壳前条锁扣"])
    for idx_k, (kx, ky) in enumerate(r6.DOGBONE_O_SEAMS):
        kmat = r5.w_to_world_mat(False) @ np.array([
            [1.0, 0.0, 0.0, kx],
            [0.0, 1.0, 0.0, ky],
            [0.0, 0.0, -1.0, (r6.X_OUTER - 7.1) - r5.X_ZERO],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        tm_key = w5.apply_proper_transform(key_raw, kmat)
        tid_k = -1.5 + float(idx_k // 2)
        add_mesh(f"Dogbone_Key_O_{idx_k + 1}", tm_key, "dogbone", [175.0, 0.0, 0.0], tid_k, 1,
                 "3D打印工字燕尾暗扣（第1步桌面按入外半壳全部 4 道接缝前/后盲槽，将 O1–O5 锁成整片刚性外半翼）",
                 "Dogbone_Key_外壳前条锁扣.stl", "P10", **pspec("Dogbone_Key_外壳前条锁扣"))
    for idx_k, (kx, ky) in enumerate(r6.DOGBONE_I_SEAMS):
        kmat = r5.w_to_world_mat(False) @ np.array([
            [1.0, 0.0, 0.0, kx],
            [0.0, 1.0, 0.0, ky],
            [0.0, 0.0, 1.0, (r6.X_INNER + 4.6) - r5.X_ZERO],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        tm_key = w5.apply_proper_transform(key_raw, kmat)
        tid_k = -1.5 + float(idx_k // 2)
        add_mesh(f"Dogbone_Key_I_{idx_k + 1}", tm_key, "dogbone", [-215.0, 0.0, 0.0], tid_k, 3,
                 "3D打印工字燕尾暗扣（第3步桌面按入内半壳全部 4 道接缝前/后盲槽，将 I1–I5 锁成整片刚性内半翼）",
                 "Dogbone_Key_外壳前条锁扣.stl", "P10", **pspec("Dogbone_Key_外壳前条锁扣"))

    plug_raw = r5.manifold_to_trimesh(trim_manis["Plug_M5_螺孔封盖"])
    for idx_p, wy in enumerate(r6.R6_M5_WYS):
        pmat = r5.w_to_world_mat(False) @ np.array([
            [1.0, 0.0, 0.0, 75.0],
            [0.0, 1.0, 0.0, wy],
            [0.0, 0.0, -1.0, r6.X_OUTER - r5.X_ZERO],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        tm_fc = w5.apply_proper_transform(plug_raw, pmat)
        tid = float(w5.tile_idx_from_wy(wy) - 2)
        add_mesh(f"Plug_M5_{idx_p + 1}", tm_fc, "plugs", [395.0, 0.0, 0.0], tid, 2,
                 "Plug_M5 外侧 M5×12 沉头孔平齐封盖（Ø10.54×1.95mm，留 0.15mm 净空不顶螺头）", "Plug_M5_螺孔封盖.stl", "P1", **pspec("Plug_M5_螺孔封盖"))

    # 7) 5x (M5x12 + Ø10 Washer + Boat T-Nut), 2x Desktop Spine Anchor M3x16, 13x Closure M3x16
    for idx_b, wy in enumerate(r6.R6_M5_WYS):
        fwd, z = r5.w_to_fwd_z(75.0, wy)
        p_outer = np.array([r6.X_OUTER - 8.35 + 4.5, -fwd, z])
        bolt = w5.make_socket_screw_fc(p_outer, np.array([-1.0, 0.0, 0.0]), 4.5, 12.0, 4.25, 2.6)
        tid = float(w5.tile_idx_from_wy(wy) - 2)
        add_mesh(f"M5x12_Spine_{idx_b + 1}", bolt, "fasteners_m5", [330.0, 0.0, 0.0], tid, 1,
                 "M5×12 杯头内六角 + Ø10×1 窄平垫（无弹片船型螺母桌面穿过O壳预拧 2 圈带上来，立柱锁紧时拉平至 0mm）")
        tnut_mat = r5.w_to_world_mat(False) @ np.array([
            [1.0, 0.0, 0.0, 75.0],
            [0.0, 1.0, 0.0, wy],
            [0.0, 0.0, 1.0, (769.6) - r5.X_ZERO],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
        tnut_tm = w5.apply_proper_transform(r5.manifold_to_trimesh(r5.box3(-5.0, -2.6, 5.0, 2.6, 0.0, 3.8)), tnut_mat)
        add_mesh(f"Boat_TNut_{idx_b + 1}", tnut_tm, "fasteners_m5", [285.0, 0.0, 0.0], tid, 1,
                 "欧标 2020 槽 6 M5 后装螺母（无弹片船型螺母预拧 2 圈推进槽口旋转 90° 卡死；若用带钢珠弹性螺母则先滚入立柱）")

    pillar_pts_all = [pt for pair in r6.get_spine_pillar_points() for pt in pair]
    for k_sa, idx_p in enumerate(sorted(r6.SPINE_ANCHOR_INDICES)):
        wx, wy = pillar_pts_all[idx_p]
        fwd, z = r5.w_to_fwd_z(wx, wy)
        p_outer = np.array([r6.X_MID - 1.2 - 2.6, -fwd, z])
        bolt = w5.make_socket_screw_fc(p_outer, np.array([1.0, 0.0, 0.0]), 2.6, 16.0, 2.75, 1.5)
        add_mesh(f"M3x16_Spine_{k_sa + 1}", bolt, "fasteners_m3", [-25.0, 0.0, 0.0], 0.0, 1,
                 "M3×16 灯脊桌面防脱螺丝（第1步桌面将拼好灯脊锁死在O壳上下两端立柱，竖起上架不松脱）")

    for idx_m, (wx, wy) in enumerate(r6.M3_IO_POINTS):
        fwd, z = r5.w_to_fwd_z(wx, wy)
        p_outer = np.array([r6.X_INNER + 10.95, -fwd, z])
        bolt = w5.make_socket_screw_fc(p_outer, np.array([1.0, 0.0, 0.0]), 2.6, 16.0, 2.75, 1.5)
        tid = -2.0 if wy < 315 else (-1.0 if wy < 555 else (0.0 if wy < 775 else (1.0 if wy < 1005 else 2.0)))
        add_mesh(f"M3x16_IO_{idx_m + 1}", bolt, "fasteners_m3", [-380.0, 0.0, 0.0], tid, 4,
                 "M3×16 合壳螺丝（I 壳 13.5mm 深沉孔，有效攻入 O 壳 7.75mm，零螺母）")

    # 8) V43 Frame, 90° + Real 60°/120° Angled Gusset Brackets, Controller, Marquee
    def pt_fc(p: dict[str, float]) -> np.ndarray:
        return np.array([p["x"], -p["z"], p["y"] - 90.0], dtype=np.float64)

    for idx_e, e in enumerate(v43["entities"]):
        et = e.get("type")
        ename = e.get("name", f"ent_{idx_e}")
        if et == "Profile":
            sp, ep = pt_fc(e["sp"]), pt_fc(e["ep"])
            sec = 30.0 if "3030" in e.get("model", "") else 20.0
            mat, L = w5.align_mat_between_points(sp, ep)
            bar = r5.manifold_to_trimesh(r5.box3(-sec / 2, -sec / 2, sec / 2, sec / 2, 0.0, L))
            add_mesh(f"ALU_{idx_e}", w5.apply_proper_transform(bar, mat), "alu_frame", [0, 0, 0], 0.0, 0,
                     f"V43 铝型材：{ename}", mirrorable=False)
        elif et in ("SlotSlotConnector", "SlotEdgeConnector"):
            p = pt_fc(e["position"])
            sz = 28.0 if "3030" in e.get("model", "") else 20.0
            brk = r5.manifold_to_trimesh(r5.box3(p[0] - sz / 2, p[1] - sz / 2, p[0] + sz / 2, p[1] + sz / 2, p[2] - sz / 2, sz))
            add_mesh(f"BRK_{idx_e}", brk, "brackets", [0, 0, 0], 0.0, 0,
                     f"V43 角码：{ename}", mirrorable=False)

    brk_data = json.loads((REPO_DIR / "_legacy_archive" / "cad" / "rev_o" / "final_review" / "侧装板试样" / "60与120度成对角码试装.json").read_text())
    for idx_b, it in enumerate(brk_data):
        nm = it["name"]
        if not any(k in nm for k in ("60度", "120度", "紧固件")):
            continue
        pts = np.array(it["positions"], dtype=np.float64)
        tris = np.array(it["triangles"], dtype=np.int32)
        pts_fc = np.column_stack([pts[:, 0], -pts[:, 2], pts[:, 1] - 90.0])
        tm_brk = trimesh.Trimesh(vertices=pts_fc, faces=tris, process=True)
        if tm_brk.volume < 0:
            tm_brk.invert()
        add_mesh(f"BRK_ANG_{idx_b}", tm_brk, "brackets", [0, 0, 0], 0.0, 0,
                 f"外购欧标斜角码：{nm}（60°长65×15 / 120°长60×15 + M5×12，O/I壳内避让槽已实测0.000mm³干涉）", mirrorable=False)

    ctrl_tm = r5.manifold_to_trimesh(r5.box3(-729.0, -441.5, 729.0, -78.5, 147.0, 110.0))
    add_mesh("RED_LMS_Controller", ctrl_tm, "controller", [0, 0, 0], 0.0, 0,
             "RED-LMS 手台（1458×363×110 mm）", mirrorable=False)

    marq_box = r5.manifold_to_trimesh(r5.box3(-690.0, -135.0, 690.0, 135.0, -42.0, 84.0))
    rot_m = np.eye(4); th = math.radians(-30.0)
    rot_m[1, 1] = math.cos(th); rot_m[1, 2] = -math.sin(th)
    rot_m[2, 1] = math.sin(th); rot_m[2, 2] = math.cos(th)
    rot_m[1, 3] = -465.0; rot_m[2, 3] = 1265.0
    add_mesh("R4_Marquee_1380", w5.apply_proper_transform(marq_box, rot_m), "marquee", [0, 0, 0], 0.0, 0,
             "R4 窄化顶牌箱（1380 mm）", mirrorable=False)

    glb_bytes = scene.export(file_type="glb")
    GLB_PATH.write_bytes(glb_bytes)
    print(f"Exported R6 GLB: {GLB_PATH} ({len(glb_bytes) / 1024:.1f} KB, gzip={len(gzip.compress(glb_bytes)) / 1024:.1f} KB), parts={len(meta)}")
    return glb_bytes, meta


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>IIDX Lightning R6 方案A · 双面发光极简双半壳 CAD 装配台</title>
<style>
  :root {
    --bg: #eef1f5; --panel: rgba(255,255,255,0.92); --panel-border: rgba(15,23,42,0.12);
    --text: #0f172a; --muted: #475569; --accent: #059669; --accent-soft: rgba(5,150,105,0.12); --chip-bg: #f1f5f9;
  }
  body.theme-dark {
    --bg: #0b0e14; --panel: rgba(17,22,33,0.90); --panel-border: rgba(148,163,184,0.18);
    --text: #f1f5f9; --muted: #94a3b8; --accent: #a855f7; --accent-soft: rgba(168,85,247,0.20); --chip-bg: #1e293b;
  }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; width:100%; height:100%; overflow:hidden; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif; background:var(--bg); color:var(--text); font-size:12px; }
  #canvas-wrap { position:fixed; inset:0; }
  .hud { position:fixed; z-index:10; background:var(--panel); backdrop-filter:blur(12px); border:1px solid var(--panel-border); border-radius:10px; box-shadow:0 8px 28px rgba(0,0,0,0.12); }
  #topbar { top:10px; left:10px; right:10px; padding:8px 12px; display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; }
  .brand { display:flex; align-items:center; gap:10px; font-weight:700; font-size:13px; }
  .badge { font-size:11px; padding:2px 7px; border-radius:99px; background:var(--accent-soft); color:var(--accent); font-weight:600; }
  .btn-row { display:flex; flex-wrap:wrap; gap:4px; align-items:center; }
  button { border:1px solid var(--panel-border); background:var(--chip-bg); color:var(--text); padding:4px 9px; border-radius:6px; font-size:11.5px; cursor:pointer; font-weight:500; }
  button:hover { border-color:var(--accent); color:var(--accent); }
  button.active { background:var(--accent); color:#fff; border-color:var(--accent); }
  #left-panel { top:62px; left:10px; bottom:10px; width:300px; padding:10px 12px; overflow-y:auto; display:flex; flex-direction:column; gap:10px; }
  #right-panel { top:62px; right:10px; width:276px; max-height:calc(100% - 72px); padding:10px 12px; overflow-y:auto; display:flex; flex-direction:column; gap:10px; }
  .sec-title { font-size:11px; font-weight:700; text-transform:uppercase; color:var(--muted); margin:0 0 6px; display:flex; justify-content:space-between; align-items:center; }
  .card { border:1px solid var(--panel-border); border-radius:8px; padding:8px 9px; background:rgba(128,128,128,0.03); }
  label.slider-row { display:flex; flex-direction:column; gap:3px; margin-bottom:6px; font-size:11.5px; }
  label.slider-row span { display:flex; justify-content:space-between; font-weight:600; }
  input[type="range"] { width:100%; accent-color:var(--accent); cursor:pointer; }
  .step-box { background:var(--accent-soft); border:1px solid rgba(16,185,129,0.25); border-radius:7px; padding:8px; line-height:1.5; font-size:11.5px; }
  .layer-list { display:grid; grid-template-columns:1fr 1fr; gap:4px; }
  .layer-item { display:flex; align-items:center; gap:5px; font-size:11.5px; padding:3px 5px; border-radius:5px; background:var(--chip-bg); cursor:pointer; }
  .swatch { width:9px; height:9px; border-radius:2px; flex-shrink:0; }
  .kv { display:grid; grid-template-columns:68px 1fr; gap:3px 6px; font-size:11.5px; }
  .kv .k { color:var(--muted); }
  #measure-readout { font-family:ui-monospace,Menlo,monospace; font-size:11.5px; line-height:1.5; background:var(--chip-bg); padding:6px 8px; border-radius:6px; }
  #bottom-hint { bottom:10px; left:320px; right:296px; padding:6px 12px; display:flex; justify-content:space-between; align-items:center; font-size:11px; color:var(--muted); }
  #loading { position:fixed; inset:0; z-index:99; display:flex; align-items:center; justify-content:center; background:var(--bg); font-size:14px; font-weight:600; }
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
<div id="loading">正在加载 R6 方案 A 1:1 mm 实测三维装配模型...</div>
<div id="canvas-wrap"></div>

<div id="topbar" class="hud">
  <div class="brand">
    <span>IIDX R6 方案A · 纯平极简+7mm光刃</span>
    <span class="badge">60°/120°角码避让 · 桌面整片预组(16燕尾扣+船型母) · PETG质感 · 2.91kg/侧</span>
  </div>
  <div class="btn-row">
    <button data-view="player_iso" class="active">内侧 3/4</button>
    <button data-view="outer_iso">外侧 3/4</button>
    <button data-view="front">正面</button>
    <button data-view="side_p174">右侧 P.174</button>
    <button data-view="top">俯视</button>
    <button data-view="zoom_spine">中脊立柱特写</button>
    <button data-view="zoom_arm">顶臂</button>
    <button data-view="zoom_foot">底脚</button>
    <button data-view="full">整机</button>
    <span style="width:1px;height:18px;background:var(--panel-border);margin:0 4px;"></span>
    <button id="btn-ortho">正交</button>
    <button id="btn-petg" class="active">PETG 质感</button>
    <button id="btn-edges">边线</button>
    <button id="btn-theme">暗房通电</button>
  </div>
</div>

<div id="left-panel" class="hud">
  <div class="card">
    <div class="sec-title">双轴对称爆炸控制</div>
    <label class="slider-row">
      <span>横向对扣爆炸（I ← 中脊 → O）<b id="val-explode">0%</b></span>
      <input id="sl-explode" type="range" min="0" max="100" value="0" />
    </label>
    <label class="slider-row">
      <span>纵向砖缝爆炸（看 O/I 错位 45mm）<b id="val-split">0%</b></span>
      <input id="sl-split" type="range" min="0" max="100" value="0" />
    </label>
    <div class="btn-row">
      <button id="btn-exp0">合拢</button>
      <button id="btn-exp65">爆炸 70%</button>
      <button id="btn-exp100">全拆解</button>
    </div>
  </div>

  <div class="card">
    <div class="sec-title">
      <span>桌面预组 → 上架 4 步演练</span>
      <button id="btn-play" style="padding:2px 8px;">自动演示</button>
    </div>
    <div class="btn-row" id="step-btns" style="margin-bottom:6px;">
      <button data-step="4" class="active">完成</button>
      <button data-step="0">0 机架角码</button>
      <button data-step="1">1 桌面外翼</button>
      <button data-step="2">2 上架M5+刃</button>
      <button data-step="3">3 桌面内翼</button>
      <button data-step="4">4 合盖M3</button>
    </div>
    <div id="step-desc" class="step-box"></div>
  </div>

  <div class="card">
    <div class="sec-title">实时 CAD 剖切面（看中心灯脊与 16.5mm 混光腔）</div>
    <div class="btn-row" id="clip-btns" style="margin-bottom:6px;">
      <button data-clip="none" class="active">关闭</button>
      <button data-clip="x">X 纵剖</button>
      <button data-clip="y">Y 水平剖</button>
      <button data-clip="z">Z 前后剖</button>
      <button id="btn-clip-flip">反向</button>
    </div>
    <label class="slider-row" style="margin-bottom:0;">
      <span>剖切面坐标 <b id="val-clip">关闭</b></span>
      <input id="sl-clip" type="range" min="0" max="1000" value="500" />
    </label>
  </div>

  <div class="card">
    <div class="sec-title">图元开关与灯色</div>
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
    <div class="sec-title">零件检验器（点击模型）</div>
    <div id="part-info" class="kv"><span class="k">选中零件</span><span>未选中</span></div>
  </div>
  <div class="card">
    <div class="sec-title"><span>两点精确测距 (mm)</span><button id="btn-measure" style="padding:2px 8px;">开启测距</button></div>
    <div id="measure-readout">点击「开启测距」后，左键依次点击两点即得实时毫米间距。</div>
  </div>
  <div class="card">
    <div class="sec-title">R6 方案 A 核验重点</div>
    <div style="font-size:11.5px;line-height:1.55;color:var(--muted);">
      1. <b>桌面整片预组 + 16 颗工字燕尾扣</b>：O1–O5（8扣含顶缝O4↔O5）与 I1–I5（8扣）全在桌面锁成整翼，桌面一并按好全部导光板并用 2 颗 M3×16 锁死直灯脊。<br/>
      2. <b>60°/120° 长角码真机避让 + 预拧船型螺母</b>：右上斜撑 65×15/60×15 角码留有 10mm 深避让槽；O 壳预带 5 颗 M5×12+Ø10 窄平垫+无弹片船型螺母（预拧 2 圈）直接推进立柱槽口锁死拉平（带滚珠弹性螺母可先滚入立柱）。<br/>
      3. <b>0.20mm 层纹 & PEI 磨砂 PETG 质感</b>：右上角「PETG 质感」实时模拟拓竹 Textured PEI 热床颗粒、侧面 0.2mm FDM 层纹、半透乳白 PETG 中心扩散光效。<br/>
      4. <b>现有 2 条 2m WS2815 免再购</b>：纯直折返总长 1.82m（留 18cm 余量），刷入 180 灯 / 0.68 亮度固件即安全直驱。
    </div>
  </div>
</div>

<div id="bottom-hint" class="hud">
  <span>左键旋转 · 右键平移 · 滚轮缩放 · 左键点击选件 / 测距（1 unit = 1.000 mm）</span>
  <span id="fps-meta">R6 方案 A · 0.000 mm³ 实测碰撞</span>
</div>

<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';

const PART_META = __PART_META_JSON__;
const GLB_B64_GZ = "__GLB_B64_GZ__";
const AXIS_WY_THREE = new THREE.Vector3(0, Math.sqrt(3) / 2, 0.5);

const STEPS = [
  { title: "第 0 步：V43 铝型材立架 + 60°/120° 长角码 + 手台", desc: "使用你已采购的 65×15 (60°) 与 60×15 (120°) 固定角码组好立架；先不放 M5 螺母（会在第 1 步先拧在翼壳背面带上来）。" },
  { title: "第 1 步：桌面拼好整片外翼 + 导光板 + 灯脊 + 预拧船型螺母", desc: "先捅穿沉孔底0.2mm支撑膜；平放桌面按入 8 颗工字燕尾扣（含 O4↔O5 顶缝）锁死 O1–O5 → 按入 5 块外导光板 → 拼好直脊贴满 1.82m 灯带并用 2 颗 M3×16 锁在两端柱 → 5 颗 M5×12+Ø10 窄平垫穿过 O 壳背面预拧船型螺母 2 圈。" },
  { title: "第 2 步：外翼整片推入立架槽口锁紧 M5 + 放前锋光刃", desc: "拎起外翼贴合 1190 主梁，将 5 颗船型螺母长边顺槽推进 6.2mm 槽口（若用带滚珠弹性螺母则先滚入立柱），逐颗拧紧自动横转 90° 并把外壳拉平贴紧（0mm 缝），扣上 Ø10.54×1.95mm Plug_M5；前槽卡入光刃并贴美纹纸防倾。" },
  { title: "第 3 步：桌面拼好整片内翼 I1–I5（8 颗燕尾扣 + 5 块内导光板）", desc: "同法在桌面按入 8 颗工字扣锁紧 I1–I5，并按入全部 5 块内侧导光板（45° 免胶卡扣防脱落），然后整片跨过 360 斜撑直接对准 9 根定位销合拢。" },
  { title: "第 4 步：拧齐 13 颗 M3×16 合壳螺丝，总装完工", desc: "I 壳 13.5mm 深沉孔内锁紧 13 颗 M3×16（有效攻入 O 壳 7.75mm），16 只套筒同步压死灯脊、D_fin T 根自锁；接通 2m 灯带试光！" },
];

const LAYER_DEFS = [
  { id: "alu_frame", label: "V43 铝型材", color: "#94a3b8", on: true },
  { id: "brackets", label: "90°/60°/120°角码", color: "#64748b", on: true },
  { id: "controller", label: "手台 RED-LMS", color: "#475569", on: true },
  { id: "marquee", label: "R4 窄顶牌", color: "#6b21a8", on: true },
  { id: "shell_o", label: "O1–O5 外半壳", color: "#222733", on: true },
  { id: "shell_i", label: "I1–I5 内半壳", color: "#343b4a", on: true },
  { id: "diffuser_out", label: "外侧导光板", color: "#d946ef", on: true },
  { id: "diffuser_in", label: "内侧导光板", color: "#e879f9", on: true },
  { id: "diffuser_fin", label: "7mm 凸出光刃", color: "#c026d3", on: true },
  { id: "led_spine", label: "纯直拼图灯脊", color: "#f8fafc", on: true },
  { id: "led_strip", label: "WS2815 双面灯带", color: "#f0abfc", on: true },
  { id: "led_front_opt", label: "前锋补灯(选配)", color: "#f5d0fe", on: false },
  { id: "wire_harness", label: "内部走线通道示意", color: "#38bdf8", on: true },
  { id: "plugs", label: "Plug/16×燕尾扣", color: "#f59e0b", on: true },
  { id: "fasteners", label: "5×M5船母/15×M3", color: "#e2e8f0", on: true },
  { id: "left_wing", label: "左翼镜像整组", color: "#10b981", on: true },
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
controls.enableDamping = true; controls.dampingFactor = 0.08;

const hemi = new THREE.HemisphereLight(0xffffff, 0x475569, 0.78);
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
const fillLight = new THREE.DirectionalLight(0xdbeafe, 0.58);
fillLight.position.set(-1800, 1000, -1400);
scene.add(fillLight);

const gridMajor = new THREE.GridHelper(3200, 32, 0x94a3b8, 0xcbd5e1);
gridMajor.position.set(0, 114, 320);
scene.add(gridMajor);
const shadowFloor = new THREE.Mesh(new THREE.PlaneGeometry(5000, 5000), new THREE.ShadowMaterial({ opacity: 0.14 }));
shadowFloor.rotation.x = -Math.PI / 2; shadowFloor.position.y = 113.5; shadowFloor.receiveShadow = true;
scene.add(shadowFloor);

const clipPlane = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 99999);
let clipAxis = 'none', clipFlip = false, clipVal = 0.5;
const sceneBounds = { min: new THREE.Vector3(-1200, 0, -1000), max: new THREE.Vector3(1200, 1500, 600) };

let currentTheme = 'cad';
let petgMode = true;
const petgUniforms = {
  uPetgMode: { value: 1.0 },
  uFrontOpt: { value: 0.0 },
};

function createPetgMaterial(kind, baseOpts) {
  const mat = new THREE.MeshPhysicalMaterial(baseOpts);
  mat.customProgramCacheKey = () => `petg_${kind}_v1`;
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uPetgMode = petgUniforms.uPetgMode;
    shader.uniforms.uFrontOpt = petgUniforms.uFrontOpt;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
varying vec3 vPetgPos;
varying vec3 vPetgNorm;
varying vec3 vAxisX;
varying vec3 vAxisY;
varying vec3 vAxisZ;`)
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
vPetgPos = position;
vPetgNorm = normalize(objectNormal);
vAxisX = normalize(normalMatrix * vec3(1.0, 0.0, 0.0));
vAxisY = normalize(normalMatrix * vec3(0.0, 1.0, 0.0));
vAxisZ = normalize(normalMatrix * vec3(0.0, 0.0, 1.0));`);

    const kindId = (kind === 'black_pei') ? 1 : (kind === 'white_pei') ? 2 : (kind === 'diffuser_panel') ? 3 : 4;
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
uniform float uPetgMode;
uniform float uFrontOpt;
varying vec3 vPetgPos;
varying vec3 vPetgNorm;
varying vec3 vAxisX;
varying vec3 vAxisY;
varying vec3 vAxisZ;

vec2 petgHash2(vec2 p) {
  p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
  return fract(sin(p) * 43758.5453);
}
float petgPebble(vec2 x) {
  vec2 n = floor(x), f = fract(x);
  float dMin = 8.0;
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      vec2 g = vec2(float(i), float(j));
      vec2 o = petgHash2(n + g);
      vec2 r = g + o - f;
      float d = dot(r, r);
      dMin = min(dMin, d);
    }
  }
  return sqrt(dMin);
}`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
if (uPetgMode > 0.5) {
  vec3 absN = abs(vPetgNorm);
  float pxScale = max(fwidth(vPetgPos.x), 0.001);
  float detailVis = smoothstep(0.55, 0.06, pxScale);
  float yzScale = max(max(fwidth(vPetgPos.y), fwidth(vPetgPos.z)), 0.001);
  float grainVis = smoothstep(0.65, 0.08, yzScale);
  vec3 localBump = vec3(0.0);
  if (absN.x > 0.78) {
    if (${kindId} == 1) {
      // Bambu Textured PEI powder-coat micro-pebble normal perturbation (~0.32 mm cells)
      vec2 uvPei = vPetgPos.yz * 3.1;
      float g0 = petgPebble(uvPei);
      float gx = petgPebble(uvPei + vec2(0.18, 0.0)) - g0;
      float gy = petgPebble(uvPei + vec2(0.0, 0.18)) - g0;
      localBump = vec3(0.0, -gx, -gy) * 0.48 * grainVis;
    } else {
      // 45-deg 0.42 mm Monotonic PETG print lines on white spine & translucent diffusers
      float diag = (vPetgPos.y + vPetgPos.z) * 10.58; // 2*pi / (0.42 * sqrt(2))
      float wave = cos(diag) * 0.14 * grainVis;
      localBump = vec3(0.0, wave, wave);
    }
  } else {
    // True 0.20 mm pitch FDM layer ridges along print-Z axis (Three.js X)
    float rid = cos(vPetgPos.x * 31.4159265);
    localBump.x = rid * ((${kindId} >= 3) ? 0.16 : 0.24) * detailVis;
  }
  vec3 bumpView = vAxisX * localBump.x + vAxisY * localBump.y + vAxisZ * localBump.z;
  normal = normalize(normal + bumpView);
}`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
if (uPetgMode > 0.5 && ${kindId} == 1) {
  float yzScaleR = max(max(fwidth(vPetgPos.y), fwidth(vPetgPos.z)), 0.001);
  float grainVisR = smoothstep(0.65, 0.08, yzScaleR);
  if (abs(vPetgNorm.x) > 0.78) {
    float cell = petgPebble(vPetgPos.yz * 3.1);
    roughnessFactor = clamp(roughnessFactor + (cell - 0.55) * 0.22 * grainVisR, 0.22, 0.68);
  }
}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
if (uPetgMode > 0.5 && ${kindId} >= 3) {
  // Wing (wx, wy) projection in mm for realistic PETG diffusion gradient from LED_Spine (wx=236) & bounce windows
  float dyW = -vPetgPos.z - 53.1269;
  float dzW =  vPetgPos.y - 199.9815;
  float wxMM = dyW * (-0.8660254) + dzW * (-0.5);
  float infillMod = 0.96 + 0.04 * sin((vPetgPos.y + vPetgPos.z) * 10.58);
  if (${kindId} == 3) {
    float distSpine = abs(wxMM - 236.0);
    float coreGain = mix(1.16, 0.80, smoothstep(0.0, 42.0, distSpine));
    totalEmissiveRadiance *= coreGain * infillMod;
  } else {
    float tipFade = mix(0.95, 0.62, smoothstep(340.0, 354.0, wxMM));
    float optBoost = mix(0.68, 1.12, uFrontOpt);
    totalEmissiveRadiance *= tipFade * optBoost * infillMod;
  }
}`);
  };
  return mat;
}

const mats = {
  alu_frame: new THREE.MeshStandardMaterial({ color: 0xb8c2cf, metalness: 0.78, roughness: 0.34, side: THREE.DoubleSide }),
  brackets: new THREE.MeshStandardMaterial({ color: 0x7c8798, metalness: 0.65, roughness: 0.42, side: THREE.DoubleSide }),
  controller: new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.15, roughness: 0.68, side: THREE.DoubleSide }),
  marquee: new THREE.MeshStandardMaterial({ color: 0x581c87, metalness: 0.1, roughness: 0.55, transparent: true, opacity: 0.72, side: THREE.DoubleSide }),
  shell_o: createPetgMaterial('black_pei', { color: 0x1b202b, metalness: 0.03, roughness: 0.40, ior: 1.57, clearcoat: 0.34, clearcoatRoughness: 0.30, side: THREE.DoubleSide }),
  shell_i: createPetgMaterial('black_pei', { color: 0x282e3d, metalness: 0.03, roughness: 0.42, ior: 1.57, clearcoat: 0.32, clearcoatRoughness: 0.32, side: THREE.DoubleSide }),
  wire_harness: new THREE.MeshStandardMaterial({ color: 0x0ea5e9, emissive: 0x0284c7, emissiveIntensity: 0.35, roughness: 0.35, side: THREE.DoubleSide }),
  plugs: createPetgMaterial('black_pei', { color: 0x13161e, metalness: 0.03, roughness: 0.42, ior: 1.57, clearcoat: 0.30, clearcoatRoughness: 0.34, side: THREE.DoubleSide }),
  dogbone: new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.18, roughness: 0.42, side: THREE.DoubleSide }),
  led_spine: createPetgMaterial('white_pei', { color: 0xf6f7f9, metalness: 0.01, roughness: 0.36, ior: 1.57, clearcoat: 0.28, clearcoatRoughness: 0.35, side: THREE.DoubleSide }),
  diffuser_out: createPetgMaterial('diffuser_panel', { color: 0xf5d0fe, emissive: 0xd946ef, emissiveIntensity: 0.42, roughness: 0.38, ior: 1.57, clearcoat: 0.24, clearcoatRoughness: 0.36, side: THREE.DoubleSide }),
  diffuser_in: createPetgMaterial('diffuser_panel', { color: 0xf5d0fe, emissive: 0xd946ef, emissiveIntensity: 0.42, roughness: 0.38, ior: 1.57, clearcoat: 0.24, clearcoatRoughness: 0.36, side: THREE.DoubleSide }),
  diffuser_fin: createPetgMaterial('diffuser_fin', { color: 0xf5d0fe, emissive: 0xd946ef, emissiveIntensity: 0.34, roughness: 0.35, ior: 1.57, clearcoat: 0.28, clearcoatRoughness: 0.30, side: THREE.DoubleSide }),
  fasteners_m5: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }),
  fasteners_m3: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }),
  led_strip: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xd946ef, emissiveIntensity: 1.25, roughness: 0.3, side: THREE.DoubleSide }),
  led_front_opt: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xd946ef, emissiveIntensity: 1.25, roughness: 0.3, side: THREE.DoubleSide }),
};

const edgeMat = new THREE.LineBasicMaterial({ color: 0x0f172a, transparent: true, opacity: 0.28 });
const highlightMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.4, roughness: 0.3, side: THREE.DoubleSide });

const instances = [];
const layerVis = Object.fromEntries(LAYER_DEFS.map(d => [d.id, d.on]));
let showEdges = false, explodeFrac = 0.0, splitFrac = 0.0, currentStep = 4, selectedObj = null;

function setPetgMode(on, autoEdges = true) {
  petgMode = Boolean(on);
  petgUniforms.uPetgMode.value = petgMode ? 1.0 : 0.0;
  document.getElementById('btn-petg').classList.toggle('active', petgMode);
  const cc = petgMode ? 0.34 : 0.0;
  mats.shell_o.clearcoat = cc; mats.shell_i.clearcoat = cc; mats.plugs.clearcoat = cc;
  mats.shell_o.roughness = petgMode ? 0.40 : 0.50;
  mats.shell_i.roughness = petgMode ? 0.42 : 0.48;
  mats.led_spine.clearcoat = petgMode ? 0.28 : 0.0;
  mats.diffuser_out.clearcoat = petgMode ? 0.24 : 0.0;
  mats.diffuser_in.clearcoat = petgMode ? 0.24 : 0.0;
  mats.diffuser_fin.clearcoat = petgMode ? 0.28 : 0.0;
  if (autoEdges) {
    showEdges = !petgMode;
    document.getElementById('btn-edges').classList.toggle('active', showEdges);
  }
  updateTransforms();
}

function mirrorGeometryX(geo) {
  const g = geo.clone();
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setX(i, -pos.getX(i));
  pos.needsUpdate = true;
  if (g.index) {
    const arr = g.index.array;
    for (let i = 0; i < arr.length; i += 3) { const t = arr[i + 1]; arr[i + 1] = arr[i + 2]; arr[i + 2] = t; }
    g.index.needsUpdate = true;
  } else {
    for (let i = 0; i < pos.count; i += 3) {
      for (let k = 0; k < 3; k++) { const a = pos.array[(i + 1) * 3 + k]; pos.array[(i + 1) * 3 + k] = pos.array[(i + 2) * 3 + k]; pos.array[(i + 2) * 3 + k] = a; }
    }
  }
  return toCreasedNormals(g, Math.PI / 6);
}

async function decodeGlb() {
  const binStr = atob(GLB_B64_GZ);
  const gzBytes = new Uint8Array(binStr.length);
  for (let i = 0; i < binStr.length; i++) gzBytes[i] = binStr.charCodeAt(i);
  const stream = new Blob([gzBytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return await new Response(stream).arrayBuffer();
}

function registerInstance(mesh, side, name, mdata) {
  mesh.castShadow = mdata.group !== 'marquee';
  mesh.receiveShadow = true;
  const origMat = mats[mdata.group] || mats.alu_frame;
  mesh.material = origMat;
  mesh.userData = { side, name, meta: mdata };
  let edges = null;
  if (!mdata.group.startsWith('fasteners') && mdata.group !== 'plugs') {
    edges = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry, 24), edgeMat);
    mesh.add(edges);
  }
  scene.add(mesh);
  instances.push({ mesh, side, name, basePos: mesh.position.clone(), meta: mdata, origMat, edges });
}

function updateTransforms() {
  for (const it of instances) {
    const sx = it.side === 'left' ? -1.0 : 1.0;
    const ex = it.meta.explode || [0, 0, 0];
    const tileOff = (it.meta.tile || 0) * 58.0 * splitFrac;
    it.mesh.position.set(
      it.basePos.x + sx * ex[0] * explodeFrac,
      it.basePos.y + ex[1] * explodeFrac + AXIS_WY_THREE.y * tileOff,
      it.basePos.z + ex[2] * explodeFrac + AXIS_WY_THREE.z * tileOff
    );
    let grpKey = it.meta.group;
    if (grpKey.startsWith('fasteners')) grpKey = 'fasteners';
    if (grpKey === 'dogbone') grpKey = 'plugs';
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
  const em = theme === 'dark' ? 1.45 : 0.42;
  mats.diffuser_out.emissiveIntensity = em;
  mats.diffuser_in.emissiveIntensity = em;
  mats.diffuser_fin.emissiveIntensity = theme === 'dark' ? 1.15 : 0.32;
  mats.led_strip.emissiveIntensity = theme === 'dark' ? 2.0 : 1.25;
  mats.led_front_opt.emissiveIntensity = theme === 'dark' ? 2.0 : 1.25;
  hemi.intensity = theme === 'dark' ? 0.35 : 0.78;
  keyLight.intensity = theme === 'dark' ? 0.85 : 1.35;
  document.getElementById('btn-theme').classList.toggle('active', theme === 'dark');
}

function setLedColor(hex) {
  const c = new THREE.Color(hex);
  const tint = c.clone().lerp(new THREE.Color(0xffffff), 0.72);
  mats.diffuser_out.color.copy(tint); mats.diffuser_out.emissive.copy(c);
  mats.diffuser_in.color.copy(tint); mats.diffuser_in.emissive.copy(c);
  mats.diffuser_fin.color.copy(tint); mats.diffuser_fin.emissive.copy(c);
  mats.led_strip.emissive.copy(c);
  mats.led_front_opt.emissive.copy(c);
}

const VIEWS = {
  player_iso: { pos: [-780, 1060, 2220], target: [360, 690, 440] },
  outer_iso:  { pos: [2200, 1080, 1850], target: [640, 690, 440] },
  zoom_petg:  { pos: [1040, 745, 595], target: [788, 695, 435] },
  front:      { pos: [0, 740, 3150], target: [0, 720, 380] },
  side_p174:  { pos: [3080, 700, 440], target: [750, 700, 440] },
  top:        { pos: [0, 3200, 440], target: [0, 680, 440] },
  zoom_spine: { pos: [-320, 920, 1180], target: [760, 720, 460] },
  zoom_arm:   { pos: [280, 1280, 980], target: [740, 1140, 560] },
  zoom_foot:  { pos: [1220, 380, 620], target: [760, 200, 220] },
  full:       { pos: [-1650, 1240, 2450], target: [0, 690, 380] },
};

function setView(name) {
  const v = VIEWS[name] || VIEWS.player_iso;
  perspCam.position.set(...v.pos); orthoCam.position.set(...v.pos); controls.target.set(...v.target);
  if (activeCam === orthoCam) {
    const d = perspCam.position.distanceTo(controls.target);
    const halfH = d * Math.tan(THREE.MathUtils.degToRad(perspCam.fov / 2));
    const asp = wrap.clientWidth / wrap.clientHeight;
    orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp; orthoCam.top = halfH; orthoCam.bottom = -halfH;
    orthoCam.zoom = 1.0; orthoCam.updateProjectionMatrix();
  }
  controls.update();
  document.querySelectorAll('#topbar [data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === name));
}

function toggleOrtho(forceOrtho = null) {
  const wantOrtho = forceOrtho !== null ? forceOrtho : (activeCam === perspCam);
  const prev = activeCam, target = controls.target.clone();
  if (wantOrtho && activeCam !== orthoCam) {
    const dist = prev.position.distanceTo(target), halfH = dist * Math.tan(THREE.MathUtils.degToRad(perspCam.fov / 2));
    const asp = wrap.clientWidth / wrap.clientHeight;
    orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp; orthoCam.top = halfH; orthoCam.bottom = -halfH;
    orthoCam.zoom = 1.0; orthoCam.position.copy(prev.position); orthoCam.quaternion.copy(prev.quaternion);
    orthoCam.updateProjectionMatrix(); activeCam = orthoCam;
  } else if (!wantOrtho && activeCam !== perspCam) {
    perspCam.position.copy(prev.position); perspCam.quaternion.copy(prev.quaternion); activeCam = perspCam;
  }
  controls.object = activeCam; controls.target.copy(target); controls.update();
  document.getElementById('btn-ortho').classList.toggle('active', activeCam === orthoCam);
}

function updateClipping() {
  if (clipAxis === 'none') {
    clipPlane.constant = 99999;
    Object.values(mats).forEach(m => { m.clippingPlanes = []; });
    document.getElementById('val-clip').textContent = '关闭'; return;
  }
  const n = new THREE.Vector3(clipAxis==='x'?1:0, clipAxis==='y'?1:0, clipAxis==='z'?1:0);
  if (clipFlip) n.negate();
  const coord = sceneBounds.min[clipAxis] + (sceneBounds.max[clipAxis] - sceneBounds.min[clipAxis]) * clipVal;
  clipPlane.setFromNormalAndCoplanarPoint(n, new THREE.Vector3(clipAxis==='x'?coord:0, clipAxis==='y'?coord:0, clipAxis==='z'?coord:0));
  Object.values(mats).forEach(m => { m.clippingPlanes = [clipPlane]; });
  document.getElementById('val-clip').textContent = `${clipAxis.toUpperCase()} = ${coord.toFixed(0)} mm`;
}

const layerBox = document.getElementById('layer-toggles');
for (const l of LAYER_DEFS) {
  const lbl = document.createElement('label');
  lbl.className = 'layer-item';
  lbl.innerHTML = `<input type="checkbox" ${l.on?'checked':''} data-layer="${l.id}"><span class="swatch" style="background:${l.color}"></span><span>${l.label}</span>`;
  lbl.querySelector('input').addEventListener('change', (e) => {
    layerVis[l.id] = e.target.checked;
    petgUniforms.uFrontOpt.value = layerVis.led_front_opt ? 1.0 : 0.0;
    updateTransforms();
  });
  layerBox.appendChild(lbl);
}

const raycaster = new THREE.Raycaster(), ptr = new THREE.Vector2(), measureGrp = new THREE.Group();
scene.add(measureGrp);
let measureMode = false, measurePts = [], ptrDownPos = { x: 0, y: 0 };
renderer.domElement.addEventListener('pointerdown', e => { ptrDownPos = { x: e.clientX, y: e.clientY }; });
renderer.domElement.addEventListener('pointerup', e => {
  if (e.button !== 0 || Math.hypot(e.clientX - ptrDownPos.x, e.clientY - ptrDownPos.y) > 4) return;
  const rect = renderer.domElement.getBoundingClientRect();
  ptr.x = ((e.clientX - rect.left) / rect.width) * 2 - 1; ptr.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(ptr, activeCam);
  const hits = raycaster.intersectObjects(instances.filter(it => it.mesh.visible).map(it => it.mesh), false);
  if (!hits.length) return;
  const hit = hits[0];
  if (measureMode) {
    if (measurePts.length >= 2) { measurePts = []; measureGrp.clear(); }
    measurePts.push(hit.point.clone());
    const sph = new THREE.Mesh(new THREE.SphereGeometry(5, 14, 14), new THREE.MeshBasicMaterial({ color: 0xf97316, depthTest: false }));
    sph.position.copy(hit.point); sph.renderOrder = 999; measureGrp.add(sph);
    if (measurePts.length === 1) {
      document.getElementById('measure-readout').innerHTML = `点 A: (${hit.point.x.toFixed(1)}, ${hit.point.y.toFixed(1)}, ${hit.point.z.toFixed(1)}) mm<br/>请点选第 2 个点 B...`;
    } else {
      const a = measurePts[0], b = measurePts[1];
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]), new THREE.LineBasicMaterial({ color: 0xf97316, depthTest: false }));
      line.renderOrder = 998; measureGrp.add(line);
      document.getElementById('measure-readout').innerHTML =
        `<b>L = ${a.distanceTo(b).toFixed(2)} mm</b><br/>ΔX=${Math.abs(b.x-a.x).toFixed(2)}  ΔY=${Math.abs(b.y-a.y).toFixed(2)}  ΔZ=${Math.abs(b.z-a.z).toFixed(2)} mm`;
    }
    return;
  }
  if (selectedObj) selectedObj.mesh.material = selectedObj.origMat;
  const found = instances.find(it => it.mesh === hit.object);
  if (found) {
    selectedObj = found; found.mesh.material = highlightMat;
    const m = found.meta, sz = m.size_mm && m.size_mm.length ? `${m.size_mm.join(' × ')} mm` : '紧固件/参考';
    document.getElementById('part-info').innerHTML = `
      <span class="k">零件名</span><span><b>${found.name}</b> (${found.side === 'left' ? '左翼' : found.side === 'right' ? '右翼' : '整机'})</span>
      <span class="k">说明</span><span>${m.label}</span>
      <span class="k">安装步</span><span>第 ${m.step} 步</span>
      <span class="k">H2C 盘位</span><span>${m.plate || '-'}</span>
      <span class="k">打印尺寸</span><span>${sz}</span>
      <span class="k">实体体积</span><span>${m.vol_cm3 ? m.vol_cm3 + ' cm³' : '-'}</span>
      <span class="k">STL 文件</span><span style="word-break:break-all;">${m.stl || '-'}</span>`;
  }
});

document.querySelectorAll('#topbar [data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
document.getElementById('btn-ortho').addEventListener('click', () => toggleOrtho());
document.getElementById('btn-petg').addEventListener('click', () => setPetgMode(!petgMode, true));
document.getElementById('btn-edges').addEventListener('click', (e) => { showEdges = !showEdges; e.target.classList.toggle('active', showEdges); updateTransforms(); });
document.getElementById('btn-theme').addEventListener('click', () => setTheme(currentTheme === 'cad' ? 'dark' : 'cad'));
document.querySelectorAll('#led-colors [data-led]').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('#led-colors [data-led]').forEach(x => x.classList.remove('active')); b.classList.add('active'); setLedColor(b.dataset.led);
}));
const slExp = document.getElementById('sl-explode'), slSplit = document.getElementById('sl-split');
function applyExplode(ePct, sPct) {
  explodeFrac = ePct / 100.0; splitFrac = sPct / 100.0; slExp.value = ePct; slSplit.value = sPct;
  document.getElementById('val-explode').textContent = `${Math.round(ePct)}%`;
  document.getElementById('val-split').textContent = `${Math.round(sPct)}%`;
  updateTransforms();
}
slExp.addEventListener('input', () => applyExplode(Number(slExp.value), Number(slSplit.value)));
slSplit.addEventListener('input', () => applyExplode(Number(slExp.value), Number(slSplit.value)));
document.getElementById('btn-exp0').addEventListener('click', () => applyExplode(0, 0));
document.getElementById('btn-exp65').addEventListener('click', () => applyExplode(70, 25));
document.getElementById('btn-exp100').addEventListener('click', () => applyExplode(100, 75));

function setStep(st) {
  currentStep = st;
  document.querySelectorAll('#step-btns [data-step]').forEach(b => b.classList.toggle('active', Number(b.dataset.step) === st));
  const info = STEPS[st] || STEPS[4];
  document.getElementById('step-desc').innerHTML = `<b>${info.title}</b><br/>${info.desc}`;
  updateTransforms();
}
document.querySelectorAll('#step-btns [data-step]').forEach(b => b.addEventListener('click', () => setStep(Number(b.dataset.step))));
let playTimer = null;
document.getElementById('btn-play').addEventListener('click', (e) => {
  if (playTimer) { clearInterval(playTimer); playTimer = null; e.target.textContent = '自动演示'; return; }
  e.target.textContent = '暂停'; let s = 0; setStep(0);
  playTimer = setInterval(() => { s = (s + 1) % 5; setStep(s); }, 2000);
});
document.querySelectorAll('#clip-btns [data-clip]').forEach(b => b.addEventListener('click', () => {
  clipAxis = b.dataset.clip; document.querySelectorAll('#clip-btns [data-clip]').forEach(x => x.classList.toggle('active', x === b)); updateClipping();
}));
document.getElementById('btn-clip-flip').addEventListener('click', (e) => { clipFlip = !clipFlip; e.target.classList.toggle('active', clipFlip); updateClipping(); });
document.getElementById('sl-clip').addEventListener('input', (e) => { clipVal = Number(e.target.value) / 1000.0; updateClipping(); });
document.getElementById('btn-measure').addEventListener('click', (e) => {
  measureMode = !measureMode; e.target.classList.toggle('active', measureMode); e.target.textContent = measureMode ? '退出测距' : '开启测距';
  if (!measureMode) { measurePts = []; measureGrp.clear(); }
});

window.addEventListener('resize', () => {
  const w = wrap.clientWidth, h = wrap.clientHeight; renderer.setSize(w, h);
  const asp = w / h; perspCam.aspect = asp; perspCam.updateProjectionMatrix();
  const halfH = (orthoCam.top - orthoCam.bottom) / 2; orthoCam.left = -halfH * asp; orthoCam.right = halfH * asp; orthoCam.updateProjectionMatrix();
});

const glbBuf = await decodeGlb();
new GLTFLoader().parse(glbBuf, '', (gltf) => {
  gltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    const mdata = PART_META[obj.name]; if (!mdata) return;
    obj.updateMatrixWorld(true);
    const rawGeo = obj.geometry.clone(); rawGeo.applyMatrix4(obj.matrixWorld);
    const rightGeo = toCreasedNormals(rawGeo, Math.PI / 6);
    registerInstance(new THREE.Mesh(rightGeo), mdata.mirrorable ? 'right' : 'frame', obj.name, mdata);
    if (mdata.mirrorable) registerInstance(new THREE.Mesh(mirrorGeometryX(rawGeo)), 'left', `L_${obj.name}`, mdata);
  });

  const qs = new URLSearchParams(location.search);
  setPetgMode(qs.get('petg') !== '0', true);
  setTheme(qs.get('theme') === 'dark' ? 'dark' : 'cad');
  setLedColor('#d946ef');
  setStep(qs.has('step') ? Number(qs.get('step')) : 4);
  applyExplode(qs.has('explode') ? Number(qs.get('explode')) * 100 : 0, qs.has('split') ? Number(qs.get('split')) * 100 : 0);
  setView(qs.get('view') || 'player_iso');
  if (qs.get('ortho') === '1') toggleOrtho(true);

  document.getElementById('loading').style.display = 'none';
  document.getElementById('fps-meta').textContent = `已加载 ${instances.length} 个实测 CAD 实体（GLB ${(glbBuf.byteLength / 1024).toFixed(0)} KB）`;
  (function animate() { requestAnimationFrame(animate); controls.update(); renderer.render(scene, activeCam); })();
});
</script>
</body>
</html>
"""


def main() -> None:
    glb_bytes, meta = build_r6_glb_and_meta()
    glb_gz_b64 = base64.b64encode(gzip.compress(glb_bytes, compresslevel=9)).decode("ascii")
    meta_json = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    html = HTML_TEMPLATE.replace("__PART_META_JSON__", meta_json).replace("__GLB_B64_GZ__", glb_gz_b64)
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"Generated R6 interactive Three.js CAD viewer: {HTML_PATH} ({len(html) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()

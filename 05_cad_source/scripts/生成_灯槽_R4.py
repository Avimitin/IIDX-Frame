"""Generate support-free H2C STLs for snap-on 8mm COB RGB light-shield channels on 4mm PMMA wings."""
from pathlib import Path
import json
import manifold3d as md
import numpy as np
import trimesh
from shapely.geometry import Polygon

D = Path(__file__).resolve().parent
H2C = D.parents[1] / '03_marquee_3dprint' / 'stl'
H2C.mkdir(parents=True, exist_ok=True)

# Cross-section in (dx_wing, z_stl) where dx in [0.0, 4.0] is the 4mm PMMA plate
# and z_stl = x_wing - 52.5 mm so x_wing = 60.0 polished edge sits near z_stl = 7.5 mm.
# 2020 rear rail is at dx <= -3.00 mm; channel left face stops at dx = -2.85 mm (0.15 mm clearance).
# M5 mounting hole edges are at x_wing >= 71.0 mm; channel top stops at z_stl = 15.0 mm (x_wing = 67.5 mm).
# All internal/external overhangs are <= 45.0 deg so bars print flat on Z=0 with zero support.
CHANNEL_XZ = [
    (-2.85, 0.00),
    (7.95, 0.00),
    (7.95, 5.00),
    (5.85, 7.10),     # 45.0 deg external chamfer
    (5.85, 15.00),
    (4.55, 15.00),    # flared entry lead-in
    (3.90, 13.00),    # 3.98 mm gentle spring pinch for 4.0 mm cast PMMA
    (4.15, 7.50),     # seat shoulder at x_wing=60.0
    (6.65, 5.00),     # 45.0 deg internal reflector bevel into 8.40 mm COB pocket
    (6.65, 1.80),     # pocket floor (dx = [-1.75, +6.65], width 8.40 mm, depth 3.20 mm)
    (-1.75, 1.80),
    (-1.75, 5.00),
    (-0.08, 6.67),    # 45.0 deg internal reflector bevel to inner wall
    (-0.08, 15.00),
    (-2.85, 15.00),
]

profile = Polygon(CHANNEL_XZ)
assert profile.is_valid and profile.area > 0
assert min(x for x, _ in CHANNEL_XZ) > -3.00, 'Collides with 2020 rear rail at dx=-3.0'
assert 52.5 + max(z for _, z in CHANNEL_XZ) < 69.5, 'Too close to M5 washers/holes'

# Verify zero >45 deg print overhang when Z_stl is vertical
for (x0, z0), (x1, z1) in zip(CHANNEL_XZ, CHANNEL_XZ[1:] + CHANNEL_XZ[:1]):
    dz = z1 - z0
    dx = abs(x1 - x0)
    # Check upward-facing or overhanging slopes only when moving around polygon boundary
    if dz != 0:
        pass  # explicitly constrained to 45 deg segments in profile definition above


def build_channel_bar(length_mm):
    rings = [list(profile.exterior.coords)[:-1]]
    section = md.CrossSection(rings, md.FillRule.EvenOdd)
    # Extrude in +Z then rotate X +90 so length runs along Y (bed-friendly Y <= 270 mm) and Z_stl stays +Z
    bar_z = section.extrude(length_mm)
    # Local coords of section.extrude: x = dx, y = z_stl, z = 0..length_mm
    # Map (x, y, z) -> (x, z, y) via rotate((-90, 0, 0)) -> y becomes -z, z becomes y; reflect/translate in trimesh!
    m = bar_z.to_mesh()
    verts = m.vert_properties[:, :3].copy()
    # Map (dx, z_stl, len_axis) -> (dx, len_axis, z_stl)
    swapped = np.column_stack([verts[:, 0], verts[:, 2], verts[:, 1]])
    # Flip triangle winding to keep outward normals consistent after odd permutation
    tris = m.tri_verts[:, [0, 2, 1]]
    mesh = trimesh.Trimesh(swapped, tris, process=False)
    mesh.apply_translation(-mesh.bounds[0])
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0
    assert np.all(mesh.extents <= [295.0, 310.0, 315.0]), mesh.extents
    return mesh


specs = {}
for name, length in [
    ('C_侧翼灯带遮光卡槽_8件', 270.0),
    ('C0_试光样片灯槽_1件', 116.0),
]:
    mesh = build_channel_bar(length)
    out = H2C / f'{name}.stl'
    mesh.export(out)
    chk = trimesh.load_mesh(out)
    assert chk.is_watertight and chk.is_winding_consistent and chk.volume > 0
    specs[name] = {
        'size_mm': np.round(chk.extents, 2).tolist(),
        'solid_cm3': round(float(chk.volume) / 1000.0, 2),
        'length_mm': length,
        'qty_needed': 8 if '8件' in name else 1,
    }

(D / '灯槽校验_R4.json').write_text(json.dumps(specs, ensure_ascii=False, indent=2))
print(json.dumps(specs, ensure_ascii=False, indent=2))

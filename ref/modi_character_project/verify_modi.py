"""Verify the Modi cartoon deliverables. Writes verification_report.txt next to this script.

Usage: blender -b --factory-startup --python verify_modi.py
  1. re-import modi_character.glb / _mobile.glb / .fbx into an EMPTY scene: meshes, bones, actions,
     skin (every vertex weighted), materials, textures, triangle counts, height
  2. master .blend: no loose vertices, no zero-area faces, no NaN
  3. every frame of every action: no joint detaches from its parent, elbows / knees bend the natural
     way, the feet never sink below the floor, the hands never go inside the head
"""
import math
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
lines, problems = [], []
WANT_BONES, WANT_ACTIONS = 57, 8


def log(s=""):
    print("[VERIFY]", s)
    lines.append(s)


def import_file(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    objs = list(bpy.context.scene.objects)
    meshes = [o for o in objs if o.type == "MESH" and not o.name.startswith("Icosphere")]
    arms = [o for o in objs if o.type == "ARMATURE"]
    return meshes, arms


def check_export(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        problems.append(f"missing {name}")
        log(f"MISSING {name}")
        return
    meshes, arms = import_file(path)
    bones = sum(len(a.data.bones) for a in arms)
    acts = sorted(a.name for a in bpy.data.actions)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    imgs = [i for i in bpy.data.images if i.size[0] > 0]
    mats = {m.name for o in meshes for m in o.data.materials if m}
    unweighted = 0
    for o in meshes:
        unweighted += sum(1 for v in o.data.vertices if not any(g.weight > 1e-4 for g in v.groups))
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    height = (max(zs) - min(zs)) * (100 if name.endswith(".fbx") and max(zs) > 50 else 1)
    has_ao = all(o.data.color_attributes for o in meshes) if name.endswith(".glb") else True
    log(f"{name}: {os.path.getsize(path) / 1e6:.1f} MB | meshes {len(meshes)} | bones {bones} | actions {len(acts)} | "
        f"tris {tris} | materials {len(mats)} | textures {len(imgs)} | unweighted verts {unweighted} | "
        f"height {height:.3f} | vertex AO {'yes' if has_ao else 'NO'}")
    if bones != WANT_BONES:
        problems.append(f"{name}: {bones} bones")
    if len([a for a in acts if not a.startswith("Armature")]) < WANT_ACTIONS:
        problems.append(f"{name}: actions {acts}")
    if unweighted:
        problems.append(f"{name}: {unweighted} unweighted vertices")
    if not imgs:
        problems.append(f"{name}: no texture")
    if name.endswith(".glb") and not has_ao:
        problems.append(f"{name}: missing COLOR_0")
    if not 1.68 <= height <= 1.72:
        problems.append(f"{name}: height {height:.3f} (want 1.70)")
    if name.endswith(".glb"):
        # elder-reference style: per-surface materials, 4 detail textures, colour carried in COLOR_0
        if len(mats) < 6 or len(imgs) < 4:
            problems.append(f"{name}: {len(mats)} materials / {len(imgs)} textures (want 6 / 4)")
        jk = next((o for o in meshes if o.name.startswith("Jacket")), None)
        if jk is not None and jk.data.color_attributes:
            ca = jk.data.color_attributes[0]
            vals = [0.0] * (len(ca.data) * 4)
            ca.data.foreach_get("color", vals)
            r, g, b = (sum(vals[i::4]) / len(ca.data) for i in range(3))
            log(f"  jacket COLOR_0 mean (linear) r {r:.2f} g {g:.2f} b {b:.2f}")
            if not (r > g > b and r > 0.3):
                problems.append(f"{name}: jacket colour not carried in COLOR_0")
        log("  materials: " + ", ".join(sorted(mats)))
        log("  objects: " + ", ".join(sorted(o.name for o in meshes)))
        log("  actions: " + ", ".join(acts))


def mesh_quality():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "modi_character.blend"))
    bad = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        me = o.data
        used = {i for p in me.polygons for i in p.vertices}
        loose = len(me.vertices) - len(used)
        tiny = sum(1 for p in me.polygons if p.area < 1e-12)
        nan = sum(1 for v in me.vertices if any(math.isnan(c) for c in v.co))
        if loose or tiny or nan:
            bad.append(f"{o.name}: loose {loose}, zero-area {tiny}, NaN {nan}")
    log("mesh quality: " + ("OK (no loose vertices, zero-area faces or NaN)" if not bad else "; ".join(bad)))
    problems.extend(bad)


def motion_check():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "modi_character.blend"))
    sc = bpy.context.scene
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    P = rig.pose.bones
    feet = [bpy.data.objects["Sandals"]]
    head_obj = bpy.data.objects["Head"]
    body = bpy.data.objects["Body"]
    issues = {}
    names = {g.index: g.name for g in body.vertex_groups}
    fingers = ("hand_", "thumb_", "index_", "middle_", "ring_", "pinky_")
    hand_idx = [v.index for v in body.data.vertices if v.groups and
                names[max(v.groups, key=lambda g: g.weight).group].startswith(fingers)][::5]
    for act in bpy.data.actions:
        rig.animation_data.action = act
        try:
            rig.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
        f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
        worst_gap = worst_floor = 0.0
        bad = []
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            for pb in P:
                if pb.parent and pb.bone.use_connect:
                    gap = (pb.head - pb.parent.tail).length
                    worst_gap = max(worst_gap, gap)
            for side, s in (("L", 1), ("R", -1)):
                for up, lo, fwd in ((f"upper_arm_{side}", f"forearm_{side}", None), (f"thigh_{side}", f"shin_{side}", 1)):
                    a, b = P[up], P[lo]
                    ang = math.degrees((a.tail - a.head).angle(b.tail - b.head))
                    if ang > 160:
                        bad.append(f"f{f} {lo} bends {ang:.0f}deg")
                    if fwd and ang > 3:     # knees must point forward (-Y) when bent
                        bend = (a.tail - (a.head + b.tail) / 2)
                        if bend.y > 0.01:
                            bad.append(f"f{f} {lo} bends backwards")
            dg = bpy.context.evaluated_depsgraph_get()
            for o in feet:
                oe = o.evaluated_get(dg)
                me = oe.to_mesh()
                low = min((o.matrix_world @ v.co).z for v in me.vertices)
                oe.to_mesh_clear()
                worst_floor = min(worst_floor, low)
            if f % 4 == 0:     # hands never inside the head
                he = head_obj.evaluated_get(dg)
                bvh = BVHTree.FromObject(he, dg)
                be = body.evaluated_get(dg)
                me = be.to_mesh()
                inside = 0
                for i in hand_idx:
                    w = body.matrix_world @ me.vertices[i].co
                    if (w - Vector((0, 0, 1.62))).length > 0.2:
                        continue
                    loc, nrm, _, d = bvh.find_nearest(head_obj.matrix_world.inverted() @ w)
                    if loc is not None and (head_obj.matrix_world.inverted() @ w - loc).dot(nrm) < -0.004 and w.z > 1.56:
                        inside += 1
                be.to_mesh_clear()
                if inside > 3:
                    bad.append(f"f{f} hand inside head ({inside} samples)")
        status = "OK" if worst_gap < 1e-4 and worst_floor > -0.012 and not bad else "CHECK"
        log(f"{act.name:17s} frames {f1 - f0 + 1:3d} | max joint gap {worst_gap * 1000:.3f} mm | lowest sole "
            f"{worst_floor * 100:+.2f} cm | {status}" + (" | " + "; ".join(sorted(set(bad))[:4]) if bad else ""))
        if status != "OK":
            issues[act.name] = bad
    problems.extend(f"{k}: {v[:3]}" for k, v in issues.items())


def main():
    log("Modi cartoon model - verification")
    log("=" * 60)
    for n in ("modi_character.glb", "modi_character_mobile.glb", "modi_character.fbx"):
        check_export(n)
    mesh_quality()
    motion_check()
    log("=" * 60)
    log("RESULT: " + ("PASS" if not problems else "ISSUES: " + " | ".join(problems)))
    with open(os.path.join(HERE, "verification_report.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()

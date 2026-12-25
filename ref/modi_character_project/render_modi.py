"""Renders of the Modi cartoon model, lit and framed like the elder reference
(ref/elder_character_project: Cycles, soft area lights, pale blue-grey background).

Usage: blender -b --factory-startup --python render_modi.py -- <model.blend> [all|qc] [out_dir]
  all : renders/ front, three_quarter, side, back (A-pose), modi_four_views_A_pose.png (the four side by
        side, as the reference's four_views_A_pose.png), the A-pose hero, face close-ups,
        modi_closeups_and_poses.png and an animation sheet
  closeups: only modi_closeups_and_poses.png
  qc  : quick contact sheet into out_dir (env QC_SHOTS="Action:frame:view,...", QC_SIZE)
env SAMPLES (Cycles samples, default 96), ENGINE=EEVEE for a fast look
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BLEND = os.path.abspath(ARGS[0])
MODE = ARGS[1] if len(ARGS) > 1 else "all"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(ARGS[2]) if len(ARGS) > 2 else os.path.join(HERE, "renders")
os.makedirs(OUT, exist_ok=True)

VIEWS = {"front": (0, -1, 0), "three_quarter": (-0.766, -0.643, 0), "side": (-1, 0, 0), "back": (0, 1, 0),
         "left": (1, 0, 0), "tq_left": (0.766, -0.643, 0)}
BG = (0.82, 0.85, 0.90)            # sRGB, as the reference renders


def srgb2lin(c):
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def setup():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = bpy.context.scene
    if os.environ.get("ENGINE") == "EEVEE":
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 32
    else:
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.samples = int(os.environ.get("SAMPLES", 96))
        cy.use_denoising = True
        cy.max_bounces = 6
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "METAL"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            cy.device = "GPU"
        except Exception:
            cy.device = "CPU"
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.30
    # world: the camera sees the flat pale background, the scene is lit by a soft grey-blue sky
    world = bpy.data.worlds.new("Studio")
    world.use_nodes = True
    nt = world.node_tree
    out = nt.nodes["World Output"]
    sky = nt.nodes["Background"]
    sky.inputs["Color"].default_value = (0.63, 0.67, 0.74, 1)
    sky.inputs["Strength"].default_value = 0.35
    flat = nt.nodes.new("ShaderNodeBackground")
    flat.inputs["Color"].default_value = (*srgb2lin(BG), 1)
    flat.inputs["Strength"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(sky.outputs[0], mix.inputs[1])
    nt.links.new(flat.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    sc.world = world
    # the reference's four area lights (W)
    for name, loc, energy, size in (("Key", (-2.0, -2.6, 2.8), 55, 2.0), ("Fill", (2.6, -1.8, 1.4), 18, 2.5),
                                    ("Rim", (1.2, 2.6, 2.6), 45, 1.5), ("BackFill", (-2.0, 2.5, 1.2), 20, 2.0)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy * (4.5 if sc.render.engine != "CYCLES" else 1.0), size
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 0.9)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    # floor: a shadow catcher (only the soft contact shadow shows on the background)
    me = bpy.data.meshes.new("Floor")
    me.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new("Floor", me)
    sc.collection.objects.link(fl)
    fl.is_shadow_catcher = True
    m = bpy.data.materials.new("FloorMat")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*srgb2lin(BG), 1)
    me.materials.append(m)
    return sc


def head_box():
    """Centre and height of the head (Head + Hair + Beard objects, rest pose)."""
    pts = []
    for n in ("Head", "Hair", "Beard"):
        o = bpy.data.objects.get(n)
        if o:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return (lo + hi) / 2, hi.z - lo.z


def rig():
    return next(o for o in bpy.data.objects if o.type == "ARMATURE")


def pose(sc, action, frame):
    r = rig()
    act = bpy.data.actions[action]
    r.animation_data.action = act
    try:
        r.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    sc.frame_set(frame)


def cam(sc, view, center, ortho_scale=None, lens=None, dist=8.0, lift=0.0):
    cd = bpy.data.cameras.new("Cam")
    c = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(c)
    d = (Vector(VIEWS[view]) + Vector((0, 0, lift))).normalized()
    c.location = Vector(center) + d * dist
    c.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cd.clip_end = 100
    if ortho_scale:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    else:
        cd.lens = lens or 85
    sc.camera = c
    return c


def render(sc, path, w, h):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def save(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=False)
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def tile(paths, out, cols):
    ims = [load(p) for p in paths]
    h, w = ims[0].shape[:2]
    rows = math.ceil(len(ims) / cols)
    canvas = np.ones((rows * h, cols * w, 4), dtype=np.float32)
    canvas[..., :3] = BG
    for i, im in enumerate(ims):
        r, c = rows - 1 - i // cols, i % cols      # image rows start at the bottom
        canvas[r * h:(r + 1) * h, c * w:(c + 1) * w] = im
    save(canvas, out)


def closeups(sc):
    pose(sc, "Idle", 0)
    hc, hh = head_box()
    fc = hc + Vector((0, -0.02, -0.03))
    # ---- close-ups and poses sheet (3 x 2, as the reference's closeups_and_poses.png) ------------
    tiles = []

    def shot(act, fr, view, center, ortho, name):
        pose(sc, act, fr)
        cam(sc, view, center, ortho_scale=ortho)
        pth = os.path.join(OUT, f"_cu_{name}.png")
        render(sc, pth, 500, 500)
        tiles.append(pth)

    shot("Idle", 0, "front", fc, hh * 1.35, "face")
    shot("Namaste", 30, "tq_left", (0, -0.17, 1.05), 0.36, "namaste_hands")
    pose(sc, "A_Pose", 0)
    r = rig()
    hand = (r.matrix_world @ r.pose.bones["hand_L"].head + r.matrix_world @ r.pose.bones["middle_03_L"].tail) / 2
    shot("A_Pose", 0, "front", hand + Vector((0, 0, 0.03)), 0.42, "hand")
    shot("A_Pose", 0, "tq_left", (0, -0.04, 0.12), 0.55, "feet")
    shot("Walk", 6, "tq_left", (0, 0, 0.86), 2.0, "walk")
    shot("Wave", 22, "front", (0, 0, 0.86), 2.0, "wave")
    tile(tiles, os.path.join(OUT, "modi_closeups_and_poses.png"), 3)
    for pth in tiles:
        os.remove(pth)


def main():
    sc = setup()
    if MODE == "qc":
        shots = os.environ.get("QC_SHOTS", "A_Pose:0:front,A_Pose:0:three_quarter,A_Pose:0:side,A_Pose:0:back")
        size = int(os.environ.get("QC_SIZE", 640))
        ortho = float(os.environ.get("QC_ORTHO", 1.98))
        cz = float(os.environ.get("QC_CZ", 0.86))
        paths = []
        for i, s in enumerate(shots.split(",")):
            act, fr, view = s.split(":")
            pose(sc, act, int(fr))
            cam(sc, view, (0, 0, cz), ortho_scale=ortho)
            pth = os.path.join(OUT, f"qc_{i:02d}.png")
            render(sc, pth, size, int(size * float(os.environ.get("QC_ASPECT", 1.25))))
            paths.append(pth)
        tile(paths, os.path.join(OUT, os.environ.get("QC_NAME", "qc.png")), int(os.environ.get("QC_COLS", 4)))
        for pth in paths:
            os.remove(pth)
        return
    if MODE == "closeups":
        closeups(sc)
        return
    # ---- the four inspection views of the A-pose (orthographic, same scale, as the reference) ----
    pose(sc, "A_Pose", 0)
    views = []
    for v in ("front", "three_quarter", "side", "back"):
        cam(sc, v, (0, 0, 0.86), ortho_scale=1.98)
        pth = os.path.join(OUT, f"modi_{v}.png")
        render(sc, pth, 1200, 1500)
        views.append(pth)
    tile(views, os.path.join(OUT, "modi_four_views_A_pose.png"), 4)
    # ---- hero A-pose preview (perspective) and face close-ups ------------------------------------
    hc, hh = head_box()
    cam(sc, "tq_left", (0, 0, 0.86), lens=70, dist=7.0, lift=0.10)
    render(sc, os.path.join(OUT, "modi_apose_preview.png"), 1200, 1500)
    pose(sc, "Idle", 0)
    fc = hc + Vector((0, -0.02, -0.03))
    cam(sc, "front", fc, ortho_scale=hh * 1.45)
    render(sc, os.path.join(OUT, "modi_face_front.png"), 1000, 1000)
    cam(sc, "tq_left", fc, ortho_scale=hh * 1.45)
    render(sc, os.path.join(OUT, "modi_face_three_quarter.png"), 1000, 1000)
    closeups(sc)
    # ---- animation sheet --------------------------------------------------------------------------
    shots = [("Idle", 0), ("Walk", 6), ("Walk", 18), ("Talk", 10), ("Wave", 22), ("Namaste", 18),
             ("Namaste", 30), ("Greeting", 6)]
    paths = []
    for i, (act, fr) in enumerate(shots):
        pose(sc, act, fr)
        cam(sc, "tq_left", (0, 0, 0.86), ortho_scale=2.0)
        pth = os.path.join(OUT, f"_anim_{i}.png")
        render(sc, pth, 600, 750)
        paths.append(pth)
    tile(paths, os.path.join(OUT, "modi_animations.png"), 4)
    for pth in paths:
        os.remove(pth)
    print("[OK] renders in", OUT)


if __name__ == "__main__":
    main()

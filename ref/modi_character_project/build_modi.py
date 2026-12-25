"""Narendra Modi: a stylized 3D cartoon character model (a standalone model, not a game fighter).

Built entirely from code with the project's mesh helpers (blender/scripts/archer/geo.py) in the
same smooth cartoon style as the two archers: subdivided, smooth-shaded parts and ambient occlusion
baked into a vertex colour, all on one palette texture (one material).

Run (offline, local Blender):
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_modi.py
  MODI_FAST=1 ...   quick preview build (no subdivision, no AO bake)
Writes next to this script:
  modi_character.blend   editable master: separate named parts, the rig, 8 actions
  modi_character.glb     skinned glTF binary: skeleton + 8 animations + palette texture
  modi_character.fbx     the same for other tools
  textures/modi_palette.png
  modi_manifest.json     bones, animations, triangle counts, objects

Units: metres. The character faces -Y (Blender front), +Z up, rest pose = neutral A-pose.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "blender", "scripts", "archer"))
import geo  # noqa: E402
from geo import V, ellipsoid, tube, surface_frame, transform, Part  # noqa: E402
from chai_commander import smoothstep, chain_weight, limb_tube, prism, ring_geo  # noqa: E402

FAST = bool(os.environ.get("MODI_FAST"))
MOBILE = os.environ.get("MODI_LOD") == "mobile"   # lighter GLB for phones: one subdivision level less
ID = "modi_character"
TITLE = "Narendra Modi (cartoon)"
RIG_NAME = "Modi_Rig"

# ----------------------------------------------------------------- palette (sRGB), one 8x8 texture
PALETTE = {
    "SKIN": (0.86, 0.62, 0.47), "SKIN_SHADE": (0.76, 0.52, 0.38), "SKIN_DARK": (0.60, 0.39, 0.28),
    "CHEEK": (0.87, 0.58, 0.45), "LIP": (0.71, 0.43, 0.37), "NAIL": (0.94, 0.78, 0.68),
    "MOUTH": (0.24, 0.08, 0.07), "TEETH": (0.98, 0.97, 0.93), "TONGUE": (0.80, 0.40, 0.38),
    "EYE_W": (0.97, 0.96, 0.93), "IRIS": (0.27, 0.16, 0.09), "PUPIL": (0.05, 0.03, 0.03), "EYE_HI": (1.0, 1.0, 1.0),
    "LASH": (0.30, 0.26, 0.24),
    "HAIR": (1.0, 1.0, 0.99), "HAIR_SHADE": (0.90, 0.90, 0.89), "HAIR_DARK": (0.68, 0.68, 0.69),
    "BROW": (0.90, 0.89, 0.87), "BROW_DARK": (0.62, 0.60, 0.59),
    "KURTA": (0.97, 0.94, 0.86), "KURTA_SHADE": (0.89, 0.85, 0.76), "KURTA_SEAM": (0.80, 0.76, 0.67),
    "JACKET": (0.93, 0.56, 0.22), "JACKET_SHADE": (0.81, 0.45, 0.16), "JACKET_DARK": (0.62, 0.32, 0.10),
    "BUTTON": (0.42, 0.24, 0.11), "BUTTON_HI": (0.68, 0.46, 0.25),
    "CHURIDAR": (0.98, 0.96, 0.91), "CHURIDAR_SHADE": (0.88, 0.85, 0.78),
    "LEATHER": (0.34, 0.19, 0.10), "LEATHER_DARK": (0.21, 0.12, 0.06), "SOLE": (0.13, 0.08, 0.05),
    "GLASS": (0.80, 0.82, 0.86), "GOLD": (0.86, 0.68, 0.32),
    "PIN_SAFFRON": (1.0, 0.56, 0.16), "PIN_WHITE": (1.0, 1.0, 1.0), "PIN_GREEN": (0.07, 0.53, 0.05),
    "PIN_NAVY": (0.04, 0.05, 0.45),
}
assert len(PALETTE) <= 64
geo.PALETTE, geo.ORDER = PALETTE, list(PALETTE)
geo.THIN, geo.SLENDER = 0.004, 0.006          # only hair-thin wires (glasses) stay crisp

SIDES = (("L", 1), ("R", -1))
HEIGHT = 1.70                # final height: the whole figure is scaled to it after the head is enlarged

# caricature proportions, as in the elder reference (ref/elder_character_project/elder_character.blend):
# the head (and everything on it) is built at natural size, then enlarged HS times about the top of
# the neck, which makes the head about a fifth of the height
HS = 1.38
K = 1.0                      # set by build_parts: final height / enlarged height
PIV = Vector((0.0, -0.004, 1.50))


def hs(v):
    return PIV + (Vector(v) - PIV) * HS


def g(x, mu, s):
    return math.exp(-((x - mu) / s) ** 2)


def interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1:] if len(pts[0]) > 2 else pts[0][1]
    for a, b in zip(pts, pts[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            if len(a) > 2:
                return tuple(p + (q - p) * t for p, q in zip(a[1:], b[1:]))
            return a[1] + (b[1] - a[1]) * t
    return pts[-1][1:] if len(pts[-1]) > 2 else pts[-1][1]


def frame(y, z):
    """Rotation with local Y = y and local Z as close to z as possible."""
    y = Vector(y).normalized()
    z = Vector(z) - y * Vector(z).dot(y)
    z.normalize()
    return Matrix((y.cross(z), y, z)).transposed()


# =================================================================== head surface
HEAD_C = V(0, -0.004, 1.615)
HEAD_R = (0.106, 0.117, 0.131)
EL_M = -0.64                 # mouth line (elevation on the head)
EYE_AZ, EYE_EL = 0.38, 0.08  # eye centres on the head
ES = 1.45                    # cartoon eyes: this much bigger than natural
GRIN_W = 0.30                # half width (azimuth) of the open, happy grin


def grin_up(a):
    t = min(1.0, (a / GRIN_W) ** 2)
    return EL_M + 0.016 + 0.034 * t


def grin_lo(a):
    t = min(1.0, (a / GRIN_W) ** 2)
    return EL_M - 0.110 + 0.160 * t


def grin_d(a, e):
    """Signed distance (radians) outside the grin opening: < 0 inside it."""
    return max(grin_lo(a) - e, e - grin_up(a), abs(a) - GRIN_W)


def _head_raw(az, el):
    rx, ry, rz = HEAD_R
    d = V(math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))
    low = smoothstep(-0.15, -1.05, el)
    p = V(rx * d.x * (1 - 0.15 * low), ry * d.y, rz * d.z)
    if d.y > 0:                                         # fuller back of the skull, tapering into the neck
        p.y *= 1.0 + 0.07 * g(el, 0.2, 0.6) - 0.22 * smoothstep(-0.35, -1.25, el) * min(1.0, d.y * 1.6)
    a = abs(az)
    disp = (0.0050 * g(az, 0, 0.55) * g(el, 0.45, 0.25)          # broad forehead
            + 0.0035 * g(a, 0.37, 0.30) * g(el, 0.25, 0.06)      # brow ridge
            - 0.0100 * g(a, 0.38, 0.19) * g(el, 0.07, 0.12)      # eye sockets (big cartoon eyes)
            + 0.0060 * g(a, 0.64, 0.22) * g(el, -0.14, 0.15)     # round cheeks
            + 0.0140 * g(az, 0, 0.45) * g(el, -0.62, 0.24)       # mouth area
            + 0.0090 * g(az, 0, 0.32) * g(el, -0.95, 0.18)       # chin
            - 0.0035 * g(a, 1.05, 0.22) * g(el, 0.32, 0.20))     # temples
    n = p.normalized()
    return HEAD_C + p + n * disp


def head_point(az, el, out=0.0):
    """Point on (or `out` metres outside) the sculpted head surface, and its normal.
    az 0 = front, + = toward the character's left (+X); el + = up."""
    p = _head_raw(az, el)
    e = 1e-3
    el2 = max(-1.55, min(1.55, el))
    ta = _head_raw(az + e, el2) - _head_raw(az - e, el2)
    te = _head_raw(az, el2 + e) - _head_raw(az, el2 - e)
    n = ta.cross(te)
    if n.length < 1e-10:
        n = p - HEAD_C
    n.normalize()
    if n.dot(p - HEAD_C) < 0:
        n = -n
    return p + n * out, n


def head_angles(v):
    r = Vector(v) - HEAD_C
    rx, ry, rz = HEAD_R
    return math.atan2(r.x / rx, -r.y / ry), math.atan2(r.z / rz, math.hypot(r.x / rx, r.y / ry))


def span(*segs):
    """Concatenate ranges: span((a, b, n), (b, c, m), ...) -> sorted unique values."""
    out = []
    for a, b, n in segs:
        out += [a + (b - a) * i / n for i in range(n + 1)]
    out = sorted(set(round(x, 6) for x in out))
    return out


def grid(az_list, el_list, point, closed=True, top=None, bottom=None, keep=None):
    """Quad grid over (az, el). point(az, el) -> Vector. top / bottom: Vector caps (poles).
    keep(i, j, az_c, el_c) -> bool filters faces. Returns verts, faces, centres."""
    na = len(az_list)
    verts = [tuple(point(a, e)) for e in el_list for a in az_list]
    faces, cen = [], []
    ncol = na if closed else na - 1
    for j in range(len(el_list) - 1):
        for i in range(ncol):
            i2 = (i + 1) % na
            a0, a1 = az_list[i], az_list[i2]
            if i2 == 0:
                a1 += 2 * math.pi
            ac, ec = (a0 + a1) / 2, (el_list[j] + el_list[j + 1]) / 2
            if keep and not keep(i, j, ac, ec):
                continue
            faces.append((j * na + i, j * na + i2, (j + 1) * na + i2, (j + 1) * na + i))
            cen.append((ac, ec))
    if top is not None:
        ti = len(verts)
        verts.append(tuple(top))
        base = (len(el_list) - 1) * na
        for i in range(ncol):
            faces.append((base + i, base + (i + 1) % na, ti))
            cen.append((az_list[i], el_list[-1] + 0.05))
    if bottom is not None:
        bi = len(verts)
        verts.append(tuple(bottom))
        for i in range(ncol):
            faces.append(((i + 1) % na, i, bi))
            cen.append((az_list[i], el_list[0] - 0.05))
    return verts, faces, cen


def add_colored(part, verts, faces, cen, color_of, weight=None):
    """Add one grid with a colour per face (faces grouped by colour; coincident vertices are welded
    by the smooth style, so the colour zones stay one surface)."""
    groups = {}
    for f, c in zip(faces, cen):
        groups.setdefault(color_of(*c), []).append(f)
    for col, fs in groups.items():
        part.add((verts, fs), col, weight)


def ellipsoid_patch(center, radii, rot, a0, a1, e0, e1, na=12, ne=6):
    """Part of an ellipsoid; local +Y is the front (a = 0), +Z up. Angles in degrees."""
    rx, ry, rz = radii
    rows = []
    for j in range(ne + 1):
        e = math.radians(e0 + (e1 - e0) * j / ne)
        row = []
        for i in range(na + 1):
            a = math.radians(a0 + (a1 - a0) * i / na)
            row.append(Vector(center) + rot @ V(rx * math.cos(e) * math.sin(a), ry * math.cos(e) * math.cos(a),
                                                 rz * math.sin(e)))
        rows.append(row)
    verts = [tuple(p) for r in rows for p in r]
    faces = []
    for j in range(ne):
        for i in range(na):
            a = j * (na + 1) + i
            faces.append((a, a + 1, a + na + 2, a + na + 1))
    return verts, faces


# =================================================================== skeleton
def arm_points(s):
    sh = V(0.178 * s, 0.012, 1.372)
    ua = V(math.cos(math.radians(50)) * s, 0, -math.sin(math.radians(50)))
    el = sh + ua * 0.290 + V(0, 0.010, 0)
    fa = V(math.cos(math.radians(58)) * s, 0, -math.sin(math.radians(58)))
    wr = el + fa * 0.255 + V(0, -0.020, 0)
    hy = V(math.cos(math.radians(64)) * s, -0.06, -math.sin(math.radians(64))).normalized()
    hz = V(s, 0, 0) - hy * (s * hy.x)
    return sh, el, wr, hy, hz.normalized()


LEG = {"hip": 0.925, "knee": 0.505, "ankle": 0.090}
FOOT_SPLAY = math.radians(8)


def leg_points(s):
    hip = V(0.092 * s, 0.004, LEG["hip"])
    knee = V(0.100 * s, -0.012, LEG["knee"])
    ank = V(0.105 * s, 0.012, LEG["ankle"])
    fd = V(s * math.sin(FOOT_SPLAY), -math.cos(FOOT_SPLAY), 0)
    ball = V(ank.x, ank.y, 0.024) + fd * 0.125
    toe = ball + fd * 0.075
    toe.z = 0.020
    return hip, knee, ank, ball, toe, fd


# fingers in hand space (L; x is mirrored for R): wrist at the origin, +Y along the hand,
# +Z the back of the hand (dorsal), +X the thumb side
FINGERS = {
    #          base                    fan  segment lengths            radii (base .. tip)                rest curl
    "index":  ((0.0270, 0.090, 0.002), 5, (0.041, 0.025, 0.021), (0.0086, 0.0080, 0.0073, 0.0066), (8, 12, 9)),
    "middle": ((0.0090, 0.094, 0.003), 1, (0.045, 0.028, 0.023), (0.0089, 0.0082, 0.0075, 0.0068), (9, 13, 10)),
    "ring":   ((-0.0095, 0.091, 0.002), -4, (0.042, 0.026, 0.022), (0.0085, 0.0078, 0.0071, 0.0064), (10, 14, 10)),
    "pinky":  ((-0.0265, 0.083, 0.000), -10, (0.032, 0.020, 0.018), (0.0074, 0.0068, 0.0062, 0.0056), (11, 15, 11)),
}
THUMB = ((0.024, 0.014, -0.006), ((0.62, 0.62, -0.48), (0.42, 0.85, -0.32), (0.25, 0.95, -0.20)),
         (0.040, 0.031, 0.026), (0.0118, 0.0104, 0.0094, 0.0084))
FIST = (70, 90, 60)
THUMB_FIST = (20, 35, 30)


def finger_chain(name):
    """Joint points (hand space, L) and per-segment dorsal vectors of one finger."""
    if name == "thumb":
        base, dirs, lens, _ = THUMB
        pts, dors = [V(*base)], []
        for d, ln in zip(dirs, lens):
            d = V(*d).normalized()
            pts.append(pts[-1] + d * ln)
            dors.append(V(0.75, -0.20, 0.65) - d * V(0.75, -0.20, 0.65).dot(d))
        return pts, [x.normalized() for x in dors]
    base, fan, lens, _, curl = FINGERS[name]
    rot = Matrix.Rotation(math.radians(fan), 3, "Z")
    pts, dors, phi = [V(*base)], [], 0.0
    for ln, c in zip(lens, curl):
        phi += math.radians(c)
        d = rot @ V(0, math.cos(phi), -math.sin(phi))
        pts.append(pts[-1] + d * ln)
        dors.append(rot @ V(0, math.sin(phi), math.cos(phi)))
    return pts, dors


FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")


def bone_defs():
    d = {
        "root": (V(0, 0, 0), V(0, 0.20, 0), None, False, None),
        "hips": (V(0, 0, 0.93), V(0, 0, 1.03), "root", False, None),
        "spine": (V(0, 0, 1.03), V(0, 0, 1.18), "hips", True, None),
        "chest": (V(0, 0, 1.18), V(0, 0, 1.40), "spine", True, None),
        "neck": (V(0, 0, 1.40), V(0, -0.004, 1.50), "chest", True, None),
        "head": (V(0, -0.004, 1.50), hs(V(0, -0.004, 1.77)), "neck", True, None),
        "jaw": (hs(V(0, 0.012, 1.583)), hs(head_point(0, -0.95)[0]), "head", False, V(0, 0, 1)),
    }
    for side, s in SIDES:
        bp = hs(head_point(EYE_AZ * s, 0.28, 0.006)[0])
        d[f"brow_{side}"] = (bp, bp + V(0, 0, 0.03), "head", False, V(0, -1, 0))
        mp = hs(head_point(GRIN_W * s, EL_M + 0.040, 0.004)[0])
        d[f"mouth_{side}"] = (mp, mp + V(0, 0, 0.025), "head", False, V(0, -1, 0))
        sh, el, wr, hy, hz = arm_points(s)
        d[f"shoulder_{side}"] = (V(0.030 * s, 0.004, 1.385), sh, "chest", False, V(0, 0, 1))
        d[f"upper_arm_{side}"] = (sh, el, f"shoulder_{side}", True, V(0, 1, 0))
        d[f"forearm_{side}"] = (el, wr, f"upper_arm_{side}", True, V(0, 1, 0))
        d[f"hand_{side}"] = (wr, wr + hy * 0.094, f"forearm_{side}", True, hz)
        hip, knee, ank, ball, toe, fd = leg_points(s)
        d[f"thigh_{side}"] = (hip, knee, "hips", False, V(0, -1, 0))
        d[f"shin_{side}"] = (knee, ank, f"thigh_{side}", True, V(0, -1, 0))
        d[f"foot_{side}"] = (ank, ball, f"shin_{side}", True, V(0, 0, 1))
        d[f"toe_{side}"] = (ball, toe, f"foot_{side}", True, V(0, 0, 1))
    return d


def build_armature(collection):
    arm = bpy.data.armatures.new(RIG_NAME)
    obj = bpy.data.objects.new(RIG_NAME, arm)
    collection.objects.link(obj)
    arm.display_type = "OCTAHEDRAL"
    obj.show_in_front = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for name, (h, t, parent, conn, roll_to) in bone_defs().items():
        b = arm.edit_bones.new(name)
        b.head, b.tail = h, t
        if roll_to is not None:
            b.align_roll(roll_to)
        if parent:
            b.parent = eb[parent]
            b.use_connect = conn
        eb[name] = b
    # five fingers x three joints per hand
    for side, s in SIDES:
        H = eb[f"hand_{side}"].matrix.copy()
        mir = Matrix.Scale(s, 3, V(1, 0, 0))
        for fn in FINGER_NAMES:
            pts, dors = finger_chain(fn)
            prev = eb[f"hand_{side}"]
            for k in range(3):
                b = arm.edit_bones.new(f"{fn}_0{k + 1}_{side}")
                b.head = H @ (mir @ pts[k])
                b.tail = H @ (mir @ pts[k + 1])
                b.align_roll(H.to_3x3() @ (mir @ dors[k]))
                b.parent = prev
                b.use_connect = k > 0
                prev = b
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.bones["root"].use_deform = False
    return obj


def rest(rig, bone):
    return rig.data.bones[bone].matrix_local.copy()


# =================================================================== skin weights
def torso_w(v):
    a = smoothstep(0.96, 1.08, v.z)
    b = smoothstep(1.13, 1.25, v.z)
    out = {"hips": 1 - a, "spine": a * (1 - b), "chest": a * b}
    sh = 0.55 * smoothstep(0.11, 0.19, abs(v.x)) * smoothstep(1.25, 1.37, v.z)
    if sh > 0:
        out = {k: w * (1 - sh) for k, w in out.items()}
        out["shoulder_L" if v.x > 0 else "shoulder_R"] = sh
    n = smoothstep(1.40, 1.47, v.z)
    if n > 0:
        out = {k: w * (1 - n) for k, w in out.items()}
        out["neck"] = out.get("neck", 0) + n
    return out


def neck_w(v):
    a = smoothstep(1.39, 1.45, v.z)
    b = smoothstep(1.49, 1.54, v.z)
    return {"chest": 1 - a, "neck": a * (1 - b), "head": a * b}


def jaw_amount(v):
    az, el = head_angles(v)
    return smoothstep(EL_M + 0.006, EL_M - 0.030, el) * smoothstep(1.30, 0.95, abs(az))


def head_w(v):
    j = jaw_amount(v)
    out = {"head": 1 - j, "jaw": j}
    az, el = head_angles(v)
    c = 0.5 * g(abs(az), GRIN_W, 0.08) * g(el, EL_M + 0.035, 0.07)   # mouth corners smile
    if c > 0.01:
        out = {k: w * (1 - c) for k, w in out.items()}
        out["mouth_L" if v.x > 0 else "mouth_R"] = c
    low = smoothstep(1.53, 1.47, v.z)                             # under the chin: blend into the neck
    if low > 0:
        out = {k: w * (1 - low) for k, w in out.items()}
        out["neck"] = low
    return out


def skirt_w(v):
    t = smoothstep(0.90, 0.55, v.z)
    wl = 0.72 * t
    s = max(0.0, min(1.0, 0.5 + v.x / 0.22))
    out = {k: w * (1 - wl) for k, w in torso_w(v).items()}
    out["thigh_L"] = wl * s
    out["thigh_R"] = wl * (1 - s)
    return out


# =================================================================== head
def build_head(done):
    # ---- skull + face skin (one sculpted surface), ears, nose -----------------------------------
    p = Part("Head", "head")
    az = span((-math.pi, -0.75, 15), (-0.75, 0.75, 40), (0.75, math.pi, 15))[:-1]
    els = span((-1.40, -1.00, 4), (-1.00, -0.76, 6), (-0.76, -0.56, 14), (-0.56, 0.45, 26), (0.45, 1.50, 12))

    def keep(i, j, ac, ec):   # the open grin: lips frame it, the jaw opens it wider
        return grin_d(ac, ec) > 0.0

    verts, faces, cen = grid(az, els, lambda a, e: head_point(a, e)[0], True,
                             top=head_point(0, math.pi / 2)[0], bottom=head_point(0, -math.pi / 2)[0], keep=keep)

    def skin_col(a, e):
        if g(abs(a), 0.62, 0.17) * g(e, -0.16, 0.11) > 0.55:
            return "CHEEK"
        return "SKIN"

    add_colored(p, verts, faces, cen, skin_col, head_w)
    # ears: big cartoon ears (as on the elder reference), with a rolled rim, an inner bowl and a lobe
    ER = 1.28
    for s in (1, -1):
        c, n = head_point(1.54 * s, 0.0, -0.002)
        R = Matrix.Rotation(math.radians(-18 * s), 3, "Z") @ Matrix.Rotation(math.radians(-10), 3, "X")
        p.add(ellipsoid(c + R @ (V(0.008 * s, 0.004, 0.002) * ER), (0.012 * ER, 0.027 * ER, 0.045 * ER), 14, 10, R),
              "SKIN", "head")
        rim = [c + R @ (V(0.014 * s, 0.027 * math.sin(t), 0.044 * math.cos(t)) * ER) for t in
               [math.radians(x) for x in (-40, -10, 20, 50, 80, 110, 140, 160)]]
        p.add(tube(rim, [r * ER for r in (0.0045, 0.0055, 0.0058, 0.0058, 0.0056, 0.0050, 0.0044, 0.0035)], sides=8),
              "SKIN", "head")
        p.add(ellipsoid(c + R @ (V(0.013 * s, 0.002, 0.003) * ER), (0.006 * ER, 0.016 * ER, 0.027 * ER), 10, 6, R),
              "SKIN_SHADE", "head")
        p.add(ellipsoid(c + R @ (V(0.010 * s, 0.006, -0.040) * ER), (0.008 * ER, 0.013 * ER, 0.013 * ER), 10, 6, R),
              "SKIN", "head")
    # nose: long bridge, broad rounded tip, flared wings, nostrils
    els_n = (0.10, 0.02, -0.07, -0.16, -0.24)
    outs = (0.001, 0.005, 0.011, 0.018, 0.023)
    pts = [head_point(0, e, o)[0] for e, o in zip(els_n, outs)]
    p.add(tube(pts, [(0.009, 0.007), (0.010, 0.008), (0.011, 0.009), (0.013, 0.011), (0.015, 0.012)], sides=10,
               ref=V(1, 0, 0)), "SKIN", "head")
    tip, n = head_point(0, -0.30, 0.021)
    p.add(ellipsoid(tip, (0.0160, 0.0150, 0.0145), 14, 10), "SKIN", "head")
    for s in (1, -1):
        al, n = head_point(0.145 * s, -0.37, 0.001)
        p.add(ellipsoid(al, (0.0125, 0.0115, 0.0105), 12, 8, surface_frame(n)), "SKIN", "head")
        p.add(tube([al + V(0.004 * s, -0.004, 0.010), al + V(0.009 * s, 0.000, 0.000),
                    al + V(0.006 * s, 0.004, -0.008)], 0.0018, sides=5), "SKIN_SHADE", "head")   # wing crease
        ns, _ = head_point(0.060 * s, -0.395, 0.009)
        p.add(ellipsoid(ns, (0.0058, 0.0062, 0.0030), 8, 5), "MOUTH", "head")
    col, _ = head_point(0, -0.380, 0.012)
    p.add(ellipsoid(col, (0.0070, 0.010, 0.0068), 10, 6), "SKIN", "head")
    # older-adult skin folds: forehead lines, under-eye bags, smile lines at the eyes
    for el, w in ((0.47, 0.30), (0.55, 0.26)):
        pts = [head_point(a, el + 0.025 * (1 - math.cos(a / w * math.pi / 2)), 0.0008)[0]
               for a in (-w, -w / 2, 0.0, w / 2, w)]
        p.add(tube(pts, [0.0008, 0.0016, 0.0019, 0.0016, 0.0008], sides=5), "SKIN_SHADE", "head")
    for s in (1, -1):
        bag = [head_point(s * a, -0.080 - 0.02 * math.sin((a - 0.22) / 0.32 * math.pi), 0.0014)[0]
               for a in (0.22, 0.30, 0.38, 0.46, 0.54)]
        p.add(tube(bag, [0.0010, 0.0020, 0.0024, 0.0020, 0.0010], sides=5), "SKIN_SHADE", "head")
        for k, de in enumerate((-0.03, 0.0, 0.03)):          # smile lines at the outer eye corners
            cf = [head_point(s * (0.64 + 0.06 * t), 0.07 + de + 0.03 * k * t * (1 if de > 0 else -1), 0.0008)[0]
                  for t in (0.0, 0.5, 1.0)]
            p.add(tube(cf, [0.0006, 0.0011, 0.0006], sides=4), "SKIN_SHADE", "head")
    done(p, cuts=1)

    # ---- eyes: big cartoon eyes (white, large iris, pupil, glint) under relaxed lids -----------
    p = Part("Eyes", "head")
    for s in (1, -1):
        es, n = head_point(EYE_AZ * s, EYE_EL, 0.0)
        e = es - n * 0.004 * ES
        F = surface_frame(n)
        rx, ry, rz = 0.0165 * ES, 0.0100 * ES, 0.0108 * ES
        p.add(ellipsoid(e, (rx, ry, rz), 18, 12, F), "EYE_W")
        io = e + n * (ry * 0.80) + F @ V(-0.0020 * s * ES, 0, -0.0004 * ES)
        p.add(ellipsoid(io, (0.0082 * ES, 0.0030 * ES, 0.0086 * ES), 14, 7, F), "IRIS")
        p.add(ellipsoid(io + n * 0.0018 * ES, (0.0040 * ES, 0.0018 * ES, 0.0042 * ES), 10, 5, F), "PUPIL")
        p.add(ellipsoid(io + n * 0.0034 * ES + F @ V(0.0032 * s * ES, 0, 0.0036 * ES),
                        (0.0019 * ES, 0.0010 * ES, 0.0019 * ES), 8, 4, F), "EYE_HI")
        p.add(ellipsoid(io + n * 0.0032 * ES + F @ V(-0.0030 * s * ES, 0, -0.0034 * ES),
                        (0.0009 * ES, 0.0006 * ES, 0.0009 * ES), 6, 3, F), "EYE_HI")
        # upper lid: covers the top of the eye a little (a warm, relaxed look); lower lid
        LT = 40
        p.add(ellipsoid_patch(e, (rx * 1.09, ry * 1.12, rz * 1.10), F, -100, 100, LT, 88, 16, 6), "SKIN")
        lid = [e + F @ V(rx * 1.10 * math.sin(math.radians(a)), ry * 1.12 * math.cos(math.radians(a)) * 0.97,
                         rz * 1.10 * math.sin(math.radians(LT)) + 0.0003) for a in range(-95, 96, 19)]
        p.add(tube(lid, [r * ES for r in (0.0010, 0.0016, 0.0019, 0.0020, 0.0020, 0.0020, 0.0020, 0.0019, 0.0016,
                                          0.0013, 0.0009)], sides=5), "LASH")
        crease = [e + F @ V(rx * 1.16 * math.sin(math.radians(a)), ry * 1.05 * math.cos(math.radians(a)),
                            rz * 1.02 + 0.0020 * math.cos(math.radians(a))) for a in range(-80, 81, 20)]
        p.add(tube(crease, 0.0010, sides=4), "SKIN_SHADE")
        p.add(ellipsoid_patch(e, (rx * 1.07, ry * 1.08, rz * 1.06), F, -95, 95, -88, -48, 16, 5), "SKIN")
        low = [e + F @ V(rx * 1.06 * math.sin(math.radians(a)), ry * 1.08 * math.cos(math.radians(a)),
                         -rz * 1.06 * math.sin(math.radians(48)) - 0.0002) for a in range(-85, 86, 17)]
        p.add(tube(low, 0.0010, sides=4), "SKIN_SHADE")
    done(p, cuts=1)

    # ---- eyebrows: white-grey, bushy, layered strands --------------------------------------------
    p = Part("Eyebrows", "head")
    for s, side in ((1, "L"), (-1, "R")):
        b = f"brow_{side}"
        arc_pts = [head_point(s * (0.15 + 0.48 * t), 0.272 + 0.050 * math.sin(math.pi * t * 0.85) - 0.032 * t, 0.004)[0]
                   for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0)]
        p.add(tube(arc_pts, [(0.0064, 0.0034), (0.0080, 0.0042), (0.0080, 0.0042), (0.0070, 0.0038),
                             (0.0056, 0.0032), (0.0034, 0.0022)], sides=8, ref=V(0, 0, 1)), "BROW", b)
        for k in range(9):
            t = 0.05 + 0.1 * k
            a = s * (0.15 + 0.48 * t)
            el0 = 0.272 + 0.050 * math.sin(math.pi * t * 0.85) - 0.032 * t
            st = [head_point(a - s * 0.01, el0 - 0.020, 0.0055)[0], head_point(a + s * 0.03, el0 + 0.004, 0.0072)[0],
                  head_point(a + s * 0.06, el0 + 0.016, 0.0058)[0]]
            p.add(tube(st, [0.0014, 0.0017, 0.0008], sides=4), "BROW_DARK" if k % 3 == 1 else "BROW", b)
    done(p, cuts=1)

    # ---- mouth: lips in a gentle closed smile, teeth and a dark mouth for talking ---------------
    p = Part("Mouth", "head")

    def corner_w(v, j_amt):
        c = smoothstep(0.012, 0.030, abs(v.x))
        side = "mouth_L" if v.x > 0 else "mouth_R"
        return {"head": (1 - c) * (1 - j_amt), "jaw": (1 - c) * j_amt, side: c}

    def upper_w(v):
        return corner_w(v, 0.0)

    def lower_w(v):
        return corner_w(v, 1.0)

    AS = [GRIN_W * x for x in (-1.0, -0.85, -0.62, -0.34, 0.0, 0.34, 0.62, 0.85, 1.0)]
    TAPER = (0.25, 0.65, 0.90, 1.0, 1.0, 1.0, 0.90, 0.65, 0.25)
    up = [head_point(a, grin_up(a) + 0.006, 0.0012)[0] for a in AS]
    p.add(tube(up, [0.0038 * t for t in TAPER], sides=8, ref=V(0, 0, 1)), "LIP", upper_w)
    lo = [head_point(a, grin_lo(a) - 0.010 * (1 - (a / GRIN_W) ** 2), 0.0020)[0] for a in AS]
    p.add(tube(lo, [(0.0060 * t, 0.0045 * t) for t in TAPER], sides=8, ref=V(0, 0, 1)), "LIP", lower_w)
    # inside the open mouth: a dark mouth bowl, a row of upper teeth, the tongue
    mc, n = head_point(0, EL_M - 0.045, -0.021)
    F = surface_frame(n)
    p.add(ellipsoid(mc, (0.042, 0.016, 0.023), 16, 10, F), "MOUTH", lambda v: {"head": 0.45, "jaw": 0.55})
    teeth = [head_point(a * 0.88, grin_up(a * 0.88) - 0.026, -0.0028)[0] for a in AS]
    p.add(tube(teeth, [(0.0062 * t, 0.0026 * t) for t in TAPER], sides=10, ref=V(0, 0, 1)), "TEETH", "head")
    p.add(ellipsoid(head_point(0, EL_M - 0.095, -0.0080)[0], (0.021, 0.008, 0.0065), 12, 6, F), "TONGUE", "jaw")
    done(p, cuts=1)

    # ---- hair: neat, short, white, combed straight back from a high forehead --------------------
    p = Part("Hair", "head")
    HL = [(0.00, 0.66), (0.28, 0.69), (0.50, 0.78), (0.70, 0.64), (0.92, 0.46), (1.12, 0.33), (1.27, 0.24),
          (1.34, 0.03), (1.45, 0.03), (1.52, 0.30), (1.62, 0.37), (1.72, 0.18), (1.84, -0.30), (2.05, -0.80),
          (2.45, -1.00), (math.pi + 0.01, -1.04)]      # nape hairline low: the big skull stays covered

    def groove(a, e):
        side = smoothstep(0.95, 0.35, e) * smoothstep(0.9, 1.4, abs(a))
        top = math.sin(a * 34 + 3.0 * math.sin(e * 5)) * smoothstep(1.42, 1.05, e)   # calm at the crown
        return (1 - side) * top + side * math.sin(e * 44 + a * 2.0)

    def hair_t(a, e):
        aa = abs(a)
        hl = interp(HL, aa)
        m = smoothstep(hl - 0.02, hl + 0.07, e)
        t = 0.0075 + 0.0095 * smoothstep(0.25, 1.15, e)
        t *= 1 - 0.45 * g(aa, 1.6, 0.35) * smoothstep(0.95, 0.25, e)          # short trimmed sides
        t += 0.0065 * g(a, 0, 0.6) * g(e, hl + 0.13, 0.13) * smoothstep(1.2, 0.0, aa)   # front swept up and back
        t += 0.0040 * g(aa, math.pi, 0.8) * g(e, 0.5, 0.45)                     # crown
        t *= 1 + 0.11 * groove(a, e)
        return m * t

    az_h = span((-math.pi, math.pi, 96))[:-1]
    el_h = span((-1.12, 1.50, 56))

    def hp(a, e):
        return head_point(a, e, hair_t(a, e) - 0.0032)[0]

    thick = {(i, j): hair_t(a, e) for j, e in enumerate(el_h) for i, a in enumerate(az_h)}

    def keep_h(i, j, ac, ec):
        i2 = (i + 1) % len(az_h)
        return max(thick[(i, j)], thick[(i2, j)], thick[(i, j + 1)], thick[(i2, j + 1)]) > 1e-4

    verts, faces, cen = grid(az_h, el_h, hp, True, top=head_point(0, math.pi / 2, hair_t(0, 1.5707) - 0.0032)[0],
                             keep=keep_h)

    def hair_col(a, e):
        return "HAIR"                     # strands are in the shape (grooves), not in the colour

    add_colored(p, verts, faces, cen, hair_col, "head")
    done(p, cuts=1)

    # ---- beard + moustache: full, trimmed, white, one volume grown from the face ----------------
    p = Part("Beard", "head")
    BT = [(0.00, -0.465), (0.28, -0.48), (0.40, -0.43), (0.56, -0.29), (0.84, -0.12), (1.12, -0.01),
          (1.36, 0.10), (1.50, 0.16), (1.70, 0.16)]

    def strands(a, e):
        return math.sin(a * 46 + e * 9) * 0.7 + math.sin(a * 17 - e * 23) * 0.3

    def beard_t(a, e):
        aa = abs(a)
        top = interp(BT, aa)
        m = smoothstep(top + 0.035, top - 0.05, e) * smoothstep(1.64, 1.54, aa)
        m *= smoothstep(0.012, 0.045, grin_d(a, e))          # clear of the open grin
        t = 0.0115
        t += 0.0040 * g(a, 0, 0.30) * g(e, -0.55, 0.07)        # moustache fullness
        t += 0.0095 * g(a, 0, 0.42) * g(e, -1.02, 0.22)        # chin: a little longer
        t += 0.0030 * g(aa, 0.9, 0.3) * g(e, -0.5, 0.3)        # full jaw line
        t *= 1 + 0.10 * strands(a, e)
        return m * t

    az_b = span((-1.75, -0.75, 10), (-0.75, 0.75, 36), (0.75, 1.75, 10))
    el_b = span((-1.48, -1.0, 6), (-1.0, 0.22, 34))
    thick = {(i, j): beard_t(a, e) for j, e in enumerate(el_b) for i, a in enumerate(az_b)}

    def keep_b(i, j, ac, ec):
        if grin_d(ac, ec) < 0.010:
            return False
        return max(thick[(i, j)], thick[(i + 1, j)], thick[(i, j + 1)], thick[(i + 1, j + 1)]) > 1e-4

    verts, faces, cen = grid(az_b, el_b, lambda a, e: head_point(a, e, beard_t(a, e) - 0.0035)[0], False, keep=keep_b)

    def beard_col(a, e):
        return "HAIR_SHADE" if e < -1.22 else "HAIR"      # only the hidden underside is a touch greyer

    add_colored(p, verts, faces, cen, beard_col, head_w)
    done(p, cuts=1)

    # ---- rimless glasses: thin lens edges, a fine bridge, gold temples --------------------------
    p = Part("Glasses", "head")
    rims = {}
    GX, GZ = 0.0290, 0.0215          # lens half width / height
    for s in (1, -1):
        es, n = head_point(EYE_AZ * s, EYE_EL, 0.0)
        F = surface_frame((n + V(0, -1, 0)).normalized())
        c = es + V(0, -0.021, 0.002) + V(0.002 * s, 0, 0)
        ux, uz = F @ V(1, 0, 0), F @ V(0, 0, 1)
        pts = []
        for k in range(21):
            t = 2 * math.pi * k / 20
            cx, cz = math.cos(t), math.sin(t)
            x = GX * math.copysign(abs(cx) ** 0.55, cx)
            z = GZ * math.copysign(abs(cz) ** 0.65, cz) - (0.003 if cz < 0 else 0.0)
            pts.append(c + ux * x + uz * z)
        p.add(tube(pts, 0.0013, sides=5, cap_start=False, cap_end=False), "GLASS")
        rims[s] = (c, ux, uz)
        outer = c + ux * (GX * s) + uz * 0.008
        ear, _ = head_point(1.45 * s, 0.10, 0.006)
        mid, _ = head_point(0.95 * s, 0.11, 0.010)
        p.add(tube([outer, outer + V(0.006 * s, 0.006, 0), mid, ear], 0.0013, sides=5), "GOLD")
        pad = c + ux * (-0.022 * s) + uz * (-0.008) + V(0, 0.006, 0)
        p.add(ellipsoid(pad, (0.0016, 0.0030, 0.0040), 6, 4), "GLASS")
    a = rims[1][0] + rims[1][1] * -GX + rims[1][2] * 0.008
    b = rims[-1][0] + rims[-1][1] * GX + rims[-1][2] * 0.008
    mid = (a + b) / 2 + V(0, -0.003, 0.004)
    p.add(tube([b, mid, a], 0.0012, sides=5), "GOLD")
    done(p, cuts=0)


# =================================================================== body
TORSO = [  # z, half width, front depth, back depth (kurta surface, under the jacket)
    (0.880, 0.186, 0.118, 0.124), (0.950, 0.182, 0.123, 0.120), (1.040, 0.176, 0.131, 0.112),
    (1.120, 0.177, 0.133, 0.109), (1.200, 0.181, 0.126, 0.107), (1.280, 0.189, 0.118, 0.108),
    (1.340, 0.193, 0.110, 0.106), (1.385, 0.180, 0.097, 0.096), (1.420, 0.135, 0.080, 0.078),
    (1.450, 0.078, 0.064, 0.060)]
JACKET = [
    (0.885, 0.197, 0.129, 0.135), (0.897, 0.197, 0.130, 0.135), (0.950, 0.193, 0.134, 0.131),
    (1.040, 0.187, 0.142, 0.123), (1.120, 0.188, 0.144, 0.120), (1.200, 0.192, 0.137, 0.118),
    (1.280, 0.200, 0.129, 0.119), (1.340, 0.206, 0.121, 0.117), (1.385, 0.203, 0.110, 0.108),
    (1.415, 0.170, 0.094, 0.090), (1.435, 0.120, 0.080, 0.076), (1.448, 0.082, 0.072, 0.068)]
SKIRT = [
    (0.970, 0.178, 0.124, 0.118), (0.900, 0.190, 0.124, 0.126), (0.800, 0.203, 0.132, 0.134),
    (0.700, 0.211, 0.140, 0.142), (0.600, 0.218, 0.147, 0.149), (0.535, 0.221, 0.151, 0.153),
    (0.520, 0.222, 0.152, 0.154)]


def section(prof, z, a, n=2.5, grow=0.0):
    rx, yf, yb = interp(prof, z)
    c, s = math.cos(a), math.sin(a)
    x = (rx + grow) * math.copysign(abs(c) ** (2 / n), c)
    y = -((yf if s > 0 else yb) + grow) * math.copysign(abs(s) ** (2 / n), s)
    return V(x, y, z)


def surf_at(prof, x, z, out=0.0, n=2.5, front=True):
    """Point on a section profile at lateral x (front or back), pushed `out` along the normal."""
    rx = interp(prof, z)[0]
    c = max(-1.0, min(1.0, x / rx))
    cc = math.copysign(abs(c) ** (n / 2), c)
    a = math.acos(cc) * (1 if front else -1)
    p = section(prof, z, a, n)
    e = 1e-3
    t1 = section(prof, z, a + e, n) - section(prof, z, a - e, n)
    t2 = section(prof, z + e, a, n) - section(prof, z - e, a, n)
    nn = t1.cross(t2).normalized()
    if nn.dot(V(p.x, p.y, 0)) < 0:
        nn = -nn
    return p + nn * out, nn


def build_body(done, rig):
    B = bone_defs()
    # ============ skin: neck, wrists + hands, ankles + feet =======================================
    skin = Part("Body", "chest")
    skin.add(tube([V(0, 0.010, 1.37), V(0, 0.006, 1.43), V(0, 0.004, 1.49), V(0, 0.002, 1.56)],
                  [(0.060, 0.064), (0.061, 0.065), (0.064, 0.068), (0.064, 0.068)], sides=16), "SKIN", neck_w)
    for side, s in SIDES:
        add_hand(skin, rig, side, s)
        sh, el, wr, hy, hz = arm_points(s)
        fa = (wr - el).normalized()
        skin.add(tube([wr - fa * 0.040, wr - fa * 0.010, wr + hy * 0.012],
                      [(0.031, 0.026), (0.030, 0.025), (0.029, 0.022)], sides=12, ref=hz),
                 "SKIN", lambda v, side=side, wr=wr, fa=fa: {
                     f"forearm_{side}": 1 - smoothstep(-0.02, 0.01, (v - wr).dot(fa)),
                     f"hand_{side}": smoothstep(-0.02, 0.01, (v - wr).dot(fa))})
        add_foot_skin(skin, side, s)
    done(skin, cuts=1)

    # ============ kurta: torso, long skirt with side slits, sleeves, collar ========================
    k = Part("Kurta", "chest")
    zs = [0.880, 0.95, 1.04, 1.12, 1.20, 1.28, 1.34, 1.385, 1.405, 1.420, 1.436, 1.450]
    rings = [[section(TORSO, z, 2 * math.pi * i / 32) for i in range(32)] for z in zs]
    k.add(ring_geo(rings), "KURTA", torso_w)
    # skirt: superellipse rings with soft folds toward the hem, open slits on both sides
    zs = [0.970, 0.900, 0.840, 0.780, 0.720, 0.660, 0.600, 0.550, 0.532, 0.520]
    NS = 48
    verts = []
    for z in zs:
        for i in range(NS):
            a = 2 * math.pi * i / NS
            q = section(SKIRT, z, a, 2.2)
            fold = 0.0085 * smoothstep(0.90, 0.60, z) * math.sin(11 * a + 0.7 * math.sin(z * 9))
            r = V(q.x, q.y, 0).normalized()
            verts.append(tuple(q + r * fold))
    hem, body = [], []
    for j in range(len(zs) - 1):
        zc = (zs[j] + zs[j + 1]) / 2
        for i in range(NS):
            ac = 2 * math.pi * (i + 0.5) / NS
            side_gap = min(abs(math.sin(ac)), 1.0)
            if zc < 0.775 and side_gap < 0.07:      # the side slits
                continue
            f = (j * NS + i, j * NS + (i + 1) % NS, (j + 1) * NS + (i + 1) % NS, (j + 1) * NS + i)
            (hem if j >= len(zs) - 3 else body).append(f)
    k.add((verts, body), "KURTA", skirt_w)
    k.add((verts, hem), "KURTA_SHADE", skirt_w)
    # collar: a small standing band that shows above the jacket collar
    col = [V(0.066 * math.cos(t), 0.004 - 0.061 * math.sin(t), 1.459) for t in
           [math.radians(90 + 11 + (360 - 22) * i / 28) for i in range(29)]]
    taper = [(0.0165 * (0.55 + 0.45 * math.sin(math.pi * i / 28) ** 0.35), 0.0026) for i in range(29)]
    k.add(tube(col, taper, sides=8, ref=V(0, 0, 1)), "KURTA", torso_w)
    # long sleeves: deltoid, one tube through the elbow, gathers above the cuff, cuff band
    for side, s in SIDES:
        sh, el, wr, hy, hz = arm_points(s)
        aw = chain_weight(sh, el, wr, f"upper_arm_{side}", f"forearm_{side}", 0.78, 1.20,
                          parent=f"shoulder_{side}", p0=-0.12, p1=0.25, pmax=0.55)
        k.add(ellipsoid(sh + V(-0.004 * s, 0.0, -0.022), (0.063, 0.066, 0.060), 14, 10), "KURTA", aw)
        prof = [(-0.05, 0.058), (0.0, 0.064), (0.25, 0.065), (0.5, 0.064), (0.75, 0.060), (0.92, 0.057),
                (1.0, 0.058), (1.08, 0.056), (1.30, 0.054), (1.55, 0.051), (1.70, 0.050), (1.75, 0.0535),
                (1.80, 0.0505), (1.84, 0.0530), (1.88, 0.0505)]
        k.add(limb_tube(sh, el, wr, prof, sides=14, cap_start=False, cap_end=False), "KURTA", aw)
        cuff = [(1.875, 0.0480), (1.90, 0.0490), (1.94, 0.0485), (1.965, 0.0460)]
        k.add(limb_tube(sh, el, wr, cuff, sides=14, cap_start=False), "KURTA_SHADE", aw)
    done(k)

    # ============ Nehru jacket (sleeveless, saffron) ================================================
    jk = Part("Jacket", "chest")
    zs = [z for z, *_ in JACKET]
    rings = [[section(JACKET, z, 2 * math.pi * i / 40) for i in range(40)] for z in zs]
    jv = [tuple(p) for r in rings for p in r]
    hem_f, body_f = [], []
    for j in range(len(zs) - 1):
        for i in range(40):
            f = (j * 40 + i, j * 40 + (i + 1) % 40, (j + 1) * 40 + (i + 1) % 40, (j + 1) * 40 + i)
            (hem_f if j == 0 else body_f).append(f)
    jk.add((jv, body_f), "JACKET", torso_w)
    jk.add((jv, hem_f), "JACKET_SHADE", torso_w)
    # standing (mandarin) collar
    col = [V(0.074 * math.cos(t), 0.002 - 0.068 * math.sin(t), 1.447) for t in
           [math.radians(90 + 13 + (360 - 26) * i / 28) for i in range(29)]]
    taper = [(0.0205 * (0.60 + 0.40 * math.sin(math.pi * i / 28) ** 0.35), 0.0034) for i in range(29)]
    jk.add(tube(col, taper, sides=8, ref=V(0, 0, 1)), "JACKET", torso_w)
    # front edge, centre placket, six buttons
    edge = [surf_at(JACKET, 0.010, z, 0.0012)[0] for z in (0.888, 0.95, 1.05, 1.15, 1.25, 1.33, 1.39, 1.425)]
    jk.add(tube(edge, 0.0013, sides=5), "JACKET_DARK", torso_w)
    for z in (1.385, 1.300, 1.215, 1.130, 1.045, 0.960):
        c, n = surf_at(JACKET, 0.0, z, 0.0024)
        F = surface_frame(n)
        jk.add(ellipsoid(c, (0.0074, 0.0030, 0.0074), 10, 5, F), "BUTTON", torso_w)
        jk.add(ellipsoid(c + n * 0.0018, (0.0040, 0.0012, 0.0040), 8, 4, F), "BUTTON_HI", torso_w)
    # welt pockets: left chest, two at the hips
    for x, z, w in ((0.105, 1.255, 0.036), (0.112, 0.985, 0.040), (-0.112, 0.985, 0.040)):
        c, n = surf_at(JACKET, x, z, 0.0008)
        F = surface_frame(n)
        ux, uz = F @ V(1, 0, 0), F @ V(0, 0, 1)
        jk.add(prism([c - ux * w - uz * 0.006, c + ux * w - uz * 0.006, c + ux * w + uz * 0.006,
                      c - ux * w + uz * 0.006], n, 0.0028), "JACKET_SHADE", torso_w)
    # seams: centre back, both sides
    back = [surf_at(JACKET, 0.0, z, 0.0008, front=False)[0] for z in (0.89, 1.0, 1.12, 1.24, 1.34, 1.42)]
    jk.add(tube(back, 0.0011, sides=4), "JACKET_SHADE", torso_w)
    for s in (1, -1):
        sd = [section(JACKET, z, 0.0 if s > 0 else math.pi, grow=0.0008) for z in (0.89, 0.98, 1.08, 1.17, 1.24)]
        jk.add(tube(sd, 0.0011, sides=4), "JACKET_SHADE", torso_w)
    # armhole edge: a soft piped trim where the sleeve comes out
    for s in (1, -1):
        c = V(0.180 * s, 0.008, 1.300)
        u = V(-0.30 * s, 0, 1).normalized()
        trim = [c + u * (0.100 * math.cos(t)) + V(0, 0.090 * math.sin(t), 0) + V(0.012 * s, 0, 0) * math.cos(t) ** 2
                for t in [2 * math.pi * i / 24 for i in range(25)]]
        keep = [q for q in trim if q.z > 1.215]
        jk.add(tube(keep, 0.0042, sides=6), "JACKET_SHADE", torso_w)
    done(jk)

    # ============ lapel pin: a small tricolour on the left chest ====================================
    pin = Part("Lapel_Pin", "chest")
    c, n = surf_at(JACKET, 0.108, 1.300, 0.0015)
    F = surface_frame(n)
    ux, uz = F @ V(1, 0, 0), F @ V(0, 0, 1)
    for k_, col_ in ((1, "PIN_SAFFRON"), (0, "PIN_WHITE"), (-1, "PIN_GREEN")):
        cc = c + uz * (0.0042 * k_)
        pin.add(prism([cc - ux * 0.0095 - uz * 0.0021, cc + ux * 0.0095 - uz * 0.0021, cc + ux * 0.0095 + uz * 0.0021,
                       cc - ux * 0.0095 + uz * 0.0021], n, 0.0018), col_, torso_w)
    pin.add(ellipsoid(c + n * 0.0019, (0.0016, 0.0005, 0.0016), 8, 3, F), "PIN_NAVY", torso_w)
    done(pin)

    # ============ churidar: fitted legs gathered at the ankles ======================================
    ch = Part("Churidar", "hips")
    ch.add(ellipsoid(V(0, 0.004, 0.905), (0.168, 0.118, 0.080), 16, 8), "CHURIDAR", "hips")
    for side, s in SIDES:
        hip, knee, ank, *_ = leg_points(s)
        lw = chain_weight(hip, knee, ank, f"thigh_{side}", f"shin_{side}", 0.70, 1.30, parent="hips", pmax=0.6)
        prof = [(-0.05, 0.080), (0.0, 0.088), (0.3, 0.084), (0.6, 0.076), (0.85, 0.066), (1.0, 0.0625),
                (1.12, 0.0640), (1.30, 0.0660), (1.45, 0.0620), (1.58, 0.0550)]
        for i in range(9):
            st = 1.66 + 0.036 * i + (0.007 if i % 3 == 1 else 0.0)
            prof.append((st, (0.0535 + 0.0010 * (i % 3)) if i % 2 else 0.0515))
        prof.append((2.0, 0.046))
        ch.add(limb_tube(hip, knee, ank, prof, sides=14), "CHURIDAR", lw)
        for st in (0.98, 1.06):     # soft creases behind the knee area
            c = hip + (knee - hip) * st if st <= 1 else knee + (ank - knee) * (st - 1)
            ch.add(tube([c + V(-0.045 * s, 0.020, 0.004), c + V(0.0, 0.050, 0.0), c + V(0.045 * s, 0.020, -0.004)],
                        0.0024, sides=5), "CHURIDAR_SHADE", lw)
    done(ch)

    # ============ sandals: dark brown leather chappals ==============================================
    sd = Part("Sandals", "foot_L")
    for side, s in SIDES:
        add_sandal(sd, side, s)
    done(sd, cuts=1)


def foot_frame(s):
    hip, knee, ank, ball, toe, fd = leg_points(s)
    lat = V(0, 0, 1).cross(fd).normalized() * -1
    a = V(ank.x, ank.y, 0.0)

    def L(x, y, z):
        return a + lat * (x * s) + fd * y + V(0, 0, z)

    def w(v, side="LR"[s < 0]):
        t = (v - a).dot(fd)
        k = smoothstep(0.110, 0.140, t)
        return {f"foot_{side}": 1 - k, f"toe_{side}": k}
    return L, lat, fd, w


def add_foot_skin(p, side, s):
    L, lat, fd, w = foot_frame(s)
    hip, knee, ank, *_ = leg_points(s)
    p.add(tube([ank + V(0, 0, 0.065), ank + V(0, 0, 0.02), ank - V(0, 0, 0.025)], [0.043, 0.044, 0.046], sides=12),
          "SKIN", lambda v, side=side: {f"shin_{side}": smoothstep(0.03, 0.08, v.z), f"foot_{side}": 1 - smoothstep(0.03, 0.08, v.z)})
    fr = [(-0.060, 0.050, 0.034, 0.026), (-0.025, 0.064, 0.046, 0.038), (0.030, 0.060, 0.052, 0.036),
          (0.090, 0.048, 0.054, 0.026), (0.150, 0.040, 0.052, 0.018), (0.190, 0.036, 0.044, 0.014)]
    rings = [[L(rx * math.cos(2 * math.pi * k / 12), y, zc + rz * math.sin(2 * math.pi * k / 12)) for k in range(12)]
             for y, zc, rx, rz in fr]
    p.add(ring_geo(rings, L(0, -0.070, 0.050), L(0, 0.200, 0.036)), "SKIN", w)
    rot = Matrix((lat * s, fd, V(0, 0, 1))).transposed()
    for x, y, r in ((-0.028, 0.196, 0.0150), (-0.006, 0.202, 0.0108), (0.011, 0.198, 0.0100),
                    (0.026, 0.191, 0.0092), (0.039, 0.180, 0.0084)):
        c = L(x, y, 0.026 + r * 0.7)
        p.add(ellipsoid(c, (r, r * 1.30, r * 0.78), 10, 6, rot), "SKIN", w)
        p.add(ellipsoid(c + fd * (r * 0.75) + V(0, 0, r * 0.45), (r * 0.62, r * 0.55, r * 0.18), 8, 4, rot), "NAIL", w)


def add_sandal(p, side, s):
    L, lat, fd, w = foot_frame(s)

    def outline(z, grow=0.0, n=20):
        pts = []
        for k in range(n):
            t = 2 * math.pi * k / n
            c, sn = math.cos(t), math.sin(t)
            x = (0.058 + grow) * math.copysign(abs(sn) ** (2 / 2.6), sn) + 0.006 * c
            y = 0.068 + (0.150 + grow) * math.copysign(abs(c) ** (2 / 2.6), c)
            pts.append(L(x, y, z))
        return pts

    p.add(ring_geo([outline(0.0), outline(0.010), outline(0.016, -0.002)], L(0.006, 0.068, 0.0), L(0.006, 0.068, 0.016)),
          "SOLE", w)
    p.add(ring_geo([outline(0.016, -0.003), outline(0.024, -0.005)], None, L(0.006, 0.068, 0.024)), "LEATHER", w)
    # wide instep band, toe ring round the big toe, a thin strap between them
    band = [L(0.060 * math.cos(t), 0.075 + 0.006 * math.sin(t), 0.024 + 0.046 * math.sin(t)) for t in
            [math.pi * i / 10 for i in range(11)]]
    p.add(tube(band, (0.020, 0.0045), sides=6, ref=fd), "LEATHER_DARK", w)
    stitch = [L(0.060 * math.cos(t), 0.075 + 0.006 * math.sin(t) - 0.0185, 0.024 + 0.046 * math.sin(t) + 0.0006)
              for t in [math.pi * i / 10 for i in range(11)]]
    p.add(tube(stitch, 0.0011, sides=4), "LEATHER", w)
    toe = L(-0.028, 0.170, 0.030)
    ring = [toe + lat * (s * 0.016 * math.cos(t)) + V(0, 0, 0.012 * math.sin(t)) for t in
            [math.pi * i / 8 for i in range(9)]]
    p.add(tube(ring, (0.0045, 0.0032), sides=5, ref=fd), "LEATHER_DARK", w)
    p.add(tube([toe + V(0, 0, 0.010), L(-0.010, 0.120, 0.040), L(0.0, 0.085, 0.060)], (0.0040, 0.0025), sides=5),
          "LEATHER_DARK", w)


def add_hand(p, rig, side, s):
    """Open, relaxed hand with five separate fingers (three joints each) and nails."""
    M = rest(rig, f"hand_{side}")
    mir = Matrix.Scale(s, 4, V(1, 0, 0))
    W = M @ mir                                         # hand space (L layout) -> world
    hand = f"hand_{side}"

    def palm_w(v):
        q = (W.inverted() @ v)
        k = smoothstep(0.012, -0.012, q.y)
        return {hand: 1 - 0.35 * k, f"forearm_{side}": 0.35 * k}

    rings = []
    for y, wx, tz, zc in ((-0.010, 0.026, 0.017, 0.000), (0.010, 0.031, 0.0185, 0.001), (0.035, 0.0365, 0.018, 0.002),
                          (0.060, 0.0395, 0.0165, 0.002), (0.080, 0.0405, 0.0145, 0.002), (0.092, 0.0385, 0.0125, 0.002)):
        ring = []
        for i in range(16):
            t = 2 * math.pi * i / 16
            c, sn = math.cos(t), math.sin(t)
            ring.append(W @ V(wx * math.copysign(abs(c) ** (2 / 2.6), c), y,
                              zc + tz * math.copysign(abs(sn) ** (2 / 2.6), sn)))
        rings.append(ring)
    p.add(ring_geo(rings, W @ V(0, -0.016, 0.0), W @ V(0, 0.098, 0.002)), "SKIN", palm_w)
    Rm = W.to_3x3()
    p.add(ellipsoid(W @ V(0.021, 0.030, -0.008), (0.016, 0.027, 0.011), 12, 8,
                    Rm @ Matrix.Rotation(math.radians(25), 3, "Z")), "SKIN", palm_w)       # thumb ball
    p.add(ellipsoid(W @ V(-0.026, 0.042, -0.006), (0.012, 0.030, 0.010), 12, 8, Rm), "SKIN", palm_w)
    for fn in FINGER_NAMES:
        pts, dors = finger_chain(fn)
        if fn == "thumb":
            radii = THUMB[3]
        else:
            radii = FINGERS[fn][3]
            kn = pts[0] + V(0, -0.004, 0.0075)
            p.add(ellipsoid(W @ kn, (0.0075, 0.0085, 0.0045), 8, 5, Rm), "SKIN", hand)   # knuckle
        d0 = (pts[1] - pts[0]).normalized()
        path = [pts[0] - d0 * 0.010]
        rad = [radii[0] * 1.05]
        for kk in range(3):
            a, b = pts[kk], pts[kk + 1]
            for t in (0.0, 0.5):
                path.append(a + (b - a) * t)
                rad.append((radii[kk] + (radii[kk + 1] - radii[kk]) * t) * (1.07 if t == 0.0 and kk > 0 else 1.0))
        dl = (pts[3] - pts[2]).normalized()
        r_tip = radii[3]
        path.append(pts[3] - dl * r_tip * 0.6)
        rad.append(r_tip)
        wpath = [W @ q for q in path]
        bones = [f"{fn}_0{i + 1}_{side}" for i in range(3)]
        joints = [W @ q for q in pts]

        def fw(v, joints=joints, bones=bones):
            best, bi, bt = 1e9, 0, 0.0
            for i in range(3):
                a, b = joints[i], joints[i + 1]
                ab = b - a
                t = max(-0.5, min(1.0, (v - a).dot(ab) / ab.length_squared))
                dd = (v - (a + ab * max(0.0, t))).length
                if dd < best:
                    best, bi, bt = dd, i, t
            out = {}
            seg_len = (joints[bi + 1] - joints[bi]).length
            blend = min(0.5, 0.004 / seg_len)
            if bi == 0 and bt < blend:
                k = smoothstep(-blend * 1.5, blend, bt)
                out = {hand: 1 - k, bones[0]: k}
            elif bt < blend and bi > 0:
                k = smoothstep(-blend, blend, bt)
                out = {bones[bi - 1]: 1 - k, bones[bi]: k}
            else:
                out = {bones[bi]: 1.0}
            return out

        p.add(tube(wpath, rad, sides=10, ref=W.to_3x3() @ dors[0]), "SKIN", fw)
        p.add(ellipsoid(W @ (pts[3] - dl * r_tip * 0.55), r_tip * 0.98, 10, 6), "SKIN", bones[2])
        # nail on the back of the last joint
        nd = dors[2]
        nc = pts[2] + (pts[3] - pts[2]) * 0.58 + nd * (radii[3] * 0.78)
        Fn = W.to_3x3() @ frame(dl, nd)
        p.add(ellipsoid(W @ nc, (radii[3] * 0.72, (pts[3] - pts[2]).length * 0.42, 0.0016), 8, 4, Fn), "NAIL", bones[2])


# =================================================================== materials (as on the elder reference)
# The elder reference uses one material per surface type with its own 1024 px texture (skin, cloth,
# leather, wood). Here: Skin, Cloth, Leather, Hair carry a generated, tiling detail texture (pores,
# weave, grain, strands); the colour of each zone comes from the palette, baked with the ambient
# occlusion into the vertex colour COLOR_0 (glTF: base colour = texture x COLOR_0).
MAT_OF = {
    **{c: "Skin" for c in ("SKIN", "SKIN_SHADE", "SKIN_DARK", "CHEEK", "LIP", "NAIL", "MOUTH", "TONGUE")},
    **{c: "Hair" for c in ("HAIR", "HAIR_SHADE", "HAIR_DARK", "BROW", "BROW_DARK")},
    **{c: "Cloth" for c in ("KURTA", "KURTA_SHADE", "KURTA_SEAM", "JACKET", "JACKET_SHADE", "JACKET_DARK",
                             "CHURIDAR", "CHURIDAR_SHADE")},
    **{c: "Leather" for c in ("LEATHER", "LEATHER_DARK", "SOLE")},
    **{c: "Gloss" for c in ("EYE_W", "IRIS", "PUPIL", "EYE_HI", "LASH", "TEETH", "BUTTON", "BUTTON_HI",
                             "PIN_SAFFRON", "PIN_WHITE", "PIN_GREEN", "PIN_NAVY")},
    **{c: "Metal" for c in ("GLASS", "GOLD")},
}
#            texture      tile (m)  roughness  metallic
MATS = {"Skin":    ("modi_skin",    0.14, 0.55, 0.0),
        "Cloth":   ("modi_cloth",   0.09, 0.92, 0.0),
        "Leather": ("modi_leather", 0.07, 0.62, 0.0),
        "Hair":    ("modi_hair",    0.05, 0.72, 0.0),
        "Gloss":   (None,           0.0,  0.22, 0.0),
        "Metal":   (None,           0.0,  0.30, 0.85)}


def _noise(n, freq, seed, aniso=(1.0, 1.0)):
    """Tiling noise (n x n): white noise low-passed in the frequency domain, normalised to -1..1."""
    import numpy as np
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(f, f)
    filt = np.exp(-((fx * aniso[0]) ** 2 + (fy * aniso[1]) ** 2) / (2 * freq ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * filt))
    return out / (np.abs(out).max() + 1e-9)


def make_detail_textures(n=1024, save=True):
    """The four detail textures (near white, so the vertex colour sets the hue). save=False: in memory
    only (the mobile GLB embeds 512 px copies without touching the 1024 px files)."""
    import numpy as np
    y, x = np.mgrid[0:n, 0:n] / n
    tex = {}
    # skin: soft mottling, fine pores, a faint warm variation
    v = 0.95 + 0.030 * _noise(n, 6, 1) + 0.018 * _noise(n, 40, 2) - 0.045 * np.clip(_noise(n, 180, 3) - 0.45, 0, 1)
    rgb = np.stack([v + 0.012 * _noise(n, 10, 4), v, v - 0.010 * _noise(n, 10, 4)], -1)
    tex["modi_skin"] = rgb
    # cloth: plain weave (over-under threads) with slubs along the threads
    N = 40
    u, w = x * N, y * N
    fu, fw = u % 1.0, w % 1.0
    over = ((np.floor(u) + np.floor(w)) % 2) == 0
    warp = np.sin(np.pi * fu) * (0.55 + 0.45 * np.sin(np.pi * fw))
    weft = np.sin(np.pi * fw) * (0.55 + 0.45 * np.sin(np.pi * fu))
    val = np.where(over, warp, weft)
    slub = np.where(over, _noise(n, 30, 5, (0.15, 1.0)), _noise(n, 30, 6, (1.0, 0.15)))
    v = 0.90 + 0.09 * val + 0.025 * slub + 0.012 * _noise(n, 5, 7)
    tex["modi_cloth"] = np.stack([v, v, v], -1)
    # leather: pebbled grain and creases
    gr = np.abs(_noise(n, 90, 8))
    v = 0.90 + 0.08 * (gr ** 0.5) - 0.06 * np.clip(0.12 - np.abs(_noise(n, 25, 9)), 0, 1) / 0.12 \
        + 0.03 * _noise(n, 6, 10)
    tex["modi_leather"] = np.stack([v, v, v], -1)
    # hair: fine strands (stretched noise) with a soft sheen variation
    v = 0.95 + 0.05 * _noise(n, 160, 11, (0.08, 1.0)) + 0.02 * _noise(n, 12, 12)
    tex["modi_hair"] = np.stack([v, v, v], -1)
    imgs = {}
    for name, rgb in tex.items():
        rgb = np.clip(rgb, 0.0, 1.0)
        img = bpy.data.images.new(name, n, n, alpha=False)
        px = np.ones((n, n, 4), dtype=np.float32)
        px[..., :3] = rgb
        img.pixels.foreach_set(px.ravel())
        if save:
            img.filepath_raw = os.path.join(HERE, "textures", f"{name}.png")
            img.file_format = "PNG"
            img.save()
        imgs[name] = img
    return imgs


def make_style_materials(imgs):
    mats = {}
    for name, (texname, _tile, rough, metal) in MATS.items():
        m = bpy.data.materials.new(f"Modi_{name}")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = geo.AO_ATTR
        attr.location = (-550, -60)
        if texname:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = imgs[texname]
            tex.location = (-550, 260)
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            mix.location = (-250, 200)
            nt.links.new(tex.outputs["Color"], mix.inputs["A"])
            nt.links.new(attr.outputs["Color"], mix.inputs["B"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5 if name == "Gloss" else 0.35
        mats[name] = m
    return mats


def apply_style_materials(objs, mats):
    """Per face: material from its palette colour, palette colour x AO into the vertex colour,
    box-projected UVs for the tiling detail textures. Returns {object: palette UVs} for the FBX."""
    import numpy as np
    order = geo.ORDER
    grid = geo.GRID
    pal_uvs = {}
    for o in objs.values():
        me = o.data
        uvl = me.uv_layers[0]
        nl = len(me.loops)
        uv = np.empty(nl * 2, dtype=np.float32)
        uvl.data.foreach_get("uv", uv)
        pal_uvs[o.name] = uv.copy()
        uv = uv.reshape(-1, 2)
        ao_attr = me.color_attributes.get(geo.AO_ATTR)
        ao = np.ones(nl * 4, dtype=np.float32)
        if ao_attr is not None:
            ao_attr.data.foreach_get("color", ao)
        ao = ao.reshape(-1, 4)[:, 0]
        # palette colour of each face (from the centre of its palette cell)
        names = []
        for poly in me.polygons:
            s0, n0 = poly.loop_start, poly.loop_total
            cu, cv = uv[s0:s0 + n0].mean(0)
            col = min(grid - 1, max(0, int(cu * grid)))
            row = min(grid - 1, max(0, int((1.0 - cv) * grid)))
            names.append(order[min(len(order) - 1, row * grid + col)])
        used = sorted({MAT_OF[c] for c in names}, key=list(MATS).index)
        me.materials.clear()
        for mname in used:
            me.materials.append(mats[mname])
        idx = {mname: i for i, mname in enumerate(used)}
        me.polygons.foreach_set("material_index", [idx[MAT_OF[c]] for c in names])
        # vertex colour = palette colour (linear) x AO
        lin = {c: tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in geo.PALETTE[c])
               for c in set(names)}
        col = np.ones((nl, 4), dtype=np.float32)
        new_uv = np.zeros((nl, 2), dtype=np.float32)
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        lv = np.empty(nl, dtype=np.int32)
        me.loops.foreach_get("vertex_index", lv)
        for poly, c in zip(me.polygons, names):
            s0, n0 = poly.loop_start, poly.loop_total
            col[s0:s0 + n0, :3] = lin[c]
            col[s0:s0 + n0, :3] *= ao[s0:s0 + n0, None]
            tile = MATS[MAT_OF[c]][1] or 1.0
            ax = int(np.argmax(np.abs(poly.normal)))
            keep = [i for i in range(3) if i != ax]
            new_uv[s0:s0 + n0] = co[lv[s0:s0 + n0]][:, keep] / tile
        attr = me.color_attributes.get(geo.AO_ATTR) or me.color_attributes.new(geo.AO_ATTR, "BYTE_COLOR", "CORNER")
        attr.data.foreach_set("color", col.ravel())
        me.color_attributes.active_color = attr
        uvl.data.foreach_set("uv", new_uv.ravel())
    return pal_uvs


# =================================================================== build
def build_parts(rig, collection, mat):
    objs, cuts_of = {}, {}

    def done(part, cuts=2):
        objs[part.name] = part.build(collection, mat, rig, V(0, 0, 0), smooth=False)
        cuts_of[part.name] = 0 if FAST else (max(0, cuts - 1) if MOBILE else cuts)
        return objs[part.name]

    build_head(done)
    for o in objs.values():                       # caricature: the whole head group, HS times bigger
        for v in o.data.vertices:
            v.co = hs(v.co)
    build_body(done, rig)
    # the whole figure (and the rig) to the final height
    global K
    K = HEIGHT / max(v.co.z for o in objs.values() for v in o.data.vertices)
    for o in objs.values():
        for v in o.data.vertices:
            v.co *= K
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    ends = {eb.name: (eb.head * K, eb.tail * K) for eb in rig.data.edit_bones}   # read all first: a
    for eb in rig.data.edit_bones:                                                # connected head moves
        eb.head, eb.tail = ends[eb.name]                                          # its parent's tail
    bpy.ops.object.mode_set(mode="OBJECT")
    # smooth style (as geo.finish_style, with per-part subdivision: the dense head grids get one cut)
    for name, o in objs.items():
        orient_outward(o)
        geo.smooth_mesh(o, cuts_of[name])
        floor = [v for v in o.data.vertices if v.co.z < 0.0005]   # smoothing rounds soles below the floor:
        for v in floor:                                            # keep their undersides flat on it
            v.co.z = 0.0005
    bpy.context.view_layer.update()
    if not FAST:
        geo.bake_vertex_ao(list(objs.values()))
    for o in objs.values():
        o["tris"] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return objs


def orient_outward(o):
    """Weld the colour zones of each surface, make the winding consistent, and turn every OPEN
    island (hair, beard, skirt, sleeves, lids) so its normals point away from its own centre."""
    import bmesh
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.faces.index_update()
    seen = set()
    for f in bm.faces:
        if f.index in seen:
            continue
        isl, stack = [], [f]
        seen.add(f.index)
        while stack:
            a = stack.pop()
            isl.append(a)
            for e in a.edges:
                for b in e.link_faces:
                    if b.index not in seen:
                        seen.add(b.index)
                        stack.append(b)
        if not any(e.is_boundary for a in isl for e in a.edges):
            continue                                     # closed: the recalculation got it right
        area = sum(a.calc_area() for a in isl) or 1.0
        cen = sum((a.calc_center_median() * a.calc_area() for a in isl), Vector()) / area
        score = sum(a.normal.dot((a.calc_center_median() - cen).normalized()) * a.calc_area() for a in isl)
        if score < 0:
            bmesh.ops.reverse_faces(bm, faces=isl)
    bm.to_mesh(me)
    bm.free()
    me.update()


# =================================================================== animation
def E(yaw=0.0, pitch=0.0, roll=0.0):
    return (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "X")
            @ Matrix.Rotation(math.radians(roll), 3, "Y"))


def mirror(v):
    return V(-v.x, v.y, v.z)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def a_pose():
    p = {"off": V(0, 0, 0), "hips": (0, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0),
         "head": (0, 0, 0), "shrug_L": 0.0, "shrug_R": 0.0, "jaw": 0.0, "brow": 0.0, "smile": 0.0}
    for side, s in SIDES:
        l = side
        sh, el, wr, hy, hz = arm_points(s)
        mid = (sh + wr) / 2
        p[f"w_{l}"] = wr.copy()
        p[f"pole_{l}"] = (el - mid).normalized()
        p[f"hy_{l}"] = hy.copy()
        p[f"hz_{l}"] = hz.copy()
        p[f"curl_{l}"] = 0.0
        p[f"thumb_{l}"] = 0.0
        hip, knee, ank, *_ = leg_points(s)
        p[f"ank_{l}"] = ank.copy()
        p[f"knee_{l}"] = V(0, -1, 0)
        p[f"foot_{l}"] = (0.0, 0.0, 0.0)
        p[f"toe_{l}"] = 0.0
    return p


def idle_pose():
    p = a_pose()
    p.update({"off": V(0, 0, -0.004), "smile": 0.35})
    for side, s in SIDES:
        w = V(0.285, -0.040, 0.858)
        p[f"w_{side}"] = w if s > 0 else mirror(w)
        p[f"pole_{side}"] = V(0.45 * s, 1.0, -0.15)
        p[f"hy_{side}"] = V(0.07 * s, -0.12, -1.0)
        p[f"hz_{side}"] = V(1.0 * s, -0.05, 0.07)
        p[f"curl_{side}"] = 0.30
        p[f"thumb_{side}"] = 0.25
    return p


def lerp_pose(a, b, t):
    out = {}
    for k, va in a.items():
        vb = b[k]
        if isinstance(va, Vector):
            out[k] = va.lerp(vb, t)
        elif isinstance(va, tuple):
            out[k] = tuple(x + (y - x) * t for x, y in zip(va, vb))
        else:
            out[k] = va + (vb - va) * t
    return out


def keyed(keys, f):
    for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            return lerp_pose(p0, p1, ease((f - f0) / (f1 - f0)))
    return dict(keys[-1][1])


def loop_sin(f, n, cycles=1.0, phase=0.0):
    return math.sin(2 * math.pi * (cycles * f / n + phase))


def turn_about(p, keys_pos, keys_vec, R, pivot):
    """Carry hand targets with the upper body when it bows (so joined hands stay at the chest)."""
    for k in keys_pos:
        p[k] = pivot + R @ (p[k] - pivot)
    for k in keys_vec:
        p[k] = R @ p[k]


def anim_a_pose(f, n):
    return a_pose()


def anim_idle(f, n=48):
    p = idle_pose()
    b = loop_sin(f, n)
    p["chest"] = (0, 1.0 * b, 0)
    p["spine"] = (0, 0.5 * b, 0)
    p["shrug_L"] = p["shrug_R"] = 0.8 * b
    p["hips"] = (0, 0, 1.0 * loop_sin(f, n, 1, 0.25))
    p["off"] = V(0.004 * loop_sin(f, n, 1, 0.25), 0, -0.004 + 0.002 * b)
    p["head"] = (2.0 * loop_sin(f, n, 1, 0.1), -1.2 * b, -1.0 * loop_sin(f, n, 1, 0.25))
    for side, s in SIDES:
        p[f"w_{side}"] = p[f"w_{side}"] + V(0, 0.004 * b, 0.003 * b)
    p["smile"] = 0.35 + 0.05 * b
    return p


def gait(ph, stride=0.13, lift=0.055):
    ph %= 1.0
    if ph < 0.55:
        t = ph / 0.55
        y = -stride + 2 * stride * t
        z = 0.0
        pitch = (-14 * (1 - ease(t / 0.25)) if t < 0.25 else 0.0) + (20 * ease((t - 0.7) / 0.3) if t > 0.7 else 0.0)
    else:
        t = (ph - 0.55) / 0.45
        y = stride - 2 * stride * ease(t)
        z = lift * math.sin(math.pi * t)
        pitch = 20 - 34 * ease(t)
    return y, z, pitch


def anim_walk(f, n=24):
    p = idle_pose()
    ph = f / n
    for side, s, off in (("L", 1, 0.0), ("R", -1, 0.5)):
        y, z, pitch = gait(ph + off)
        # toe down (push-off): lift by the ball's drop; toe up (heel strike): lift by the heel's drop
        lift_heel = (0.13 if pitch > 0 else 0.085) * abs(math.sin(math.radians(pitch)))
        p[f"ank_{side}"] = V(0.105 * s, 0.012 + y, LEG["ankle"] + z + lift_heel)
        p[f"foot_{side}"] = (0.0, pitch, 0.0)
        p[f"toe_{side}"] = max(0.0, pitch) * 0.9
        p[f"knee_{side}"] = V(0.05 * s, -1, 0)
        swing = math.cos(2 * math.pi * (ph + off))       # +1: this leg forward -> this arm back
        w = p[f"w_{side}"]
        p[f"w_{side}"] = w + V(0, 0.10 * swing, 0.025 * max(0.0, -swing))
    bob = math.cos(4 * math.pi * ph)
    p["off"] = V(0, 0, -0.016 + 0.008 * (1 - bob) / 2)
    p["hips"] = (5 * math.cos(2 * math.pi * ph), 2.0, 2.0 * math.sin(2 * math.pi * ph))
    p["spine"] = (-2.5 * math.cos(2 * math.pi * ph), 1.0, -1.0 * math.sin(2 * math.pi * ph))
    p["chest"] = (-2.5 * math.cos(2 * math.pi * ph), 1.0, 0)
    p["head"] = (0, -1.5 + 0.8 * bob, 0)
    p["smile"] = 0.4
    return p


def anim_talk(f, n=48):
    p = idle_pose()
    p["jaw"] = max(0.0, 5.5 * (0.5 + 0.5 * loop_sin(f, n, 6)) * (0.55 + 0.45 * loop_sin(f, n, 2, 0.15)))
    p["smile"] = 0.30 + 0.10 * loop_sin(f, n, 1)
    p["brow"] = 0.45 * max(0.0, loop_sin(f, n, 2, 0.1))
    p["head"] = (4 * loop_sin(f, n, 1), 2.5 * loop_sin(f, n, 2), -1.5 * loop_sin(f, n, 1, 0.3))
    p["chest"] = (-4 + 2 * loop_sin(f, n, 1), 1.5, 0)
    g1 = loop_sin(f, n, 2)
    p["w_R"] = V(-0.215 + 0.020 * loop_sin(f, n, 1), -0.255, 1.075 + 0.035 * g1)
    p["pole_R"] = V(-1, 0.5, -0.5)
    p["hy_R"] = V(-0.15, -0.80, 0.55 + 0.15 * g1)
    p["hz_R"] = V(-0.35, 0.35, -0.85)
    p["curl_R"] = 0.05 + 0.10 * loop_sin(f, n, 2, 0.25)
    p["thumb_R"] = -0.2
    p["w_L"] = p["w_L"] + V(0, -0.02, 0.01 * loop_sin(f, n, 2, 0.4))
    return p


def wave_pose(f):
    p = idle_pose()
    p["w_R"] = V(-0.335, -0.075, 1.585)
    p["pole_R"] = V(-1, 0.35, -0.65)
    p["hy_R"] = V(0.0, -0.08, 1.0)
    p["hz_R"] = V(0.0, 1.0, 0.08)
    p["curl_R"] = -0.85
    p["thumb_R"] = -0.6
    p["shrug_R"] = 4.0
    p["smile"] = 0.85
    p["brow"] = 0.35
    p["head"] = (-6, -2, 3)
    p["chest"] = (-4, 0, 2)
    return p


def anim_wave(f, n=48):
    idle = idle_pose()
    if f <= 10:
        return lerp_pose(idle, wave_pose(f), ease(f / 10))
    if f >= 40:
        return lerp_pose(wave_pose(f), idle, ease((f - 40) / 8))
    p = wave_pose(f)
    w = math.sin(2 * math.pi * (f - 10) / 7.5)
    p["w_R"] = p["w_R"] + V(0.040 * w, 0, 0.006 * abs(w))
    p["hy_R"] = Matrix.Rotation(math.radians(-22 * w), 3, "Y") @ p["hy_R"]
    return p


def namaste_pose():
    p = idle_pose()
    for side, s in SIDES:
        p[f"w_{side}"] = V(0.0215 * s, -0.168, 1.160)
        p[f"pole_{side}"] = V(1.0 * s, 0.45, -0.70)
        p[f"hy_{side}"] = V(0.0, -0.30, 1.0)
        p[f"hz_{side}"] = V(1.0 * s, 0.0, 0.0)
        p[f"curl_{side}"] = -1.0
        p[f"thumb_{side}"] = -0.25
    p["smile"] = 0.6
    return p


def anim_namaste(f, n=56):
    idle, nam = idle_pose(), namaste_pose()
    bow = namaste_pose()
    bow.update({"spine": (0, 5, 0), "chest": (0, 7, 0), "neck": (0, 5, 0), "head": (0, 9, 0), "smile": 0.75,
                "brow": 0.15})
    keys = [(0, idle), (14, nam), (20, nam), (28, bow), (34, bow), (42, nam), (46, nam), (56, idle)]
    p = keyed(keys, f)
    # carry the joined hands with the bowing chest
    pitch = p["spine"][1] + p["chest"][1]
    if abs(pitch) > 1e-4:
        R = Matrix.Rotation(math.radians(pitch), 3, "X")
        turn_about(p, ("w_L", "w_R"), ("hy_L", "hy_R", "hz_L", "hz_R", "pole_L", "pole_R"), R, V(0, 0, 1.08))
    return p


def greet_pose():
    p = idle_pose()
    for side, s in SIDES:
        p[f"w_{side}"] = V(0.370 * s, -0.110, 1.470)
        p[f"pole_{side}"] = V(1.0 * s, 0.4, -0.8)
        p[f"hy_{side}"] = V(0.12 * s, -0.10, 1.0)
        p[f"hz_{side}"] = V(0.0, 1.0, 0.1)
        p[f"curl_{side}"] = -0.75
        p[f"thumb_{side}"] = -0.5
        p[f"shrug_{side}"] = 3.0
    p["smile"] = 0.95
    p["brow"] = 0.40
    return p


def anim_greeting(f, n=48):
    p = greet_pose()
    for side, s, ph in (("L", 1, 0.0), ("R", -1, 0.5)):
        w = loop_sin(f, n, 4, ph)
        p[f"w_{side}"] = p[f"w_{side}"] + V(0.030 * w, 0, 0.008 * w)
        p[f"hy_{side}"] = Matrix.Rotation(math.radians(-15 * w), 3, "Y") @ p[f"hy_{side}"]
    p["head"] = (12 * loop_sin(f, n, 1), -2, 2 * loop_sin(f, n, 1))
    p["chest"] = (6 * loop_sin(f, n, 1), 0, 0)
    return p


def anim_expressions(f, n=64):
    base = idle_pose()
    neutral = dict(base, smile=0.05, brow=0.0, jaw=0.0)
    big = dict(base, smile=1.0, brow=0.55, jaw=4.0, head=(0, -3, 4))
    think = dict(base, smile=-0.15, brow=-0.6, jaw=0.0, head=(5, 4, -3))
    surprised = dict(base, smile=0.1, brow=1.0, jaw=9.0, head=(0, -4, 0))
    keys = [(0, neutral), (10, big), (22, big), (30, think), (40, think), (48, surprised), (56, surprised), (64, neutral)]
    return keyed(keys, f)


ANIMATIONS = [
    # name,               fn,               frames, loop
    ("A_Pose",            anim_a_pose,      1, False),
    ("Idle",              anim_idle,        48, True),
    ("Walk",              anim_walk,        24, True),
    ("Talk",              anim_talk,        48, True),
    ("Wave",              anim_wave,        48, False),
    ("Namaste",           anim_namaste,     56, False),
    ("Greeting",          anim_greeting,    48, True),
    ("Face_Expressions",  anim_expressions, 64, True),
]
FPS = 24


class Poser:
    """Turns a pose description into bone transforms: FK for the body, analytic two-bone IK for
    arms and legs, explicit world orientation for hands and feet, local curl for the fingers."""

    def __init__(self, rig):
        self.rig = rig
        bones = rig.data.bones
        self.R = {b.name: b.matrix_local.copy() for b in bones}
        self.Ri = {k: v.inverted() for k, v in self.R.items()}
        self.par = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.len = {b.name: b.length for b in bones}
        kids = {}
        for b in bones:
            kids.setdefault(self.par[b.name], []).append(b.name)
        order, todo = [], list(kids[None])
        while todo:
            nme = todo.pop(0)
            order.append(nme)
            todo += kids.get(nme, [])
        self.order = order
        self.ik_cache = {}

    def inh(self, P, n):
        p = self.par[n]
        return self.R[n].copy() if p is None else P[p] @ self.Ri[p] @ self.R[n]

    def delta(self, P, n, D, loc=None):
        M = self.inh(P, n)
        p = self.par[n]
        Q = Matrix.Identity(3) if p is None else (P[p] @ self.Ri[p]).to_3x3()
        out = (Q @ D @ self.R[n].to_3x3()).to_4x4()
        out.translation = M.translation + (Q @ loc if loc is not None else V(0, 0, 0))
        return out

    @staticmethod
    def aim(M, d):
        y = M.to_3x3() @ V(0, 1, 0)
        out = (y.rotation_difference(d.normalized()).to_matrix() @ M.to_3x3()).to_4x4()
        out.translation = M.translation.copy()
        return out

    @staticmethod
    def two_bone(S, W, l1, l2, pole):
        d = W - S
        dist = max(abs(l1 - l2) + 0.02, min(d.length, (l1 + l2) * 0.9995))
        u = d.normalized()
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
        h = math.sqrt(max(l1 * l1 - a * a, 0.0))
        v = pole - u * pole.dot(u)
        if v.length < 1e-6:
            v = V(0, -1, 0) - u * u.y
        v.normalize()
        return S + u * a + v * h, S + u * dist

    def bone(self, P, n, p):
        side = n[-1] if n[-2:] in ("_L", "_R") else None
        s = 1 if side == "L" else -1
        if n == "root":
            return self.R[n].copy()
        if n == "hips":
            out = (E(*p["hips"]) @ self.R[n].to_3x3()).to_4x4()
            out.translation = self.R[n].translation + p["off"]
            return out
        if n in ("spine", "chest", "neck", "head"):
            return self.delta(P, n, E(*p[n]))
        if n == "jaw":
            return self.delta(P, n, E(0, p["jaw"], 0))
        if n.startswith("brow_"):
            return self.delta(P, n, Matrix.Identity(3), V(0, 0, 0.006 * p["brow"]) * (HS * K))
        if n.startswith("mouth_"):
            sm = p["smile"]
            return self.delta(P, n, Matrix.Identity(3), V(s * 0.0025 * max(sm, 0.0), -0.0010 * max(sm, 0.0),
                                                           0.0045 * sm) * (HS * K))
        if n.startswith("shoulder_"):
            return self.delta(P, n, E(0, 0, -s * p[f"shrug_{side}"]))
        if n.startswith("upper_arm_") or n.startswith("thigh_"):
            M = self.inh(P, n)
            S = M.translation.copy()
            lower = ("forearm_" if n.startswith("upper") else "shin_") + side
            tgt = p[f"w_{side}"] if n.startswith("upper") else p[f"ank_{side}"]
            pole = p[f"pole_{side}"] if n.startswith("upper") else p[f"knee_{side}"]
            Ej, Wj = self.two_bone(S, tgt, self.len[n], self.len[lower], pole)
            self.ik_cache[lower] = Wj
            return self.aim(M, Ej - S)
        if n.startswith("forearm_") or n.startswith("shin_"):
            M = self.inh(P, n)
            return self.aim(M, self.ik_cache[n] - M.translation)
        if n.startswith("hand_"):
            M = self.inh(P, n)
            out = frame(p[f"hy_{side}"], p[f"hz_{side}"]).to_4x4()
            out.translation = M.translation
            return out
        if n.startswith("foot_"):
            M = self.inh(P, n)
            out = (E(*p[f"foot_{side}"]) @ self.R[n].to_3x3()).to_4x4()
            out.translation = M.translation
            return out
        if n.startswith("toe_"):
            return self.inh(P, n) @ Matrix.Rotation(math.radians(p[f"toe_{side}"]), 4, "X")
        for fn in FINGER_NAMES:
            if n.startswith(fn + "_0"):
                k = int(n[len(fn) + 2]) - 1
                c = p[f"thumb_{side}"] if fn == "thumb" else p[f"curl_{side}"]
                if fn == "thumb":
                    ang = -THUMB_FIST[k] * c
                else:
                    restc = FINGERS[fn][4][k]
                    ang = restc * (-c) if c < 0 else -FIST[k] * c
                return self.inh(P, n) @ Matrix.Rotation(math.radians(ang), 4, "X")
        return self.inh(P, n)

    def solve(self, p):
        p = {k: (v * K if (k == "off" or k[:2] == "w_" or k[:4] == "ank_") else v) for k, v in p.items()}
        P = {}
        for n in self.order:
            P[n] = self.bone(P, n, p)
        pbs = self.rig.pose.bones
        for n in self.order:
            pbs[n].matrix_basis = self.inh(P, n).inverted() @ P[n]
        return P


def bake_all(rig):
    poser = Poser(rig)
    rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    acts = {}
    for name, fn, frames, loop in ANIMATIONS:
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
        prev = {}
        for f in range(frames + 1):
            poser.solve(fn(f, frames))
            for pb in rig.pose.bones:
                q = pb.rotation_quaternion.copy()
                if pb.name in prev:
                    q.make_compatible(prev[pb.name])
                pb.rotation_quaternion = q
                prev[pb.name] = q
                pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
                pb.keyframe_insert("location", frame=f, group=pb.name)
        act.use_frame_range = True
        act.frame_start, act.frame_end = 0, frames
        act["loop"] = loop
        act["fps"] = FPS
        acts[name] = act
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    return acts


# =================================================================== main
def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def main():
    os.makedirs(os.path.join(HERE, "textures"), exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.unit_settings.system = "METRIC"
    coll = bpy.data.collections.new("Modi_Character")
    scene.collection.children.link(coll)
    img = geo.make_palette_image(os.path.join(HERE, "textures", "modi_palette.png"), None, "modi_palette")
    mat = geo.make_palette_material(img, "Modi_Palette", roughness=0.62, vertex_ao=not FAST)

    rig = build_armature(coll)
    parts = build_parts(rig, coll, mat)
    mats = make_style_materials(make_detail_textures(512 if (FAST or MOBILE) else 1024, save=not MOBILE))
    pal_uvs = apply_style_materials(parts, mats)
    bpy.data.materials.remove(mat)              # the palette now lives in the vertex colours
    acts = bake_all(rig)
    tris = {n: int(o["tris"]) for n, o in parts.items()}

    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    objs = [rig] + list(parts.values())
    if MOBILE:
        select_only(objs)
        bpy.ops.export_scene.gltf(
            filepath=os.path.join(HERE, f"{ID}_mobile.glb"), export_format="GLB", use_selection=True,
            export_apply=False, export_yup=True, export_animations=True, export_animation_mode="ACTIONS",
            export_skins=True, export_force_sampling=True, export_image_format="AUTO")
        print("[OK] mobile GLB:", sum(tris.values()), "tris")
        return
    if not FAST:
        select_only(objs)
        bpy.ops.export_scene.gltf(
            filepath=os.path.join(HERE, f"{ID}.glb"), export_format="GLB", use_selection=True, export_apply=False,
            export_yup=True, export_animations=True, export_animation_mode="ACTIONS", export_skins=True,
            export_force_sampling=True, export_image_format="AUTO")
        # FBX: most FBX importers ignore vertex colours, so for the FBX every material shows the flat
        # palette texture through the palette UVs (restored afterwards; the .blend and GLB keep the
        # detail textures x vertex colour)
        keep_uv = {}
        for o in parts.values():
            uvl = o.data.uv_layers[0]
            cur = [0.0] * (len(o.data.loops) * 2)
            uvl.data.foreach_get("uv", cur)
            keep_uv[o.name] = cur
            uvl.data.foreach_set("uv", pal_uvs[o.name])
        relink = []
        for m in mats.values():
            nt = m.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            pt = nt.nodes.new("ShaderNodeTexImage")
            pt.image, pt.interpolation = img, "Closest"
            old = [lk.from_socket for lk in bsdf.inputs["Base Color"].links]
            nt.links.new(pt.outputs["Color"], bsdf.inputs["Base Color"])
            relink.append((nt, bsdf, pt, old))
        select_only(objs)
        bpy.ops.export_scene.fbx(
            filepath=os.path.join(HERE, f"{ID}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
            apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X", mesh_smooth_type="FACE", path_mode="COPY",
            embed_textures=True, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0, bake_anim_force_startend_keying=True)
        for nt, bsdf, pt, old in relink:
            nt.nodes.remove(pt)
            if old:
                nt.links.new(old[0], bsdf.inputs["Base Color"])
        for o in parts.values():
            o.data.uv_layers[0].data.foreach_set("uv", keep_uv[o.name])
    rig.animation_data.action = acts["Idle"]
    try:
        rig.animation_data.action_slot = acts["Idle"].slots[0]
    except Exception:
        pass
    scene.frame_start, scene.frame_end = 0, 48
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f"{ID}{'_fast' if FAST else ''}.blend"), compress=True,
                                relative_remap=True)
    bones = [b.name for b in rig.data.bones]
    manifest = {
        "character": TITLE, "id": ID, "rig": RIG_NAME, "units": "meters", "height_m": HEIGHT,
        "rest_pose": "A-pose", "forward_blender": "-Y", "up_blender": "+Z", "forward_gltf": "+Z", "fps": FPS,
        "bones": bones, "bone_count": len(bones),
        "fingers": "5 per hand, 3 joints each (thumb/index/middle/ring/pinky_01..03_L/R)",
        "face_rig": ["jaw", "brow_L", "brow_R", "mouth_L", "mouth_R"],
        "objects": sorted(parts), "materials": [m.name for m in mats.values()],
        "textures": [f"textures/{t}.png" for t, *_ in MATS.values() if t] + ["textures/modi_palette.png (FBX)"],
        "animations": [{"name": n, "frames": f + 1, "duration_s": round(f / FPS, 3), "loop": lp}
                       for n, _, f, lp in ANIMATIONS],
        "triangles": {"per_object": tris, "total": sum(tris.values())},
        "style": "caricature cartoon after ref/elder_character_project/elder_character.blend: big head, big "
                 "eyes, open grin, big ears; per-surface materials with detail textures; colour x AO in COLOR_0",
        "reference": "ref/elder_character_project/elder_character.blend",
        "note": "Standalone model. Not part of the archery battle.",
    }
    if not FAST:
        with open(os.path.join(HERE, "modi_manifest.json"), "w") as fh:
            json.dump(manifest, fh, indent=2)
    print("[OK] modi build:", sum(tris.values()), "tris,", len(bones), "bones,", len(acts), "actions",
          "(fast)" if FAST else "")


if __name__ == "__main__":
    main()

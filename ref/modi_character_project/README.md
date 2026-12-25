# Narendra Modi: stylized 3D cartoon character

A standalone, editable, rigged cartoon model built entirely from code with the local Blender. **It is not part
of the archery battle**, and the game code does not load it.

## Style reference

The look follows `ref/elder_character_project/elder_character.blend`:

| Reference trait | How this model follows it |
|---|---|
| Big caricature head (about a fifth of the height) | The head and everything on it is enlarged 1.38× about the top of the neck, and the figure is scaled to 1.70 m (the reference is 1.65 m) |
| Large cartoon eyes with white, iris, pupil and glint | Eyes 1.45× natural size: big dark-brown irises, two glints, relaxed upper lids |
| Open, happy mouth with a row of upper teeth | A wide open grin: upper teeth, tongue and dark mouth, framed by the lips and the white moustache |
| Big ears | Ears 1.28× bigger |
| One material per surface type, each with its own 1024 px texture | 6 materials: Skin, Cloth, Leather, Hair (each with a generated 1024 px detail texture: pores, plain weave, grain, strands), Gloss and Metal |
| Soft Cycles studio light, pale blue-grey background | `render_modi.py` uses the same four area lights (Key 55 W, Fill 18 W, Rim 45 W, BackFill 20 W), the same background and an orthographic 1.98 m frame |
| `four_views_A_pose.png`, `closeups_and_poses.png` | `renders/modi_four_views_A_pose.png`, `renders/modi_closeups_and_poses.png` |

## Files

| File | What it is |
|---|---|
| `modi_character.blend` | Editable master: 13 separate named objects, the rig, 8 actions |
| `modi_character.glb` | Skinned glTF: skeleton, 8 animations, 6 materials, 4 detail textures; zone colour × baked AO in COLOR_0. 204,190 tris, 12.5 MB |
| `modi_character_mobile.glb` | Same rig, animations and materials with one subdivision level less and 512 px textures, for phones. 65,274 tris, 4.7 MB |
| `modi_character.fbx` | Same mesh, rig and animations for other tools. Most FBX importers ignore vertex colours, so the FBX shows the flat palette colours (palette texture embedded) |
| `textures/modi_skin.png`, `modi_cloth.png`, `modi_leather.png`, `modi_hair.png` | The 1024 px tiling detail textures (near white: the vertex colour sets the hue) |
| `textures/modi_palette.png` | The 256 px colour palette (used by the FBX) |
| `renders/` | Front, three-quarter, side and back A-pose views; the four views side by side; A-pose hero; face close-ups; close-ups and poses sheet; animation sheet |
| `modi_manifest.json` | Bones, animations, objects, triangle counts |
| `verification_report.txt` | Output of `verify_modi.py` (result: PASS) |
| `build_modi.py` / `render_modi.py` / `verify_modi.py` | The scripts that make, render and check everything |

## Character

- **Face:** a big caricature head with a broad forehead and soft lines, rounded cheeks, a long nose with a
  rounded tip, big ears, big friendly cartoon eyes, and an open, happy grin with the upper teeth showing.
- **Hair:** short, white, combed straight back from a high forehead, with layered grooves.
- **Beard and moustache:** a full, trimmed white beard grown as one volume from the face. The moustache joins
  it at the mouth corners, and the beard is slightly longer at the chin.
- **Glasses:** large rimless lenses with thin edges and gold temples. It is a separate object, so it can be hidden.
- **Clothes:**
  - Ivory long-sleeve kurta with a standing collar, side slits and soft folds.
  - Saffron sleeveless Nehru jacket over the kurta: mandarin collar, six buttons, three welt pockets, back and
    side seams, and piped armholes.
  - Small tricolour lapel pin.
  - Cream churidar gathered at the ankles.
  - Dark brown leather chappals with a toe ring.
- **Hands:** five separate fingers per hand, three joints each, with knuckles and nails.

## Rig (57 bones)

| Area | Bones |
|---|---|
| Body | root, hips, spine, chest, neck, head |
| Face | jaw, brow_L/R, mouth_L/R |
| Arms | shoulder, upper_arm, forearm, hand (L and R) |
| Fingers | thumb, index, middle, ring and pinky, `_01.._03` (L and R) |
| Legs | thigh, shin, foot, toe (L and R) |

The rest pose is the neutral A-pose. Every vertex is skin-weighted, and the elbows, knees and wrists blend
smoothly between bones.

## Animations (24 fps)

| Name | Frames | Loop |
|---|---|---|
| A_Pose | 2 | no |
| Idle | 49 | yes |
| Walk | 25 | yes |
| Talk | 49 | yes |
| Wave | 49 | no |
| Namaste | 57 | no |
| Greeting | 49 | yes |
| Face_Expressions | 65 | yes |

Namaste brings the palms together in front of the chest, with a small bow.

## Rebuild (offline)

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup --python build_modi.py                       # master .blend / .glb / .fbx
MODI_LOD=mobile $B -b --factory-startup --python build_modi.py       # modi_character_mobile.glb
$B -b --factory-startup --python render_modi.py -- modi_character.blend all
$B -b --factory-startup --python verify_modi.py
```

`build_modi.py` imports the shared mesh helpers from `blender/scripts/archer/` (geo.py, chai_commander.py),
so run it inside this project.

## Limits

- **How it was made:** it is built procedurally (code-generated, subdivided shapes), not hand-sculpted. The
  likeness comes from the well-known features (white swept-back hair, trimmed white beard, rimless glasses,
  kurta with a saffron Nehru jacket), not from a photo match. No reference image was supplied.
- **Textures:** detail textures (pores, weave, grain, strands) are generated in code and box-projected; there
  are no normal maps. Where the projection changes direction there can be a faint seam in the weave.
- **Use:** a respectful, non-violent likeness is intended. It should not be used as a combatant in the battle
  game.

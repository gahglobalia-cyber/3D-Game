# Game assets: where they are made, and how to change and use them

Everything is made **locally** with the installed Blender (`/Applications/Blender.app`, 5.3.1).
No downloads, no cloud, no accounts. Python scripts build the meshes, rig, animations, textures, exports
and 2D sprites from scratch, so every asset can be rebuilt with one command.

There are two playable characters on one shared 38-bone rig with the same 22 animations:

- **Chai Commander**: an elderly archer with a white beard, round glasses, an orange Nehru waistcoat and
  a cream kurta. Docs: [`CHAI_COMMANDER_ASSET_DOC.md`](../../assets/3d/characters/chai_commander/CHAI_COMMANDER_ASSET_DOC.md).
- **Captain Curly**: curly brown hair, a salt-and-pepper beard, a white polo shirt and jeans.
  Docs: [`CAPTAIN_CURLY_ASSET_DOC.md`](../../assets/3d/characters/captain_curly/CAPTAIN_CURLY_ASSET_DOC.md).

The player picks one on the Home screen; the other becomes the rival.

```
3D-Game/
├─ build_characters.sh                ← ONE COMMAND: both characters' models, rig, 22 animations, exports, game GLBs, checks, 2D
├─ build_game.sh                      ← shortcut: only the game GLBs + joint check
├─ blender/scripts/archer/
│  ├─ geo.py                          mesh helpers + the shared colour palette (PALETTE)
│  ├─ characters.py                   character registry: CHARACTER=<id> picks one for every script below
│  ├─ chai_commander.py               Chai Commander: 20 body parts + the shared 38-bone rig (fingers, toes, face bones)
│  ├─ captain_curly.py                Captain Curly: 20 body parts on the same rig
│  ├─ weapons.py                      bow, bowstring, arrow
│  ├─ anim.py                         pose solver (IK) + all 22 animations
│  ├─ env.py                          ground, trees, bushes, rocks, mountains, spark effect
│  ├─ build_character.py              one character's master .blend + GLB + FBX + one FBX per animation
│  ├─ build_game_assets.py            exports the game GLBs below
│  ├─ render_sprites.py               2D frames, sprite sheets, previews (and the app's half-size sheets)
│  ├─ render_home_hero.py             the Home screen picture
│  └─ joint_check.py / verify_exports.py   quality checks
├─ assets/3d/characters/<id>/             master files: .blend, .glb, .fbx, animations/, textures/, qc/, docs
├─ assets/2d/characters/<id>/             sprites/, sprite_sheets/, previews/, sprites.json (6 views x 22 clips)
├─ assets/characters/battlefield.blend    editable environment pieces
├─ assets/game_textures/                  env_palette.png, weapons_palette.png
└─ rn-archer-viewer/assets/           ← WHAT THE GAME LOADS
   ├─ 3d/characters/chai_commander.glb        2.5 MB · 38,640 tris · 38 bones · 22 clips (smooth cartoon style)
   ├─ 3d/characters/captain_curly.glb         2.3 MB · 36,736 tris · same rig and 22 clips (smooth cartoon style)
   ├─ 3d/weapons/wooden_bow.glb       41 KB · 1,104 tris (2-bone rig: bow + string)
   ├─ 3d/weapons/arrow.glb            13 KB · 400 tris
   ├─ 3d/weapons/quiver.glb           25 KB · 948 tris
   ├─ 3d/environment/ground.glb       398 KB · 3,960 tris
   ├─ 3d/environment/trees.glb        555 KB · 7,612 tris
   ├─ 3d/environment/bushes.glb       579 KB · 6,874 tris
   ├─ 3d/environment/rocks.glb        153 KB · 1,960 tris
   ├─ 3d/environment/mountains.glb    27 KB · 294 tris
   ├─ 3d/effects/impact_effect.glb    4 KB · 8 tris (instanced for sparks and dust)
   ├─ 3d/assets_report.json           sizes, triangle counts, clip names
   ├─ 2d/<id>/<view>/<clip>.png       132 half-size sprite sheets per character (about 6 MB each) for the asset viewer
   ├─ 2d/<id>/portrait.png            picker portrait on the Home screen
   └─ ui/home_hero.jpg                Home screen picture, rendered from the game GLBs
```

Total: about 98.5k triangles for the whole battlefield.

Both archers use the smooth style of `ref/chai_commander_smooth.glb`: rounded parts, smooth normals, and AO
baked into a vertex colour. On top of that they share the cartoon look of `ref/elder_character_project.zip`:
- A big head with big ears and expressive eyes.
- Slim arms, and hands with separate fingers.
- Soft cloth folds.

The game copies have one subdivision level, about 37 to 39k triangles each. The masters in
`assets/3d/characters/<id>/` have two levels, about 83 to 87k each.

---

## 1. Rebuild after a change

```bash
cd ~/Desktop/3D-Game
./build_characters.sh                       # everything, both characters (about 35 minutes, mostly the 2D render)
./build_characters.sh build [<id>]          # master .blend / GLB / FBX / per-animation FBX
./build_characters.sh game                  # game GLBs into the app (both characters, weapons, environment)
./build_characters.sh check [<id>]          # joint check of all 22 animations
./build_characters.sh render [<id>]         # 2D sprites, sheets, previews
./build_characters.sh app                   # half-size sheets + portraits into the app, regenerate src/game/characterSprites.ts
./build_characters.sh hero                  # the Home screen picture
./build_characters.sh verify [<id>]         # re-imports every export and checks the 2D set
./build_game.sh                             # = game + check
```

`<id>` is `chai_commander` or `captain_curly`; leave it out for both.

Then reload the app: shake the phone → Reload, or press `r` in the Metro terminal.

`joint_check` tests every frame of all 22 animations. It checks for:

- detached joints
- backward knees
- over-bent elbows
- feet or body sinking into the floor
- sliding feet in the standing clips
- body parts passing through each other (allowed contacts such as the bow in the fist are whitelisted)

It must print `RESULT: PASS`. The report is `assets/3d/characters/chai_commander/qc/joint_report.txt`.

---

## 2. Change things

### Colours (the fastest change)

Every asset uses one small **palette texture** (8×8 colour cells), so recolouring means editing one RGB value:

- `blender/scripts/archer/geo.py` → `PALETTE`: all shared colours, e.g. `"VEST"` (orange waistcoat), `"KURTA"`,
  `"HAIR"`, `"FRAME"` (glasses), `"SHIRT"`, `"JEANS"`, `"CURLY"` (Captain Curly's hair), `"BEARD"`.
- Each character module can override cells for itself only: `PALETTE` in `captain_curly.py` (his skin and brows).
- Environment colours (`GRASS`, `PINE`, `ROCK`, `MOUNTAIN`, `SNOW`, …) are in the same `PALETTE`.

Run `./build_characters.sh build` and `./build_characters.sh game` afterwards, and `render` + `app` if you want new sprites.

### Shapes

- `chai_commander.py` / `captain_curly.py`: `build_head` (head, face, glasses, hair, beard), `build_torso` (waistcoat, kurta,
  collar, buttons), `build_limbs` (slim sleeves and forearms, hands with separate fingers, pajama legs, sandals with toes), `build_quiver`.
- Proportions are at the top of the file and in `bone_defs()`: `HEIGHT`, `HEAD_C`, `HEAD_R`, `GRIP_OFFSET`, `FINGER_R`.
- Bow and arrow size: `weapons.py` → `BOW_HALF`, `BOW_BRACE`, `ARROW_LEN`.
- Environment: `env.py` → `build_trees`, `build_bushes`, `build_rocks`, `build_mountains`.

### Animations

`anim.py` defines every pose as *world-space targets*: hand, foot and hip positions plus angles for the
spine, head, fingers, toes and face bones (jaw, brows, smile, beard). Two-bone IK solves the arms and
legs, so you move a hand target instead of fiddling with bone rotations.

- `ANIMATIONS = [(name, function, frames, loop), …]` is the list of clips.
- To add a clip: write `def anim_wave(f, n=24): return keyed([(0, idle_pose()), (12, …), (n, idle_pose())], f)`
  and append `("wave", anim_wave, 24, True)`. It is exported, checked and rendered automatically.
  Add the name to `ARCHER_CLIPS` in [src/game/ArcherRig.ts](../src/game/ArcherRig.ts), then call
  `archer.play('wave')` in [src/game/Battle.ts](../src/game/Battle.ts).
- Always re-run `./build_characters.sh check` (both characters) and keep it at PASS.

### Edit by hand in Blender

Open `assets/3d/characters/chai_commander/chai_commander.blend` (all parts separate, rig `Chai_Rig`,
all 22 actions) or `assets/characters/battlefield.blend`. To make a game GLB by hand, export with
**File → Export → glTF 2.0 (.glb)**:

- Format: glTF Binary
- Include: selected objects (rig + body + `NockedArrow`)
- Transform: +Y Up
- Animation: Mode = **Actions**, "Always sample animations" ON

> Hand edits are overwritten the next time the build scripts run. Keep your edited `.blend` under a new
> name, or move the change into the Python script so it is permanent.

---

## 3. Rules the game relies on (keep these when you make new assets)

| Rule | Why |
|---|---|
| Units are metres. Characters stand on z = 0 and face **−Y in Blender** (= +Z in glTF). | The game turns the player to face the rival and mirrors the rival |
| The bone names `hips spine neck head upper_arm_L/R forearm_L/R hand_L/R thigh_L/R shin_L/R foot_L/R arrow` must exist | Hit capsules, the aim bend and the arrow spawn point are read from these bones |
| The `arrow` bone's origin is the **nock**, and its +Y axis points to the **tip** | The flying arrow starts exactly where the nocked arrow was |
| The nocked arrow mesh is named **`NockedArrow`** | It is hidden on release and shown again after the shot |
| Clip names as in `ARCHER_CLIPS` (`greeting hold_bow pull_string aim_bow release_arrow hit_reaction stagger fall_down defeat victory happy laughing …`) | The state machine plays them by name |
| `arrow.glb` has its nock at the origin and its tip toward −Y in Blender | The game points it along the flight direction |
| One material + one palette texture per GLB, Closest filtering (characters: × the baked-AO vertex colour `COLOR_0`) | Few draw calls, crisp colours, small files |

---

## 4. Use the assets in code

All game files are listed in one place, [src/game/assets.ts](../src/game/assets.ts):

```ts
export const GAME_ASSETS = {
  chai_commander: require('../../assets/3d/characters/chai_commander.glb'),
  captain_curly:  require('../../assets/3d/characters/captain_curly.glb'),
  // …
};
```

- `metro.config.js` registers `.glb` as an asset type, and drei's `useGLTF` loads it on the device.
- **Add a new prop**, e.g. a barrel:
  1. Generate it in `env.py` (copy `build_rocks`) and add a line to `build_environment()` in `build_game_assets.py`.
  2. Run `./build_game.sh`.
  3. Add `barrel: require('../../assets/3d/environment/barrel.glb')` to `GAME_ASSETS`, and `'barrel'` to `BATTLE_KEYS`.
  4. In the `Battle` constructor pass it in `environment`, or place it yourself (`scene.add(gltf.scene)`).
- **Look at it first:** add it to `ITEMS` in [src/screens/AssetViewerScreen.tsx](../src/screens/AssetViewerScreen.tsx).
  The **3D asset viewer** shows any GLB with its triangle and bone counts, every animation clip, and the
  2D sprite sheet of the same clip in any of the 6 views.
- **Other engines:** the GLBs load in Godot, Unity (glTFast), Unreal, Babylon or plain three.js.
  `assets/3d/characters/chai_commander/chai_commander.fbx` has all 22 takes, and `animations/` has one FBX per clip.

---

## 5. 2D sprites

`./build_characters.sh render` renders, for each character, all 22 animations from the 3D rig in 6 views
(`front`, `front_right`, `right`, `back`, `left`, `front_left`): 1,296 transparent 512 px frames,
132 sprite sheets (256 px cells), 1024 px turnaround stills, previews and `sprites.json`.

- Every frame uses the same orthographic camera, so all frames share one canvas size, one pixel scale and one ground line.
- They are in `assets/2d/characters/<id>/`.
- `./build_characters.sh app` writes half-size sheets and a portrait per character into the app and runs
  `npm run sync-assets`, which generates [src/game/characterSprites.ts](../src/game/characterSprites.ts).
  The asset viewer and the Home screen's archer picker use it.

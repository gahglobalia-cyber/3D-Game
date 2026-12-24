# Chai Commander: game introduction and details

A turn-based 3D archery duel for Android and iOS, built with React Native, Expo and three.js.
Two smooth-styled 3D archers, Chai Commander and Captain Curly, stand 18 m apart on a meadow and take turns shooting arrows at each other.
You pick your archer on the Home screen; the other one is the rival. The duel is played in **landscape**.
You pull back to aim, gravity bends every shot, and the first archer to reach 0 HP loses.

Every model, rig, animation and texture is original. A Blender Python script on this Mac
generates all of them ([ASSET_PIPELINE.md](ASSET_PIPELINE.md)). The game borrows the
classic "artillery duel" gameplay genre only. It contains no characters, art, UI or branding from any existing game.

---

## 1. How a match plays

| Step | What happens | Game state |
|---|---|---|
| 1 | The camera pans to you. You hold the bow ready. | `READY` |
| 2 | You touch the screen and pull back. The archer draws the string and leans to your angle. White dots show the start of the arc. | `AIMING` |
| 3 | You let go. The arrow flies and the camera follows it. | `SHOOTING` |
| 4 | The arrow sticks in the ground or in the rival. Sparks or dust appear, and damage is applied. The camera shows where the arrow ended up. | `SHOOTING` |
| 5 | The rival thinks, draws, aims and shoots back. | `ENEMY_TURN` |
| 6 | Steps 1–5 repeat until one archer reaches 0 HP. | |
| 7 | The winner plays the victory animation and the loser falls. After about 1.6 s a card offers Next level / Replay / Menu. | `PLAYER_WIN` / `PLAYER_LOSE` |

The pause button (**II**), the Android back button, and sending the app to the background all lead to `PAUSED`.
Pausing freezes physics, animation and timers. Resume continues exactly where the game stopped.

### Controls

- **Aim:** touch anywhere on the battlefield and drag *away* from the rival, like a slingshot.
  - The drag **direction** sets the angle, from −15° to 85°.
  - The drag **length** sets the power. 38 % of the screen width gives 100 %.
- **Shoot:** lift your finger.
- **Cancel:** slide back to where you started, so power is below 8 %, then lift.

### Damage and health

| Hit zone | Damage | Reaction animation |
|---|---|---|
| Head | 100 (instant knockout) | `fall_down` |
| Body / chest | 50 | `hit_reaction` |
| Arm or leg | 25 | `stagger` |

Each archer has 100 HP. All values are in [src/game/config.ts](../src/game/config.ts) (`CONFIG.damage`, `CONFIG.maxHp`).

### Difficulty and levels

The rival solves the real ballistic equation for your chest (or head), then adds Gaussian aiming error.

| Difficulty | Angle error σ | Speed error σ | Error × after each miss | Lowest possible σ | Tries for the head |
|---|---|---|---|---|---|
| Easy | 8° | 10 % | 0.90 | 2.5° | never |
| Normal | 4.6° | 6.5 % | 0.85 | 1.2° | 12 % |
| Hard | 1.7° | 2.5 % | 0.80 | 0.5° | 30 % |

- **Learning:** every miss multiplies the rival's error by the factor above, so the rival zeroes in over a match.
- **Levels:** each new level multiplies the starting error by 0.88 (level 2 = ×0.88, level 3 = ×0.77, and so on).

---

## 2. Physics

All gameplay happens in the X/Y plane. X runs across the field and Y is up.

```
launch:   vx = speed · cos(angle) · facing        vy = speed · sin(angle)
each step (dt = 1/120 s):   vy -= g · dt ;   x += vx · dt ;   y += vy · dt
```

| Setting | Value |
|---|---|
| Gravity | 9.81 m/s² (debug panel can change it) |
| Launch speed | 6 m/s (0 % power) to 26 m/s (100 %) |
| Arrow length | 0.78 m |
| Physics step | fixed 1/120 s, independent of frame rate |

- **Orientation:** the arrow always points along its velocity, `rotation = atan2(vy, vx)`.
- **Collision:** each step, the tip's path from the previous position to the new one is tested against the opponent's hit capsules.
  - Each archer has 10 capsules (head, torso, upper and lower arms, upper and lower legs).
  - The capsules are rebuilt every frame from the animated bones, so they follow the pose.
  - When the path crosses several capsules, the first one along the path wins.
- **Sticking:** the tip is pushed 12 cm in and the arrow is re-parented to the bone it hit, so it moves with the body, even during the fall.
  Arrows that hit the ground sink 16 cm in and stay there.
- **Arrow pool:** 12 arrows are reused, and the oldest stuck arrow is recycled first. No allocations happen during play.

The physics and AI are plain TypeScript with no three.js, and they are unit-tested ([tests/](../tests)).

---

## 3. Animation (all skeletal)

Both characters use the same 38-bone rig from the Blender pipeline (body, fingers, toes and a
face rig: jaw, brows, mouth corners, beard). The model root never rotates. All 22 clips are in each GLB;
the duel uses these:

| Clip | Frames @ 24 fps | Used for |
|---|---|---|
| `greeting` | 40 (loop) | both archers wave at match start (1.7 s) |
| `idle` | 48 (loop) | the rival while waiting |
| `hold_bow` | 48 (loop) | ready stance, arrow nocked |
| `pull_string` | 18 | **scrubbed by your finger**: power 0 → 100 % = frame 0 → 18 |
| `aim_bow` | 48 (loop) | full-draw hold (also used to measure the base aim angle) |
| `release_arrow` | 20 | the shot; the nocked arrow is hidden and a flying arrow is spawned |
| `hit_reaction` | 16 | body hit |
| `stagger` | 26 | arm or leg hit |
| `happy` | 32 | the shooter celebrates briefly after a hit that doesn't kill |
| `laughing` | 32 | the opponent laughs briefly after a miss |
| `fall_down` | 32 | death by headshot (falls face-down) |
| `defeat` | 40 | death by body or limb hit (sinks to his knees) |
| `victory` | 36 | winner |

The other clips (`walk`, `run`, `turn_left`, `turn_right`, `look_around`, `talking`, `sad`, `angry`,
`surprised`) are included for future use and can be previewed in the asset viewer.

- **Aim angle:** after the animation mixer runs, the code adds a rotation to the `spine` bone about the character's own side-to-side axis.
  It also counter-rotates the `neck` by 55 % so the head stays readable.
  The bow arm, the string and the nocked arrow all follow, so the arrow on screen points exactly where the shot will go.
  A test checks this to within 3° ([tests/battle.sim.test.ts](../tests/battle.sim.test.ts)).
- **Rival placement:** the rival is the same rig, mirrored (`scale.x = −1`), so both archers show their right side to the camera.

---

## 4. Screens

| Screen | File | Content |
|---|---|---|
| Home | [src/screens/HomeScreen.tsx](../src/screens/HomeScreen.tsx) | Title, introduction, hit-zone table, archer picker (portraits), difficulty picker, Play, How to play, Asset viewer |
| Game | [src/screens/GameScreen.tsx](../src/screens/GameScreen.tsx) | **Landscape.** 3D battle, HUD with both archers' names, touch aiming, pause / win / lose cards, debug panel |
| How to play | [src/screens/HowToPlayScreen.tsx](../src/screens/HowToPlayScreen.tsx) | Controls, rules, damage, physics, rival behaviour |
| 3D asset viewer | [src/screens/AssetViewerScreen.tsx](../src/screens/AssetViewerScreen.tsx) | Every game GLB with triangle and bone counts; every clip; 2D sprite sheets |

Navigation is plain React state in [App.tsx](../App.tsx), with no navigation library.
**Orientation:** [App.tsx](../App.tsx) locks the screen with `expo-screen-orientation`: LANDSCAPE while the
game screen is shown, PORTRAIT_UP everywhere else (`app.json` sets `"orientation": "default"` so both are allowed).
In landscape the camera frames 6.4 m of height (an archer is about 30 % of the screen tall, about 14 m visible across),
the HUD hugs the top edge with side margins for the camera cutout, and full drag power is measured on the
screen's short side, so aiming feels the same as in portrait. `expo-screen-orientation` is a native module:
after adding it the development build had to be rebuilt once.
No new native modules were added, so the existing development build keeps working.

### HUD

- top left: your health bar
- top right: the rival's health bar
- top centre: level number and difficulty
- **II**: pause
- **DBG**: debug panel
- centre: event messages ("HEADSHOT! −100", "Missed!", "Your turn")
- bottom: angle and power meter while aiming, turn hint, weapon

### Debug panel (DBG)

| Shows | Controls |
|---|---|
| state, angle, power and launch speed | **Reset match** |
| arrow velocity and position (live in flight) | **Test arrow**: fires with the current or last angle and power; no damage, no turn change |
| gravity, power scale | **Trajectory ON/OFF**: the dotted aim guide |
| collision result (e.g. `HIT enemy head (head)`, `ground at x=…`) | **Full path ON/OFF**: guide shows the whole arc |
| both HP values, rival's current aim error σ | **Hitboxes ON/OFF**: draws all 20 hit capsules (red head, yellow body, cyan limbs) |
| arrows flying / free in the pool | **g − / g + / g 9.81**: gravity |
| FPS, game-logic ms, render ms, draw calls, triangles | **power − / power +**: launch speed scale ×0.5 – ×1.8 |

---

## 5. Performance notes

- **Measured** on a Samsung Galaxy A21s (a low-end 2020 phone) with the **dev** JS bundle: about 50 FPS during play, with game logic about 3 ms and render submission about 8 ms per frame.
  A release build runs JS faster still.
- Low draw count: about 15 draw calls and about 39k triangles. Each environment GLB is one mesh, each character is one skinned mesh plus the arrow, and the clouds are merged into one geometry.
- glTF PBR materials are swapped for `MeshLambertMaterial` at load, which is much cheaper per pixel on mobile GPUs.
- The sky dome and the backup ground plane are drawn last, so the depth test skips every pixel already covered. This cut overdraw roughly in half.
- Every shader is compiled while the battlefield loads (`Battle.warmup`), so the first shot doesn't stutter.
- No allocations happen per frame: arrows, trails, particles (one `InstancedMesh`) and the trajectory dots are all pooled.
- The HUD re-renders 10× per second. The 3D loop never goes through React state.
- **Background / foreground:** going to the background pauses the match and stops rendering (`frameloop="never"`).
  Leaving the game screen disposes every geometry, material and texture the battle created.

---

## 6. Code map

```
rn-archer-viewer/
├─ App.tsx                    screen switcher
├─ src/game/
│  ├─ config.ts               all tunables (damage, HP, speeds, difficulty table)
│  ├─ physics.ts              projectile step, trajectory sampling, segment-vs-capsule maths
│  ├─ ai.ts                   ballistic solver + EnemyBrain (error, learning, headshot tries)
│  ├─ ArcherRig.ts            one archer: mixer, clips, aim bend, hit capsules
│  ├─ Battle.ts               the engine: state machine, arrows, effects, camera, debug drawing
│  ├─ BattleScene.tsx         loads the GLBs inside <Canvas>, ticks the engine
│  └─ assets.ts               the list of GLB files
├─ src/screens/…              Home, Game, How to play, Asset viewer
├─ tests/                     node:test unit + headless gameplay tests
└─ assets/3d/…                the GLBs made by the Blender pipeline
```

## 7. Tests

```bash
cd rn-archer-viewer
npm test            # 24 tests: physics, AI, and a headless match on the real GLBs
npm run typecheck   # app + tests
npm run lint
```

The headless test loads the real character GLBs with three.js in Node, with no GPU. It plays the game through the same API the touch layer uses. It checks:

- skeletal aiming accuracy
- body hits (50) and headshots (100 → win)
- arrows sticking to bones
- enemy turns until the player loses
- pause freezing an arrow in mid-air
- cancel by low power
- every debug control
- arrow-pool reuse
- restart and next level
- either archer can be the player (Captain Curly vs Chai Commander plays a full turn)
- landscape camera: the player archer is fully on screen and about a third of its height

# Chai Commander: આખી એપની સમજૂતી (ગુજરાતીમાં)

આ ફાઇલમાં એપ વિશે બધું એક જગ્યાએ છે: ગેમ શું છે, કેવી રીતે રમાય છે, અંદર કેવી રીતે કામ કરે છે,
3D assets ક્યાં અને કેવી રીતે બને છે, અને ફોન પર કેવી રીતે ચલાવવી.

ફાઇલ નામ, folder અને commands અંગ્રેજીમાં જ રાખ્યા છે, કારણ કે terminal માં એ જ રીતે લખવા પડે છે.

---

## ભાગ 1: એપ શું છે?

**Chai Commander** ટર્ન-આધારિત (વારાફરતી રમાતી) 3D તીરંદાજી ગેમ છે.

- બે તીરંદાજ એક લીલા મેદાનમાં 18 મીટર દૂર ઊભા છે:
  - **Chai Commander**: સફેદ દાઢી, ગોળ ચશ્માં, કેસરી નહેરુ જેકેટ અને ક્રીમ કુર્તાવાળા વડીલ તીરંદાજ.
  - **Captain Curly**: વાંકડિયા ભૂરા વાળ, સફેદ-કાળી (salt-and-pepper) દાઢી, સફેદ polo shirt અને jeans.
- Home સ્ક્રીન પર તમે તમારો તીરંદાજ પસંદ કરો છો. બીજો આપોઆપ તમારો હરીફ બને છે.
- ગેમ **આડા (landscape)** ફોનમાં રમાય છે. ગેમ શરૂ થતાં ફોનની સ્ક્રીન જાતે આડી થઈ જાય છે,
  અને menu સ્ક્રીનો ઊભી (portrait) જ રહે છે.
- બંને વારાફરતી એકબીજા પર તીર છોડે છે.
- તમે આંગળીથી પાછળ ખેંચીને નિશાન લો છો.
- ગુરુત્વાકર્ષણ (gravity) દરેક તીરને નીચે વાળે છે, એટલે અંદાજ લગાવવો પડે છે.
- જેની health (HP) પહેલા 0 થાય તે હારે છે.

**ટેક્નોલોજી:**

| ભાગ | શું વાપર્યું છે |
|---|---|
| મોબાઇલ એપ | React Native 0.88 + Expo SDK 58 |
| 3D ગ્રાફિક્સ | three.js + @react-three/fiber |
| 3D assets | Blender 5.3.1 (તમારા Mac પર, Python script વડે) |
| ભાષા | TypeScript |

**મૌલિકતા (originality):** બધા characters, ધનુષ્ય, તીર, ઝાડ, પથ્થર, animations અને textures
તમારા Mac પર Blender script થી નવા બનાવ્યા છે. ઇન્ટરનેટ પરથી કોઈ art ડાઉનલોડ કર્યું નથી.
ગેમ ફક્ત "artillery duel" પ્રકારની રમત-પદ્ધતિ (gameplay) પરથી પ્રેરિત છે. તેમાં કોઈ બીજી ગેમના
characters, art, UI કે branding નથી.

---

## ભાગ 2: ગેમ કેવી રીતે રમાય?

### એક મેચનાં પગલાં

| પગલું | શું થાય છે | Game state |
|---|---|---|
| 1 | કૅમેરા તમારા તીરંદાજ પર આવે છે. તમે ધનુષ્ય તૈયાર પકડો છો. | `READY` |
| 2 | તમે સ્ક્રીન પર આંગળી મૂકીને પાછળ ખેંચો છો. તીરંદાજ દોરી ખેંચે છે અને એંગલ પ્રમાણે વળે છે. સફેદ ટપકાં તીરનો શરૂઆતનો માર્ગ બતાવે છે. | `AIMING` |
| 3 | તમે આંગળી છોડો છો. તીર ઊડે છે અને કૅમેરા તેની પાછળ જાય છે. | `SHOOTING` |
| 4 | તીર જમીનમાં કે હરીફમાં ચોંટી જાય છે. ચિનગારી કે ધૂળ ઊડે છે અને damage લાગે છે. કૅમેરા બતાવે છે કે તીર ક્યાં પડ્યું. | `SHOOTING` |
| 5 | હરીફ વિચારે છે, દોરી ખેંચે છે, નિશાન લે છે અને તીર છોડે છે. | `ENEMY_TURN` |
| 6 | કોઈ એકની HP 0 ન થાય ત્યાં સુધી પગલાં 1 થી 5 ફરી થાય છે. | |
| 7 | જીતનાર victory animation કરે છે અને હારનાર પડી જાય છે. આશરે 1.6 સેકન્ડ પછી Next level / Replay / Menu કાર્ડ આવે છે. | `PLAYER_WIN` / `PLAYER_LOSE` |

**Pause (`PAUSED`):** આ ત્રણમાંથી કોઈ પણ રીતે ગેમ અટકે છે:
- **II** બટન દબાવો.
- Android નું back બટન દબાવો.
- એપ background માં જાય (દા.ત. Home બટન દબાવો).

Pause માં physics, animation અને timer બધું થીજી જાય છે. Resume દબાવો એટલે ગેમ બરાબર ત્યાંથી જ ચાલુ થાય છે.

### નિયંત્રણ (Controls)

- **નિશાન લેવું:** મેદાન પર ક્યાંય પણ આંગળી મૂકો અને હરીફથી *વિરુદ્ધ દિશામાં* ખેંચો, ગિલોલ (slingshot) ની જેમ.
  - ખેંચવાની **દિશા** એટલે એંગલ: −15° થી 85°.
  - ખેંચવાની **લંબાઈ** એટલે power. સ્ક્રીનની પહોળાઈના 38% જેટલું ખેંચો એટલે 100% power.
- **તીર છોડવું:** આંગળી ઉઠાવી લો.
- **રદ કરવું (cancel):** આંગળી જ્યાંથી શરૂ કરી હતી ત્યાં પાછી લાવો (power 8% થી ઓછો), પછી ઉઠાવો.

### Damage અને Health

| ક્યાં વાગ્યું | Damage | પ્રતિક્રિયા (animation) |
|---|---|---|
| માથું (Head) | 100 (સીધો knockout) | `fall_down` (પડી જવું) |
| શરીર / છાતી (Body) | 50 | `hit_reaction` (ઝટકો) |
| હાથ કે પગ (Arm / Leg) | 25 | `stagger` (લથડવું) |

દરેક તીરંદાજ પાસે 100 HP છે. આ બધા આંકડા [src/game/config.ts](../src/game/config.ts) ફાઇલમાં છે
(`CONFIG.damage`, `CONFIG.maxHp`). ત્યાં બદલો એટલે ગેમમાં બદલાઈ જાય.

### Difficulty (મુશ્કેલી) અને Levels

હરીફ તમારી છાતી (કે માથા) સુધીનો સાચો તીરનો માર્ગ ગણિતથી ગણે છે, પછી તેમાં માણસ જેવી ભૂલ ઉમેરે છે.

| Difficulty | એંગલ ભૂલ | ઝડપ ભૂલ | દરેક ચૂક પછી ભૂલ × | સૌથી ઓછી ભૂલ | માથા પર નિશાન |
|---|---|---|---|---|---|
| Easy | 8° | 10% | 0.90 | 2.5° | ક્યારેય નહીં |
| Normal | 4.6° | 6.5% | 0.85 | 1.2° | 12% વખત |
| Hard | 1.7° | 2.5% | 0.80 | 0.5° | 30% વખત |

- **શીખવું:** હરીફ દરેક વખત ચૂકે ત્યારે તેની ભૂલ ઉપરના આંકડાથી ગુણાય છે, એટલે મેચ આગળ વધે તેમ તે વધુ ચોક્કસ બને છે.
- **Levels:** જીત્યા પછી "Next level" દબાવો. દરેક નવા level માં હરીફની શરૂઆતની ભૂલ 0.88 થી ગુણાય છે
  (level 2 = ×0.88, level 3 = ×0.77, વગેરે). એટલે level વધે તેમ હરીફ વધુ સારું નિશાન લે છે.

---

## ભાગ 3: તીરનું physics (અંદર કેવી રીતે કામ કરે છે)

ગેમ X/Y સપાટીમાં રમાય છે. X એટલે મેદાનની આડી દિશા, Y એટલે ઉપર.

```
તીર છૂટે ત્યારે:   vx = speed · cos(angle) · દિશા        vy = speed · sin(angle)
દરેક પગલે (dt = 1/120 સેકન્ડ):   vy -= g · dt ;   x += vx · dt ;   y += vy · dt
```

| સેટિંગ | કિંમત |
|---|---|
| ગુરુત્વાકર્ષણ (gravity) | 9.81 m/s² (debug panel થી બદલી શકાય) |
| તીરની ઝડપ | 6 m/s (0% power) થી 26 m/s (100% power) |
| તીરની લંબાઈ | 0.78 મીટર |
| Physics પગલું | હંમેશાં 1/120 સેકન્ડ, ફોન ધીમો હોય તો પણ સરખું |

- **તીરની દિશા:** તીર હંમેશાં પોતાની ગતિની દિશામાં જ મોં રાખે છે.
- **વાગ્યું કે નહીં (collision):** દરેક પગલે તીરની અણીનો માર્ગ હરીફના 10 "capsules" (માથું, ધડ, હાથના બે ભાગ, પગના બે ભાગ) સાથે ચકાસાય છે.
  - આ capsules દર frame એ હાડકાં (bones) ની સ્થિતિ પરથી ફરી બને છે, એટલે animation સાથે ખસે છે.
  - તીર એક સાથે બે ભાગમાંથી પસાર થાય તો જે પહેલાં આવે તે ગણાય.
- **ચોંટવું:** તીરની અણી 12 સેમી અંદર જાય છે અને તીર વાગેલા હાડકા સાથે જોડાઈ જાય છે. એટલે તીરંદાજ પડે ત્યારે તીર પણ સાથે જ ખસે.
  જમીન પર પડેલું તીર 16 સેમી અંદર ઘૂસીને ત્યાં જ ઊભું રહે છે.
- **તીરનો pool:** ફક્ત 12 તીર ફરી ફરી વપરાય છે. બધાં વપરાઈ જાય તો સૌથી જૂનું ચોંટેલું તીર ફરી વપરાય. રમતી વખતે નવી memory લેવાતી નથી.

Physics અને AI નો code સાદી TypeScript છે (three.js વગર), અને તેના unit tests [tests/](../tests) folder માં છે.

---

## ભાગ 4: Animations (બધાં હાડકાં આધારિત)

બંને characters માં Blender માં બનેલું **એક જ 38 હાડકાંનું** skeleton (rig) છે: શરીર, આંગળીઓ, અંગૂઠો, પગના પંજા,
અને ચહેરાનાં હાડકાં (જડબું, ભમર, મોઢાના ખૂણા, દાઢી). આખો model ક્યારેય ફરતો નથી, ફક્ત હાડકાં હલે છે.
બંનેનાં 22 animations એકસરખાં છે, એટલે કોઈ પણ player કે હરીફ બની શકે. ગેમમાં આ વપરાય છે:

| Clip | Frames (24 fps) | ક્યાં વપરાય છે |
|---|---|---|
| `greeting` | 40 (loop) | મેચની શરૂઆતમાં બંને હાથ હલાવીને નમસ્તે કરે (1.7 સેકન્ડ) |
| `idle` | 48 (loop) | હરીફ રાહ જુએ ત્યારે |
| `hold_bow` | 48 (loop) | તૈયાર સ્થિતિ, તીર દોરી પર |
| `pull_string` | 18 | **તમારી આંગળી ચલાવે છે**: power 0 → 100% = frame 0 → 18 |
| `aim_bow` | 48 (loop) | પૂરી દોરી ખેંચીને પકડવું (મૂળ એંગલ માપવા પણ વપરાય) |
| `release_arrow` | 20 | તીર છોડવું. દોરી પરનું તીર છુપાય અને ઊડતું તીર બને |
| `hit_reaction` | 16 | શરીર પર વાગે ત્યારે |
| `stagger` | 26 | હાથ કે પગ પર વાગે ત્યારે |
| `happy` | 32 | તીર વાગે (પણ હરીફ ન પડે) ત્યારે છોડનાર થોડું ખુશ થાય |
| `laughing` | 32 | તીર ચૂકે ત્યારે સામેવાળો હસે |
| `fall_down` | 32 | માથા પર વાગવાથી મૃત્યુ (ઘૂંટણ પર પડીને મોઢાભેર પડે) |
| `defeat` | 40 | શરીર કે હાથ-પગ પર વાગવાથી હાર (ઘૂંટણ પર બેસી જાય, માથું નમાવે) |
| `victory` | 36 | જીત (કૂદીને ધનુષ્ય સાથે હાથ ઊંચા) |

બાકીનાં clips (`walk`, `run`, `turn_left`, `turn_right`, `look_around`, `talking`, `sad`, `angry`, `surprised`)
ભવિષ્ય માટે તૈયાર છે. તેમને asset viewer માં જોઈ શકાય છે.

- **નિશાનનો એંગલ:** animation ચાલ્યા પછી code `spine` (કરોડરજ્જુ) હાડકાને બાજુની ધરી પર વાળે છે.
  સાથે `neck` (ગરદન) ને 55% ઉલટું વાળે છે, જેથી માથું બહુ ન નમે.
  ધનુષ્યવાળો હાથ, દોરી અને તીર બધું સાથે ખસે છે. એટલે સ્ક્રીન પર તીર બરાબર ત્યાં જ તકાયેલું દેખાય છે જ્યાં તે જશે.
  એક ટેસ્ટ ચકાસે છે કે આ 3° ની અંદર ચોક્કસ છે.
- **હરીફનું સ્થાન:** હરીફ એ જ rig છે, ફક્ત અરીસા જેવો ઉલટો (`scale.x = −1`). એટલે બંને તીરંદાજ કૅમેરા તરફ પોતાની જમણી બાજુ બતાવે છે.

---

## ભાગ 5: સ્ક્રીન (Screens)

| સ્ક્રીન | ફાઇલ | શું છે |
|---|---|---|
| Home | [src/screens/HomeScreen.tsx](../src/screens/HomeScreen.tsx) | ટાઇટલ, ગેમનો પરિચય, damage ટેબલ, **તીરંદાજ પસંદગી (ચિત્રો સાથે)**, difficulty પસંદગી, Play, How to play, Asset viewer |
| Game | [src/screens/GameScreen.tsx](../src/screens/GameScreen.tsx) | **આડી (landscape) સ્ક્રીન.** 3D યુદ્ધ, બંને તીરંદાજનાં નામ સાથે HUD, આંગળીથી નિશાન, pause / win / lose કાર્ડ, debug panel |
| How to play | [src/screens/HowToPlayScreen.tsx](../src/screens/HowToPlayScreen.tsx) | નિયંત્રણ, નિયમો, damage, physics, હરીફની વર્તણૂક |
| 3D asset viewer | [src/screens/AssetViewerScreen.tsx](../src/screens/AssetViewerScreen.tsx) | ગેમની દરેક GLB ફાઇલ, triangle અને bone ની ગણતરી, દરેક animation, 2D sprite sheets |

સ્ક્રીન બદલવાનું કામ [App.tsx](../App.tsx) માં સાદા React state થી થાય છે, કોઈ navigation library નથી.
કોઈ નવું native module ઉમેર્યું નથી, એટલે ફોનમાં પહેલેથી install કરેલું APK ચાલુ રહે છે.

### HUD (રમતી વખતે સ્ક્રીન પરની માહિતી)

- ઉપર ડાબે: તમારી health bar ("YOU")
- ઉપર જમણે: હરીફની health bar ("RIVAL")
- ઉપર વચ્ચે: level નંબર અને difficulty
- **II**: pause
- **DBG**: debug panel
- વચ્ચે: સંદેશા ("HEADSHOT! −100", "Missed!", "Your turn")
- નીચે: નિશાન લેતી વખતે એંગલ અને power meter, શું કરવું તેની સૂચના, હથિયારનું નામ

### Debug panel (DBG બટન)

| શું બતાવે છે | કયાં બટન છે |
|---|---|
| state, એંગલ, power અને તીરની ઝડપ | **Reset match**: મેચ ફરી શરૂ |
| ઊડતા તીરની velocity અને position (live) | **Test arrow**: ટેસ્ટ તીર છોડે. Damage નહીં, વારો નહીં બદલાય |
| gravity, power scale | **Trajectory ON/OFF**: ટપકાંવાળી aim guide |
| collision પરિણામ (દા.ત. `HIT enemy head (head)`, `ground at x=…`) | **Full path ON/OFF**: આખો તીરનો માર્ગ બતાવે |
| બંનેની HP, હરીફની હાલની નિશાન ભૂલ | **Hitboxes ON/OFF**: બધા 20 capsules દોરે (લાલ = માથું, પીળો = શરીર, આસમાની = હાથ-પગ) |
| કેટલાં તીર ઊડે છે / કેટલાં ખાલી છે | **g − / g + / g 9.81**: gravity બદલો |
| FPS, game-logic ms, render ms, draw calls, triangles | **power − / power +**: તીરની ઝડપ ×0.5 થી ×1.8 |


**સ્ક્રીન ફેરવવી (orientation):** [App.tsx](../App.tsx) `expo-screen-orientation` વાપરીને ગેમ સ્ક્રીન પર
LANDSCAPE અને બાકીની સ્ક્રીનો પર PORTRAIT લૉક કરે છે (`app.json` માં `"orientation": "default"`).
Landscape માં કૅમેરા 6.4 મીટર ઊંચાઈ બતાવે છે: તીરંદાજ સ્ક્રીનની આશરે 30% ઊંચાઈ જેટલો દેખાય અને આશરે 14 મીટર
પહોળું મેદાન દેખાય. HUD ઉપરની કિનારીએ રહે છે, બાજુમાં કૅમેરાના કાણા માટે જગ્યા છોડે છે.
પૂરો power ખેંચવાનું અંતર સ્ક્રીનની નાની બાજુ પરથી મપાય છે, એટલે નિશાન લેવાનું portrait જેવું જ લાગે.
`expo-screen-orientation` native module છે, એટલે ફોન પરની development build એક વાર ફરી બનાવવી પડે છે.
---

## ભાગ 6: Performance (ઝડપ)

- **માપેલું:** Samsung Galaxy A21s (2020 નો સસ્તો ફોન) પર development bundle સાથે રમતી વખતે આશરે 50 FPS.
  દર frame એ game logic આશરે 3 ms અને render આશરે 8 ms લે છે. Release build માં JS હજી ઝડપી ચાલવી જોઈએ (હજી માપ્યું નથી).
- **ઓછા draw calls:** આશરે 15 draw calls. ઉપરનું 50 FPS નું માપ જૂના (flat) characters સાથે હતું, ત્યારે આશરે 48 હજાર triangles હતા.
  - હવે બંને characters smooth cartoon style માં છે, તેથી મેદાનમાં કુલ આશરે 98.5 હજાર triangles છે.
  - નવા characters સાથે ફોન પર FPS હજી ફરી માપવાનું બાકી છે.
  - જો ધીમું લાગે, તો `geo.py` માં `GAME_CUTS = 0` કરીને `./build_characters.sh game` ચલાવો. એથી smooth shading અને AO રહે છે, પણ triangles ઓછા થાય છે.
  - દરેક environment GLB એક જ mesh છે.
  - દરેક character એક skinned mesh વત્તા તીર છે.
  - બધાં વાદળ એક જ geometry માં જોડ્યાં છે.
- **સસ્તા materials:** load વખતે glTF ના PBR materials ને `MeshLambertMaterial` થી બદલવામાં આવે છે, જે મોબાઇલ GPU પર ઘણું સસ્તું છે.
- **આકાશ છેલ્લે:** આકાશ અને નીચેની વધારાની જમીન સૌથી છેલ્લે દોરાય છે. એટલે જે pixels પહેલેથી ઢંકાયેલા હોય તે ફરી રંગાતા નથી. આનાથી વધારાનું કામ આશરે અડધું થયું.
- **Shader warm-up:** મેદાન load થતું હોય ત્યારે જ બધા shaders compile થાય છે (`Battle.warmup`), એટલે પહેલા તીર વખતે ગેમ અટકતી નથી.
- **નવી memory નહીં:** તીર, trails, ચિનગારી (એક `InstancedMesh`) અને ટપકાં બધું ફરી વપરાય છે.
- **HUD:** સેકન્ડમાં 10 વખત update થાય છે. 3D loop React state માંથી પસાર થતો નથી.
- **Background / foreground:** એપ background માં જાય તો મેચ pause થાય અને rendering બંધ થાય.
  Game સ્ક્રીન છોડો ત્યારે battle એ બનાવેલી બધી geometry, materials અને textures સાફ (dispose) થાય છે.

---

## ભાગ 7: Code નો નકશો

```
rn-archer-viewer/
├─ App.tsx                    સ્ક્રીન બદલવાનું કામ
├─ src/game/
│  ├─ config.ts               બધા બદલી શકાય તેવા આંકડા (damage, HP, ઝડપ, difficulty)
│  ├─ physics.ts              તીરનું physics, માર્ગની ગણતરી, collision નું ગણિત
│  ├─ ai.ts                   હરીફનું દિમાગ (સાચો માર્ગ + ભૂલ + શીખવું)
│  ├─ ArcherRig.ts            એક તીરંદાજ: animations, નિશાનનો વળાંક, hit capsules
│  ├─ Battle.ts               ગેમનું એન્જિન: state machine, તીર, effects, કૅમેરા, debug
│  ├─ BattleScene.tsx         GLB ફાઇલો load કરે અને દર frame એન્જિન ચલાવે
│  └─ assets.ts               ગેમની બધી GLB ફાઇલોની યાદી
├─ src/screens/…              Home, Game, How to play, Asset viewer
├─ src/ui/theme.ts            એપના રંગો
├─ tests/                     tests (physics, AI, આખી મેચ)
├─ assets/3d/…                Blender એ બનાવેલી GLB ફાઇલો
├─ assets/ui/home_hero.jpg    Home સ્ક્રીનનું ચિત્ર (Blender માં render કરેલું)
└─ docs/                      આ docs
```

---

## ભાગ 8: 3D Assets ક્યાં બને છે?

બધું તમારા Mac પર જ, Blender (`/Applications/Blender.app`, 5.3.1) થી બને છે.
કોઈ download નથી, cloud નથી, account નથી. બધું Python scripts છે જે mesh, rig, animations,
textures, exports અને 2D sprites શરૂઆતથી બનાવે છે. એટલે એક command થી બધું ફરી બનાવી શકાય.
Characters ની પૂરી વિગત (અંગ્રેજીમાં): `assets/3d/characters/chai_commander/CHAI_COMMANDER_ASSET_DOC.md`
અને `assets/3d/characters/captain_curly/CAPTAIN_CURLY_ASSET_DOC.md`.

```
3D-Game/
├─ build_characters.sh                ← એક COMMAND: બંને characters નાં model, rig, 22 animations, exports, ગેમ GLB, checks, 2D
├─ build_game.sh                      ← ટૂંકો રસ્તો: ફક્ત ગેમની GLB + joint check
├─ blender/scripts/archer/
│  ├─ geo.py                          mesh helpers + બધાના સહિયારા રંગોની palette (PALETTE)
│  ├─ characters.py                   characters ની યાદી: CHARACTER=<id> થી દરેક script એક character પસંદ કરે
│  ├─ chai_commander.py               Chai Commander: શરીરના 20 ભાગ + સહિયારું 38 હાડકાંનું rig (આંગળી, પંજા, ચહેરો)
│  ├─ captain_curly.py                Captain Curly: શરીરના 20 ભાગ, એ જ rig પર
│  ├─ weapons.py                      ધનુષ્ય, દોરી, તીર
│  ├─ anim.py                         pose solver (IK) + બધાં 22 animations
│  ├─ env.py                          જમીન, ઝાડ, ઝાડીઓ, પથ્થર, પર્વત, ચિનગારી
│  ├─ build_character.py              એક character ની મુખ્ય .blend + GLB + FBX + દરેક animation નું અલગ FBX
│  ├─ build_game_assets.py            ગેમની GLB ફાઇલો export કરે
│  ├─ render_sprites.py               2D frames, sprite sheets, previews
│  ├─ render_home_hero.py             Home સ્ક્રીનનું ચિત્ર
│  └─ joint_check.py / verify_exports.py   ગુણવત્તા ચકાસણી
├─ assets/3d/characters/<id>/             મુખ્ય ફાઇલો: .blend, .glb, .fbx, animations/, textures/, qc/, docs
├─ assets/2d/characters/<id>/             sprites/, sprite_sheets/, previews/, sprites.json (6 દિશા x 22 clips)
├─ assets/characters/battlefield.blend    મેદાનના ભાગોની Blender ફાઇલ
├─ assets/game_textures/                  env_palette.png, weapons_palette.png
└─ rn-archer-viewer/assets/           ← ગેમ આ ફાઇલો LOAD કરે છે
```

### ગેમની asset ફાઇલો

| ફાઇલ | સાઇઝ | Triangles | નોંધ |
|---|---|---|---|
| `3d/characters/chai_commander.glb` | 2.5 MB | 38,640 | 38 bones, 22 animations, કેસરી જેકેટ, smooth cartoon style |
| `3d/characters/captain_curly.glb` | 2.3 MB | 36,736 | એ જ rig અને 22 animations, polo shirt + jeans, smooth cartoon style |
| `3d/weapons/wooden_bow.glb` | 41 KB | 1,104 | 2-bone rig (ધનુષ્ય + દોરી) |
| `3d/weapons/arrow.glb` | 13 KB | 400 | ઊડતું તીર |
| `3d/weapons/quiver.glb` | 25 KB | 948 | ભાથો (જમીનમાં ખોસેલો દેખાય છે) |
| `3d/environment/ground.glb` | 398 KB | 3,960 | જમીન અને ટેકરીઓ |
| `3d/environment/trees.glb` | 555 KB | 7,612 | પાઇન અને ગોળ ઝાડ |
| `3d/environment/bushes.glb` | 579 KB | 6,874 | ઝાડીઓ, ફૂલ, ઘાસ |
| `3d/environment/rocks.glb` | 153 KB | 1,960 | પથ્થર |
| `3d/environment/mountains.glb` | 27 KB | 294 | બરફવાળા પર્વત |
| `3d/effects/impact_effect.glb` | 4 KB | 8 | ચિનગારી અને ધૂળ માટે |
| `2d/<id>/<દિશા>/<clip>.png` | દરેક character ના આશરે 6 MB | - | 132 sprite sheets (asset viewer માટે) |
| `2d/<id>/portrait.png` | - | - | Home સ્ક્રીન પર તીરંદાજ પસંદગીનું ચિત્ર |
| `ui/home_hero.jpg` | - | - | Home સ્ક્રીનનું ચિત્ર |

આખા મેદાનમાં કુલ આશરે 98.5 હજાર triangles છે. વિગત `assets/3d/assets_report.json` માં છે.

**Smooth style:** બંને તીરંદાજ હવે `ref/chai_commander_smooth.glb` જેવા દેખાય છે.
- દરેક ભાગ ગોળ અને લીસો (smooth) છે.
- હાથ અને પગ કોણી/ઘૂંટણ પર એક જ ટ્યુબની જેમ વળે છે.
- ખૂણામાં હળવો પડછાયો (ambient occlusion) vertex colour માં bake થયેલો છે.

**Cartoon style:** `ref/elder_character_project.zip` ના દેખાવ પ્રમાણે બંને તીરંદાજ હવે વધુ cartoon જેવા છે:
- મોટું માથું અને મોટા કાન.
- iris, કીકી, ચમક અને પોપચાંવાળી મોટી આંખો, અને નીચલો હોઠ.
- પાતળા હાથ, અને અલગ-અલગ આંગળીઓવાળી હથેળી.
- કપડાંમાં નરમ સળ, અને Chai Commander ના પગમાં આંગળીઓ.

અહીં માત્ર style લીધી છે. બંને પાત્રો મૂળ (original) જ રહે છે.

Blender માં આ કામ `geo.finish_style()` કરે છે. Master ફાઇલોમાં 2 subdivision cuts છે (reference જેવું), અને ગેમની GLB માં 1 cut છે, જેથી ફોન પર ઝડપ જળવાય.

---

## ભાગ 9: Assets કેવી રીતે બદલવા અને ફરી બનાવવા?

### ફરી બનાવવા માટે commands

```bash
cd ~/Desktop/3D-Game
./build_characters.sh                  # બધું, બંને characters (આશરે 35 મિનિટ, મોટા ભાગે 2D render)
./build_characters.sh build [<id>]     # મુખ્ય .blend / GLB / FBX / દરેક animation નું FBX
./build_characters.sh game             # ગેમની GLB ફાઇલો (બંને characters, હથિયાર, મેદાન)
./build_characters.sh check [<id>]     # બધાં 22 animations નું joint check
./build_characters.sh render [<id>]    # 2D sprites, sheets, previews
./build_characters.sh app              # એપ માટે અડધી સાઇઝના sheets + ચિત્રો, src/game/characterSprites.ts ફરી બનાવે
./build_characters.sh hero             # Home સ્ક્રીનનું ચિત્ર
./build_characters.sh verify [<id>]    # દરેક export ફરી ખોલીને ચકાસે, 2D પણ
./build_game.sh                        # = game + check
```

`<id>` એટલે `chai_commander` અથવા `captain_curly`. ન લખો તો બંને માટે ચાલે.

પછી એપ reload કરો: ફોન હલાવો → **Reload**, અથવા Metro terminal માં `r` દબાવો.

**Joint check** બંને characters નાં બધાં 22 animations ની દરેક frame ચકાસે છે:
- સાંધા છૂટા ન પડે
- ઘૂંટણ ઉલટા ન વળે
- કોણી વધારે ન વળે
- પગ કે શરીર જમીનમાં ન ઘૂસે
- ઊભા રહેવાનાં clips માં પગ લપસે નહીં
- શરીરના ભાગ એકબીજામાંથી પસાર ન થાય (મુઠ્ઠીમાં ધનુષ્ય જેવા જરૂરી સ્પર્શ માન્ય છે)

તે `RESULT: PASS` બતાવવું જ જોઈએ. Report અહીં લખાય છે:
`assets/3d/characters/<id>/qc/joint_report.txt`.

### રંગ બદલવા (સૌથી સહેલું)

દરેક asset એક નાની **palette texture** (8×8 રંગનાં ખાનાં) વાપરે છે. એટલે રંગ બદલવો એટલે ફક્ત એક RGB આંકડો બદલવો:

- `blender/scripts/archer/geo.py` → `PALETTE`: બધા રંગો, દા.ત. `"VEST"` (કેસરી જેકેટ), `"KURTA"`, `"HAIR"` (વાળ),
  `"FRAME"` (ચશ્માં), `"SHIRT"`, `"JEANS"`, `"CURLY"` (Captain Curly ના વાળ), `"BEARD"` (દાઢી).
- કોઈ એક character ના જ રંગ બદલવા: તેની ફાઇલમાં `PALETTE` (દા.ત. `captain_curly.py` માં ચામડી અને ભમરનો રંગ).
- મેદાનના રંગો (`GRASS`, `PINE`, `ROCK`, `MOUNTAIN`, `SNOW`, …) પણ એ જ `PALETTE` માં છે.

પછી `./build_characters.sh build` અને `./build_characters.sh game` ચલાવો (નવા sprites જોઈએ તો `render` અને `app` પણ).

### આકાર અને કપડાં બદલવા

- `chai_commander.py` / `captain_curly.py`: `build_head` (માથું, ચહેરો, ચશ્માં, વાળ, દાઢી), `build_torso` (જેકેટ, કુર્તો, કૉલર, બટન),
  `build_limbs` (બાંય, મોટા હાથ, મુઠ્ઠી, પાયજામો, ચંપલ), `build_quiver` (ભાથો).
- શરીરનું માપ ફાઇલની શરૂઆતમાં અને `bone_defs()` માં છે: `HEIGHT`, `HEAD_C`, `HEAD_R`, `GRIP_OFFSET`, `FINGER_R`.
- ધનુષ્ય અને તીરનું માપ: `weapons.py` → `BOW_HALF`, `BOW_BRACE`, `ARROW_LEN`.
- મેદાન: `env.py` → `build_trees`, `build_bushes`, `build_rocks`, `build_mountains`.
  દરેક function ની શરૂઆતમાં કેટલાં, કેટલાં ફેલાયેલાં અને કેટલાં મોટાં તે સાદા આંકડા છે.
  `ground_z()` જમીનની ઊંચાઈ નક્કી કરે છે.

### Animations બદલવા કે ઉમેરવા

`anim.py` માં દરેક pose (શરીરની સ્થિતિ) "દુનિયામાં ક્યાં હોવું જોઈએ" તરીકે લખી છે:
હાથ, પગ અને કમરની જગ્યા, અને કરોડ, માથું, આંગળી, પંજા અને ચહેરા (જડબું, ભમર, સ્મિત, દાઢી) ના એંગલ. પછી two-bone IK હાથ-પગ જાતે ગોઠવે છે.
એટલે હાડકાં એક-એક ફેરવવાને બદલે ફક્ત હાથ ક્યાં હોવો જોઈએ તે બદલો.

- `ANIMATIONS = [(name, function, frames, loop), …]` એ બધાં clips ની યાદી છે.
- નવું clip ઉમેરવા: `def anim_wave(f, n=24): return keyed([(0, idle_pose()), (12, …), (n, idle_pose())], f)`
  લખો અને યાદીમાં `("wave", anim_wave, 24, True)` ઉમેરો. તે જાતે export, check અને render થશે.
  [src/game/ArcherRig.ts](../src/game/ArcherRig.ts) ના `ARCHER_CLIPS` માં નામ ઉમેરો, પછી
  [src/game/Battle.ts](../src/game/Battle.ts) માં `archer.play('wave')` લખો.
- હંમેશાં પછી `./build_characters.sh check` (બંને characters) ચલાવો અને PASS રાખો.

### Blender માં હાથથી edit કરવું

તમે `assets/3d/characters/chai_commander/chai_commander.blend` (બધા ભાગ અલગ, rig `Chai_Rig`, બધાં 22 actions)
અથવા `assets/characters/battlefield.blend` Blender માં ખોલીને હાથથી બદલી શકો છો.
ગેમ માટે GLB હાથથી બનાવવી હોય તો **File → Export → glTF 2.0 (.glb)** થી આ settings સાથે export કરો:

- Format: glTF Binary
- Include: પસંદ કરેલા objects (rig + body + `NockedArrow`)
- Transform: +Y Up
- Animation: Mode = **Actions**, "Always sample animations" ON

> **ધ્યાન રાખો:** હવે પછી build scripts ચલાવશો ત્યારે હાથથી કરેલા ફેરફાર ભૂંસાઈ જશે.
> તમારી edit કરેલી `.blend` ફાઇલ નવા નામે રાખો, અથવા ફેરફાર Python script માં મૂકો જેથી તે કાયમી રહે.

---

## ભાગ 10: નવા assets બનાવો ત્યારે આ નિયમો રાખો

ગેમ આ નિયમો પર આધાર રાખે છે. તેમાંથી કોઈ તૂટે તો ગેમ બરાબર નહીં ચાલે.

| નિયમ | કેમ જરૂરી |
|---|---|
| માપ મીટરમાં. Character z = 0 પર ઊભો રહે અને Blender માં **−Y તરફ** મોં રાખે (glTF માં +Z). | ગેમ player ને હરીફ તરફ ફેરવે છે અને હરીફને ઉલટો કરે છે |
| આ bone નામ હોવાં જ જોઈએ: `hips spine neck head upper_arm_L/R forearm_L/R hand_L/R thigh_L/R shin_L/R foot_L/R arrow` | Hit capsules, નિશાનનો વળાંક અને તીર ક્યાંથી નીકળે તે આ હાડકાં પરથી નક્કી થાય છે |
| `arrow` bone નું મૂળ (origin) તીરનો **પાછળનો છેડો (nock)** છે, અને તેની +Y ધરી **અણી** તરફ છે | ઊડતું તીર બરાબર ત્યાંથી શરૂ થાય જ્યાં દોરી પરનું તીર હતું |
| દોરી પરના તીરના mesh નું નામ **`NockedArrow`** જ હોવું જોઈએ | તીર છોડતી વખતે તેને છુપાવાય છે અને પછી ફરી બતાવાય છે |
| Clip નામ `ARCHER_CLIPS` પ્રમાણે (`greeting hold_bow pull_string aim_bow release_arrow hit_reaction stagger fall_down defeat victory happy laughing …`) | State machine તેમને નામથી ચલાવે છે |
| `arrow.glb` નો nock origin પર અને અણી Blender માં −Y તરફ | ગેમ તેને ઉડાનની દિશામાં ફેરવે છે |
| દરેક GLB માં એક material + એક palette texture, Closest filtering | ઓછા draw calls, સ્પષ્ટ રંગો, નાની ફાઇલો |

---

## ભાગ 11: Assets code માં કેવી રીતે વાપરવા?

ગેમની બધી ફાઇલો એક જ જગ્યાએ લખેલી છે: [src/game/assets.ts](../src/game/assets.ts)

```ts
export const GAME_ASSETS = {
  chai_commander: require('../../assets/3d/characters/chai_commander.glb'),
  captain_curly:  require('../../assets/3d/characters/captain_curly.glb'),
  // …
};
```

- `metro.config.js` માં `.glb` ને asset તરીકે નોંધ્યું છે, અને drei નું `useGLTF` તેને ફોન પર load કરે છે.
- **નવો prop ઉમેરવો** (દા.ત. પીપડું / barrel):
  1. `env.py` માં બનાવો (`build_rocks` ની કૉપી કરીને), અને `build_game_assets.py` ના `build_environment()` માં એક લીટી ઉમેરો.
  2. `./build_game.sh` ચલાવો.
  3. `GAME_ASSETS` માં `barrel: require('../../assets/3d/environment/barrel.glb')` ઉમેરો.
  4. `BATTLE_KEYS` માં `'barrel'` ઉમેરો.
  5. `Battle` constructor માં તેને `environment` માં આપો, અથવા જાતે મૂકો (`scene.add(gltf.scene)`).
- **પહેલાં જોઈ લો:** [src/screens/AssetViewerScreen.tsx](../src/screens/AssetViewerScreen.tsx) ના `ITEMS` માં ઉમેરો.
  **3D asset viewer** સ્ક્રીન કોઈ પણ GLB તેના triangles, bones અને બધાં animations સાથે બતાવે છે,
  અને એ જ clip નો 2D sprite 6 માંથી કોઈ પણ દિશાથી.
- **બીજાં game engines:** આ જ GLB ફાઇલો Godot, Unity (glTFast), Unreal, Babylon કે સાદા three.js માં પણ ચાલે છે.
  `assets/3d/characters/chai_commander/chai_commander.fbx` માં બધાં 22 animations છે, અને `animations/` માં દરેક clip નું અલગ FBX.

### 2D sprites

`./build_characters.sh render` દરેક character નાં બધાં 22 animations ને 3D rig પરથી 6 દિશામાં render કરે છે
(`front`, `front_right`, `right`, `back`, `left`, `front_left`): 1,296 પારદર્શક 512 px frames,
132 sprite sheets (256 px ખાનાં), 1024 px ચારે બાજુનાં ચિત્રો, previews અને `sprites.json`.

- દરેક frame એક જ orthographic કૅમેરાથી બને છે, એટલે બધાંનું canvas, pixel માપ અને જમીનની લીટી એકસરખાં છે.
- તે `assets/2d/characters/<id>/` માં છે.
- `render_sprites.py` નો `app` mode અડધી સાઇઝના sheets એપમાં મૂકે છે, અને `npm run sync-assets`
  [src/game/characterSprites.ts](../src/game/characterSprites.ts) બનાવે છે, જે asset viewer અને Home સ્ક્રીનની તીરંદાજ પસંદગી વાપરે છે.

---

## ભાગ 12: ફોન પર કેવી રીતે ચલાવવી (Android)

Samsung Galaxy A21s પર USB થી ચકાસેલું છે.

એપ Expo **development build** છે (package `com.surfoverse.rnarcherviewer`), અને ગેમ માટે કોઈ નવું native module ઉમેર્યું નથી.
એટલે ફોનમાં પહેલેથી install કરેલું APK ચાલુ રહે છે. ફક્ત Metro માંથી આવતો JavaScript બદલાય છે.

### રોજ ચલાવવા (APK install છે)

```bash
cd ~/Desktop/3D-Game/rn-archer-viewer
nvm use 22                                   # Expo SDK 58 ને Node 22 જોઈએ (.nvmrc)
adb reverse tcp:8081 tcp:8081                # ફોનનું localhost:8081 → આ Mac
npx expo start --dev-client --clear          # --clear ફક્ત metro.config.js બદલ્યા પછી એક વાર
```

પછી ફોનમાં **rn-archer-viewer** ખોલો.

**બીજો પ્રોજેક્ટ કે લાલ error દેખાય તો:**
- Port 8081 પર એક જ Metro ચાલવું જોઈએ. તમારા બીજા પ્રોજેક્ટ (`rork-surfoverse-super-app`) નું Metro ચાલુ હોય તો તેને બંધ કરો.
  અથવા આ પ્રોજેક્ટ બીજા port પર ચલાવો: `--port 8082` અને `adb reverse tcp:8081 tcp:8082`.
- ફોન હલાવો → **Reload**.

### APK install કે ફરી build કરવું

ફક્ત નવું native module ઉમેરો ત્યારે, અથવા નવા ફોન પર જ જરૂરી છે.

```bash
npx expo run:android                         # build કરે, install કરે અને Metro શરૂ કરે
# અથવા ફક્ત build:
cd android && ./gradlew app:assembleDebug    # → android/app/build/outputs/apk/debug/app-debug.apk
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

### પૂરી ચકાસણીની યાદી (checklist)

1. **Home:** ટાઇટલનું ચિત્ર, પરિચય અને difficulty બટન દેખાય. **Hard** દબાવો, પછી **PLAY**.
2. **Loading:** સસ્તા ફોન પર આશરે 10 સેકન્ડ "Loading battlefield…", પછી કૅમેરા તમારા તીરંદાજ પર આવે.
3. **નિશાન:** આંગળી મૂકો અને નીચે-ડાબી તરફ ખેંચો.
   - તીરંદાજ દોરી ખેંચે અને એંગલ વધારો તેમ પાછળ નમે.
   - Power bar ભરાય.
   - સફેદ ટપકાં માર્ગ બતાવે.
   - આંગળી પાછી લાવીને લગભગ 0 power પર છોડો: તીર રદ થાય.
4. **તીર છોડો:** કૅમેરા તીરની પાછળ જાય. વાગે તો ચિનગારી અને "Body hit −50" (કે "HEADSHOT! −100"), અને હરીફ ઝટકો ખાય કે લથડે.
   ચૂકો તો તીર ધૂળના ગોટા સાથે જમીનમાં ઊભું રહે.
5. **હરીફનો વારો:** કૅમેરા હરીફ પર જાય. તે દોરી ખેંચે, નિશાન લે અને તીર છોડે. તીર જેને વાગે તેમાં ચોંટેલાં રહે.
6. **અંત:** HP 0 થાય ત્યારે હારનાર પડે અને જીતનાર ઉજવણી કરે. પછી Victory / Defeated કાર્ડ આવે. **Next level** અને **Replay** અજમાવો.
7. **Pause:** તીર ઊડતું હોય ત્યારે **II** દબાવો. તીર હવામાં થીજી જાય. **Resume** થી આગળ ચાલે.
   Android નું back બટન દબાવો: pause થાય, બીજી વાર દબાવો એટલે menu પર જાય.
8. **Background:** મેચ ચાલુ હોય ત્યારે Home દબાવો અને પાછા આવો. ગેમ pause હોય અને કંઈ ખસ્યું ન હોય.
9. **DBG panel:** ખોલીને ચકાસો:
   - આંકડા live બદલાય છે.
   - **Hitboxes ON** બંને તીરંદાજ પર રંગીન capsules દોરે છે.
   - **Test arrow** વારો બદલ્યા વગર તીર છોડે છે.
   - **g −/+** થી તીરનો વળાંક દેખીતો બદલાય છે.
   - **power −/+** થી ઝડપ બદલાય છે.
   - **Reset match** થી health પૂરી થાય છે.
   - FPS લીટી frame rate અને frame નો ખર્ચ બતાવે છે.
10. **3D asset viewer:** દરેક GLB load થાય. Player અને હરીફનાં animations ચાલે. બાકીની વસ્તુઓ ગોળ ફરે.
11. **How to play:** સ્ક્રીન scroll થાય, અને back બટન menu પર લઈ જાય.

### Logs જોવા

```bash
adb logcat -s ReactNativeJS
```

ગેમ એક વાર `[GAME] battlefield ready …` લખે છે, અને dev build માં દર 5 સેકન્ડે `[PERF] fps …` લખે છે.

---

## ભાગ 13: Tests અને ચકાસણી

```bash
cd rn-archer-viewer
npm test            # 24 tests: physics, AI, અને સાચી GLB ફાઇલો સાથે આખી મેચ (ફોન વગર)
npm run typecheck   # app + tests ની TypeScript ચકાસણી
npm run lint        # code ની ગુણવત્તા
```

"Headless" ટેસ્ટ સાચાં character GLB ને Node માં three.js થી, GPU વગર, load કરે છે.
તે ગેમને એ જ API થી રમે છે જે આંગળીના touch વાપરે છે, અને આ ચકાસે છે:

- હાડકાંથી લીધેલું નિશાન ચોક્કસ છે
- શરીર પર વાગે તો 50, માથા પર 100 અને જીત
- તીર હાડકા સાથે ચોંટે છે
- હરીફ વારા લે છે અને આખરે player હારે છે
- Pause માં તીર હવામાં થીજે છે
- ઓછા power થી તીર રદ થાય છે
- દરેક debug બટન કામ કરે છે
- તીરનો pool ફરી વપરાય છે
- Restart અને next level
- મેચની શરૂઆતમાં `greeting`, ચૂકે ત્યારે હરીફ હસે (`laughing`), શરીર પર વાગીને હાર થાય ત્યારે `defeat` અને જીતનારનું `victory`
- બંને character માં 22 clips અને ચહેરા/આંગળીનાં હાડકાં છે
- Captain Curly ને player તરીકે લઈને પણ આખો વારો રમાય છે
- Landscape કૅમેરામાં player આખો દેખાય છે અને સ્ક્રીનની આશરે ત્રીજા ભાગની ઊંચાઈ જેટલો છે

**છેલ્લું પરિણામ (Captain Curly + landscape પછી):** 24/24 tests પાસ, typecheck પાસ, lint પાસ.

---

## ભાગ 14: હાલની સ્થિતિ અને બાકી કામ

**ફોન પર ચકાસેલું:**
- Home સ્ક્રીન અને મેદાન load થવું
- નિશાન લેવું (દોરી ખેંચાય, શરીર વળે, ટપકાં દેખાય)
- તીર છોડવું અને કૅમેરાનું તીર પાછળ જવું
- ચૂકવું, હરીફનો વારો
- Headshot (−100) અને Victory સ્ક્રીન
- Debug panel અને hitboxes
- Galaxy A21s પર આશરે 50 FPS (dev bundle)

**ફોન પર હજી નથી જોયું:**
- છેલ્લો ફેરફાર: તીર પડે ત્યાં કૅમેરા જાય (હરીફ પડતો દેખાય), અને Victory/Defeat કાર્ડ આશરે 1.6 સેકન્ડ પછી આવે.
  Tests અને typecheck પાસ છે, પણ ફોન પર જોવાનું બાકી છે. ભાગ 12 ની checklist થી ચકાસી શકો છો.

**સુધારી શકાય તેવી બાબતો:**
- 60 FPS નું લક્ષ્ય: હાલ આશરે 50 FPS છે. Release build માં માપવું બાકી છે.
- `walk`, `run`, `turn_left/right`, `look_around`, `talking`, `sad`, `angry`, `surprised` animations તૈયાર છે પણ ગેમમાં હજી વપરાતાં નથી.

**મહત્ત્વનું:** બધું ફક્ત તમારા Mac પર છે. કંઈ commit, push કે upload કર્યું નથી.

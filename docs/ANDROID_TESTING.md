# Testing the game on an Android phone

Tested on a Samsung Galaxy A21s over USB.

The app is an Expo **development build** (package `com.surfoverse.rnarcherviewer`), and the game adds no new native modules.
So an APK you already installed keeps working. Only the JavaScript bundle from Metro changes.

## Every day (APK already installed)

```bash
cd ~/Desktop/3D-Game/rn-archer-viewer
nvm use 22                                   # Expo SDK 58 needs Node 22 (.nvmrc)
adb reverse tcp:8081 tcp:8081                # phone's localhost:8081 → this Mac
npx expo start --dev-client --clear          # --clear once after metro.config.js changes
```

Open **rn-archer-viewer** on the phone. If it shows another project or a red error, check two things:

- Only one Metro should be running on port 8081. If another project's Metro is there, stop it, or start this one on another port, e.g. `--port 8082`, plus `adb reverse tcp:8081 tcp:8082`.
- Shake the phone → **Reload**.

## Install or rebuild the APK

You only need this after adding a native module, or on a new phone.

```bash
npx expo run:android                         # builds, installs and starts Metro
# or build only:
cd android && ./gradlew app:assembleDebug    # → android/app/build/outputs/apk/debug/app-debug.apk
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

## Checklist for a full test

1. **Home:** the title picture, introduction and difficulty chips appear. Tap **Hard**, then **PLAY**.
2. **Loading:** "Loading battlefield…" for about 10 s on a low-end phone, then the camera pans to your archer.
3. **Aim:** touch, then pull down-left.
   - The archer draws the string and leans back as you raise the angle.
   - The power bar fills.
   - White dots show the arc.
   - Slide back and release with almost no power: the shot is cancelled.
4. **Shoot:** the camera follows the arrow. A hit shows sparks and "Body hit −50" (or "HEADSHOT! −100"), and the rival flinches or staggers.
   A miss leaves the arrow standing in the ground with a puff of dust.
5. **Rival's turn:** the camera pans to the rival, who draws, aims and shoots. Arrows stay stuck in whoever they hit.
6. **Finish:** at 0 HP the loser falls and the winner celebrates. Then the Victory / Defeated card appears. Try **Next level** and **Replay**.
7. **Pause:** tap **II** mid-flight. The arrow freezes in the air. **Resume** continues.
   Press the Android back button: it pauses, and a second press goes back to the menu.
8. **Background:** press Home during a match, then come back. The game is paused and nothing moved.
9. **DBG panel:** open it and check:
   - The values update live.
   - **Hitboxes ON** draws the coloured capsules on both archers.
   - **Test arrow** fires without changing turns.
   - **g −/+** visibly changes the arc.
   - **power −/+** changes the speed.
   - **Reset match** restores full health.
   - The FPS line shows the frame rate and frame cost.
10. **3D asset viewer:** every GLB loads. Player and rival clips play. Static props spin.
11. **How to play:** the screen scrolls, and the back button returns to the menu.

## Logs

```bash
adb logcat -s ReactNativeJS
```

The game logs `[GAME] battlefield ready …` once and, in dev builds, `[PERF] fps …` every 5 s.
On the Galaxy A21s with the dev bundle it showed about 50 FPS, about 3 ms game logic and about 8 ms render.

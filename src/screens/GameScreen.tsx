/**
 * The playable duel (landscape): 3D canvas + touch aiming + HUD + overlays + debug panel.
 * App.tsx locks the screen to landscape while this screen is shown; the layout also copes with
 * the brief moment before the rotation lands.
 * Touch: put a finger anywhere, pull BACK (away from the rival) and release. Pull length = power,
 * pull direction = angle (like a slingshot).
 */
import { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { AppState, BackHandler, LogBox, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions, type GestureResponderEvent } from 'react-native';
import { Canvas } from '@react-three/fiber/native';
import type { Battle, Snapshot } from '../game/Battle.ts';
import { BattleScene } from '../game/BattleScene.tsx';
import { CONFIG, DIFFICULTY, type Difficulty } from '../game/config.ts';
import { CHARACTERS, opponentOf, type CharacterId } from '../game/characters.ts';
import { C } from '../ui/theme.ts';

// three r18x warns that R3F's internal THREE.Clock is deprecated - harmless, keep the dev overlay clean
LogBox.ignoreLogs(['THREE.Clock']);

type Props = { difficulty: Difficulty; character: CharacterId; onExit: () => void };

export default function GameScreen({ difficulty, character, onExit }: Props) {
  const engineRef = useRef<Battle | null>(null);
  const [ready, setReady] = useState(false);
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [debugOpen, setDebugOpen] = useState(false);
  const [active, setActive] = useState(true);
  const [toast, setToast] = useState<{ text: string; id: number } | null>(null);
  const { width, height } = useWindowDimensions();
  const wide = width > height;                   // landscape layout (the normal case)
  const L = wide ? land : port;
  const rival = CHARACTERS[opponentOf(character)].name;
  const drag = useRef({ x: 0, y: 0, on: false });
  const readyAt = useRef(0);

  // HUD refresh ~10 Hz (the 3D loop runs on its own at full frame rate)
  useEffect(() => {
    const id = setInterval(() => {
      const e = engineRef.current;
      if (!e) return;
      const s = e.snapshot();
      setSnap(s);
      setToast((t) => (!t || t.id !== s.messageId ? { text: s.message, id: s.messageId } : t));
    }, 100);
    return () => clearInterval(id);
  }, []);

  // background -> pause and stop rendering; foreground -> keep the pause menu up
  useEffect(() => {
    const sub = AppState.addEventListener('change', (st) => {
      if (st === 'active') setActive(true);
      else {
        engineRef.current?.pause();
        setActive(false);
      }
    });
    return () => sub.remove();
  }, []);

  // Android back button: pause first, second press leaves
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      const e = engineRef.current;
      if (e && e.state !== 'PAUSED' && e.state !== 'PLAYER_WIN' && e.state !== 'PLAYER_LOSE') e.pause();
      else onExit();
      return true;
    });
    return () => sub.remove();
  }, [onExit]);

  const aimFrom = (ev: GestureResponderEvent) => {
    const e = engineRef.current;
    if (!e) return;
    const dx = ev.nativeEvent.pageX - drag.current.x;
    const dy = ev.nativeEvent.pageY - drag.current.y;
    const pull = Math.hypot(dx, dy);
    const power = pull / (CONFIG.dragForFullPower * Math.min(width, height));
    if (pull < 4) {
      e.updateAim(e.aimAngle, 0);
      return;
    }
    // slingshot: aim is opposite to the pull. Pulling left/down aims right/up.
    const angle = Math.atan2(dy, Math.max(-dx, 0.001));
    e.updateAim(angle, power);
  };

  const onGrant = (ev: GestureResponderEvent) => {
    const e = engineRef.current;
    if (!e || !e.beginAim()) return;
    drag.current = { x: ev.nativeEvent.pageX, y: ev.nativeEvent.pageY, on: true };
  };
  const onMove = (ev: GestureResponderEvent) => {
    if (drag.current.on) aimFrom(ev);
  };
  const onRelease = () => {
    if (!drag.current.on) return;
    drag.current.on = false;
    engineRef.current?.releaseAim();
  };
  const onTerminate = () => {
    drag.current.on = false;
    engineRef.current?.cancelAim();
  };

  const act = useCallback((fn: (e: Battle) => void) => () => {
    const e = engineRef.current;
    if (e) {
      fn(e);
      setSnap(e.snapshot());
    }
  }, []);

  const s = snap;
  const state = s?.state ?? 'READY';

  return (
    <View style={styles.root}>
      <Canvas style={StyleSheet.absoluteFill} frameloop={active ? 'always' : 'never'}
        camera={{ position: [-6, 3, 18], fov: 50, near: 0.3, far: 420 }}>
        <Suspense fallback={null}>
          <BattleScene difficulty={difficulty} character={character} engineRef={engineRef} onReady={() => { readyAt.current = Date.now(); setReady(true); }} />
        </Suspense>
      </Canvas>

      {/* full-screen touch layer for aiming (under the HUD buttons) */}
      <View style={StyleSheet.absoluteFill}
        onStartShouldSetResponder={(ev) => !!engineRef.current && engineRef.current.state === 'READY' &&
          Date.now() - readyAt.current > 500 && ev.nativeEvent.touches.length <= 1}
        onMoveShouldSetResponder={() => false}
        onResponderGrant={onGrant} onResponderMove={onMove} onResponderRelease={onRelease}
        onResponderTerminate={onTerminate} onResponderTerminationRequest={() => false} />

      {/* ---------------- HUD ---------------- */}
      <View style={[styles.top, L.top]} pointerEvents="box-none">
        <HealthBar label={`YOU · ${CHARACTERS[character].name}`} hp={s?.playerHp ?? CONFIG.maxHp} color={C.player} align="left" />
        <View style={styles.centerTop} pointerEvents="box-none">
          <Text style={styles.level}>LEVEL {s?.level ?? 1}</Text>
          <Text style={styles.diff}>{DIFFICULTY[s?.difficulty ?? difficulty].label}</Text>
        </View>
        <HealthBar label={`${rival} · RIVAL`} hp={s?.enemyHp ?? CONFIG.maxHp} color={C.enemy} align="right" />
      </View>
      <View style={[styles.topButtons, L.topButtons]} pointerEvents="box-none">
        <IconBtn label="II" onPress={act((e) => e.pause())} />
        <IconBtn label="DBG" onPress={() => setDebugOpen((o) => !o)} on={debugOpen} />
      </View>

      {toast && toast.text ? (
        <View style={[styles.toastWrap, L.toastWrap]} pointerEvents="none">
          <Text key={toast.id} style={[styles.toast, /HEADSHOT/.test(toast.text) && styles.toastBig]}>{toast.text}</Text>
        </View>
      ) : null}

      <View style={[styles.bottom, L.bottom]} pointerEvents="none">
        {state === 'AIMING' ? (
          <View style={styles.aimBox}>
            <Text style={styles.aimTxt}>Angle {Math.round(s?.angleDeg ?? 0)}°   ·   Power {Math.round((s?.power ?? 0) * 100)}%</Text>
            <View style={styles.powerTrack}>
              <View style={[styles.powerFill, { width: `${Math.round((s?.power ?? 0) * 100)}%`, backgroundColor: powerColor(s?.power ?? 0) }]} />
            </View>
          </View>
        ) : null}
        <Text style={styles.hint}>
          {!ready ? 'Loading battlefield…'
            : state === 'READY' ? 'Touch anywhere, pull BACK to aim, release to shoot'
              : state === 'AIMING' ? 'Release to shoot · slide back to the start to cancel'
                : state === 'SHOOTING' ? 'Arrow away!'
                  : state === 'ENEMY_TURN' ? 'Rival\'s turn - brace yourself!' : ''}
        </Text>
        <Text style={styles.weapon}>Weapon: Wooden Bow  ·  Arrows ∞</Text>
      </View>

      {debugOpen && s ? <DebugPanel s={s} act={act} style={L.debug} /> : null}

      {!ready ? (
        <View style={styles.loading}><Text style={styles.loadingTxt}>Loading battlefield…</Text></View>
      ) : null}

      {state === 'PAUSED' ? (
        <Overlay title="Paused">
          <MenuBtn label="Resume" primary onPress={act((e) => e.resume())} />
          <MenuBtn label="Restart match" onPress={act((e) => e.restart())} />
          <MenuBtn label="Main menu" onPress={onExit} />
        </Overlay>
      ) : null}
      {state === 'PLAYER_WIN' && (s?.stateAge ?? 0) > 1.6 ? (
        <Overlay title="Victory!" subtitle={`You beat ${rival} on level ${s?.level}.`}>
          <MenuBtn label="Next level" primary onPress={act((e) => e.nextLevel())} />
          <MenuBtn label="Replay level" onPress={act((e) => e.restart())} />
          <MenuBtn label="Main menu" onPress={onExit} />
        </Overlay>
      ) : null}
      {state === 'PLAYER_LOSE' && (s?.stateAge ?? 0) > 1.6 ? (
        <Overlay title="Defeated" subtitle={`${rival} was faster this time.`}>
          <MenuBtn label="Try again" primary onPress={act((e) => e.restart())} />
          <MenuBtn label="Main menu" onPress={onExit} />
        </Overlay>
      ) : null}
    </View>
  );
}

function powerColor(p: number): string {
  return p < 0.4 ? '#5ad16a' : p < 0.8 ? '#f2c230' : '#f0603a';
}

function HealthBar({ label, hp, color, align }: { label: string; hp: number; color: string; align: 'left' | 'right' }) {
  const pct = Math.max(0, Math.min(1, hp / CONFIG.maxHp));
  return (
    <View style={[styles.hpBox, align === 'right' && { alignItems: 'flex-end' }]}>
      <Text style={styles.hpLabel}>{label}  {hp}</Text>
      <View style={styles.hpTrack}>
        <View style={[styles.hpFill, { width: `${pct * 100}%`, backgroundColor: color }, align === 'right' && { alignSelf: 'flex-end' }]} />
      </View>
    </View>
  );
}

function IconBtn({ label, onPress, on }: { label: string; onPress: () => void; on?: boolean }) {
  return (
    <Pressable onPress={onPress} hitSlop={8} style={[styles.iconBtn, on && { backgroundColor: C.accent }]}>
      <Text style={styles.iconTxt}>{label}</Text>
    </Pressable>
  );
}

function Overlay({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <View style={styles.overlay}>
      <View style={styles.card}>
        <Text style={styles.cardTitle}>{title}</Text>
        {subtitle ? <Text style={styles.cardSub}>{subtitle}</Text> : null}
        <View style={{ gap: 10, marginTop: 14, alignSelf: 'stretch' }}>{children}</View>
      </View>
    </View>
  );
}

function MenuBtn({ label, onPress, primary }: { label: string; onPress: () => void; primary?: boolean }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.menuBtn, primary && styles.menuBtnPrimary, pressed && { opacity: 0.75 }]}>
      <Text style={[styles.menuTxt, primary && { color: '#fff' }]}>{label}</Text>
    </Pressable>
  );
}

function DebugPanel({ s, act, style }: { s: Snapshot; act: (fn: (e: Battle) => void) => () => void; style: object }) {
  const d = s.debug;
  const rows: [string, string][] = [
    ['state', s.pausedFrom ? `PAUSED (from ${s.pausedFrom})` : s.state],
    ['angle', `${s.angleDeg.toFixed(1)}°`],
    ['power', `${Math.round(s.power * 100)}%  (${s.speed.toFixed(1)} m/s)`],
    ['velocity', `${d.vx.toFixed(2)}, ${d.vy.toFixed(2)} m/s`],
    ['position', `${d.x.toFixed(2)}, ${d.y.toFixed(2)} m`],
    ['gravity', `${d.gravity.toFixed(2)} m/s²`],
    ['power scale', `×${d.powerScale.toFixed(2)}`],
    ['collision', d.collision],
    ['HP', `you ${s.playerHp}  ·  rival ${s.enemyHp}`],
    ['AI error σ', `${d.aiError.toFixed(2)}°`],
    ['arrows', `${d.flying} flying · ${d.arrowsInPool} free`],
    ['FPS', `${d.fps}   (logic ${d.logicMs.toFixed(1)} ms · render ${d.renderMs.toFixed(1)} ms · ${d.drawCalls} calls · ${Math.round(d.triangles / 1000)}k tris)`],
  ];
  return (
    <ScrollView style={[styles.debug, style]} contentContainerStyle={{ padding: 10 }}>
      {rows.map(([k, v]) => (
        <Text key={k} style={styles.debugTxt}><Text style={styles.debugKey}>{k}: </Text>{v}</Text>
      ))}
      <View style={styles.debugBtns}>
        <DBtn label="Reset match" onPress={act((e) => e.restart())} />
        <DBtn label="Test arrow" onPress={act((e) => e.spawnTestArrow())} />
        <DBtn label={`Trajectory ${d.showTrajectory ? 'ON' : 'OFF'}`} onPress={act((e) => { e.showTrajectory = !e.showTrajectory; })} />
        <DBtn label={`Full path ${d.fullTrajectory ? 'ON' : 'OFF'}`} onPress={act((e) => { e.fullTrajectory = !e.fullTrajectory; })} />
        <DBtn label={`Hitboxes ${d.showCollision ? 'ON' : 'OFF'}`} onPress={act((e) => e.setShowCollision(!e.showCollision))} />
        <DBtn label="g −" onPress={act((e) => e.setGravity(e.gravity - 1))} />
        <DBtn label="g +" onPress={act((e) => e.setGravity(e.gravity + 1))} />
        <DBtn label="g 9.81" onPress={act((e) => e.setGravity(CONFIG.gravity))} />
        <DBtn label="power −" onPress={act((e) => e.setPowerScale(e.powerScale - 0.1))} />
        <DBtn label="power +" onPress={act((e) => e.setPowerScale(e.powerScale + 0.1))} />
      </View>
    </ScrollView>
  );
}

function DBtn({ label, onPress }: { label: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} hitSlop={4} style={({ pressed }) => [styles.dBtn, pressed && { opacity: 0.6 }]}>
      <Text style={styles.dBtnTxt}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#cfe8f6' },
  top: { position: 'absolute', flexDirection: 'row', alignItems: 'flex-start' },
  centerTop: { alignItems: 'center', paddingHorizontal: 8, minWidth: 84 },
  level: { color: '#fff', fontWeight: '900', fontSize: 15, textShadowColor: '#0007', textShadowRadius: 4 },
  diff: { color: '#fff', fontSize: 11, fontWeight: '700', textShadowColor: '#0007', textShadowRadius: 4 },
  hpBox: { flex: 1, maxWidth: 280 },
  hpLabel: { color: '#fff', fontWeight: '800', fontSize: 12, marginBottom: 3, textShadowColor: '#0008', textShadowRadius: 4 },
  hpTrack: { height: 12, borderRadius: 6, backgroundColor: '#0005', overflow: 'hidden', borderWidth: 1.5, borderColor: '#fff', alignSelf: 'stretch' },
  hpFill: { height: '100%', borderRadius: 5 },
  topButtons: { position: 'absolute', gap: 8, alignItems: 'flex-end' },
  iconBtn: { minWidth: 44, height: 36, paddingHorizontal: 8, borderRadius: 10, backgroundColor: '#0006', alignItems: 'center', justifyContent: 'center' },
  iconTxt: { color: '#fff', fontWeight: '900', fontSize: 13 },
  toastWrap: { position: 'absolute', left: 0, right: 0, alignItems: 'center' },
  toast: { color: '#fff', fontSize: 20, fontWeight: '900', textShadowColor: '#000a', textShadowRadius: 6, paddingHorizontal: 12 },
  toastBig: { fontSize: 30, color: '#ffe14d' },
  bottom: { position: 'absolute', alignItems: 'center', gap: 6 },
  aimBox: { alignSelf: 'stretch', maxWidth: 460, width: '100%', backgroundColor: '#0006', borderRadius: 12, padding: 10, gap: 6 },
  aimTxt: { color: '#fff', fontWeight: '800', textAlign: 'center' },
  powerTrack: { height: 14, borderRadius: 7, backgroundColor: '#fff3', overflow: 'hidden' },
  powerFill: { height: '100%' },
  hint: { color: '#fff', fontWeight: '700', fontSize: 14, textAlign: 'center', textShadowColor: '#000a', textShadowRadius: 5 },
  weapon: { color: '#ffffffd0', fontSize: 11, fontWeight: '600', textShadowColor: '#0009', textShadowRadius: 4 },
  loading: { ...StyleSheet.absoluteFill, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' },
  loadingTxt: { color: C.text, fontSize: 18, fontWeight: '800' },
  overlay: { ...StyleSheet.absoluteFill, backgroundColor: '#0008', alignItems: 'center', justifyContent: 'center', padding: 16 },
  card: { backgroundColor: '#fffdf6', borderRadius: 20, padding: 18, alignItems: 'center', alignSelf: 'stretch', maxWidth: 420,
    marginHorizontal: 'auto' },
  cardTitle: { fontSize: 28, fontWeight: '900', color: C.text },
  cardSub: { fontSize: 14, color: C.muted, marginTop: 6, textAlign: 'center' },
  menuBtn: { paddingVertical: 11, borderRadius: 12, backgroundColor: '#e9e4d6', alignItems: 'center' },
  menuBtnPrimary: { backgroundColor: C.accent },
  menuTxt: { fontSize: 16, fontWeight: '800', color: C.text },
  debug: { position: 'absolute', backgroundColor: '#000000c0', borderRadius: 10 },
  debugTxt: { color: '#e8f6ff', fontSize: 11, fontFamily: 'monospace' },
  debugKey: { color: '#7fd3ff', fontWeight: '700' },
  debugBtns: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 },
  dBtn: { backgroundColor: '#ffffff26', borderRadius: 7, paddingHorizontal: 9, paddingVertical: 7 },
  dBtnTxt: { color: '#fff', fontSize: 11, fontWeight: '700' },
});

// landscape (the normal case): side margins clear the camera cutout, HUD hugs the top edge
const land = StyleSheet.create({
  top: { top: 10, left: 44, right: 150 },
  topButtons: { top: 10, right: 44, flexDirection: 'row' },
  toastWrap: { top: 62 },
  bottom: { bottom: 10, left: 44, right: 44 },
  debug: { top: 56, left: 44, width: 400, bottom: 10 },
});
// portrait fallback (only visible for a moment while the screen rotates)
const port = StyleSheet.create({
  top: { top: 44, left: 12, right: 12 },
  topButtons: { top: 84, right: 12 },
  toastWrap: { top: 130 },
  bottom: { bottom: 26, left: 16, right: 16 },
  debug: { top: 170, left: 10, right: 10, maxHeight: 420 },
});

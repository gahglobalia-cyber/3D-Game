/**
 * 3D asset viewer: inspect every GLB the game uses (characters with all their skeletal clips,
 * weapons, environment, effects) plus each character's 2D sprite sheets in all 6 views.
 */
import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { BackHandler, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Canvas, useFrame, useThree } from '@react-three/fiber/native';
import { useGLTF } from '@react-three/drei/native';
import * as THREE from 'three';
import type { GLTF } from 'three-stdlib';
import { GAME_ASSETS, type GameAssetKey } from '../game/assets.ts';
import { ARCHER_CLIPS, ONE_SHOT } from '../game/ArcherRig.ts';
import { CHARACTER_SPRITES, SPRITE_VIEWS, type SpriteSet, type SpriteView } from '../game/characterSprites.ts';
import { CHARACTER_IDS, type CharacterId } from '../game/characters.ts';
import { C } from '../ui/theme.ts';

const ITEMS: { key: GameAssetKey; label: string; path: string }[] = [
  { key: 'chai_commander', label: 'Chai Commander', path: 'characters/chai_commander.glb' },
  { key: 'captain_curly', label: 'Captain Curly', path: 'characters/captain_curly.glb' },
  { key: 'bow', label: 'Bow', path: 'weapons/wooden_bow.glb' },
  { key: 'arrow', label: 'Arrow', path: 'weapons/arrow.glb' },
  { key: 'quiver', label: 'Quiver', path: 'weapons/quiver.glb' },
  { key: 'trees', label: 'Trees', path: 'environment/trees.glb' },
  { key: 'bushes', label: 'Bushes', path: 'environment/bushes.glb' },
  { key: 'rocks', label: 'Rocks', path: 'environment/rocks.glb' },
  { key: 'mountains', label: 'Mountains', path: 'environment/mountains.glb' },
  { key: 'ground', label: 'Ground', path: 'environment/ground.glb' },
  { key: 'spark', label: 'Spark FX', path: 'effects/impact_effect.glb' },
];
const CLIP_ORDER: readonly string[] = ARCHER_CLIPS;
const VIEW_LABEL: Record<SpriteView, string> = {
  front: 'Front', front_right: '3/4 R', right: 'Right', back: 'Back', left: 'Left', front_left: '3/4 L',
};

type Info = { tris: number; meshes: number; bones: number; clips: string[] };

function Model({ item, clip, onInfo }: { item: GameAssetKey; clip: string; onInfo: (i: Info) => void }) {
  const gltf = useGLTF(GAME_ASSETS[item] as unknown as string) as GLTF;
  const turntable = useRef<THREE.Group>(null);
  const getThree = useThree((s) => s.get);
  const mixer = useMemo(() => new THREE.AnimationMixer(gltf.scene), [gltf]);

  useEffect(() => {
    gltf.scene.position.set(0, 0, 0);
    gltf.scene.rotation.set(0, 0, 0);
    gltf.scene.scale.set(1, 1, 1);
    let tris = 0, meshes = 0;
    const bones = new Set<string>();
    gltf.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh) {
        meshes++;
        m.frustumCulled = false;
        tris += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3;
        if ((m as THREE.SkinnedMesh).isSkinnedMesh) (m as THREE.SkinnedMesh).skeleton.bones.forEach((b) => bones.add(b.name));
      }
    });
    onInfo({ tris: Math.round(tris), meshes, bones: bones.size, clips: gltf.animations.map((a) => a.name) });
    // frame the model
    const camera = getThree().camera as THREE.PerspectiveCamera;
    gltf.scene.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const size = box.getSize(new THREE.Vector3());
    const centre = box.getCenter(new THREE.Vector3());
    const r = Math.max(size.x, size.y, size.z) * 0.5 || 1;
    const d = r / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * 1.15;
    camera.near = Math.max(0.01, d / 100);
    camera.far = d * 20;
    camera.position.set(centre.x + d * 0.55, centre.y + d * 0.35, centre.z + d * 0.85);
    camera.lookAt(centre);
    camera.updateProjectionMatrix();
    return () => {
      mixer.stopAllAction();
    };
  }, [gltf, getThree, mixer, onInfo]);

  useEffect(() => {
    const c = gltf.animations.find((a) => a.name === clip);
    mixer.stopAllAction();
    if (!c) return;
    const a = mixer.clipAction(c);
    a.reset();
    if (ONE_SHOT.has(clip)) {
      a.setLoop(THREE.LoopOnce, 1);
      a.clampWhenFinished = true;
    } else a.setLoop(THREE.LoopRepeat, Infinity);
    a.play();
  }, [clip, gltf, mixer]);

  useFrame((_, dt) => {
    mixer.update(dt);
    if (turntable.current && gltf.animations.length === 0) turntable.current.rotation.y += dt * 0.4;
  });

  return (
    <group ref={turntable}>
      <primitive object={gltf.scene} dispose={null} />
    </group>
  );
}

function SpritePlayer({ set, action, view }: { set: SpriteSet; action: string; view: SpriteView }) {
  const meta = set.animations[action];
  const sheet = set.sheets[view]?.[action];
  const [frame, setFrame] = useState(0);
  useEffect(() => {
    if (!meta) return;
    const n = meta.frames;
    const id = setInterval(() => setFrame((f) => (meta.loop ? (f + 1) % n : Math.min(f + 1, n - 1))), 1000 / meta.fps);
    return () => clearInterval(id);
  }, [meta]);
  if (!meta || !sheet) return <Text style={styles.small}>no sprite sheet for “{action}”</Text>;
  const cell = 132;
  const col = frame % meta.cols, row = Math.floor(frame / meta.cols);
  return (
    <View style={{ width: cell, height: cell, overflow: 'hidden' }}>
      <Image source={sheet}
        style={{ width: cell * meta.cols, height: cell * meta.rows, transform: [{ translateX: -col * cell }, { translateY: -row * cell }] }} />
    </View>
  );
}

export default function AssetViewerScreen({ onBack }: { onBack: () => void }) {
  const [item, setItem] = useState<GameAssetKey>('chai_commander');
  const [clip, setClip] = useState('idle');
  const [info, setInfo] = useState<Info | null>(null);
  const [view, setView] = useState<SpriteView>('right');
  const current = ITEMS.find((i) => i.key === item)!;
  const clips = useMemo(() => (info?.clips ?? []).slice().sort((a, b) => CLIP_ORDER.indexOf(a) - CLIP_ORDER.indexOf(b)), [info]);

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      onBack();
      return true;
    });
    return () => sub.remove();
  }, [onBack]);

  return (
    <View style={styles.root}>
      <View style={styles.header}>
        <Pressable onPress={onBack} hitSlop={10}><Text style={styles.back}>‹ Back</Text></Pressable>
        <Text style={styles.title}>3D asset viewer</Text>
        <View style={{ width: 50 }} />
      </View>
      <ScrollView horizontal style={styles.bar} contentContainerStyle={styles.barIn} showsHorizontalScrollIndicator={false}>
        {ITEMS.map((i) => (
          <Pressable key={i.key} onPress={() => { setInfo(null); setItem(i.key); setClip('idle'); }}
            style={[styles.chip, i.key === item && styles.chipOn]}>
            <Text style={[styles.chipTxt, i.key === item && { color: '#fff' }]}>{i.label}</Text>
          </Pressable>
        ))}
      </ScrollView>
      <View style={styles.canvas}>
        <Canvas camera={{ position: [2.6, 1.5, 3.4], fov: 35 }}>
          <color attach="background" args={['#dfe7ee']} />
          <hemisphereLight args={['#eef6ff', '#6d7f52', 1.2]} />
          <directionalLight position={[3, 6, 4]} intensity={2.2} />
          <Suspense fallback={null}>
            <Model key={item} item={item} clip={clip} onInfo={setInfo} />
          </Suspense>
        </Canvas>
        {!info ? <Text style={styles.loading}>loading…</Text> : null}
      </View>
      <Text style={styles.status}>
        assets/3d/{current.path}{info ? `  ·  ${info.tris} tris · ${info.meshes} mesh${info.meshes > 1 ? 'es' : ''}${info.bones ? ` · ${info.bones} bones` : ''}${info.clips.length ? ` · ${info.clips.length} clips` : ''}` : ''}
      </Text>
      {clips.length ? (
        <ScrollView horizontal style={styles.bar} contentContainerStyle={styles.barIn} showsHorizontalScrollIndicator={false}>
          {clips.map((n) => (
            <Pressable key={n} onPress={() => setClip(n)} style={[styles.chip, n === clip && styles.chipOn]}>
              <Text style={[styles.chipTxt, n === clip && { color: '#fff' }]}>{n}</Text>
            </Pressable>
          ))}
        </ScrollView>
      ) : <Text style={styles.small}>Static mesh (turntable).</Text>}
      {(CHARACTER_IDS as readonly string[]).includes(item) ? (
        <>
          <View style={styles.spriteRow}>
            <SpritePlayer key={`${item}-${clip}-${view}`} set={CHARACTER_SPRITES[item as CharacterId]} action={clip} view={view} />
            <Text style={styles.small}>2D sprite sheet{'\n'}rendered from the same rig{'\n'}clip: {clip} · {VIEW_LABEL[view]}</Text>
          </View>
          <View style={styles.viewRow}>
            {SPRITE_VIEWS.map((v) => (
              <Pressable key={v} onPress={() => setView(v)} style={[styles.chipSm, v === view && styles.chipOn]}>
                <Text style={[styles.chipTxtSm, v === view && { color: '#fff' }]}>{VIEW_LABEL[v]}</Text>
              </Pressable>
            ))}
          </View>
        </>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.bg },
  header: { paddingTop: 50, paddingHorizontal: 16, paddingBottom: 6, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  back: { fontSize: 16, fontWeight: '800', color: C.accent },
  title: { fontSize: 20, fontWeight: '900', color: C.text },
  bar: { maxHeight: 48, flexGrow: 0 },
  barIn: { gap: 6, paddingHorizontal: 12, alignItems: 'center' },
  chip: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 9, backgroundColor: '#e6dfcd' },
  chipOn: { backgroundColor: C.accent },
  chipTxt: { fontSize: 13, fontWeight: '700', color: C.text },
  canvas: { height: 320, marginTop: 6 },
  loading: { position: 'absolute', alignSelf: 'center', top: 140, color: C.muted, fontWeight: '700' },
  status: { fontSize: 11, color: C.text, textAlign: 'center', marginVertical: 6, paddingHorizontal: 10 },
  small: { fontSize: 12, color: C.muted, textAlign: 'center', marginTop: 4 },
  spriteRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 14, marginTop: 6 },
  viewRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 6, marginTop: 6, paddingHorizontal: 10 },
  chipSm: { paddingHorizontal: 9, paddingVertical: 6, borderRadius: 8, backgroundColor: '#e6dfcd' },
  chipTxtSm: { fontSize: 12, fontWeight: '700', color: C.text },
});

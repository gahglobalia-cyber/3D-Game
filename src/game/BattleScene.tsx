/** Inside <Canvas>: loads all battle GLBs in parallel, builds the Battle engine and ticks it every frame. */
import { useEffect, useRef, type MutableRefObject } from 'react';
import { useFrame, useThree } from '@react-three/fiber/native';
import { useGLTF } from '@react-three/drei/native';
import * as THREE from 'three';
import type { GLTF } from 'three-stdlib';
import { BATTLE_KEYS, assetUrl } from './assets.ts';
import { Battle } from './Battle.ts';
import type { Difficulty } from './config.ts';
import { opponentOf, type CharacterId } from './characters.ts';

type Props = {
  difficulty: Difficulty;
  character: CharacterId;      // the player's archer; the opponent is the other one
  engineRef: MutableRefObject<Battle | null>;
  onReady: () => void;
};

export function BattleScene({ difficulty, character, engineRef, onReady }: Props) {
  const gltfs = useGLTF(BATTLE_KEYS.map(assetUrl)) as unknown as GLTF[];
  const scene = useThree((s) => s.scene);
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const gl = useThree((s) => s.gl);
  const logT = useRef(0);

  useEffect(() => {
    const byKey = Object.fromEntries(BATTLE_KEYS.map((k, i) => [k, gltfs[i]])) as Record<string, GLTF>;
    const battle = new Battle(scene, camera, {
      player: byKey[character], enemy: byKey[opponentOf(character)], arrow: byKey.arrow, quiver: byKey.quiver, spark: byKey.spark,
      environment: [byKey.ground, byKey.trees, byKey.bushes, byKey.rocks, byKey.mountains],
    }, difficulty);
    engineRef.current = battle;
    battle.warmup(gl);
    console.log('[GAME] battlefield ready', JSON.stringify({ player: character, opponent: opponentOf(character), clips: byKey[character].animations.length }));
    onReady();
    return () => {
      engineRef.current = null;
      battle.dispose();
    };
    // the battle is built once per mount (character is fixed per match); difficulty changes go through battle.setDifficulty
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gltfs, scene, camera, gl]);

  // priority 1 = we render ourselves, so the debug panel can show game-logic vs render time
  useFrame((state, dt) => {
    const e = engineRef.current;
    const t0 = performance.now();
    e?.update(dt);
    const t1 = performance.now();
    state.gl.render(state.scene, state.camera);
    e?.reportFrameTimes(t1 - t0, performance.now() - t1, state.gl.info.render.calls, state.gl.info.render.triangles);
    if (__DEV__ && e && (logT.current += dt) > 5) {
      logT.current = 0;
      const d = e.snapshot().debug;
      console.log(`[PERF] fps ${d.fps} logic ${d.logicMs.toFixed(1)}ms render ${d.renderMs.toFixed(1)}ms calls ${d.drawCalls} tris ${d.triangles} state ${e.state}`);
    }
  }, 1);
  return null;
}

/**
 * Every 3D asset the game uses. All files are produced locally by
 *   blender/scripts/archer/build_game_assets.py   (run: ./build_characters.sh game)
 * and bundled by Metro (metro.config.js adds the .glb extension).
 */
/* eslint-disable @typescript-eslint/no-require-imports -- Metro bundles binary assets via require() */
export const GAME_ASSETS = {
  chai_commander: require('../../assets/3d/characters/chai_commander.glb'),
  captain_curly: require('../../assets/3d/characters/captain_curly.glb'),
  bow: require('../../assets/3d/weapons/wooden_bow.glb'),
  arrow: require('../../assets/3d/weapons/arrow.glb'),
  quiver: require('../../assets/3d/weapons/quiver.glb'),
  ground: require('../../assets/3d/environment/ground.glb'),
  trees: require('../../assets/3d/environment/trees.glb'),
  bushes: require('../../assets/3d/environment/bushes.glb'),
  rocks: require('../../assets/3d/environment/rocks.glb'),
  mountains: require('../../assets/3d/environment/mountains.glb'),
  spark: require('../../assets/3d/effects/impact_effect.glb'),
} as const;

export type GameAssetKey = keyof typeof GAME_ASSETS;

/** Ordered list for the battlefield loader (one parallel load). */
export const BATTLE_KEYS: GameAssetKey[] = [
  'chai_commander', 'captain_curly', 'arrow', 'quiver', 'spark', 'ground', 'trees', 'bushes', 'rocks', 'mountains',
];

/** drei/native resolves Metro asset ids at runtime; the type says string. */
export const assetUrl = (k: GameAssetKey): string => GAME_ASSETS[k] as unknown as string;

// Metro config for the archer viewer.
const path = require('path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

// Bundle 3D model files as assets.
config.resolver.assetExts.push('glb', 'gltf', 'fbx');

// three >= 0.18x: its CommonJS entry (build/three.cjs) calls Node's process.emitWarning(),
// which does not exist in React Native -> "TypeError: undefined is not a function" at startup
// and a blank screen. @react-three/fiber/native require()s "three", so it hits that file.
// Always resolve "three" to the ES module build instead (also keeps a single three instance).
const THREE_ESM = path.join(__dirname, 'node_modules/three/build/three.module.js');
const defaultResolve = config.resolver.resolveRequest;
config.resolver.resolveRequest = (context, moduleName, platform) => {
  if (moduleName === 'three') {
    return { type: 'sourceFile', filePath: THREE_ESM };
  }
  return (defaultResolve ?? context.resolveRequest)(context, moduleName, platform);
};

module.exports = config;

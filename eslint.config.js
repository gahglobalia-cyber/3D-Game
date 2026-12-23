// https://docs.expo.dev/guides/using-eslint/
const { defineConfig } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');

module.exports = defineConfig([
  expoConfig,
  {
    ignores: ['dist/*', 'android/*', 'ios/*'],
  },
  {
    // react-three-fiber JSX elements (<mesh>, <primitive object=…>) use three.js props
    rules: { 'react/no-unknown-property': 'off' },
  },
]);

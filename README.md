# Chai Commander: 3D archery duel (React Native + Expo + three.js)

A turn-based 3D archery duel. Pull back to aim, read the arc, and outshoot the rival. Pick Chai Commander or Captain Curly (two smooth-styled 3D archers, 22 animations each); the duel is played in landscape.
Every 3D asset is generated locally with Blender (see `../blender/scripts/archer`).

| Doc | What |
|---|---|
| [docs/GAME_DESIGN.md](docs/GAME_DESIGN.md) | Game introduction, rules, damage, AI, physics, animation, screens, debug panel, code map |
| [docs/ASSET_PIPELINE.md](docs/ASSET_PIPELINE.md) | Where the assets are made, how to change them, rebuild them and use them in code |
| [docs/ANDROID_TESTING.md](docs/ANDROID_TESTING.md) | Running on a phone + full test checklist |
| [docs/APP_GUIDE_GUJARATI.md](docs/APP_GUIDE_GUJARATI.md) | આખી એપની સમજૂતી ગુજરાતીમાં (all of the above, in Gujarati) |

```bash
nvm use 22
npm install
npx expo start --dev-client     # app on the phone (dev build already installed)
npm test                        # 24 tests (physics, AI, headless match on the real GLBs)
npm run typecheck
npm run lint
```

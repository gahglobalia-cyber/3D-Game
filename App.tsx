/**
 * Chai Commander - app shell.
 * Four screens switched with plain state (no navigation library):
 *   home -> game | how-to | assets
 * The duel is played in LANDSCAPE; every other screen is portrait (expo-screen-orientation).
 */
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import * as ScreenOrientation from 'expo-screen-orientation';
import type { Difficulty } from './src/game/config.ts';
import type { CharacterId } from './src/game/characters.ts';
import HomeScreen from './src/screens/HomeScreen.tsx';
import GameScreen from './src/screens/GameScreen.tsx';
import HowToPlayScreen from './src/screens/HowToPlayScreen.tsx';
import AssetViewerScreen from './src/screens/AssetViewerScreen.tsx';

type Screen = 'home' | 'game' | 'howto' | 'assets';

export default function App() {
  const [screen, setScreen] = useState<Screen>('home');
  const [difficulty, setDifficulty] = useState<Difficulty>('normal');
  const [character, setCharacter] = useState<CharacterId>('chai_commander');
  const home = useCallback(() => setScreen('home'), []);

  useEffect(() => {
    const lock = screen === 'game' ? ScreenOrientation.OrientationLock.LANDSCAPE : ScreenOrientation.OrientationLock.PORTRAIT_UP;
    ScreenOrientation.lockAsync(lock).catch((e) => console.warn('[APP] orientation lock failed', e));
  }, [screen]);

  return (
    <View style={styles.root}>
      <StatusBar style={screen === 'game' ? 'light' : 'dark'} hidden={screen === 'game'} />
      {screen === 'home' && (
        <HomeScreen difficulty={difficulty} onDifficulty={setDifficulty} character={character} onCharacter={setCharacter}
          onPlay={() => setScreen('game')} onHowTo={() => setScreen('howto')} onAssets={() => setScreen('assets')} />
      )}
      {screen === 'game' && <GameScreen difficulty={difficulty} character={character} onExit={home} />}
      {screen === 'howto' && <HowToPlayScreen onBack={home} />}
      {screen === 'assets' && <AssetViewerScreen onBack={home} />}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
});

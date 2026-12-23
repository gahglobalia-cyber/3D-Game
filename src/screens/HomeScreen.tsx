/** Title screen: game introduction, archer + difficulty choice, entry to the other screens. */
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { DIFFICULTIES, DIFFICULTY, type Difficulty } from '../game/config.ts';
import { CHARACTER_IDS, CHARACTERS, opponentOf, type CharacterId } from '../game/characters.ts';
import { CHARACTER_SPRITES } from '../game/characterSprites.ts';
import { C } from '../ui/theme.ts';

const HERO = require('../../assets/ui/home_hero.jpg');

const BLURB: Record<Difficulty, string> = {
  easy: 'Rival aims loosely and never goes for the head.',
  normal: 'Rival corrects after every miss. Sometimes tries a headshot.',
  hard: 'Sharp shooter. Learns fast and loves headshots.',
};

type Props = {
  difficulty: Difficulty;
  onDifficulty: (d: Difficulty) => void;
  character: CharacterId;
  onCharacter: (c: CharacterId) => void;
  onPlay: () => void;
  onHowTo: () => void;
  onAssets: () => void;
};

export default function HomeScreen({ difficulty, onDifficulty, character, onCharacter, onPlay, onHowTo, onAssets }: Props) {
  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      <View style={styles.heroWrap}>
        <Image source={HERO} style={styles.hero} resizeMode="cover" />
        <View style={styles.heroShade} />
        <View style={styles.titleBox}>
          <Text style={styles.kicker}>A TURN-BASED 3D ARCHERY DUEL</Text>
          <Text style={styles.title}>Chai Commander</Text>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.h2}>The duel</Text>
        <Text style={styles.p}>
          Two archers face each other across a meadow, eighteen metres apart: Chai Commander in his
          saffron waistcoat and Captain Curly in his white polo. Pick your archer; the other one is
          your rival. Take turns firing arrows across the valley: pull back to set the angle and power,
          read the arc, and let go. Gravity bends every shot, so each miss teaches you something.
          (Miss, and the rival laughs at you.) The duel is played in landscape.
        </Text>
        <View style={styles.zoneRow}>
          <Zone label="Head" dmg="100" color="#d63c4a" />
          <Zone label="Body" dmg="50" color="#e0a526" />
          <Zone label="Arm / Leg" dmg="25" color="#2fb7c4" />
        </View>
        <Text style={styles.small}>Each archer has 100 HP. One clean headshot ends the round.</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.h2}>Choose your archer</Text>
        <View style={styles.pickRow}>
          {CHARACTER_IDS.map((id) => {
            const on = id === character;
            return (
              <Pressable key={id} onPress={() => onCharacter(id)}
                style={[styles.pick, on && { borderColor: CHARACTERS[id].color, backgroundColor: '#fff' }]}>
                <Image source={CHARACTER_SPRITES[id].portrait} style={styles.portrait} resizeMode="contain" />
                <Text style={[styles.pickName, on && { color: CHARACTERS[id].color }]}>{CHARACTERS[id].name}</Text>
                <Text style={styles.pickTag}>{CHARACTERS[id].tagline}</Text>
                <Text style={[styles.pickBadge, on && { backgroundColor: CHARACTERS[id].color, color: '#fff' }]}>
                  {on ? 'YOU' : 'RIVAL'}
                </Text>
              </Pressable>
            );
          })}
        </View>
        <Text style={styles.small}>You play {CHARACTERS[character].name}. Your rival is {CHARACTERS[opponentOf(character)].name}.</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.h2}>Difficulty</Text>
        <View style={styles.diffRow}>
          {DIFFICULTIES.map((d) => (
            <Pressable key={d} onPress={() => onDifficulty(d)}
              style={[styles.diffBtn, d === difficulty && styles.diffOn]}>
              <Text style={[styles.diffTxt, d === difficulty && { color: '#fff' }]}>{DIFFICULTY[d].label}</Text>
            </Pressable>
          ))}
        </View>
        <Text style={styles.small}>{BLURB[difficulty]}</Text>
      </View>

      <Pressable onPress={onPlay} style={({ pressed }) => [styles.play, pressed && { transform: [{ scale: 0.98 }] }]}>
        <Text style={styles.playTxt}>PLAY</Text>
      </Pressable>
      <View style={styles.row}>
        <Pressable onPress={onHowTo} style={styles.secondary}><Text style={styles.secTxt}>How to play</Text></Pressable>
        <Pressable onPress={onAssets} style={styles.secondary}><Text style={styles.secTxt}>3D asset viewer</Text></Pressable>
      </View>
      <Text style={styles.footer}>
        Every character, bow, arrow, tree and rock was modelled and animated with a local Blender script
        (blender/scripts/archer). No downloaded art.
      </Text>
    </ScrollView>
  );
}

function Zone({ label, dmg, color }: { label: string; dmg: string; color: string }) {
  return (
    <View style={[styles.zone, { borderColor: color }]}>
      <Text style={[styles.zoneDmg, { color }]}>{dmg}</Text>
      <Text style={styles.zoneLbl}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.bg },
  content: { paddingBottom: 90 },
  heroWrap: { height: 330, overflow: 'hidden' },
  hero: { width: '100%', height: '100%' },
  heroShade: { ...StyleSheet.absoluteFill, backgroundColor: '#00000022' },
  titleBox: { position: 'absolute', left: 20, right: 20, top: 58 },
  kicker: { color: '#fff', fontWeight: '800', letterSpacing: 2, fontSize: 12, textShadowColor: '#0009', textShadowRadius: 5 },
  title: { color: '#fff', fontSize: 38, fontWeight: '900', textShadowColor: '#000a', textShadowRadius: 8 },
  card: { backgroundColor: C.card, marginHorizontal: 16, marginTop: 14, borderRadius: 16, padding: 16, borderWidth: 1, borderColor: C.line },
  h2: { fontSize: 18, fontWeight: '900', color: C.text, marginBottom: 6 },
  p: { fontSize: 14, lineHeight: 20, color: C.text },
  small: { fontSize: 12, color: C.muted, marginTop: 8 },
  zoneRow: { flexDirection: 'row', gap: 8, marginTop: 12 },
  zone: { flex: 1, borderWidth: 2, borderRadius: 12, paddingVertical: 8, alignItems: 'center' },
  zoneDmg: { fontSize: 20, fontWeight: '900' },
  zoneLbl: { fontSize: 12, color: C.text, fontWeight: '700' },
  pickRow: { flexDirection: 'row', gap: 10 },
  pick: { flex: 1, borderWidth: 2, borderColor: C.line, borderRadius: 14, padding: 8, alignItems: 'center', backgroundColor: '#f3eee0' },
  portrait: { width: 120, height: 120 },
  pickName: { fontSize: 15, fontWeight: '900', color: C.text, marginTop: 2 },
  pickTag: { fontSize: 11, color: C.muted, textAlign: 'center', marginTop: 2, minHeight: 28 },
  pickBadge: { marginTop: 6, fontSize: 11, fontWeight: '900', letterSpacing: 1, color: C.muted, backgroundColor: '#e6dfcd',
    paddingHorizontal: 10, paddingVertical: 3, borderRadius: 8, overflow: 'hidden' },
  diffRow: { flexDirection: 'row', gap: 8 },
  diffBtn: { flex: 1, paddingVertical: 11, borderRadius: 10, backgroundColor: '#ece6d6', alignItems: 'center' },
  diffOn: { backgroundColor: C.accent },
  diffTxt: { fontWeight: '800', color: C.text },
  play: { marginHorizontal: 16, marginTop: 18, backgroundColor: C.accent, borderRadius: 16, paddingVertical: 18, alignItems: 'center',
    borderBottomWidth: 4, borderBottomColor: C.accentDark },
  playTxt: { color: '#fff', fontSize: 22, fontWeight: '900', letterSpacing: 3 },
  row: { flexDirection: 'row', gap: 10, marginHorizontal: 16, marginTop: 10 },
  secondary: { flex: 1, backgroundColor: C.card, borderRadius: 12, paddingVertical: 13, alignItems: 'center', borderWidth: 1, borderColor: C.line },
  secTxt: { fontWeight: '800', color: C.text },
  footer: { fontSize: 11, color: C.muted, textAlign: 'center', marginHorizontal: 24, marginTop: 18 },
});

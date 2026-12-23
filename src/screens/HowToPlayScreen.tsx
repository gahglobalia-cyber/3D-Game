/** Rules, controls and the details behind the duel. */
import { useEffect } from 'react';
import { BackHandler, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { CONFIG, DIFFICULTY } from '../game/config.ts';
import { C } from '../ui/theme.ts';

export default function HowToPlayScreen({ onBack }: { onBack: () => void }) {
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
        <Text style={styles.title}>How to play</Text>
        <View style={{ width: 50 }} />
      </View>
      <ScrollView contentContainerStyle={styles.content}>
        <Section title="1 · Aim and shoot">
          <Bullet>On the home screen pick your archer: Chai Commander or Captain Curly. The other one is your rival.</Bullet>
          <Bullet>The duel turns your phone to LANDSCAPE. Hold it sideways; menus stay upright.</Bullet>
          <Bullet>Touch anywhere on the battlefield and pull your finger BACK (away from the rival), like a slingshot.</Bullet>
          <Bullet>The pull direction sets the ANGLE, the pull length sets the POWER (bar at the bottom).</Bullet>
          <Bullet>White dots show the first part of the arc. The rest is up to you.</Bullet>
          <Bullet>Release to fire. Slide back to where you started (almost no power) to cancel.</Bullet>
        </Section>
        <Section title="2 · Turns">
          <Bullet>You shoot, then the rival shoots. The camera follows every arrow.</Bullet>
          <Bullet>Arrows stick where they land: in the ground, or in the archer they hit.</Bullet>
          <Bullet>First archer to drop to 0 HP loses. Win to unlock the next level, where the rival aims better.</Bullet>
        </Section>
        <Section title="3 · Damage">
          <Row k="Head" v={`${CONFIG.damage.head} (instant knockout)`} />
          <Row k="Body / chest" v={`${CONFIG.damage.body}`} />
          <Row k="Arm or leg" v={`${CONFIG.damage.limb} (the archer staggers)`} />
          <Row k="Health" v={`${CONFIG.maxHp} each`} />
        </Section>
        <Section title="4 · Physics">
          <Bullet>Launch speed is {CONFIG.minSpeed}–{CONFIG.maxSpeed} m/s depending on power, and gravity is {CONFIG.gravity} m/s².</Bullet>
          <Bullet>Each step: vx = speed·cos(angle), vy = speed·sin(angle); then vy −= g·dt. The arrow always points along its velocity.</Bullet>
          <Bullet>The archers stand {CONFIG.archerX * 2} m apart. A strong, flat shot needs about 8–12°. A soft shot needs a high lob.</Bullet>
        </Section>
        <Section title="5 · The rival">
          {Object.values(DIFFICULTY).map((d) => (
            <Row key={d.label} k={d.label} v={`aim error ±${d.angleErrDeg}°, gets ${Math.round((1 - d.learn) * 100)}% sharper per miss, headshot try ${Math.round(d.headshotChance * 100)}%`} />
          ))}
          <Bullet>The rival works out the real ballistic angle, then adds human-like error. Every miss shrinks that error.</Bullet>
        </Section>
        <Section title="6 · Buttons">
          <Row k="II" v="pause (Resume / Restart / Menu)" />
          <Row k="DBG" v="debug panel: live physics values, test arrow, hitboxes, gravity and power tweaks" />
          <Row k="Android back" v="pause, press again to leave" />
        </Section>
      </ScrollView>
    </View>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.card}>
      <Text style={styles.h2}>{title}</Text>
      {children}
    </View>
  );
}

function Bullet({ children }: { children: React.ReactNode }) {
  return <Text style={styles.p}>•  {children}</Text>;
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <View style={styles.row}>
      <Text style={styles.k}>{k}</Text>
      <Text style={styles.v}>{v}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.bg },
  header: { paddingTop: 50, paddingHorizontal: 16, paddingBottom: 10, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  back: { fontSize: 16, fontWeight: '800', color: C.accent },
  title: { fontSize: 20, fontWeight: '900', color: C.text },
  content: { padding: 16, paddingTop: 4, gap: 12, paddingBottom: 40 },
  card: { backgroundColor: C.card, borderRadius: 16, padding: 16, borderWidth: 1, borderColor: C.line, gap: 6 },
  h2: { fontSize: 16, fontWeight: '900', color: C.text, marginBottom: 2 },
  p: { fontSize: 14, lineHeight: 20, color: C.text },
  row: { flexDirection: 'row', gap: 10 },
  k: { width: 100, fontWeight: '800', color: C.text, fontSize: 13 },
  v: { flex: 1, color: C.text, fontSize: 13, lineHeight: 18 },
});

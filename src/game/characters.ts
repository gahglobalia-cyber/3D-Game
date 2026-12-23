/**
 * The two playable archers. Both share one 38-bone rig and the same 22 animations, so either can be
 * the player or the opponent. The opponent is always the other character.
 * (No require() here: this file is imported by the Node tests too.)
 */
export type CharacterId = 'chai_commander' | 'captain_curly';

export const CHARACTER_IDS: readonly CharacterId[] = ['chai_commander', 'captain_curly'];

export const CHARACTERS: Record<CharacterId, { name: string; tagline: string; color: string }> = {
  chai_commander: {
    name: 'Chai Commander',
    tagline: 'White beard, round glasses, saffron waistcoat.',
    color: '#f07a33',
  },
  captain_curly: {
    name: 'Captain Curly',
    tagline: 'Curly hair, salt-and-pepper beard, white polo and jeans.',
    color: '#3b5a8c',
  },
};

export const opponentOf = (id: CharacterId): CharacterId =>
  id === 'chai_commander' ? 'captain_curly' : 'chai_commander';

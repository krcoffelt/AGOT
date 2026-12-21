// The two hosts of Gullmarch Strand and the people you can fight as. Everyone and everything here is invented for this game.
export const BLADE = 0, SPEAR = 1, BOW = 2;
export const ARMIES = [
  { id: 'wardens', name: 'The Merrow Wardens', short: 'Wardens', men: 9000, dir: 1, color: '#2f8f92', css: '#5fc4c4',
    line: 'Keepers of the shore lamps. Fewer, steadier, and fighting for home.',
    story: 'For two hundred years the Wardens have lit the safe road across the strand and asked nothing for it. This winter they put the lamps out.',
    mix: [0.42, 0.34, 0.24], grit: 1.84 },
  { id: 'levy', name: 'The Harrow Levy', short: 'Levy', men: 12000, dir: -1, color: '#b4552a', css: '#e8935a',
    line: 'Hill farmers under arms. More of them, hungry, and out of time.',
    story: 'Blight took the upland harvest. The grain ships lie beyond the strand, the lamps are dark, and the sea will close the road by evening.',
    mix: [0.5, 0.3, 0.2], grit: 1.0 },
];
export const HEROES = [
  { id: 'marr', side: 0, kind: 'blade', name: 'Ysolde Marr', role: 'Lampwright Captain', arms: 'Sword and shield', text: 'Hard to move. Blocks almost anything from the front.', hp: 130, dmg: 0.95, speed: 5.6, range: 2.7, arc: 1.05, swing: 0.5 },
  { id: 'teck', side: 0, kind: 'spear', name: 'Orrin Teck', role: 'Harpooner', arms: 'Long spear', text: 'Longest reach on the field. Thrusts through two ranks.', hp: 105, dmg: 1.15, speed: 5.9, range: 4.3, arc: 0.34, swing: 0.58 },
  { id: 'quill', side: 0, kind: 'bow', name: 'Isaura Quill', role: 'Marsh fowler', arms: 'Longbow', text: 'Kills from two hundred metres. Fragile up close.', hp: 85, dmg: 1.2, speed: 6.1, range: 2.2, arc: 0.8, swing: 0.6 },
  { id: 'sallow', side: 0, kind: 'rider', name: 'Bram Sallow', role: 'Rider of Kittiwake', arms: 'Dragon', text: 'Quick and slender. Turns inside anything in the sky.', hp: 100 , speed: 1.12, turn: 1.25, breath: 1 },
  { id: 'roe', side: 1, kind: 'blade', name: 'Dagna Roe', role: 'Ploughguard', arms: 'Broadsword and shield', text: 'Hits wide and hard. Clears a circle in the press.', hp: 125, dmg: 1.1, speed: 5.4, range: 2.8, arc: 1.35, swing: 0.6 },
  { id: 'thatch', side: 1, kind: 'spear', name: 'Corvin Thatch', role: 'Hedge captain', arms: 'Boar spear', text: 'Fast thrusts and quicker feet.', hp: 100, dmg: 1.0, speed: 6.2, range: 3.9, arc: 0.4, swing: 0.46 },
  { id: 'ames', side: 1, kind: 'bow', name: 'Nettle Ames', role: 'Crow-scarer', arms: 'Hill bow', text: 'Draws faster than anyone alive.', hp: 85, dmg: 1.0, speed: 6.2, range: 2.2, arc: 0.8, swing: 0.45 },
  { id: 'oster', side: 1, kind: 'rider', name: 'Hale Oster', role: 'Rider of Old Furrow', arms: 'Dragon', text: 'Slow to turn, broad in the chest, and burns longer.', hp: 150, speed: 0.95, turn: 0.85, breath: 1.5 },
];

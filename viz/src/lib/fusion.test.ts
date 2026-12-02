import { describe, it, expect } from 'vitest';
import { fusionCell, majorities, type FusionData, type FusionSetting } from './fusion';
import analysis from '../data/fusionPlurality.json';
import l5 from '../../public/data/fusion/fusionL5.json';
import { overlap, partitions, pooled } from './coalitionShapes';

const app = l5 as unknown as FusionData;

const str = (s: Record<string, unknown>): FusionSetting => ({
  scope: s.scope as FusionSetting['scope'], floor: String(s.floor) as FusionSetting['floor'],
  rule: s.rule as FusionSetting['rule'], model: s.model as FusionSetting['model'],
  pull: String(s.pull) as FusionSetting['pull'],
});

describe('fusion payload lookup', () => {
  it('reproduces the analysis payload at every setting', () => {
    const scen = analysis.scenarios as unknown as Array<Record<string, unknown> & {
      senate: { seats: Record<string, number>; majorities: string[] }; president: { ecWinner: string | null };
    }>;
    expect(scen.length).toBe(72);
    for (const s of scen) {
      const c = fusionCell(app, str(s));
      const seats = Object.fromEntries(Object.entries(s.senate.seats).filter(([, n]) => n > 0));
      expect(c.seats).toEqual(seats);
      expect(c.maj).toEqual(s.senate.majorities);
      expect(c.ew).toEqual(s.president.ecWinner);
    }
  });

  it('seats 102 senators in every cell', () => {
    for (const row of app.cells) {
      const n = row.slice(1).reduce((a, i, j) => a + app.st[j][i][4].length, 0);
      expect(n).toBe(102);
    }
  });
});

describe('majorities', () => {
  it('names a single line that clears the bar', () => {
    expect(majorities({ CON: 60, LBR: 42 }, 52)).toEqual(['CON']);
  });
  it('lists only minimal coalitions', () => {
    expect(majorities({ LBR: 30, STY: 30, CON: 42 }, 52)).toEqual(['LBR+CON', 'STY+CON', 'LBR+STY']);
  });
});

describe('coalition shapes', () => {
  it('reproduce every national merger overlap the analysis recorded', () => {
    for (const row of app.nat) {
      const steps = row[8];
      const parties = Object.keys(app.shapes);
      const parts = partitions(parties, steps);
      steps.forEach((s, i) => {
        if (s[0] !== 'm') return;
        const a = pooled(s[1].split(','), app), b = pooled(s[2].split(','), app);
        expect(Math.abs(overlap(a, b) - s[3])).toBeLessThan(0.15);
        expect(parts[i + 1].some(L => L.length === s[1].split(',').length + s[2].split(',').length)).toBe(true);
      });
    }
  });
});

describe('two-party comparison', () => {
  it('splits each 2024 voter group fully across the nominees at every setting', () => {
    for (const row of app.nat) {
      for (const g of ['Harris', 'Trump'] as const) {
        const sum = Object.values(row[9][g]).reduce((a, b) => a + b, 0);
        expect(Math.abs(sum - 100)).toBeLessThan(0.5);
      }
    }
  });
  it('stores party makeup as shares of all voters, so party ID sums to 100 over every party', () => {
    const tot = Object.values(app.twoParty.makeup).reduce((a, r) => a + Object.values(r.pid).reduce((x, y) => x + y, 0), 0);
    expect(Math.abs(tot - 100)).toBeLessThan(0.1);
  });
});


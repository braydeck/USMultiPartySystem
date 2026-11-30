import { describe, it, expect } from 'vitest';
import { fusionCell, majorities, type FusionData, type FusionSetting } from './fusion';
import analysis from '../data/fusionPlurality.json';
import l5 from '../../public/data/fusion/fusionL5.json';

const app = l5 as unknown as FusionData;

const str = (s: Record<string, unknown>): FusionSetting => ({
  rule: s.rule as FusionSetting['rule'], V: String(s.V) as FusionSetting['V'], S: String(s.S) as FusionSetting['S'],
  F: String(s.F) as FusionSetting['F'], wDSA: String(s.wDSA) as FusionSetting['wDSA'],
  wSTY: String(s.wSTY) as FusionSetting['wSTY'], extra: s.extra as FusionSetting['extra'],
});

describe('fusion payload lookup', () => {
  it('reproduces the analysis payload at every gate setting with everyone endorsing', () => {
    const scen = analysis.scenarios as unknown as Array<Record<string, unknown> & {
      senate: { seats: Record<string, number>; majorities: string[] }; president: { ecWinner: string | null };
    }>;
    expect(scen.length).toBeGreaterThan(100);
    for (const s of scen) {
      const c = fusionCell(app, str(s));
      const seats = Object.fromEntries(Object.entries(s.senate.seats).filter(([, n]) => n > 0));
      expect(c.seats).toEqual(seats);
      expect(c.maj).toEqual(s.senate.majorities);
      expect(c.ew).toEqual(s.president.ecWinner);
    }
  });

  it('seats 102 senators in every cell', () => {
    for (const row of app.cells.slice(0, 200)) {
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

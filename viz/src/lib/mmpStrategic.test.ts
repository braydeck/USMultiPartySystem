import { describe, it, expect } from 'vitest';
import strategic from '../../public/data/houseMmpStrategic.json';
import sincere from '../../public/data/houseMmp.json';
import type { MmpConfig } from '../components/house/MmpView';
import { configWithoutDC, mmpNationalWithoutDC } from './dcHouse';
import {
  MMP_STRATEGIC_SHAPES, MMP_STRATEGIC_SHARES, strategicMmpConfig, type MmpStrategicData,
} from './mmpStrategic';

const data = strategic as unknown as MmpStrategicData;
const base = sincere as unknown as Record<string, Record<string, MmpConfig>>;
const STOPS = ['0', '5', '10', '15', '20', '25', '30'];
const sum = (m: Record<string, number>) => Object.values(m).reduce((a, b) => a + b, 0);

describe('strategic MMP configs', () => {
  it('add up to the national block at every setting, with DC in and out', () => {
    for (const map of ['double', 'triple'] as const) {
      for (const stop of STOPS) {
        for (const shape of MMP_STRATEGIC_SHAPES) {
          for (const share of MMP_STRATEGIC_SHARES.filter(s => s !== '0')) {
            const cfg = strategicMmpConfig(base[map][stop], data, map, stop, shape, share)!;
            const nat = cfg.national;
            const seats: Record<string, number> = {};
            for (const st of Object.values(cfg.byState)) {
              expect(sum(st.mmpSeats)).toBe(st.totalSeats);
              for (const [p, n] of Object.entries(st.mmpSeats)) seats[p] = (seats[p] ?? 0) + n;
            }
            expect(seats).toEqual(nat.mmpSeats);
            expect(sum(nat.mmpSeats)).toBe(nat.totalSeats);
            expect(Object.values(cfg.districts).reduce((a, d) => a + Object.keys(d).length, 0)).toBe(436);
            const noDc = configWithoutDC(cfg)!;
            expect(noDc.national.totalSeats).toBe(map === 'double' ? 871 : 1722);
            expect(sum(noDc.national.mmpSeats)).toBe(noDc.national.totalSeats);
          }
        }
      }
    }
  });

  it('measures votes and Gallagher against first choices, not the counted vote', () => {
    for (const map of ['double', 'triple'] as const) {
      for (const stop of STOPS) {
        for (const shape of MMP_STRATEGIC_SHAPES) {
          for (const share of MMP_STRATEGIC_SHARES.filter(s => s !== '0')) {
            const cfg = strategicMmpConfig(base[map][stop], data, map, stop, shape, share)!;
            const nat = cfg.national;
            expect(nat.voteShare).toEqual(base[map][stop].national.voteShare);
            for (const [fips, st] of Object.entries(cfg.byState)) {
              expect(st.voteShare).toEqual(base[map][stop].byState[fips].voteShare);
            }
            // Recomputed from the rounded shares, so it agrees with the payload to rounding.
            const parties = new Set([...Object.keys(nat.voteShare), ...Object.keys(nat.mmpSeats)]);
            const sq = [...parties].reduce((a, p) =>
              a + ((nat.voteShare[p] ?? 0) - (nat.mmpSeats[p] ?? 0) / nat.totalSeats * 100) ** 2, 0);
            expect(Math.abs(Math.sqrt(sq / 2) - nat.gallagher.mmp)).toBeLessThan(0.02);
          }
        }
      }
    }
    // Default (turnout 5%, 10% switching, rises with closeness, double map): 1.50 sincere, 1.10 on the counted vote.
    expect(strategicMmpConfig(base.double['5'], data, 'double', '5', 'close', '10')!.national.gallagher.mmp).toBe(1.86);
  });

  it("drops DC's seats under the setting, not DC's sincere seats", () => {
    let moved = 0;
    for (const map of ['double', 'triple'] as const) {
      for (const stop of STOPS) {
        for (const shape of MMP_STRATEGIC_SHAPES) {
          for (const share of MMP_STRATEGIC_SHARES.filter(s => s !== '0')) {
            const cfg = strategicMmpConfig(base[map][stop], data, map, stop, shape, share)!;
            const dc = cfg.byState['11'];
            if (JSON.stringify(dc.mmpSeats) !== JSON.stringify(base[map][stop].byState['11'].mmpSeats)) moved++;
            // HouseTab's DC entry is built from the config's own DC row.
            const nat = mmpNationalWithoutDC(cfg.national, {
              seats: dc.mmpSeats, districtSeats: dc.districtSeats, districts: dc.districtCount, tier: 'urban' })!;
            const rest: Record<string, number> = {};
            for (const [fips, st] of Object.entries(cfg.byState)) {
              if (fips === '11') continue;
              for (const [p, n] of Object.entries(st.mmpSeats)) rest[p] = (rest[p] ?? 0) + n;
            }
            expect(nat.mmpSeats).toEqual(rest);
            expect(nat.mmpSeats).toEqual(configWithoutDC(cfg)!.national.mmpSeats);
            const tiers = nat.districtTiers!;
            expect(sum(tiers.urban) + sum(tiers.suburban) + sum(tiers.rural)).toBe(435);
          }
        }
      }
    }
    // DC's delegation moves under strategic voting in some settings, so the sincere seats would be wrong.
    expect(moved).toBeGreaterThan(0);
  });

  it('is the same election under both shapes when every eligible voter switches', () => {
    for (const stop of STOPS) {
      const even = strategicMmpConfig(base.double[stop], data, 'double', stop, 'even', '100')!;
      const close = strategicMmpConfig(base.double[stop], data, 'double', stop, 'close', '100')!;
      expect(close.national.mmpSeats).toEqual(even.national.mmpSeats);
    }
  });
});

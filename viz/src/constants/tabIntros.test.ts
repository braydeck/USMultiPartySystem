import { describe, it, expect } from 'vitest';
import raw from '../../public/data/housePartyList.json';
import { HOUSE_DISTRICTS } from './tabIntros';

type D = { seatCount: number };
const payload = raw as unknown as Record<string, Record<string, Record<string, { districts: Record<string, D[]> }>>>;

describe('House intro counts match housePartyList.json (top7, 5% stop)', () => {
  for (const map of ['double', 'triple'] as const) {
    it(map, () => {
      const ds = payload.top7[map]['5'].districts;
      for (const dc of [true, false]) {
        const rows = Object.entries(ds).filter(([k]) => dc || k !== '11').flatMap(([, v]) => v);
        const want = HOUSE_DISTRICTS[map][dc ? 'dc' : 'noDC'];
        expect(rows.length).toBe(want.districts);
        expect(rows.reduce((s, r) => s + r.seatCount, 0)).toBe(want.seats);
        expect(Math.min(...rows.map(r => r.seatCount))).toBe(want.min);
        expect(Math.max(...rows.map(r => r.seatCount))).toBe(want.max);
      }
    });
  }
});

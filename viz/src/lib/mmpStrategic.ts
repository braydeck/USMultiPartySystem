import type { MmpConfig, MmpNational, SeatMap } from '../components/house/MmpView';

/**
 * Single-vote MMP with strategic district voting (`pipeline/build_house_mmp_strategic.py`,
 * `viz/public/data/houseMmpStrategic.json`). A share of voters whose party finishes third or lower
 * in their district vote for one of its top two, which under one vote also moves the state top-off.
 * The payload carries only what the switch changes; everything fixed by the map (state sizes,
 * district counts, density tiers, respondent counts) comes from the sincere `houseMmp.json` config.
 * DC's rows stay in, so `configWithoutDC` drops them exactly as it does for the sincere config.
 *
 * Every vote share and Gallagher index the config carries is measured against voters' first
 * choices, not the counted (post-switch) vote (docs/framework.md, "Plurality is where the app models
 * a response to the rule"; viz/DECISIONS.md 2026-12-10): a switched vote gives up the voter's
 * preference, and counted-vote shares would read the switch as agreement. The counted-vote shares
 * and Gallagher stay in the payload and are not shown.
 */

export const MMP_STRATEGIC_SHARES = ['0', '10', '25', '50', '100'] as const;
export type MmpStrategicShare = typeof MMP_STRATEGIC_SHARES[number];
export const MMP_STRATEGIC_SHARE_LABELS: Record<MmpStrategicShare, string> = {
  '0': '0%', '10': '10%', '25': '25%', '50': '50%', '100': '100%',
};
export const MMP_STRATEGIC_SHAPES = ['even', 'close'] as const;
export type MmpStrategicShape = typeof MMP_STRATEGIC_SHAPES[number];
export const MMP_STRATEGIC_SHAPE_LABELS: Record<MmpStrategicShape, string> = {
  even: 'Even', close: 'Rises with closeness',
};

type Gallagher = MmpNational['gallagher'];

interface MapBlock {
  /** `gallagher` is on the counted vote; `gallagher.sincere` on first choices. */
  national: MmpNational & { gallagher: Gallagher & { sincere: Gallagher } };
  topoff: Record<string, number[]>;
  overhang: Record<string, number>;
}

export interface MmpStrategicSetting {
  eligible: number;
  switched: number;
  winners: Record<string, string>;
  /** Counted (post-switch) vote; the app shows first-choice shares instead. */
  voteShare: Record<string, number[]>;
  double: MapBlock;
  triple: MapBlock;
}

export interface MmpStrategicData {
  meta: { parties: string[]; districts: Record<string, string[]> };
  [stop: string]: unknown;
}

export function strategicSetting(data: MmpStrategicData | undefined, stop: string,
  shape: MmpStrategicShape, share: MmpStrategicShare): MmpStrategicSetting | undefined {
  const byStop = data?.[stop] as Record<string, Record<string, MmpStrategicSetting>> | undefined;
  return byStop?.[shape]?.[share];
}

const toMap = (parties: string[], v: number[] | undefined): SeatMap => {
  const out: SeatMap = {};
  (v ?? []).forEach((n, i) => { if (n) out[parties[i]] = n; });
  return out;
};

/** The sincere config with one strategic setting's seats and winners swapped in. Vote shares stay
 *  the sincere config's (first choices at the same turnout stop), and the Gallagher indices are the
 *  setting's seats against those shares. */
export function strategicMmpConfig(sincere: MmpConfig | undefined, data: MmpStrategicData | undefined,
  wyoming: 'double' | 'triple', stop: string, shape: MmpStrategicShape, share: MmpStrategicShare,
): MmpConfig | undefined {
  const s = strategicSetting(data, stop, shape, share);
  if (!sincere || !data || !s) return undefined;
  const { parties, districts: keys } = data.meta;
  const blk = s[wyoming];
  const byState: MmpConfig['byState'] = {};
  const districts: MmpConfig['districts'] = {};
  for (const [fips, row] of Object.entries(sincere.byState)) {
    const codes = s.winners[fips] ?? '';
    const districtSeats: SeatMap = {};
    const dists: MmpConfig['districts'][string] = {};
    keys[fips].forEach((key, i) => {
      const winner = parties[Number(codes[i])];
      districtSeats[winner] = (districtSeats[winner] ?? 0) + 1;
      const base = sincere.districts[fips]?.[key];
      dists[key] = { winner, densityTier: base?.densityTier, nRespondents: base?.nRespondents ?? 0 };
    });
    const topoffSeats = toMap(parties, blk.topoff[fips]);
    const mmpSeats: SeatMap = { ...districtSeats };
    for (const [p, n] of Object.entries(topoffSeats)) mmpSeats[p] = (mmpSeats[p] ?? 0) + n;
    byState[fips] = {
      abbr: row.abbr, totalSeats: row.totalSeats, districtCount: row.districtCount,
      voteShare: row.voteShare,
      districtSeats, topoffSeats, mmpSeats, overhang: blk.overhang[fips] ?? 0,
    };
    districts[fips] = dists;
  }
  const { gallagher, ...rest } = blk.national;
  const national: MmpNational = {
    ...rest, voteShare: sincere.national.voteShare,
    gallagher: { mmp: gallagher.sincere.mmp, districtOnly: gallagher.sincere.districtOnly },
  };
  return { national, byState, districts };
}

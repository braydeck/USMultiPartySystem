import dcHouseSeats from '../data/dcHouseSeats.json';
import depthNational from '../data/houseDepthNational.json';
import { CLUSTER_TO_PARTY } from '../constants/parties';
import type { HouseSeat } from '../types';
import { DC_FIPS } from './dc';

/**
 * Dropping DC from the House when DC is not a state. Every House payload counts DC's district;
 * these helpers take its seats back out. Configs that carry `byState` (the lazy party-list, MMP
 * and reserve payloads, full field or dissolved) subtract DC's own row. The bundled national
 * summaries carry no per-state rows, so they read DC's seats from `dcHouseSeats.json`
 * (`pipeline/build_dc_seats.py`). Shares, Gallagher indices and coverage rates stay as built, with
 * DC's voters in (DC is 0.2% of them).
 */

type Counts = Record<string, number>;
type Entry = { seats: Counts; districtSeats?: Counts; reserveSeats?: Counts; tier: string | null; districts?: number };
type ByStop = Record<string, Record<string, Record<string, Entry>>>;
const DC_HOUSE = dcHouseSeats as unknown as Record<'stv' | 'list' | 'mmp' | 'reserveStv' | 'reserveList' | 'crossover', ByStop>;

/** DC's seats in one full-field configuration. MMP and the crossover field (rank-7 STV) have no depth level. */
export function dcHouse(system: keyof typeof DC_HOUSE, depth: string, mag: string, stop: string): Entry | undefined {
  return DC_HOUSE[system]?.[system === 'mmp' || system === 'crossover' ? 'all' : depth]?.[mag]?.[stop];
}

export function subtract(a: Counts | undefined, b: Counts | undefined): Counts {
  const out: Counts = { ...(a ?? {}) };
  for (const [p, n] of Object.entries(b ?? {})) {
    const v = (out[p] ?? 0) - n;
    if (v > 0) out[p] = v; else delete out[p];
  }
  return out;
}

const sum = (c: Counts | undefined) => Object.values(c ?? {}).reduce((x, y) => x + y, 0);

function omitDC<T>(r: Record<string, T> | undefined): Record<string, T> | undefined {
  if (!r || !(DC_FIPS in r)) return r;
  const out: Record<string, T> = {};
  for (const [k, v] of Object.entries(r)) if (k !== DC_FIPS && !k.startsWith(`${DC_FIPS}-`)) out[k] = v;
  return out;
}

/** A per-state or per-district map without DC. */
export const mapWithoutDC = omitDC;

type Cfg = { national: Record<string, unknown>; byState: Record<string, Record<string, unknown>>; districts?: Record<string, unknown> };

/** A party-list or MMP config without DC: every `*Seats` count in `national` less DC's own, the
 *  totals reduced, and DC's state and district rows gone. */
export function configWithoutDC<C>(cfg: C | undefined): C | undefined {
  const c = cfg as unknown as Cfg | undefined;
  const st = c?.byState?.[DC_FIPS];
  if (!c || !st) return cfg;
  const national: Record<string, unknown> = { ...c.national };
  for (const [k, v] of Object.entries(c.national)) {
    if (k.endsWith('Seats') && v && typeof v === 'object' && st[k] && typeof st[k] === 'object') {
      national[k] = subtract(v as Counts, st[k] as Counts);
    }
  }
  if (typeof national.totalSeats === 'number') national.totalSeats = (national.totalSeats as number) - (st.totalSeats as number ?? 0);
  if (typeof national.districtTotal === 'number') national.districtTotal = (national.districtTotal as number) - (st.districtCount as number ?? 1);
  if (typeof national.topoffTotal === 'number') national.topoffTotal = (national.topoffTotal as number) - sum(st.topoffSeats as Counts);
  return { ...c, national, byState: omitDC(c.byState), districts: omitDC(c.districts as Record<string, unknown>) } as unknown as C;
}

/** A reserve config without DC. Its national block nests each system's counts under `list` and
 *  `stv`, while the state rows flatten them (`listSeats`, `listDistrictSeats`, …). */
export function reserveConfigWithoutDC<C>(cfg: C | undefined): C | undefined {
  const c = cfg as unknown as Cfg | undefined;
  const st = c?.byState?.[DC_FIPS];
  if (!c || !st) return cfg;
  const national: Record<string, unknown> = { ...c.national };
  for (const sys of ['list', 'stv'] as const) {
    const n = c.national[sys] as Record<string, unknown> | undefined;
    if (!n) continue;
    national[sys] = {
      ...n,
      seats: subtract(n.seats as Counts, st[`${sys}Seats`] as Counts),
      districtSeats: subtract(n.districtSeats as Counts, st[`${sys}DistrictSeats`] as Counts),
      reserveSeats: subtract(n.reserveSeats as Counts, st[`${sys}ReserveSeats`] as Counts),
    };
  }
  for (const k of ['totalSeats', 'districtSeats', 'reserveSeats'] as const) {
    if (typeof national[k] === 'number' && typeof st[k] === 'number') national[k] = (national[k] as number) - (st[k] as number);
  }
  return { ...c, national, byState: omitDC(c.byState), districts: omitDC(c.districts as Record<string, unknown>) } as unknown as C;
}

/** The bundled reserve national block (no state rows) less DC's seats. */
export function reserveNationalWithoutDC<N>(nat: N | undefined, dcList: Entry | undefined, dcStv: Entry | undefined): N | undefined {
  if (!nat) return nat;
  const n = { ...(nat as unknown as Record<string, unknown>) };
  for (const [sys, e] of [['list', dcList], ['stv', dcStv]] as const) {
    const b = n[sys] as Record<string, unknown> | undefined;
    if (!b || !e) continue;
    n[sys] = { ...b, seats: subtract(b.seats as Counts, e.seats),
      districtSeats: subtract(b.districtSeats as Counts, e.districtSeats),
      reserveSeats: subtract(b.reserveSeats as Counts, e.reserveSeats) };
  }
  const dcTotal = sum(dcStv?.seats);
  if (typeof n.totalSeats === 'number') n.totalSeats = (n.totalSeats as number) - dcTotal;
  if (typeof n.districtSeats === 'number') n.districtSeats = (n.districtSeats as number) - sum(dcStv?.districtSeats);
  if (typeof n.reserveSeats === 'number') n.reserveSeats = (n.reserveSeats as number) - sum(dcStv?.reserveSeats);
  return n as unknown as N;
}

/** The bundled MMP national block less DC's seats. */
export function mmpNationalWithoutDC<N>(nat: N | undefined, dc: Entry | undefined): N | undefined {
  if (!nat || !dc) return nat;
  const n = { ...(nat as unknown as Record<string, unknown>) };
  n.mmpSeats = subtract(n.mmpSeats as Counts, dc.seats);
  if (n.districtSeats && typeof n.districtSeats === 'object') n.districtSeats = subtract(n.districtSeats as Counts, dc.districtSeats);
  if (n.topoffSeats && typeof n.topoffSeats === 'object') n.topoffSeats = subtract(n.topoffSeats as Counts, subtract(dc.seats, dc.districtSeats));
  const tiers = n.districtTiers as Record<string, Counts> | undefined;
  if (tiers && dc.tier && tiers[dc.tier]) n.districtTiers = { ...tiers, [dc.tier]: subtract(tiers[dc.tier], dc.districtSeats) };
  if (typeof n.totalSeats === 'number') n.totalSeats = (n.totalSeats as number) - sum(dc.seats);
  if (typeof n.districtTotal === 'number') n.districtTotal = (n.districtTotal as number) - (dc.districts ?? 1);
  if (typeof n.topoffTotal === 'number') n.topoffTotal = (n.topoffTotal as number) - (sum(dc.seats) - sum(dc.districtSeats));
  return n as unknown as N;
}

type Tiers = { urban: Counts; suburban: Counts; rural: Counts };

/** The bundled depth block (national STV and list seats plus their tier splits) less DC's seats. */
export function depthEntryWithoutDC<E extends { national: { stvSeats: Counts; listSeats?: Counts }; stvTiers: Tiers; listTiers: Tiers }>(
  e: E | undefined, dcStv: Entry | undefined, dcList: Entry | undefined,
): E | undefined {
  if (!e) return e;
  const tier = (t: Tiers, d: Entry | undefined): Tiers => {
    const k = (d?.tier ?? 'urban') as keyof Tiers;
    return d ? { ...t, [k]: subtract(t[k], d.seats) } : t;
  };
  return {
    ...e,
    national: { ...e.national, stvSeats: subtract(e.national.stvSeats, dcStv?.seats),
      ...(typeof (e.national as { totalSeats?: number }).totalSeats === 'number'
        ? { totalSeats: (e.national as unknown as { totalSeats: number }).totalSeats - sum(dcStv?.seats) } : {}),
      ...(e.national.listSeats ? { listSeats: subtract(e.national.listSeats, dcList?.seats) } : {}) },
    stvTiers: tier(e.stvTiers, dcStv), listTiers: tier(e.listTiers, dcList),
  };
}

const PARTY_CLUSTER: Record<string, number> = Object.fromEntries(
  Object.entries(CLUSTER_TO_PARTY).map(([k, v]) => [v, Number(k)]));

/** Seat rows (party, tier split, national) less DC's seats in DC's tier, shares recomputed. */
export function houseSeatsWithoutDC(rows: HouseSeat[], dc: Counts | undefined, tier = 'urban'): HouseSeat[] {
  if (!dc || !Object.keys(dc).length) return rows;
  const minus = (r: HouseSeat) => dc[CLUSTER_TO_PARTY[String(r.party)]] ?? 0;
  const out = rows.map(r => {
    const m = minus(r);
    if (!m) return r;
    const t = tier as 'urban' | 'suburban' | 'rural';
    return { ...r, national: r.national - m, [t]: Math.max(0, (r[t] as number) - m) };
  }).filter(r => r.national > 0);
  const total = out.reduce((a, r) => a + r.national, 0) || 1;
  return out.map(r => ({ ...r, pctNational: (r.national / total) * 100 }));
}

/** DC's seats by party from its districts' elected lists. */
export function electedCounts(districts: { elected: string[] }[] | undefined): Counts | undefined {
  if (!districts) return undefined;
  const c: Counts = {};
  for (const d of districts) for (const p of d.elected) { const k = p.split('_')[0]; c[k] = (c[k] ?? 0) + 1; }
  return c;
}

export { PARTY_CLUSTER };

/**
 * National STV seats at the app defaults (top7, double, 5% turnout gap) from `houseDepthNational.json`,
 * the file the House tab's headline bar reads. For the tabs that have no settings bar.
 */
export function defaultStvSeats(dc: boolean): Counts {
  const nat = (depthNational as unknown as Record<string, Record<string, Record<string, { national: { stvSeats: Counts } }>>>)
    .top7?.double?.['5']?.national.stvSeats ?? {};
  return dc ? nat : subtract(nat, dcHouse('stv', 'top7', 'double', '5')?.seats);
}

import { useUrlState } from '../hooks/useUrlState';

/**
 * DC statehood. Off by default: DC sends no senators and no House members, as today. Its voters
 * still vote for president, and under the 23rd Amendment it keeps the electors of the least
 * populous state (4 here, the same as it would hold as a state), so the Electoral College stays at
 * 975. Every payload is built with DC as a state; with statehood off the page drops DC's seats.
 * Bootstrap seat ranges still include DC (a range edge moves by at most DC's own seats).
 */
export const DC_FIPS = '11';
export const DC_ABBR = 'DC';

export type DcMode = 'off' | 'on';

export function useDcStatehood(): [boolean, (on: boolean) => void] {
  const [raw, setRaw] = useUrlState<DcMode>('dc', 'off', { allowed: ['off', 'on'] });
  return [raw === 'on', (on: boolean) => setRaw(on ? 'on' : 'off')];
}

/** Senate seats and the seats a majority needs: 100 and 51 without DC, 102 and 52 with statehood. */
export const senateSeats = (dc: boolean) => (dc ? 102 : 100);
export const senateMajority = (dc: boolean) => senateSeats(dc) / 2 + 1;

/** States whose House delegations vote in a contingent election: 50 without DC, 51 with statehood. */
export const contingentStates = (dc: boolean) => (dc ? 51 : 50);

export const isDC = (fipsOrAbbr: string | undefined) => fipsOrAbbr === DC_FIPS || fipsOrAbbr === DC_ABBR;

/** A per-state record without DC, or unchanged with statehood on. */
export function withoutDC<T>(byState: Record<string, T>, dc: boolean): Record<string, T> {
  if (dc || !(DC_FIPS in byState || DC_ABBR in byState)) return byState;
  const out: Record<string, T> = {};
  for (const [k, v] of Object.entries(byState)) if (!isDC(k)) out[k] = v;
  return out;
}

/** A per-state list without DC's rows, or unchanged with statehood on. */
export function rowsWithoutDC<T>(rows: T[], dc: boolean, key: (r: T) => string | undefined): T[] {
  return dc ? rows : rows.filter(r => !isDC(key(r)));
}

/** Party seat totals less DC's seats. */
export function subtractSeats(totals: Record<string, number>, dcSeats: Record<string, number> | undefined, dc: boolean): Record<string, number> {
  if (dc || !dcSeats) return totals;
  const out = { ...totals };
  for (const [p, n] of Object.entries(dcSeats)) out[p] = Math.max(0, (out[p] ?? 0) - n);
  return out;
}

/** Bootstrap payload with DC's Senate race dropped from each method's per-state results. The seat
 *  ranges are left as built. */
export function uncertaintyWithoutDC<U extends { senate: { cond: { states: Record<string, unknown> }; irv: { states: Record<string, unknown> } } }>(
  u: U | undefined, dc: boolean,
): U | undefined {
  if (!u || dc) return u;
  return {
    ...u,
    senate: {
      ...u.senate,
      cond: { ...u.senate.cond, states: withoutDC(u.senate.cond.states, false) },
      irv: { ...u.senate.irv, states: withoutDC(u.senate.irv.states, false) },
    },
  };
}

/** A payload keyed by state under `states`, without DC's entry. */
export function statesWithoutDC<P extends { states: Record<string, unknown> }>(p: P, dc: boolean): P {
  return dc || !p ? p : { ...p, states: withoutDC(p.states, false) };
}

/** House chamber sizes for the map toggle: DC's district holds 2 seats on the double map, 4 on the triple. */
export const houseSizeLabels = (dc: boolean): Record<'double' | 'triple', string> => ({
  double: `Double (${dc ? '873' : '871'})`,
  triple: `Triple (~${dc ? '1,726' : '1,722'})`,
});

import { useMemo } from 'react';
import { useLazyData, fetchJson } from '../hooks/useDissolve';
import { useUrlState } from '../hooks/useUrlState';
import { PARTY_NAMES, partyOrder } from '../constants/parties';

/**
 * Plurality with fusion endorsements, for the Senate and Presidency views. Which parties share a
 * ballot line comes from three gates (analysis/fusion/coalitions.py): viability, senior partner and
 * followability. Every setting is precomputed by analysis/fusion/fusion_plurality.py into
 * viz/public/data/fusion/fusionL<stop>.json; the page only looks a setting up.
 * Write-up: docs/analysis/fusion_plurality.md.
 */

export const FUSION_RULES = ['electability', 'size'] as const;
export type FusionRule = typeof FUSION_RULES[number];
export const FUSION_RULE_LABELS: Record<FusionRule, string> = {
  electability: 'Most electable', size: 'Largest party',
};

/** Viability: a line's nominee needs at least this % of first preferences in the race. */
export const FUSION_V = ['0', '5', '10', '15', '20'] as const;
export type FusionV = typeof FUSION_V[number];
/** Senior partner: the nominee needs at least this share of the line's largest member's first preferences. */
export const FUSION_S = ['0.25', '0.5', '0.75', '1'] as const;
export type FusionS = typeof FUSION_S[number];
export const FUSION_S_LABELS: Record<FusionS, string> = { '0.25': '¼', '0.5': '½', '0.75': '¾', '1': 'all' };
/** Followability: at least this % of an endorsing party's voters vote for the nominee. */
export const FUSION_F = ['50', '60', '70', '80'] as const;
export type FusionF = typeof FUSION_F[number];

/** Willingness: Reluctantly raises every bar halfway to 100%; Never always runs its own nominee. */
export const FUSION_W = ['1', '0.5', '0'] as const;
export type FusionW = typeof FUSION_W[number];
export const FUSION_W_LABELS: Record<FusionW, string> = { '1': 'Normally', '0.5': 'Reluctantly', '0': 'Never' };

/** Optional extra closeness filter on every endorsement. */
export const FUSION_EXTRA = ['none', 'overlap', 'record'] as const;
export type FusionExtra = typeof FUSION_EXTRA[number];
export const FUSION_EXTRA_LABELS: Record<FusionExtra, string> = {
  none: 'None', overlap: 'Factor overlap', record: 'Bill votes',
};

/** One setting, resolved: Senate seats per state and the national presidential race. */
export interface FusionCell {
  seats: Record<string, number>;
  /** The line holding a Senate majority alone, e.g. ["CON"], or each smallest set of up to three
   *  seat-holding lines that clears it together, e.g. ["STY+CON", "CUP+CON"]. */
  maj: string[];
  /** Per state, in `states` order: resample win shares, full-sample winner, ballot lines, votes by line. */
  st: [Record<string, number>, string, string, string][];
  /** National ballot lines. */
  pl: string;
  /** National votes by line, 'CON=18.9/NAT=22.0;LBR=…' (% of all votes). */
  plv: string;
  /** National popular vote, % by nominee party. */
  pv: Record<string, number>;
  /** Plurality winner per state, in `states` order. */
  pw: string[];
  ec: Record<string, number>;
  ew: string | null;
}

type NatRow = [string, string, Record<string, number>, string[], Record<string, number>, string | null];
type StRow = [Record<string, number>, string, string, string, [string, string]];

/** The lazy payload. Distinct outcomes are stored once; `cells` follows `axes` row-major and holds,
 *  per setting, the national row then one row per state. */
export interface FusionData {
  stop: string;
  states: string[];
  abbr: string[];
  axes: [string, (string | number)[]][];
  extraTau: Record<'overlap' | 'record', number>;
  senateMajority: number;
  bootstrapDraws: number;
  nat: NatRow[];
  st: StRow[][];
  cells: number[][];
}

export interface FusionSetting {
  rule: FusionRule;
  V: FusionV;
  S: FusionS;
  F: FusionF;
  wDSA: FusionW;
  wSTY: FusionW;
  extra: FusionExtra;
}

function cellIndex(data: FusionData, s: FusionSetting): number {
  let i = 0;
  for (const [axis, values] of data.axes) {
    const v = s[axis as keyof FusionSetting];
    const j = values.findIndex(x => typeof x === 'number' ? x === Number(v) : x === v);
    if (j < 0) throw new Error(`fusion: ${axis}=${v} not in payload`);
    i = i * values.length + j;
  }
  return i;
}

/** Port of fusion_plurality.majorities: a single line with a majority, or every smallest set of up
 *  to three seat-holding lines (no surplus member) that clears it together. */
export function majorities(seats: Record<string, number>, majority: number): string[] {
  const held = partyOrder().filter(p => (seats[p] ?? 0) > 0);
  const out: string[][] = [];
  const sum = (c: string[]) => c.reduce((a, p) => a + seats[p], 0);
  const combos = (k: number, start = 0, acc: string[] = []): string[][] =>
    acc.length === k ? [acc] : held.slice(start).flatMap((p, i) => combos(k, start + i + 1, [...acc, p]));
  for (let k = 1; k <= held.length; k++) {
    for (const c of combos(k)) {
      if (sum(c) >= majority && !out.some(o => o.every(p => c.includes(p)))) out.push(c);
    }
    if (out.length && (k === 1 || k === 3)) break;
  }
  out.sort((a, b) => a.length - b.length || sum(b) - sum(a));
  return out.map(c => c.join('+'));
}

/** The outcome at one setting. */
export function fusionCell(data: FusionData, s: FusionSetting): FusionCell {
  const row = data.cells[cellIndex(data, s)];
  const [pl, plv, pv, pw, ec, ew] = data.nat[row[0]];
  const seats: Record<string, number> = {};
  const st = data.states.map((_, j) => {
    const [dist, point, lines, votes, pair] = data.st[j][row[j + 1]];
    for (const p of pair) seats[p] = (seats[p] ?? 0) + 1;
    return [dist, point, lines, votes] as [Record<string, number>, string, string, string];
  });
  return { seats, maj: majorities(seats, data.senateMajority), st, pl, plv, pv, pw, ec, ew };
}

/** The outcome at one setting, stable across renders while the setting and payload stay the same. */
export function useFusionCell(data: FusionData | null, s: FusionSetting): FusionCell | undefined {
  const { rule, V, S, F, wDSA, wSTY, extra } = s;
  return useMemo(() => (data ? fusionCell(data, { rule, V, S, F, wDSA, wSTY, extra }) : undefined),
    [data, rule, V, S, F, wDSA, wSTY, extra]);
}

/** Shared URL state, so a setting chosen on the Senate tab carries to the Presidency and back.
 *  Defaults: most electable nominee, viability 10%, senior partner half, followability 60%, every
 *  party endorsing normally, no extra filter. */
export function useFusionSetting() {
  const [rule, setRule] = useUrlState<FusionRule>('frule', 'electability', { allowed: [...FUSION_RULES] });
  const [V, setV] = useUrlState<FusionV>('fv', '10', { allowed: [...FUSION_V] });
  const [S, setS] = useUrlState<FusionS>('fsp', '0.5', { allowed: [...FUSION_S] });
  const [F, setF] = useUrlState<FusionF>('ff', '60', { allowed: [...FUSION_F] });
  const [wDSA, setWDSA] = useUrlState<FusionW>('fwd', '1', { allowed: [...FUSION_W] });
  const [wSTY, setWSTY] = useUrlState<FusionW>('fws', '1', { allowed: [...FUSION_W] });
  const [extra, setExtra] = useUrlState<FusionExtra>('fx', 'none', { allowed: [...FUSION_EXTRA] });
  const setting: FusionSetting = { rule, V, S, F, wDSA, wSTY, extra };
  return { setting, setRule, setV, setS, setF, setWDSA, setWSTY, setExtra };
}

export function useFusionData(stop: string): FusionData | null {
  return useLazyData<FusionData>(`fusionL${stop}`, () => fetchJson<FusionData>(`data/fusion/fusionL${stop}.json`));
}

export interface BallotLine { nominee: string; endorsers: string[] }

/** 'CON:NAT,LP|STY:OAO|PRG' → nominee and endorsing parties per line. */
export function parseLines(s: string): BallotLine[] {
  return s.split('|').filter(Boolean).map(part => {
    const [nominee, rest] = part.split(':');
    return { nominee, endorsers: rest ? rest.split(',') : [] };
  });
}

/** One nominee's ticket: its own line first, then each endorsing party's line, as % of all votes. */
export interface Ticket { nominee: string; lines: { party: string; pct: number }[]; total: number }

/** 'CON=18.9/NAT=22.0;LBR=14.2/PRG=8.2' → tickets, largest first. */
export function parseTickets(s: string): Ticket[] {
  return s.split(';').filter(Boolean).map(t => {
    const lines = t.split('/').map(x => { const [party, v] = x.split('='); return { party, pct: Number(v) }; });
    return { nominee: lines[0].party, lines, total: lines.reduce((a, l) => a + l.pct, 0) };
  }).sort((a, b) => b.total - a.total);
}

/** The three gates in one sentence, for the views' intro cards. */
export function gatesText(s: FusionSetting): string {
  const senior = s.S === '1' ? 'at least as many as' : `at least ${FUSION_S_LABELS[s.S]} as many as`;
  return `A party can put an ally's nominee on its ballot line instead of running its own when at least ${s.F}% `
    + `of its voters would vote for that nominee, the nominee's party has at least ${s.V}% of first preferences, `
    + `and ${senior} the largest party on the line.`;
}

/** The party holding a Senate majority alone, or null when it takes a coalition. */
export function majorityParty(maj: string[]): string | null {
  return maj.length && !maj[0].includes('+') ? maj[0] : null;
}

const pname = (p: string) => PARTY_NAMES[p] ?? p;

/** The coalitions that clear the majority line, in words. */
export function majorityText(maj: string[], seats: Record<string, number>, majority: number): string {
  const solo = majorityParty(maj);
  if (solo) return `The ${pname(solo)} line holds a majority alone, ${seats[solo]} seats with ${majority} needed`;
  if (!maj.length) return `No combination of up to three lines reaches ${majority}`;
  const sets = maj.slice(0, 3).map(m => {
    const ps = m.split('+');
    return `${ps.map(pname).join(' + ')} (${ps.reduce((a, p) => a + (seats[p] ?? 0), 0)})`;
  });
  return `No line reaches ${majority} alone. Coalitions that do: ${sets.join('; ')}${maj.length > 3 ? `; and ${maj.length - 3} more` : ''}`;
}

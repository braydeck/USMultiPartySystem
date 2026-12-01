import { useMemo } from 'react';
import { useLazyData, fetchJson } from '../hooks/useDissolve';
import { useUrlState } from '../hooks/useUrlState';
import { partyOrder } from '../constants/parties';

/**
 * Plurality with fusion endorsements, for the Senate and Presidency views. Coalitions come from
 * analysis/fusion/coalitions.py: natural partners (each other's closest in factor space) start
 * together, the smallest line joins the line closest to it until a coalition has a majority, and a
 * party whose voters would not vote for its line's nominee moves to the line they would. The Senate
 * forms coalitions per state; the presidency forms them nationally. Every setting is precomputed by
 * analysis/fusion/fusion_plurality.py into viz/public/data/fusion/fusionL<stop>.json.
 * Write-up: docs/analysis/fusion_plurality.md.
 */

/** Senate coalitions: the national deal applied in every state, or each state's own. The presidency is always national. */
export const FUSION_SCOPES = ['national', 'state'] as const;
export type FusionScope = typeof FUSION_SCOPES[number];
export const FUSION_SCOPE_LABELS: Record<FusionScope, string> = { national: 'National', state: 'State by state' };

export const FUSION_RULES = ['electability', 'size'] as const;
export type FusionRule = typeof FUSION_RULES[number];
export const FUSION_RULE_LABELS: Record<FusionRule, string> = {
  electability: 'Most electable', size: 'Largest party',
};

/** How a voter whose own party has no nominee votes: for the nominee they rank highest, or split
 *  across the nominees by how well they fit each party. */
export const FUSION_MODELS = ['rank', 'split'] as const;
export type FusionModel = typeof FUSION_MODELS[number];
export const FUSION_MODEL_LABELS: Record<FusionModel, string> = { rank: 'Next choice', split: 'Split by fit' };

/** Endorsement pull: % of an endorsing party's voters who would not vote for its nominee but do anyway. */
export const FUSION_PULL = ['0', '25', '50'] as const;
export type FusionPull = typeof FUSION_PULL[number];

/** One setting, resolved: Senate seats per state and the national presidential race. */
export interface FusionCell {
  seats: Record<string, number>;
  /** The line holding a Senate majority alone, e.g. ["CON"], or each smallest set of up to three
   *  seat-holding lines that clears it together, e.g. ["STY+CON", "CUP+CON"]. */
  maj: string[];
  /** Per state, in `states` order: resample win shares, full-sample winner, ballot lines, votes by line. */
  st: [Record<string, number>, string, string, string][];
  /** National ballot lines, 'CON:NAT|STY:DSA,PRG'. */
  pl: string;
  /** National votes by line, 'CON=18.9/NAT=22.0;STY=…' (% of all votes). */
  plv: string;
  /** National popular vote, % by nominee party. */
  pv: Record<string, number>;
  /** Plurality winner per state, in `states` order. */
  pw: string[];
  ec: Record<string, number>;
  ew: string | null;
  /** Share of resamples (coalitions formed again in each) each nominee wins the Electoral College; 'none' = nobody. */
  ewDist: Record<string, number>;
  /** % of voters whose favorite party is on each nominee's national line. */
  support: Record<string, number>;
}

type NatRow = [string, string, Record<string, number>, string[], Record<string, number>, string | null,
  Record<string, number>, Record<string, number>];
type StRow = [Record<string, number>, string, string, string, [string, string]];

/** The lazy payload. Distinct outcomes are stored once; `cells` follows `axes` row-major and holds,
 *  per setting, the national row then one row per state. */
export interface FusionData {
  stop: string;
  states: string[];
  abbr: string[];
  axes: [string, (string | number)[]][];
  senateMajority: number;
  bootstrapDraws: number;
  /** % of voters whose favorite (first-choice) party is each party: national, then per state in `states` order. */
  support: Record<string, number>;
  supportSt: Record<string, number>[];
  nat: NatRow[];
  st: StRow[][];
  cells: number[][];
}

export interface FusionSetting {
  scope: FusionScope;
  rule: FusionRule;
  model: FusionModel;
  pull: FusionPull;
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
  const [pl, plv, pv, pw, ec, ew, ewDist, support] = data.nat[row[0]];
  const seats: Record<string, number> = {};
  const st = data.states.map((_, j) => {
    const [dist, point, lines, votes, pair] = data.st[j][row[j + 1]];
    for (const p of pair) seats[p] = (seats[p] ?? 0) + 1;
    return [dist, point, lines, votes] as [Record<string, number>, string, string, string];
  });
  return { seats, maj: majorities(seats, data.senateMajority), st, pl, plv, pv, pw, ec, ew, ewDist, support };
}

/** The outcome at one setting, stable across renders while the setting and payload stay the same. */
export function useFusionCell(data: FusionData | null, s: FusionSetting): FusionCell | undefined {
  const { scope, rule, model, pull } = s;
  return useMemo(() => (data ? fusionCell(data, { scope, rule, model, pull }) : undefined), [data, scope, rule, model, pull]);
}

/** Shared URL state, so a setting chosen on the Senate tab carries to the Presidency and back.
 *  Defaults: national coalitions, most electable nominee, next-choice vote, no endorsement pull. */
export function useFusionSetting() {
  const [scope, setScope] = useUrlState<FusionScope>('fscope', 'national', { allowed: [...FUSION_SCOPES] });
  const [rule, setRule] = useUrlState<FusionRule>('frule', 'electability', { allowed: [...FUSION_RULES] });
  const [model, setModel] = useUrlState<FusionModel>('fmodel', 'rank', { allowed: [...FUSION_MODELS] });
  const [pull, setPull] = useUrlState<FusionPull>('fpull', '0', { allowed: [...FUSION_PULL] });
  const setting: FusionSetting = { scope, rule, model, pull };
  return { setting, setScope, setRule, setModel, setPull };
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

/** How the lines formed, for the views' intro cards. */
export function gatesText(scope: FusionScope = 'national'): string {
  return 'Parties ally with the parties closest to them in factor space, smallest first, until one coalition '
    + (scope === 'national'
      ? 'has a majority of the national vote. The same coalitions run in every state.'
      : 'has a majority of the vote, separately in each state.');
}

/** The party holding a Senate majority alone, or null when it takes a coalition. */
export function majorityParty(maj: string[]): string | null {
  return maj.length && !maj[0].includes('+') ? maj[0] : null;
}

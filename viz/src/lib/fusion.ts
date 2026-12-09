import { useMemo } from 'react';
import { useLazyData, fetchJson } from '../hooks/useDissolve';
import { useUrlState } from '../hooks/useUrlState';
import { partyOrder } from '../constants/parties';
import { DC_FIPS, senateMajority } from './dc';

/**
 * Plurality with fusion endorsements, for the Senate and Presidency views. Coalitions come from
 * analysis/fusion/coalitions.py: every party starts alone, and the two coalitions whose factor-space
 * shapes overlap most merge (each coalition's shape recomputed from all its voters) until no two
 * overlap by the floor; there is no majority target. Voters vote their own party's line,
 * which counts for the nominee it endorses. A party stays on its line when more than half its voters rank
 * the line's nominee above the strongest rival line's nominee, and otherwise moves to that rival's line. Every setting is precomputed by
 * analysis/fusion/fusion_plurality.py into viz/public/data/fusion/fusionL<stop>.json.
 * Write-up: docs/analysis/fusion_plurality.md.
 */

/** Senate coalitions: the national deal applied in every state, or each state's own. The presidency is always national. */
export const FUSION_SCOPES = ['national', 'state'] as const;
export type FusionScope = typeof FUSION_SCOPES[number];
export const FUSION_SCOPE_LABELS: Record<FusionScope, string> = { national: 'National', state: 'State by state' };

/** Least overlap (0-100) two coalitions' shapes need to merge. Each stop is the midpoint of an overlap range
 *  that gives one structure nationally at the 5% stop: two blocs (18.3-23.7), three blocs (23.8-25.2), the
 *  closest pairs only (25.3-31.1). */
export const FUSION_FLOORS = ['21', '24.5', '28'] as const;
export type FusionFloor = typeof FUSION_FLOORS[number];

/** Nominee: the member most acceptable to the line's own voters, by average ballot position or by
 *  how well its shape fits the coalition's. */
export const FUSION_RULES = ['acceptable', 'fit'] as const;
export type FusionRule = typeof FUSION_RULES[number];
export const FUSION_RULE_LABELS: Record<FusionRule, string> = {
  acceptable: 'Most acceptable', fit: 'Best fit',
};

/** How a voter whose own party has no nominee votes: for the nominee they rank highest, or split
 *  across the nominees by how well they fit each party. */
export const FUSION_MODELS = ['rank', 'split'] as const;
export type FusionModel = typeof FUSION_MODELS[number];
export const FUSION_MODEL_LABELS: Record<FusionModel, string> = { rank: 'Next choice', split: 'Split by fit' };

/** Endorsement pull: % of an endorsing party's voters who would not vote for its nominee but do anyway.
 *  100 (the default) is line-following: every voter votes their own party's line; 0-50 are sensitivity stops. */
export const FUSION_PULL = ['0', '25', '50', '100'] as const;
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
  /** How the national coalitions formed, in order. */
  steps: FusionStep[];
  /** How 2024 Harris and Trump voters vote in this race: % of each group's votes per nominee. */
  tv: Record<'Harris' | 'Trump', Record<string, number>>;
}

/** A merger of two coalitions (comma-joined parties) and their shapes' overlap, or a ballot-check
 *  move of one party from one coalition to another. */
export type FusionStep = ['m', string, string, number] | ['v', string, string, string];

type NatRow = [string, string, Record<string, number>, string[], Record<string, number>, string | null,
  Record<string, number>, Record<string, number>, FusionStep[], FusionCell['tv']];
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
  /** Factor order of `shapes` (standardized scores). */
  factors: string[];
  /** Each party's national shape at this turnout stop: weighted mean and covariance of its voters. */
  shapes: Record<string, { mean: number[]; cov: number[][] }>;
  /** Today's parties beside the coalitions. `makeup`: each party's voters by self-identified party (pid)
   *  and by reported 2024 and 2020 presidential vote, as weighted % of all voters (sum over a coalition's
   *  parties, then normalize). `shapes`: Democratic and Republican
   *  identifiers and Harris and Trump voters, on the same scale as `shapes`. */
  twoParty: {
    makeup: Record<string, { pid: Record<string, number>; vote24: Record<string, number>; vote20: Record<string, number> }>;
    shapes: Record<'Democrats' | 'Republicans' | 'Harris voters' | 'Trump voters', { mean: number[]; cov: number[][] }>;
  };
  nat: NatRow[];
  st: StRow[][];
  cells: number[][];
}

export interface FusionSetting {
  scope: FusionScope;
  floor: FusionFloor;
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
  const [pl, plv, pv, pw, ec, ew, ewDist, support, steps, tv] = data.nat[row[0]];
  const seats: Record<string, number> = {};
  const st = data.states.map((_, j) => {
    const [dist, point, lines, votes, pair] = data.st[j][row[j + 1]];
    for (const p of pair) seats[p] = (seats[p] ?? 0) + 1;
    return [dist, point, lines, votes] as [Record<string, number>, string, string, string];
  });
  return { seats, maj: majorities(seats, data.senateMajority), st, pl, plv, pv, pw, ec, ew, ewDist, support, steps, tv };
}

/** The outcome at one setting, stable across renders while the setting and payload stay the same. */
export function useFusionCell(data: FusionData | null, s: FusionSetting): FusionCell | undefined {
  const { scope, floor, rule, model, pull } = s;
  return useMemo(() => (data ? fusionCell(data, { scope, floor, rule, model, pull }) : undefined),
    [data, scope, floor, rule, model, pull]);
}

/** Shared URL state, so a setting chosen on the Senate tab carries to the Presidency and back.
 *  Defaults: national coalitions, overlap floor 21, best-fit nominee, next-choice vote, 100% endorsement
 *  pull (voters follow their party's line). The nominee rule and the vote model have no control on the page; `frule` and `fmodel` in the
 *  URL still reach every precomputed setting. */
export function useFusionSetting() {
  const [scope, setScope] = useUrlState<FusionScope>('fscope', 'national', { allowed: [...FUSION_SCOPES] });
  const [floor, setFloor] = useUrlState<FusionFloor>('ffloor', '21', { allowed: [...FUSION_FLOORS] });
  const [rule, setRule] = useUrlState<FusionRule>('frule', 'fit', { allowed: [...FUSION_RULES] });
  const [model, setModel] = useUrlState<FusionModel>('fmodel', 'rank', { allowed: [...FUSION_MODELS] });
  const [pull, setPull] = useUrlState<FusionPull>('fpull', '100', { allowed: [...FUSION_PULL] });
  const setting: FusionSetting = { scope, floor, rule, model, pull };
  return { setting, setScope, setFloor, setRule, setModel, setPull };
}

/** The payload's Senate side without DC's race, for the Senate view when DC is not a state: DC's
 *  column leaves `states`, `abbr`, `st`, `supportSt` and every cell, and a majority needs 51 of 100.
 *  The national rows stay as built, since DC still votes for president. */
export function fusionSenateWithoutDC(data: FusionData | null, dc: boolean): FusionData | null {
  if (!data || dc) return data;
  const j = data.states.indexOf(DC_FIPS);
  if (j < 0) return data;
  const keep = <T,>(xs: T[]) => xs.filter((_, i) => i !== j);
  return {
    ...data, states: keep(data.states), abbr: keep(data.abbr), st: keep(data.st), supportSt: keep(data.supportSt),
    cells: data.cells.map(r => r.filter((_, k) => k !== j + 1)), senateMajority: senateMajority(false),
  };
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
  return 'Coalitions whose voters share the most factor space merge first, until no two coalitions overlap '
    + 'enough to merge. The candidate with the most votes wins. '
    + (scope === 'national' ? 'The same coalitions run in every state.' : 'Each state forms its own coalitions.');
}

/** The party holding a Senate majority alone, or null when it takes a coalition. */
export function majorityParty(maj: string[]): string | null {
  return maj.length && !maj[0].includes('+') ? maj[0] : null;
}

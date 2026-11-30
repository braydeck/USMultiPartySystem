import { useLazyData, fetchJson } from '../hooks/useDissolve';
import { useUrlState } from '../hooks/useUrlState';
import { PARTY_COLORS } from '../constants/parties';

/**
 * Plurality with fusion endorsements, for the Senate and Presidency views. Every setting is
 * precomputed by analysis/fusion/fusion_plurality.py into viz/public/data/fusion/fusionL<stop>.json;
 * the page only looks a setting up. Write-up: docs/analysis/fusion_plurality.md.
 */

export const FUSION_INPUTS = ['agreement', 'attitude', 'blend'] as const;
export type FusionInput = typeof FUSION_INPUTS[number];
export const FUSION_INPUT_LABELS: Record<FusionInput, string> = {
  agreement: 'Votes', attitude: 'Voters', blend: 'Both',
};
export const FUSION_INPUT_HINTS: Record<FusionInput, string> = {
  agreement: 'Parties endorse partners whose legislators vote the same way on the 37 bills.',
  attitude: 'Parties endorse partners their own voters also partly fit.',
  blend: 'The average of voting record and voter overlap.',
};

export const FUSION_RULES = ['electability', 'size'] as const;
export type FusionRule = typeof FUSION_RULES[number];
export const FUSION_RULE_LABELS: Record<FusionRule, string> = {
  electability: 'Most electable', size: 'Largest party',
};

export const FUSION_W = ['0', '0.25', '0.5', '0.75', '1'] as const;
export type FusionW = typeof FUSION_W[number];
export const FUSION_W_LABELS: Record<FusionW, string> = { '0': '0', '0.25': '¼', '0.5': '½', '0.75': '¾', '1': '1' };
export const FUSION_TAU_LEVELS = ['0', '1', '2', '3', '4', '5', '6'] as const;
export type FusionTau = typeof FUSION_TAU_LEVELS[number];

export type Bloc = 'left' | 'center' | 'right';
export const BLOCS: readonly Bloc[] = ['left', 'center', 'right'];
export const BLOC_LABELS: Record<Bloc, string> = { left: 'Left', center: 'Center', right: 'Right' };

/** One setting: Senate seats per state and the national presidential race. */
export interface FusionCell {
  seats: Record<string, number>;
  blocs: Record<Bloc, number>;
  /** Smallest bloc combinations clearing the Senate majority, e.g. ["right"] or ["left+center", …]. */
  maj: string[];
  /** Per state, in `states` order: resample win shares, full-sample winner, ballot lines. */
  st: [Record<string, number>, string, string][];
  /** National ballot lines. */
  pl: string;
  /** National popular vote, % by nominee party. */
  pv: Record<string, number>;
  /** Plurality winner per state, in `states` order. */
  pw: string[];
  ec: Record<string, number>;
  ew: string | null;
}

export interface FusionData {
  stop: string;
  states: string[];
  abbr: string[];
  taus: Record<FusionInput, number[]>;
  wGrid: number[];
  blocs: Record<Bloc, string[]>;
  senateMajority: number;
  bootstrapDraws: number;
  cells: Record<string, FusionCell>;
}

export interface FusionSetting {
  input: FusionInput;
  rule: FusionRule;
  tau: FusionTau;
  wDSA: FusionW;
  wSTY: FusionW;
}

export const cellKey = (s: FusionSetting) => `${s.input}|${s.rule}|${s.tau}|${s.wDSA}|${s.wSTY}`;

/** Shared URL state, so a setting chosen on the Senate tab carries to the Presidency and back.
 *  Defaults: voting record, most electable nominee, middle threshold, full willingness. */
export function useFusionSetting() {
  const [input, setInput] = useUrlState<FusionInput>('fin', 'agreement', { allowed: [...FUSION_INPUTS] });
  const [rule, setRule] = useUrlState<FusionRule>('frule', 'electability', { allowed: [...FUSION_RULES] });
  const [tau, setTau] = useUrlState<FusionTau>('ftau', '3', { allowed: [...FUSION_TAU_LEVELS] });
  const [wDSA, setWDSA] = useUrlState<FusionW>('fwd', '1', { allowed: [...FUSION_W] });
  const [wSTY, setWSTY] = useUrlState<FusionW>('fws', '1', { allowed: [...FUSION_W] });
  const setting: FusionSetting = { input, rule, tau, wDSA, wSTY };
  return { setting, setInput, setRule, setTau, setWDSA, setWSTY };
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

export function blocOf(blocs: Record<Bloc, string[]>, party: string): Bloc | undefined {
  return BLOCS.find(b => blocs[b].includes(party));
}

/** The bloc holding a majority alone, or null when it takes two. */
export function majorityBloc(maj: string[]): Bloc | null {
  const alone = maj.find(m => !m.includes('+'));
  return (alone as Bloc | undefined) ?? null;
}

/** A bloc takes the colour of its middle party, so it reads as that family of parties. */
export const BLOC_COLORS: Record<Bloc | 'none', string> = {
  left: PARTY_COLORS.LBR, center: PARTY_COLORS.STY, right: PARTY_COLORS.CON, none: '#cbd5e1',
};

/** "Right alone" / "Any two blocs" — the coalitions that clear the majority line. */
export function majorityText(maj: string[]): string {
  if (maj.length === 0) return 'No coalition of blocs clears the majority';
  const alone = maj.filter(m => !m.includes('+'));
  if (alone.length) return `The ${BLOC_LABELS[alone[0] as Bloc].toLowerCase()} bloc holds a majority alone`;
  if (maj.length === 3) return 'No bloc holds a majority alone; any two blocs together do';
  const pairs = maj.map(m => m.split('+').map(b => BLOC_LABELS[b as Bloc].toLowerCase()).join(' + '));
  return `No bloc holds a majority alone; it takes ${pairs.join(' or ')}`;
}

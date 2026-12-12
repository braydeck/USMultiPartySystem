import { VERDICT_STYLE } from '../components/legislation/UnifiedBillTable';

/** Teal for better, magenta for worse: the Legislation verdict tints' text colours. */
export const BETTER = VERDICT_STYLE['Likely Passes'].text;
export const WORSE = VERDICT_STYLE['Likely Fails'].text;

/** One decimal as the rule tables print it. */
export const tenths = (v: number) => Math.round(v * 10);
export const fmt1 = (v: number) => (tenths(v) / 10).toFixed(1);

export const TABLE_SHELL = 'rounded-lg border border-border bg-card overflow-x-auto';
export const SELECTED_ROW = 'bg-blue-50/70';

/** What running its own candidate costs a party: 0 almost nothing, 1 a little, 3 a lot. */
export const COST_LABEL: Record<0 | 1 | 3, string> = { 0: 'Almost nothing', 1: 'A little', 3: 'A lot' };

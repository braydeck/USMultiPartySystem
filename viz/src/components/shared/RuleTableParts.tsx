import type { ReactNode } from 'react';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { VERDICT_STYLE } from '../legislation/UnifiedBillTable';
import { CostPips } from './RuleCards';
import { InfoTip } from './InfoTip';
import { BETTER, WORSE, COST_LABEL, tenths } from '../../lib/ruleTable';

/**
 * Pieces shared by the House and Senate rule tables. Rule names, glyphs and bars stay neutral because
 * the system colours collide with party colours (viz/DECISIONS.md 2026-12-10); rules are told apart by
 * name and description. Advantages and tradeoffs use the Legislation verdict tints.
 */
const TINT = { pro: VERDICT_STYLE['Likely Passes'], con: VERDICT_STYLE['Likely Fails'] };

const NEUTRAL_INK = '#334155';

export function RulePill({ tone, children }: { tone: 'pro' | 'con'; children: ReactNode }) {
  const t = TINT[tone];
  return (
    <Badge variant="outline" className="rounded-md px-2 py-0 text-xs font-semibold whitespace-nowrap"
      style={{ backgroundColor: t.bg, color: t.text, borderColor: t.border }}>
      {children}
    </Badge>
  );
}

/** Bold rule name, its one-line description, and its advantage and tradeoff pills in a row below. */
export function RuleName({ term, desc, pro, con }: { term: string; desc: string; pro: string[]; con: string[] }) {
  return (
    <div className="min-w-[13rem] max-w-[21rem]">
      <div className="text-sm font-bold text-foreground">{term}</div>
      <div className="text-2xs text-muted-foreground leading-snug mt-0.5">{desc}</div>
      <div className="flex flex-wrap gap-1 mt-1.5">
        {pro.map(t => <RulePill key={t} tone="pro">{t}</RulePill>)}
        {con.map(t => <RulePill key={t} tone="con">{t}</RulePill>)}
      </div>
    </div>
  );
}

/** A column header: label, its "?", and a baseline tag on its own line underneath. */
export function ColHead({ label, info, tag, className }: { label: string; info?: ReactNode; tag?: string; className?: string }) {
  return (
    <th scope="col" className={cn('px-3 pt-2.5 pb-1.5 text-left align-bottom text-3xs font-bold uppercase tracking-widest text-muted-foreground', className)}>
      <span>{label}</span>{info && <InfoTip label={`What ${label.toLowerCase()} means`}>{info}</InfoTip>}
      {tag && (
        <span className="mt-1 block w-fit rounded-md border border-border bg-slate-100 px-1.5 text-3xs font-semibold normal-case tracking-normal text-slate-700 whitespace-nowrap">
          {tag}
        </span>
      )}
    </th>
  );
}

/** A value on a short neutral bar, the number at its end. */
export function NeutralBar({ value, max, height = 'h-2.5', shade = 'bg-slate-600', label, children }: {
  value: number; max: number; height?: string; shade?: string; label: string; children?: ReactNode;
}) {
  return (
    <div className="flex items-center gap-2 whitespace-nowrap">
      <div className={cn('w-[90px] shrink-0 rounded-sm bg-slate-100 relative', height)} role="img" aria-label={label}>
        <div className={cn('absolute inset-y-0 left-0 rounded-sm', shade)} style={{ width: `${Math.min(value, max) / max * 100}%` }} />
      </div>
      <span className="text-xs font-semibold tabular-nums text-foreground">{label}</span>
      {children}
    </div>
  );
}

export function CostCell({ cost }: { cost: 0 | 1 | 3 }) {
  return (
    <span className="flex items-center gap-1.5 whitespace-nowrap">
      <CostPips n={cost} color={NEUTRAL_INK} />
      <span className="text-xs text-foreground">{COST_LABEL[cost]}</span>
    </span>
  );
}

/** Difference of two displayed (rounded) values, so the label adds up on the page; lower is better. */
export function Delta({ now, was }: { now: number; was: number }) {
  const d = tenths(now) - tenths(was);
  const sign = d > 0 ? '+' : d < 0 ? '−' : '';
  return (
    <span className="text-3xs font-semibold whitespace-nowrap" style={{ color: d > 0 ? WORSE : d < 0 ? BETTER : undefined }}>
      {sign}{(Math.abs(d) / 10).toFixed(1)} pts
    </span>
  );
}


import type { ReactNode } from 'react';
import { InfoTip } from '../shared/InfoTip';
import { RuleGlyph, type GlyphKind } from '../shared/RuleGlyph';
import {
  ColHead, CostCell, Delta, NeutralBar, RuleName,
  PhoneHead, PhoneRule, PhoneBody, PhoneCost, PHONE_GRID, PHONE_FOOTER,
} from '../shared/RuleTableParts';
import { TABLE_SHELL, SELECTED_ROW, fmt1, COST_LABEL, tenths, BETTER, WORSE } from '../../lib/ruleTable';
import { cn } from '@/lib/utils';
import table from '../../data/houseRuleTable.json';
import currentHouseBaseline from '../../data/currentHouseBaseline.json';

/**
 * The House's six counting setups side by side: wasted votes and seats out of line, each on a short bar,
 * the reserve and local switching under MMP as indented changes to the rule above them. Every figure
 * is the default setting (double or triple map, turnout 5%, ballots ranked 7, DC left out), read from
 * `houseRuleTable.json`, which `analysis/house_rule_cards/house_rule_card_measures.py` writes.
 */
type Wyoming = 'double' | 'triple';
type System = 'stv' | 'list' | 'mmp';

interface Rule { key: System; term: string; desc: string; glyph: GlyphKind; cost: 0 | 1 | 3; pro: string[]; con: string[] }
const RULES: Rule[] = [
  { key: 'stv', term: 'STV', desc: 'Rank candidates. Your vote moves to your next choice until it helps elect someone.',
    glyph: 'rank', cost: 0, pro: ['Later choices count'], con: ['Long ballot'] },
  { key: 'list', term: 'Party List', desc: 'Pick a party. Each party wins seats in line with its share of the district vote.',
    glyph: 'mark', cost: 1, pro: ['One mark'], con: ['Small-party votes elect no one'] },
  { key: 'mmp', term: 'MMP', desc: 'One vote picks your district’s member and your party’s statewide share. Extra seats even it out.',
    glyph: 'mmp', cost: 1, pro: ['One member per district'], con: ['Rewards voting top-two locally'] },
];

const WASTED_MAX = 22;
const OUT_OF_LINE_MAX = 10.5;

export function HouseRuleTable({ wyoming, system, atDefaults, dcOn }: {
  wyoming: Wyoming;
  system: System;
  /** False when the turnout stop, ballot depth, field or dissolve setting differs from what the table was computed at. */
  atDefaults: boolean;
  dcOn: boolean;
}) {
  const t = table[wyoming];
  const o = t.seatsOutOfLine, w = t.wasted;
  const settingsNote = [
    !atDefaults && 'Figures are at the defaults (turnout gap 5%, 7 ranked choices), whatever the settings above say.',
    dcOn && 'Figures leave out DC.',
  ].filter(Boolean).join(' ');
  const note = (text: string) => <>{text}{settingsNote && <> {settingsNote}</>}</>;

  const reserveDef = `States with 10 or more seats fill about a fifth of them statewide. The ${t.statesWithoutReserve} smaller states already elect statewide.`;
  const switchDef = '10% of voters whose party finishes third or lower in their district vote for one of the top two instead. Seats are measured against the choices they gave up.';

  const sub = (label: string, def: string, wasted: ReactNode, outOfLine: number, base: { out: number }) => (
    <tr className="border-b border-border/50 last:border-0">
      <td className="px-3 pb-2 pl-7 text-xs font-semibold text-foreground/80 whitespace-nowrap">{label}<InfoTip label="What this row changes">{def}</InfoTip></td>
      <td />
      <td className="px-3 pb-2">{wasted}</td>
      <td className="px-3 pb-2">
        <NeutralBar value={outOfLine} max={OUT_OF_LINE_MAX} height="h-1.5" shade="bg-slate-400" label={`${fmt1(outOfLine)}%`}>
          <Delta now={outOfLine} was={base.out} />
        </NeutralBar>
      </td>
      <td />
    </tr>
  );
  const wastedBar = (v: number, was: number) => (
    <NeutralBar value={v} max={WASTED_MAX} height="h-1.5" label={`${fmt1(v)}%`}><Delta now={v} was={was} /></NeutralBar>
  );

  const main = (r: Rule, wasted: number, out: number) => (
    <tr className={cn('border-b border-border/50', system === r.key && SELECTED_ROW)}>
      <td className="px-3 py-2.5 align-top"><RuleName term={r.term} desc={r.desc} pro={r.pro} con={r.con} /></td>
      <td className="px-3 py-2.5"><RuleGlyph kind={r.glyph} /></td>
      <td className="px-3 py-2.5"><NeutralBar value={wasted} max={WASTED_MAX} label={`${fmt1(wasted)}%`} /></td>
      <td className="px-3 py-2.5"><NeutralBar value={out} max={OUT_OF_LINE_MAX} shade="bg-slate-400" label={`${fmt1(out)}%`} /></td>
      <td className="px-3 py-2.5"><CostCell cost={r.cost} /></td>
    </tr>
  );
  const [stv, list, mmp] = RULES;

  const wastedInfo = note('Over-votes, plus votes that elect no one the voter marked. Where a rule also counts statewide (the reserve, MMP), a vote that elects no one in its district is not wasted when its first-choice party wins a seat in the state. This is STV’s own standard: an STV ballot moves on through the voter’s rankings until it helps elect someone.');
  const outInfo = note('The share of seats that would change party if every party held its share of first choices. This is Party List’s own standard: a list seats parties by first choices, while STV moves votes on through voters’ rankings and departs from first choices by design.');

  const change = (now: number, was: number) => {
    const d = tenths(now) - tenths(was);
    return (
      <span className="block text-3xs font-semibold" style={{ color: d > 0 ? WORSE : d < 0 ? BETTER : undefined }}>
        {d > 0 ? '+' : d < 0 ? '−' : ''}{(Math.abs(d) / 10).toFixed(1)}
      </span>
    );
  };
  const phoneSub = (label: string, def: string, wasted: ReactNode, outOfLine: number, base: { out: number }) => (
    <div className={cn(PHONE_GRID, 'border-b border-border/50 px-3 py-1.5 pl-8')}>
      <div className="text-2xs font-semibold text-foreground/80">{label}<InfoTip label="What this row changes">{def}</InfoTip></div>
      <div className="text-right text-xs font-semibold tabular-nums">{wasted}</div>
      <div className="text-right text-xs font-semibold tabular-nums">{fmt1(outOfLine)}%{change(outOfLine, base.out)}</div>
      <div />
    </div>
  );
  const phoneMain = (r: Rule, wasted: number, out: number) => (
    <PhoneRule key={r.key} name={r.term} selected={system === r.key}
      cells={[`${fmt1(wasted)}%`, `${fmt1(out)}%`, <PhoneCost key="c" cost={r.cost} />]}>
      <PhoneBody glyph={<RuleGlyph kind={r.glyph} />} desc={r.desc} pro={r.pro} con={r.con}>
        <div className="mt-1.5">Lost by running alone: {COST_LABEL[r.cost].toLowerCase()}</div>
      </PhoneBody>
    </PhoneRule>
  );

  return (
    <>
    <div className="sm:hidden rounded-lg border border-border bg-card">
      <PhoneHead cols={[
        { label: 'Rule' },
        { label: 'Wasted', info: <>{wastedInfo} Today’s House: {Math.round(currentHouseBaseline.wastedShare)}%.</> },
        { label: 'Out of line', info: <>{outInfo} One winner per seat: {Math.round(o.fptpDrawn)}%.</> },
        { label: 'Lost alone', info: 'How much of a small party’s vote is lost when it runs its own candidates.' },
      ]} />
      {phoneMain(stv, w.stv, o.stv)}
      {phoneSub('+ state reserve', reserveDef, <>{fmt1(w.stvReserve)}%{change(w.stvReserve, w.stv)}</>, o.stvReserve, { out: o.stv })}
      {phoneMain(list, w.list, o.list)}
      {phoneSub('+ state reserve', reserveDef, <>{fmt1(w.listReserve)}%{change(w.listReserve, w.list)}</>, o.listReserve, { out: o.list })}
      {phoneMain(mmp, w.mmp, o.mmp)}
      {phoneSub('+ 10% switch locally', switchDef,
        <>{fmt1(t.gaveUpFirstChoice)}%<span className="block text-3xs font-normal text-muted-foreground">give up 1st</span></>,
        o.mmpSwitch, { out: o.mmp })}
      <div className="px-3 py-2 text-3xs text-muted-foreground">{PHONE_FOOTER}</div>
    </div>
    <div className={cn(TABLE_SHELL, 'hidden sm:block')}>
      <table className="w-full min-w-[46rem] border-collapse text-xs">
        <caption className="sr-only">House counting rules compared on wasted votes, seats out of line with first choices, and the cost of running alone</caption>
        <thead>
          <tr className="border-b border-border">
            <ColHead label="Rule" />
            <ColHead label="Ballot" />
            <ColHead label="Wasted votes" tag={`Today: ${Math.round(currentHouseBaseline.wastedShare)}%`}
              info={wastedInfo} />
            <ColHead label="Seats out of line" tag={`One winner per seat: ${Math.round(o.fptpDrawn)}%`}
              info={outInfo} />
            <ColHead label="Lost by running alone" info="How much of a small party’s vote is lost when it runs its own candidates." />
          </tr>
        </thead>
        <tbody>
          {main(stv, w.stv, o.stv)}
          {sub('+ state reserve', reserveDef, wastedBar(w.stvReserve, w.stv), o.stvReserve, { out: o.stv })}
          {main(list, w.list, o.list)}
          {sub('+ state reserve', reserveDef, wastedBar(w.listReserve, w.list), o.listReserve, { out: o.list })}
          {main(mmp, w.mmp, o.mmp)}
          {sub('+ 10% switch locally', switchDef,
            <span className="text-2xs text-foreground/80"><b>{fmt1(t.gaveUpFirstChoice)}%</b> give up their first choice</span>,
            o.mmpSwitch, { out: o.mmp })}
        </tbody>
      </table>
    </div>
    </>
  );
}

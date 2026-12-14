import type { ReactNode } from 'react';
import { InfoTip } from '../shared/InfoTip';
import { RuleGlyph, type GlyphKind } from '../shared/RuleGlyph';
import {
  ColHead, CostCell, RuleName, PhoneHead, PhoneRule, PhoneBody, PHONE_FOOTER,
} from '../shared/RuleTableParts';
import { TABLE_SHELL, SELECTED_ROW, COST_LABEL } from '../../lib/ruleTable';
import { PARTY_COLORS, PARTY_NAMES, F5_ORDER } from '../../constants/parties';
import { cn } from '@/lib/utils';
import fit from '../../data/senateFit.json';

/**
 * The Senate's three counting rules side by side: how each counts, how close the senators it elects sit
 * to their voters (place of the senator's party among the voter's nine, state and country), the chamber
 * it draws, and what a party loses by running its own candidate. The fit columns are the app defaults,
 * read from `senateFit.json` (`analysis/senate_fit/senate_fit.py`); the chamber is the one the page draws.
 */
export type SenateRuleKey = 'condorcet' | 'irv' | 'fusion';

interface Rule { key: SenateRuleKey; term: string; desc: string; glyph: GlyphKind; cost: 0 | 1 | 3; pro: string[]; con: string[] }
const RULES: Rule[] = [
  { key: 'condorcet', term: 'Condorcet', desc: 'Rank candidates. The winner beats every rival head-to-head.',
    glyph: 'pairs', cost: 0, pro: ['Broad acceptability wins'], con: ['Leans to the center'] },
  { key: 'irv', term: 'IRV', desc: 'Rank candidates. Last place drops each round and its votes move on.',
    glyph: 'rounds', cost: 1, pro: ['Seats the most parties'], con: ['Can drop a consensus pick early'] },
  { key: 'fusion', term: 'Plurality + fusion', desc: 'Mark one line. Parties share nominees, and their votes add up.',
    glyph: 'fusion', cost: 3, pro: ['Today’s ballot'], con: ['Needs pre-election deals'] },
];

const nth = (v: number) => `${v.toFixed(1)}th`;

const KEY_LINE = 'How voters rank the senators’ party among all nine: 1st is their own party, 9th their last choice. A party picked at random averages 5th.';
const HOME_INFO = 'Averaged over each state’s voters for their own two senators. It uses each voter’s full order of all nine parties, not the Senate ballot, which lists only the candidates still running.';
const ALL_INFO = 'Averaged over every voter in the country for all 100 senators. A senator who fits their own state can sit far from voters elsewhere.';

function ChamberStrip({ counts, wide }: { counts?: Record<string, number>; wide?: boolean }) {
  const parties = F5_ORDER.filter(p => (counts?.[p] ?? 0) > 0);
  if (!counts || parties.length === 0) return <span className="text-2xs text-muted-foreground">Not drawn at this setting</span>;
  return (
    <div className={wide ? 'w-full max-w-[18rem]' : 'w-[140px]'}>
      <div className="flex h-3.5 gap-0.5" role="img"
        aria-label={parties.map(p => `${PARTY_NAMES[p] ?? p} ${counts[p]}`).join(', ')}>
        {parties.map(p => (
          <div key={p} className="h-full rounded-sm" title={`${PARTY_NAMES[p] ?? p}: ${counts[p]} seats`}
            style={{ flex: counts[p], backgroundColor: PARTY_COLORS[p] ?? '#6b7280' }} />
        ))}
      </div>
      <div className="mt-1 text-3xs text-muted-foreground">{parties.length} of 9 parties seated</div>
    </div>
  );
}

function Place({ value, note }: { value: number; note?: ReactNode }) {
  return (
    <div className="whitespace-nowrap">
      <span className="text-base font-bold tabular-nums text-foreground">{nth(value)}</span>
      <span className="text-2xs text-muted-foreground"> of 9</span>
      {note && <InfoTip label="What this place counts">{note}</InfoTip>}
    </div>
  );
}

export function SenateRuleTable({ active, chambers, atDefaults, fusionAtDefaults, dcOn }: {
  active: SenateRuleKey;
  /** Seats per party in the chamber the page draws, by rule (fusion absent when it has no chamber at this setting). */
  chambers: Partial<Record<SenateRuleKey, Record<string, number>>>;
  /** False when the turnout stop, field or dissolve setting differs from what the fit was computed at. */
  atDefaults: boolean;
  /** False when the fusion settings differ from the defaults the fusion fit was computed at. */
  fusionAtDefaults: boolean;
  dcOn: boolean;
}) {
  const note = (text: string) => [
    text,
    !atDefaults && 'Figures are at the defaults (turnout gap 5%, all nine parties), whatever the settings above say.',
    !fusionAtDefaults && 'Fusion’s figures are at its default coalition settings.',
    dcOn && 'Figures leave out DC.',
  ].filter(Boolean).join(' ');
  const fr = fit.rules;
  const closerNote = `Counting only the closer of each voter’s two senators, IRV places them ${nth(fr.irv.closerOfTwo)}, Condorcet ${nth(fr.condorcet.closerOfTwo)}, and fusion ${nth(fr.fusion.closerOfTwo)}.`;

  const homeInfo = note(HOME_INFO);
  const allInfo = note(ALL_INFO);
  const partiesSeated = (k: SenateRuleKey) => {
    const c = chambers[k];
    return c ? F5_ORDER.filter(p => (c[p] ?? 0) > 0).length : null;
  };

  return (
    <div>
      <p className="mb-2 text-xs leading-snug text-foreground/80">{KEY_LINE}</p>
      <div className="sm:hidden rounded-lg border border-border bg-card">
        <PhoneHead cols={[
          { label: 'Rule' },
          { label: 'Home state', info: homeInfo },
          { label: 'Nationwide', info: allInfo },
          { label: 'Parties', info: 'Parties holding at least one of the 100 seats.' },
        ]} />
        {RULES.map(r => {
          const f = fr[r.key], n = partiesSeated(r.key);
          return (
            <PhoneRule key={r.key} name={r.term} selected={active === r.key}
              cells={[
                nth(f.state), nth(f.country),
                n === null ? '—' : <>{n}<span className="text-2xs font-normal text-muted-foreground"> of 9</span></>,
              ]}>
              <PhoneBody glyph={<RuleGlyph kind={r.glyph} />} desc={r.desc} pro={r.pro} con={r.con}>
                <div className="mt-2"><ChamberStrip counts={chambers[r.key]} wide /></div>
                <div className="mt-1.5">Cost of running its own candidate: {COST_LABEL[r.cost].toLowerCase()}</div>
              </PhoneBody>
            </PhoneRule>
          );
        })}
        <div className="px-3 py-2 text-3xs text-muted-foreground">{PHONE_FOOTER}</div>
      </div>
    <div className={cn(TABLE_SHELL, 'hidden sm:block')}>
      <table className="w-full min-w-[56rem] border-collapse text-xs">
        <caption className="sr-only">Senate counting rules compared on where voters place their senators' party, the chamber each draws, and the cost of running alone</caption>
        <thead>
          <tr className="border-b border-border">
            <ColHead label="Rule" />
            <ColHead label="How it counts" />
            <ColHead label="Rank from home-state voters" info={homeInfo} />
            <ColHead label="Rank from all voters" info={allInfo} />
            <ColHead label="Chamber" />
            <ColHead label="Cost of running its own candidate" info="How much a party’s allies lose when it runs its own candidate." />
          </tr>
        </thead>
        <tbody>
          {RULES.map(r => {
            const f = fr[r.key];
            return (
              <tr key={r.key} className={cn('border-b border-border/50 last:border-0', active === r.key && SELECTED_ROW)}>
                <td className="px-3 py-2.5 align-top"><RuleName term={r.term} desc={r.desc} pro={r.pro} con={r.con} /></td>
                <td className="px-3 py-2.5"><RuleGlyph kind={r.glyph} /></td>
                <td className="px-3 py-2.5">
                  <Place value={f.state} note={r.key === 'irv' ? note(closerNote) : undefined} />
                </td>
                <td className="px-3 py-2.5"><Place value={f.country} /></td>
                <td className="px-3 py-2.5 min-w-[9.5rem]"><ChamberStrip counts={chambers[r.key]} /></td>
                <td className="px-3 py-2.5"><CostCell cost={r.cost} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 pt-2">
        {F5_ORDER.map(p => (
          <span key={p} className="flex items-center gap-1.5 text-3xs text-muted-foreground">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: PARTY_COLORS[p] }} />{PARTY_NAMES[p] ?? p}
          </span>
        ))}
      </div>
    </div>
  );
}

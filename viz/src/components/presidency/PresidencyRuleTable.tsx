import type { ReactNode } from 'react';
import { RuleGlyph, type GlyphKind } from '../shared/RuleGlyph';
import {
  ColHead, CostCell, RuleName, PhoneHead, PhoneRule, PhoneBody, PhoneCost, PHONE_FOOTER,
} from '../shared/RuleTableParts';
import { TABLE_SHELL, SELECTED_ROW, COST_LABEL } from '../../lib/ruleTable';
import { PARTY_COLORS, PARTY_NAMES } from '../../constants/parties';
import { useFusionPresidency } from '../fusion/FusionPresidencyView';
import type { HouseStateEntry } from '../../types';
import { cn } from '@/lib/utils';
import fit from '../../data/presidencyFit.json';

/**
 * The Presidency's three counting rules side by side: how each counts, where voters place the president's
 * party among their nine, who wins at the page's settings, and what a party loses by running its own
 * candidate. Places come from `presidencyFit.json` (`analysis/presidency_fit/presidency_fit.py`), looked up
 * at the live turnout stop; winners are the ones the rest of the page shows.
 */
export type PresidencyRuleKey = 'condorcet' | 'irv' | 'fusion';

interface Rule { key: PresidencyRuleKey; term: string; desc: string; glyph: GlyphKind; cost: 0 | 1 | 3; pro: string[]; con: string[] }
const RULES: Rule[] = [
  { key: 'condorcet', term: 'Condorcet', desc: 'Rank candidates. The winner beats every rival head-to-head.',
    glyph: 'pairs', cost: 0, pro: ['Broad acceptability wins'], con: ['Leans to the center'] },
  { key: 'irv', term: 'IRV', desc: 'Rank candidates. Last place drops each round and its votes move on.',
    glyph: 'rounds', cost: 1, pro: ['Rewards a strong first-choice base'], con: ['Can drop a consensus pick early'] },
  { key: 'fusion', term: 'Plurality + fusion', desc: 'Mark one line. Parties share nominees, and their votes add up.',
    glyph: 'fusion', cost: 3, pro: ['Today’s ballot'], con: ['Needs pre-election deals'] },
];

const nth = (v: number) => `${v.toFixed(1)}th`;
const name = (p: string) => PARTY_NAMES[p] ?? p;

const KEY_LINE = 'How voters rank the president’s party among all nine: 1st is their own party, 9th their last choice. A party picked at random averages 5th.';
const RANK_INFO = 'Averaged over every voter in the country, counting each voter’s full order of all nine parties, not the final ballot. DC’s voters are included.';

interface Row { party: string | null; share?: number | null; shareText?: string }

function Place({ value }: { value: number | null }) {
  if (value === null) return <span className="text-base font-bold text-muted-foreground">—</span>;
  return (
    <div className="whitespace-nowrap">
      <span className="text-base font-bold tabular-nums text-foreground">{nth(value)}</span>
      <span className="text-2xs text-muted-foreground"> of 9</span>
    </div>
  );
}

function Winner({ row }: { row: Row }) {
  if (!row.party) return <span className="text-base font-bold text-muted-foreground">—</span>;
  return (
    <div>
      <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
        <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ backgroundColor: PARTY_COLORS[row.party] ?? '#6b7280' }} />
        {name(row.party)}
      </div>
      {row.share != null && <div className="mt-0.5 text-3xs text-muted-foreground">{row.shareText}</div>}
    </div>
  );
}

export function PresidencyRuleTable({ active, stop, ranked, houseStateMap, fusionAvailable, fullField }: {
  /** Rules the current count highlights: both ranked rules, or fusion. */
  active: PresidencyRuleKey[];
  /** Turnout stop key, '0' to '30'. */
  stop: string;
  /** The page's ranked winners as party codes, with the share of resamples each wins (undefined outside the bootstrap's settings). */
  ranked: { condorcet: { party: string; share?: number }; irv: { party: string; share?: number } };
  houseStateMap: Record<string, HouseStateEntry>;
  /** False when there is no fusion count at the page's settings (Crossover field or parties dissolved). */
  fusionAvailable: boolean;
  /** True when the ballots differ from the full-field ones the places were computed on (dissolved parties or Crossover). */
  fullField: boolean;
}) {
  const { cell, tally } = useFusionPresidency(stop, houseStateMap);
  const places = (fit.stops as Record<string, Record<string, number>>)[stop] ?? {};
  const placeOf = (p: string | null) => (p && places[p] !== undefined ? places[p] : null);
  const rankInfo = [RANK_INFO, fullField && 'Places are for the full field of nine parties, whatever the settings above say.']
    .filter(Boolean).join(' ');

  const fWin = fusionAvailable && tally?.winner ? tally.winner : null;
  const fShare = fWin && cell ? cell.ewDist[fWin] : undefined;
  const rows: Record<PresidencyRuleKey, Row> = {
    condorcet: { party: ranked.condorcet.party, share: ranked.condorcet.share,
      shareText: `wins in ${Math.round((ranked.condorcet.share ?? 0) * 100)}% of resamples` },
    irv: { party: ranked.irv.party, share: ranked.irv.share,
      shareText: `wins in ${Math.round((ranked.irv.share ?? 0) * 100)}% of resamples` },
    fusion: { party: fWin, share: fShare,
      shareText: `wins the Electoral College in ${Math.round((fShare ?? 0) * 100)}% of resamples` },
  };
  const winnerInfo = 'The president each rule elects at the settings below. Resamples redraw the survey respondents and refit the parties 1,000 times.';

  return (
    <div>
      <p className="mb-2 text-xs leading-snug text-foreground/80">{KEY_LINE}</p>
      <div className="sm:hidden rounded-lg border border-border bg-card">
        <PhoneHead cols={[
          { label: 'Rule' },
          { label: 'Rank', info: rankInfo },
          { label: 'Winner', info: winnerInfo },
          { label: 'Cost', info: 'How much a party’s allies lose when it runs its own candidate.' },
        ]} />
        {RULES.map(r => (
          <PhoneRule key={r.key} name={r.term} selected={active.includes(r.key)}
            cells={[
              placeOf(rows[r.key].party) === null ? '—' : nth(placeOf(rows[r.key].party)!),
              <PartyShort key="w" party={rows[r.key].party} />,
              <PhoneCost key="c" cost={r.cost} />,
            ]}>
            <PhoneBody glyph={<RuleGlyph kind={r.glyph} />} desc={r.desc} pro={r.pro} con={r.con}>
              {rows[r.key].party && rows[r.key].share != null && (
                <div className="mt-1.5">{name(rows[r.key].party!)} {rows[r.key].shareText}</div>
              )}
              <div className="mt-1.5">Cost of running its own candidate: {COST_LABEL[r.cost].toLowerCase()}</div>
            </PhoneBody>
          </PhoneRule>
        ))}
        <div className="px-3 py-2 text-3xs text-muted-foreground">{PHONE_FOOTER}</div>
      </div>
      <div className={cn(TABLE_SHELL, 'hidden sm:block')}>
        <table className="w-full min-w-[52rem] border-collapse text-xs">
          <caption className="sr-only">Presidential counting rules compared on where voters place the president’s party, who each elects, and the cost of running alone</caption>
          <thead>
            <tr className="border-b border-border">
              <ColHead label="Rule" />
              <ColHead label="How it counts" />
              <ColHead label="Rank from all voters" info={rankInfo} />
              <ColHead label="Winner" info={winnerInfo} />
              <ColHead label="Cost of running its own candidate" info="How much a party’s allies lose when it runs its own candidate." />
            </tr>
          </thead>
          <tbody>
            {RULES.map(r => (
              <tr key={r.key} className={cn('border-b border-border/50 last:border-0', active.includes(r.key) && SELECTED_ROW)}>
                <td className="px-3 py-2.5 align-top"><RuleName term={r.term} desc={r.desc} pro={r.pro} con={r.con} /></td>
                <td className="px-3 py-2.5"><RuleGlyph kind={r.glyph} /></td>
                <td className="px-3 py-2.5"><Place value={placeOf(rows[r.key].party)} /></td>
                <td className="px-3 py-2.5 min-w-[10rem]"><Winner row={rows[r.key]} /></td>
                <td className="px-3 py-2.5"><CostCell cost={r.cost} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PartyShort({ party }: { party: string | null }): ReactNode {
  if (!party) return '—';
  return (
    <span className="inline-flex items-center justify-end gap-1 text-xs font-semibold">
      <span className="h-2 w-2 shrink-0 rounded-sm" style={{ backgroundColor: PARTY_COLORS[party] ?? '#6b7280' }} />
      <span className="min-w-0 text-right leading-tight">{name(party)}</span>
    </span>
  );
}

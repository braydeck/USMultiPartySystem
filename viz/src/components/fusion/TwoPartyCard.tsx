import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, getContrastText } from '../../constants/parties';
import { overlap, pooled } from '../../lib/coalitionShapes';
import { parseLines, type FusionCell, type FusionData } from '../../lib/fusion';
import { TicketChip } from './BallotLines';

const name = (p: string) => PARTY_NAMES[p] ?? p;
const color = (p: string) => PARTY_COLORS[p] ?? '#6b7280';
const OTHER = '#cbd5e1';

type Key = 'vote24' | 'vote20' | 'pid';
const BARS: { key: Key; label: string; cats: { c: string; fill: string; label?: string }[] }[] = [
  { key: 'vote24', label: '2024 vote', cats: [{ c: 'Harris', fill: color('DEM') }, { c: 'Trump', fill: color('REP') }, { c: 'Other', fill: OTHER }] },
  { key: 'vote20', label: '2020 vote', cats: [{ c: 'Biden', fill: color('DEM') }, { c: 'Trump', fill: color('REP') }, { c: 'Other', fill: OTHER }] },
  { key: 'pid', label: 'Party ID', cats: [{ c: 'Democrat', fill: color('DEM') }, { c: 'Independent', fill: color('IND') },
    { c: 'Republican', fill: color('REP') }, { c: 'Other', fill: OTHER, label: 'Other or not sure' }] },
];

/** Members' makeup on one measure, summed over a coalition's parties (each stored as % of all voters). */
function makeup(data: FusionData, parties: string[], key: Key): Record<string, number> {
  const t: Record<string, number> = {};
  for (const p of parties) for (const [c, v] of Object.entries(data.twoParty.makeup[p]?.[key] ?? {})) t[c] = (t[c] ?? 0) + v;
  return t;
}
const pct = (t: Record<string, number>) => {
  const s = Object.values(t).reduce((a, b) => a + b, 0) || 1;
  return Object.fromEntries(Object.entries(t).map(([c, v]) => [c, (v / s) * 100]));
};

function Stack({ parts }: { parts: { label: string; v: number; fill: string; tag?: string }[] }) {
  return (
    <div className="flex h-4 flex-1 overflow-hidden rounded-sm bg-muted">
      {parts.filter(x => x.v > 0).map(x => (
        <div key={x.label} className="flex items-center justify-center text-4xs font-semibold tabular-nums"
          style={{ width: `${x.v}%`, backgroundColor: x.fill, color: getContrastText(x.fill) }} title={`${x.label}: ${x.v.toFixed(1)}%`}>
          {x.tag && x.v >= 14 ? `${x.tag} ${Math.round(x.v)}` : x.v >= 9 ? `${Math.round(x.v)}` : ''}
        </div>
      ))}
    </div>
  );
}

/**
 * The coalitions beside today's parties: each line's members (voters whose own party is on it) by 2024
 * and 2020 presidential vote and party ID, each coalition's shape overlap with Democratic and Republican
 * identifiers, and how 2024 Harris and Trump voters vote in this race.
 */
export function TwoPartyCard({ data, cell }: { data: FusionData; cell: FusionCell }) {
  const lines = parseLines(cell.pl).map(l => ({ nominee: l.nominee, parties: [l.nominee, ...l.endorsers] }));
  const all = Object.keys(data.twoParty.makeup);
  const total = (key: Key, c: string) => makeup(data, all, key)[c] ?? 0;
  const held = (parties: string[], key: Key, c: string) => ((makeup(data, parties, key)[c] ?? 0) / (total(key, c) || 1)) * 100;
  const sh = data.twoParty.shapes;
  const dr = overlap(sh.Democrats, sh.Republicans);

  const byTrump = [...lines].sort((a, b) => held(b.parties, 'vote24', 'Trump') - held(a.parties, 'vote24', 'Trump'));
  const byHarris = [...lines].sort((a, b) => held(b.parties, 'vote24', 'Harris') - held(a.parties, 'vote24', 'Harris'));
  const rightLine = byTrump[0], leftLine = byHarris[0];
  const headline = rightLine && leftLine && rightLine !== leftLine
    ? `${name(leftLine.nominee)}'s coalition holds ${Math.round(held(leftLine.parties, 'vote24', 'Harris'))}% of Harris voters; `
      + `${name(rightLine.nominee)}'s holds ${Math.round(held(rightLine.parties, 'vote24', 'Trump'))}% of Trump voters.`
    : `${name(rightLine.nominee)}'s coalition holds ${Math.round(held(rightLine.parties, 'vote24', 'Harris'))}% of Harris voters and ${Math.round(held(rightLine.parties, 'vote24', 'Trump'))}% of Trump voters.`;

  return (
    <Card className="p-4 space-y-4">
      <div>
        <h4 className={`${CARD_HEADING} mb-1`}>The Coalitions and Today's Parties</h4>
        <p className="text-sm font-medium text-foreground">{headline}</p>
        <p className={`${CARD_HINT} mt-1 max-w-3xl`}>
          Members are voters whose own party is on the line. Vote and party ID are self-reported in the 2024 CES;
          vote shares count those who reported a vote for president.
        </p>
      </div>

      <div className="space-y-3">
        {lines.map(l => (
          <div key={l.nominee} className="space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <TicketChip nominee={l.nominee} endorsers={l.parties.slice(1)} />
              <span className="text-2xs text-muted-foreground tabular-nums">
                Shape overlap with Democrats {Math.round(overlap(pooled(l.parties, data), sh.Democrats))} · Republicans{' '}
                {Math.round(overlap(pooled(l.parties, data), sh.Republicans))}
              </span>
            </div>
            {BARS.map(b => {
              const p = pct(makeup(data, l.parties, b.key));
              return (
                <div key={b.key} className="flex items-center gap-2">
                  <span className="w-16 shrink-0 text-2xs text-muted-foreground">{b.label}</span>
                  <Stack parts={b.cats.map(c => ({ label: c.label ?? c.c, v: p[c.c] ?? 0, fill: c.fill }))} />
                </div>
              );
            })}
          </div>
        ))}
        <div className="flex flex-wrap gap-x-3 gap-y-1 text-2xs text-muted-foreground">
          {[['Harris, Biden, or Democrat', color('DEM')], ['Independent', color('IND')], ['Trump or Republican', color('REP')],
            ['Other', OTHER]].map(([l, f]) => (
            <span key={l} className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: f }} />{l}</span>
          ))}
        </div>
      </div>

      <div className="space-y-1.5 border-t border-border pt-3">
        <div className={TABLE_HEADER}>How 2024 voters vote in this race</div>
        {(['Harris', 'Trump'] as const).map(g => {
          const t = cell.tv[g];
          const parts = Object.entries(t).sort((a, b) => b[1] - a[1]).map(([p, v]) => ({ label: name(p), v, fill: color(p), tag: p }));
          return (
            <div key={g} className="flex items-center gap-2">
              <span className="w-16 shrink-0 text-2xs text-muted-foreground">{g} voters</span>
              <Stack parts={parts} />
            </div>
          );
        })}
        <p className={CARD_HINT}>
          Segments are each nominee's share of the group's votes. At the default endorsement pull, each voter votes their
          own party's line, which counts for the nominee that line endorses. Self-identified party and past vote play no
          part in it. Shape overlap uses the same 0 to 100 measure coalitions
          merge on; Democrats and Republicans overlap each other by {Math.round(dr)}.
        </p>
      </div>
    </Card>
  );
}

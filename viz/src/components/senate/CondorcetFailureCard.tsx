import { useMemo } from 'react';
import { Card } from '@/components/ui/card';
import { PARTY_COLORS, PARTY_NAMES, SYSTEM_COLORS, partyOrder } from '../../constants/parties';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL, FOOTNOTE } from '../../constants/typography';

interface Matchup { candidateA: string; candidateB: string; margin: number; winner: string }
interface CondState { abbr: string; matchups: Matchup[] }
interface Row { abbr: string; irv: string; cw: string; margin: number }

const party = (code: string) => code.split('_')[0];
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** Party code with its colour swatch; the text stays in the text ink. */
function PartyTag({ p, small }: { p: string; small?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-1 ${small ? 'text-2xs' : 'text-xs'} font-medium text-foreground`} title={name(p)}>
      <span className="inline-block w-2.5 h-2.5 rounded-sm shrink-0" style={{ backgroundColor: PARTY_COLORS[p] ?? '#6b7280' }} />
      {p}
    </span>
  );
}

/** IRV winner (rows) against the Condorcet winner (columns): how many states each pairing covers. */
function PairGrid({ rows }: { rows: Row[] }) {
  const order = partyOrder();
  const irvP = order.filter(p => rows.some(r => party(r.irv) === p));
  const cwP = order.filter(p => rows.some(r => party(r.cw) === p));
  const cell = (a: string, b: string) => rows.filter(r => party(r.irv) === a && party(r.cw) === b);
  const max = Math.max(...irvP.flatMap(a => cwP.map(b => cell(a, b).length)));
  return (
    <div>
      <div className={`${FIELD_LABEL} text-3xs mb-2`}>States by pairing</div>
      <div className="inline-grid gap-0.5" style={{ gridTemplateColumns: `3.5rem repeat(${cwP.length}, 2.75rem)` }}>
        <span className="text-3xs text-muted-foreground self-end leading-tight pb-1">IRV ↓<br />Cond. →</span>
        {cwP.map(b => <span key={b} className="flex justify-center items-end pb-1"><PartyTag p={b} /></span>)}
        {irvP.map(a => (
          <div key={a} className="contents">
            <span className="flex items-center"><PartyTag p={a} /></span>
            {cwP.map(b => {
              const hits = cell(a, b);
              const alpha = Math.round(40 + 120 * hits.length / max).toString(16).padStart(2, '0');
              return (
                <span key={b}
                  className={`h-8 rounded flex items-center justify-center text-xs tabular-nums ${hits.length ? 'font-semibold text-foreground' : 'bg-muted/50'}`}
                  style={hits.length ? { backgroundColor: SYSTEM_COLORS.Condorcet + alpha } : undefined}
                  title={hits.length ? `IRV elects ${name(a)} where ${name(b)} wins head to head: ${hits.map(h => h.abbr).join(', ')}` : undefined}>
                  {hits.length || ''}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

/** Share of voters ranking one of the pair above the other who prefer the Condorcet winner. */
const prefer = (r: Row) => Math.round(50 + r.margin / 2);  // banded on the shown, rounded value

const BANDS: { label: string; test: (pct: number) => boolean }[] = [
  { label: '60% or more', test: pct => pct >= 60 },
  { label: '55 to 60%', test: pct => pct >= 55 && pct < 60 },
  { label: 'Under 55%', test: pct => pct < 55 },
];

/** States grouped by how strongly voters prefer the Condorcet winner to the IRV winner. */
function PreferenceBands({ rows }: { rows: Row[] }) {
  return (
    <div className="min-w-0">
      <div className={`${FIELD_LABEL} text-3xs mb-2`}>Voters preferring the Condorcet winner</div>
      <div className="space-y-3">
        {BANDS.map(band => {
          const inBand = rows.filter(r => band.test(prefer(r)));
          if (!inBand.length) return null;
          return (
            <div key={band.label} className="grid gap-x-4 gap-y-1.5 sm:grid-cols-[6rem_1fr]">
              <div className="pt-1.5">
                <div className="text-sm font-semibold text-foreground">{band.label}</div>
                <div className="text-2xs text-muted-foreground">{inBand.length} state{inBand.length === 1 ? '' : 's'}</div>
              </div>
              <div className="grid gap-1.5 grid-cols-[repeat(auto-fill,minmax(6.5rem,1fr))]">
                {inBand.map(r => (
                  <div key={r.abbr} className="rounded-md border border-border/70 px-2 py-1.5"
                    title={`${r.abbr}: IRV elects ${name(party(r.irv))}; ${prefer(r)}% of voters who rank one above the other prefer ${name(party(r.cw))}`}>
                    <div className="flex items-baseline justify-between">
                      <span className="text-xs font-semibold text-foreground">{r.abbr}</span>
                      <span className="text-xs tabular-nums text-foreground">{prefer(r)}%</span>
                    </div>
                    <div className="flex items-center gap-1 mt-0.5 text-2xs text-muted-foreground">
                      <PartyTag p={party(r.irv)} small />→<PartyTag p={party(r.cw)} small />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * States where IRV elects a finalist whom the Condorcet winner, the finalist who beats every rival
 * one-on-one, beats head to head. Both read the same full-sample ballots: the head-to-head file for
 * the Condorcet winner and the margin, the round-by-round file for the IRV winner.
 */
export function CondorcetFailureCard({ cond, irv }: {
  cond: { states: Record<string, CondState> };
  irv: { states: Record<string, { winner: string }> };
}) {
  const { rows, withWinner, cycles } = useMemo(() => {
    const rows: Row[] = [];
    let withWinner = 0, cycles = 0;
    for (const [fips, s] of Object.entries(cond.states)) {
      const iw = irv.states[fips]?.winner;
      if (!iw) continue;
      const cands = new Set(s.matchups.flatMap(m => [m.candidateA, m.candidateB]));
      const wins: Record<string, number> = {};
      for (const m of s.matchups) wins[m.winner] = (wins[m.winner] ?? 0) + 1;
      const cw = [...cands].find(c => wins[c] === cands.size - 1);
      if (!cw) { cycles += 1; continue; }
      withWinner += 1;
      if (party(cw) === party(iw)) continue;
      const m = s.matchups.find(x => new Set([x.candidateA, x.candidateB, cw, iw]).size === 2);
      rows.push({ abbr: s.abbr, irv: iw, cw, margin: m?.margin ?? 0 });
    }
    rows.sort((a, b) => b.margin - a.margin || a.abbr.localeCompare(b.abbr));
    return { rows, withWinner, cycles };
  }, [cond, irv]);

  return (
    <Card className="p-4 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center gap-x-5 gap-y-2">
        <div className="shrink-0">
          <div className="text-3xl font-bold tabular-nums text-foreground leading-none">
            {rows.length}<span className="text-lg font-semibold text-muted-foreground"> of {withWinner}</span>
          </div>
          <div className="text-2xs text-muted-foreground mt-1">states</div>
        </div>
        <div>
          <h4 className={`${CARD_HEADING} mb-1`}>Where IRV Elects Someone Condorcet Would Not</h4>
          <p className={`${CARD_HINT} max-w-2xl`}>
            In these states, IRV elects a senator whom another finalist beats head to head. IRV can
            eliminate that finalist before transfers reach them. In Scottish council elections with four
            or more competitive parties, the two rules pick different parties in about 1 in 5 wards.
          </p>
        </div>
      </div>

      {rows.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[auto_1fr] pt-3 border-t border-border/50">
          <PairGrid rows={rows} />
          <PreferenceBands rows={rows} />
        </div>
      )}

      <p className={FOOTNOTE}>
        Shares count only voters who rank one of the two finalists above the other. Each tile reads IRV
        winner → Condorcet winner. Scottish rate: 1,070 council wards, 2007 to 2022, counted by party, with
        incomplete ballots extended from voters who share the same first choice.
        {cycles > 0 && ` ${cycles} state${cycles === 1 ? ' has' : 's have'} no finalist who beats every rival and ${cycles === 1 ? 'is' : 'are'} left out.`}
      </p>
    </Card>
  );
}

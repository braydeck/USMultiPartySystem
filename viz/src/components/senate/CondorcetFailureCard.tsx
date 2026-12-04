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
function PartyTag({ p }: { p: string }) {
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-foreground" title={name(p)}>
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

/** One row per state, sorted by how far the Condorcet winner beats the IRV winner. */
function MarginBars({ rows }: { rows: Row[] }) {
  const top = Math.max(10, Math.ceil(Math.max(...rows.map(r => r.margin)) / 10) * 10);
  const ticks = Array.from({ length: top / 10 + 1 }, (_, i) => i * 10);
  const cols = 'grid-cols-[2.75rem_3.25rem_0.75rem_3.25rem_1fr_2.5rem]';
  return (
    <div className="min-w-0">
      <div className={`grid ${cols} gap-x-1.5 items-end mb-1`}>
        <span className={`${FIELD_LABEL} text-3xs`}>State</span>
        <span className={`${FIELD_LABEL} text-3xs`}>IRV</span>
        <span />
        <span className={`${FIELD_LABEL} text-3xs`}>Cond.</span>
        <span className="relative h-3 text-3xs text-muted-foreground tabular-nums">
          {ticks.map(t => (
            <span key={t} className={`absolute ${t === 0 ? '' : t === top ? '-translate-x-full' : '-translate-x-1/2'}`}
              style={{ left: `${(t / top) * 100}%` }}>{t}</span>
          ))}
        </span>
        <span className={`${FIELD_LABEL} text-3xs text-right`}>Pts</span>
      </div>
      {rows.map(r => (
        <div key={r.abbr} className={`grid ${cols} gap-x-1.5 items-center h-6 rounded hover:bg-muted/50`}
          title={`${r.abbr}: IRV elects ${name(party(r.irv))}; ${name(party(r.cw))} beats ${name(party(r.irv))} head to head by ${r.margin.toFixed(1)} points`}>
          <span className="text-xs font-semibold text-foreground">{r.abbr}</span>
          <PartyTag p={party(r.irv)} />
          <span className="text-xs text-muted-foreground text-center">→</span>
          <PartyTag p={party(r.cw)} />
          <span className="relative h-full flex items-center">
            {ticks.slice(1).map(t => (
              <span key={t} className="absolute inset-y-0 border-l border-border/60" style={{ left: `${(t / top) * 100}%` }} />
            ))}
            <span className="relative h-2.5 rounded-r" style={{ width: `${(r.margin / top) * 100}%`, backgroundColor: SYSTEM_COLORS.Condorcet }} />
          </span>
          <span className="text-xs tabular-nums text-right text-foreground">{r.margin.toFixed(1)}</span>
        </div>
      ))}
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
            eliminate that finalist before transfers reach them.
          </p>
        </div>
      </div>

      {rows.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[auto_1fr] pt-3 border-t border-border/50">
          <PairGrid rows={rows} />
          <MarginBars rows={rows} />
        </div>
      )}

      <p className={FOOTNOTE}>
        Points are the Condorcet winner&apos;s margin over the IRV winner among ballots ranking one above
        the other.
        {cycles > 0 && ` ${cycles} state${cycles === 1 ? ' has' : 's have'} no finalist who beats every rival and ${cycles === 1 ? 'is' : 'are'} left out.`}
      </p>
    </Card>
  );
}

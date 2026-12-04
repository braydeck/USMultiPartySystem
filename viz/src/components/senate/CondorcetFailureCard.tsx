import { useMemo } from 'react';
import { Card } from '@/components/ui/card';
import { PARTY_COLORS, PARTY_NAMES, getContrastText } from '../../constants/parties';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL, FOOTNOTE } from '../../constants/typography';

interface Matchup { candidateA: string; candidateB: string; margin: number; winner: string }
interface CondState { abbr: string; matchups: Matchup[] }

const party = (code: string) => code.split('_')[0];

function Pill({ code }: { code: string }) {
  const p = party(code), c = PARTY_COLORS[p] ?? '#6b7280';
  return (
    <span className="inline-block text-3xs font-bold rounded px-1.5 py-0.5 tabular-nums chip-text"
      style={{ backgroundColor: c, color: getContrastText(c) }} title={PARTY_NAMES[p] ?? p}>{p}</span>
  );
}

/**
 * States where IRV elects a finalist whom the Condorcet winner, the finalist who beats every rival
 * one-on-one, beats head to head. Both counts read the same full-sample ballots: the head-to-head
 * file for the Condorcet winner and the margin, the round-by-round file for the IRV winner.
 */
export function CondorcetFailureCard({ cond, irv }: {
  cond: { states: Record<string, CondState> };
  irv: { states: Record<string, { winner: string }> };
}) {
  const { rows, withWinner, cycles, pairs } = useMemo(() => {
    const rows: { abbr: string; irv: string; cw: string; margin: number }[] = [];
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
    const byPair: Record<string, { irv: string; cw: string; n: number }> = {};
    for (const r of rows) {
      const k = `${party(r.irv)}>${party(r.cw)}`;
      (byPair[k] ??= { irv: r.irv, cw: r.cw, n: 0 }).n += 1;
    }
    return { rows, withWinner, cycles, pairs: Object.values(byPair).sort((a, b) => b.n - a.n) };
  }, [cond, irv]);

  return (
    <Card className="p-4 space-y-3">
      <div>
        <h4 className={`${CARD_HEADING} mb-1`}>Where IRV Elects Someone Condorcet Would Not</h4>
        <p className="text-sm text-foreground">
          In <span className="font-semibold">{rows.length} of {withWinner}</span> states, IRV elects a
          senator whom another finalist beats head to head.
        </p>
        <p className={`${CARD_HINT} mt-1`}>
          IRV can eliminate the finalist most voters prefer to every rival before transfers reach that
          finalist. Margins are points of the head-to-head vote.
        </p>
      </div>

      {pairs.length > 0 && (
        <div className="flex flex-wrap gap-x-4 gap-y-1.5">
          {pairs.map(p => (
            <span key={`${p.irv}${p.cw}`} className="flex items-center gap-1 text-2xs text-muted-foreground">
              IRV elects <Pill code={p.irv} /> where <Pill code={p.cw} /> wins head to head
              <span className="font-semibold text-foreground tabular-nums">· {p.n}</span>
            </span>
          ))}
        </div>
      )}

      {rows.length > 0 && (
        <div className="pt-2 border-t border-border/50">
          <div className={`${FIELD_LABEL} text-3xs mb-1`}>State · IRV winner · Condorcet winner · margin</div>
          <div className="columns-1 sm:columns-2 lg:columns-3 gap-x-6">
            {rows.map(r => (
              <div key={r.abbr} className="break-inside-avoid grid grid-cols-[2.5rem_2.75rem_2.75rem_3rem] gap-x-2 items-center py-0.5 text-xs">
                <span className="font-semibold text-foreground">{r.abbr}</span>
                <Pill code={r.irv} />
                <Pill code={r.cw} />
                <span className="text-right tabular-nums text-foreground">+{r.margin.toFixed(1)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {cycles > 0 && (
        <p className={FOOTNOTE}>
          {cycles} state{cycles === 1 ? ' has' : 's have'} no finalist who beats every rival, so no
          Condorcet winner to miss; {cycles === 1 ? 'it is' : 'they are'} left out of the count.
        </p>
      )}
    </Card>
  );
}

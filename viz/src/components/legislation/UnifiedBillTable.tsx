import { useState, useMemo } from 'react';
import type { VoteModelRow, CandidateVoteRow } from '../../types';
import { getBlendColor, getPrimaryParty } from '../../constants/parties';
import type { VoteMode, HouseSystem } from '../../constants/labels';
import { blocOutcome, passProbability, houseProbField, presSigns, type SeatMap } from './voteBloc';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { SIGNAL } from '../../lib/bam';

interface Props {
  houseRows: VoteModelRow[];
  senateRows: VoteModelRow[];
  pipeline: 'rawMulti' | 'factorDev';
  senateMethod: 'condorcet' | 'irv';
  presWinner: string;
  wyoming?: 'double' | 'triple';
  system?: HouseSystem;
  voteModel?: VoteMode;
  candidateVotes?: CandidateVoteRow[];
  houseSeats?: SeatMap;
  senateSeats?: SeatMap;
  depth?: string;
  reserve?: string;
  /** Compute every passage chance from the seat maps instead of the precomputed columns (which
   *  are built with DC as a state). */
  fromSeats?: boolean;
}

const SENATE_PROB_FIELD: Record<string, keyof VoteModelRow> = {
  'rawMulti+condorcet':  'condRawMultiProbPass',
  'rawMulti+irv':        'irvRawMultiProbPass',
  'factorDev+condorcet': 'condFDProbPass',
  'factorDev+irv':       'irvFDProbPass',
};

// Crossover only: the party-line side resolves through presSignOf against `presWinner`, the
// president this table already names in its own column header.
const FD_SIGN_FIELD: Record<string, keyof VoteModelRow> = {
  'factorDev+condorcet': 'presFDCondSigns',
  'factorDev+irv':       'presFDIRVSigns',
};

const FD_PCT_FIELD: Record<string, keyof VoteModelRow> = {
  'factorDev+condorcet': 'presFDCondPct',
  'factorDev+irv':       'presFDIRVPct',
};

export type VerdictLabel =
  | 'Clearly Passes' | 'Likely Passes'   | 'Possibly Passes'
  | 'Tossup'
  | 'Possibly Fails' | 'Likely Fails'    | 'Clearly Fails';

export const VERDICT_STYLE: Record<string, { bg: string; text: string; border: string }> = {
  // bam poles (src/lib/bam.ts SIGNAL): teal passes, magenta fails, slate tossup
  'Clearly Passes': { bg: '#c8e6e0', text: '#134e4a', border: '#4fa89b' },
  'Likely Passes':  { bg: '#e3f2ef', text: '#134e4a', border: '#8fccc2' },
  'Possibly Passes':{ bg: '#f0f8f6', text: '#2b7a70', border: '#c8e6e0' },
  'Tossup':         { bg: '#f8fafc', text: '#475569', border: '#cbd5e1' },
  'Possibly Fails': { bg: '#faf3f7', text: '#a5477f', border: '#e7c8db' },
  'Likely Fails':   { bg: '#f4e4ed', text: '#7a1f58', border: '#c884ab' },
  'Clearly Fails':  { bg: '#e7c8db', text: '#4d0d33', border: '#a5477f' },
};

/** Single-estimate: 45–55% is a tossup zone. Multi-estimate: straddles 50% → tossup. */
export function getBayesianLabel(probs: (number | undefined)[]): VerdictLabel | '' {
  const valid = probs.filter((p): p is number => p !== undefined && p !== null);
  if (valid.length === 0) return '';
  const lo   = Math.min(...valid);
  const hi   = Math.max(...valid);
  const mean = valid.reduce((a, b) => a + b, 0) / valid.length;
  const tossup = (lo < 0.50 && hi > 0.50) ||
                 (valid.length === 1 && mean >= 0.45 && mean <= 0.55);
  if (tossup) return 'Tossup';
  if (mean > 0.50) {
    if (mean >= 0.80) return 'Clearly Passes';
    if (mean >= 0.65) return 'Likely Passes';
    return 'Possibly Passes';
  } else {
    if (mean <= 0.20) return 'Clearly Fails';
    if (mean <= 0.35) return 'Likely Fails';
    return 'Possibly Fails';
  }
}

export function getDirection(label: VerdictLabel | ''): 'pass' | 'fail' | 'uncertain' {
  if (label.includes('Passes')) return 'pass';
  if (label.includes('Fails'))  return 'fail';
  return 'uncertain';
}

export function VerdictBadge({ label }: { label: VerdictLabel | '' }) {
  if (!label) return <span className="text-muted-foreground text-xs">—</span>;
  const s = VERDICT_STYLE[label];
  return (
    <Badge
      variant="outline"
      className="whitespace-nowrap"
      style={{ backgroundColor: s.bg, color: s.text, borderColor: s.border }}
    >
      {label}
    </Badge>
  );
}

/** President sign/veto with the same graded confidence bands as the pass/fail verdicts —
 *  the sign chance is the winning party's support level, so it carries the same uncertainty.
 *  Reuses getBayesianLabel for both the grade and the color, relabeled Signs/Vetoes. */
export function SignBadge({ prob }: { prob: number | undefined }) {
  const base = getBayesianLabel([prob]);
  if (!base) return <span className="text-muted-foreground text-xs">—</span>;
  const label = base.replace('Passes', 'Signs').replace('Fails', 'Vetoes');
  const s = VERDICT_STYLE[base];
  return (
    <Badge
      variant="outline"
      className="whitespace-nowrap"
      style={{ backgroundColor: s.bg, color: s.text, borderColor: s.border }}
    >
      {label}
    </Badge>
  );
}

/** Whipped mode: a deterministic verdict (no probability spread), styled with the Clearly bands. */
export function WhippedBadge({ pass, kind }: { pass: boolean; kind: 'pass' | 'sign' }) {
  const label = kind === 'sign' ? (pass ? 'Signs' : 'Vetoes') : (pass ? 'Passes' : 'Fails');
  const s = VERDICT_STYLE[pass ? 'Clearly Passes' : 'Clearly Fails'];
  return (
    <Badge variant="outline" className="whitespace-nowrap"
      style={{ backgroundColor: s.bg, color: s.text, borderColor: s.border }}>
      {label}
    </Badge>
  );
}

function ProbBar({ prob }: { prob: number | undefined }) {
  if (prob === undefined || prob === null) return <span className="text-slate-300 text-xs">—</span>;
  const pct   = Math.round(prob * 100);
  const color = prob > 0.65 ? SIGNAL.yesStrong : prob > 0.50 ? SIGNAL.yes : prob > 0.35 ? SIGNAL.neutral : SIGNAL.no;
  return (
    <div className="flex items-center gap-1.5 min-w-[90px]">
      <div className="flex-1 h-1.5 bg-slate-200 rounded-full overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
      <span className="text-xs font-mono w-7 text-right" style={{ color }}>{pct}%</span>
    </div>
  );
}

type SortKey = 'congress' | 'bill' | 'house' | 'senate' | 'pres';

/** A bill likely to pass both chambers: 65% or more in each (Likely or Clearly Passes). */
const LIKELY = 0.65;
const GRID = 'md:grid-cols-[1fr_150px_150px_150px]';

export function UnifiedBillTable({ houseRows, senateRows, pipeline, senateMethod, presWinner, wyoming = 'double',
                                   system = 'stv', voteModel = 'free', candidateVotes = [], houseSeats = {}, senateSeats = {},
                                   depth, reserve, fromSeats = false }: Props) {
  const [domain, setDomain] = useState<string>('All');
  const [sort, setSort] = useState<{ key: SortKey; dir: 'asc' | 'desc' }>({ key: 'congress', dir: 'desc' });
  const whipped = voteModel === 'whipped';

  const combo          = `${pipeline}+${senateMethod}`;
  const senateProbField = SENATE_PROB_FIELD[combo];
  const houseField      = fromSeats ? undefined : houseProbField(system, pipeline, wyoming, { depth, reserve });
  const isFD            = pipeline === 'factorDev';
  const presParty       = getPrimaryParty(presWinner);
  const fdSignField     = FD_SIGN_FIELD[combo] ?? 'presFDCondSigns';
  const fdPctField      = FD_PCT_FIELD[combo] ?? 'presFDCondPct';
  const presColor       = getBlendColor(presWinner);
  const presLabel       = `President: ${getPrimaryParty(presWinner)}`;

  const houseByVar  = useMemo(() => Object.fromEntries(houseRows.map(r => [r.variable, r])),  [houseRows]);
  const senateByVar = useMemo(() => Object.fromEntries(senateRows.map(r => [r.variable, r])), [senateRows]);
  const candByVar   = useMemo(() => Object.fromEntries(candidateVotes.map(r => [r.variable, r])), [candidateVotes]);

  const allVars = useMemo(() => {
    const vars = new Set([...houseRows.map(r => r.variable), ...senateRows.map(r => r.variable)]);
    return Array.from(vars);
  }, [houseRows, senateRows]);

  const domains = useMemo(() => {
    const d = new Set<string>();
    for (const r of [...houseRows, ...senateRows]) d.add(r.domain);
    return ['All', ...Array.from(d).sort()];
  }, [houseRows, senateRows]);

  // Build per-bill row data: House/Senate pass probabilities + the president's sign chance.
  const rows = useMemo(() => {
    return allVars
      .filter(v => domain === 'All' || (houseByVar[v] ?? senateByVar[v])?.domain === domain)
      .map(variable => {
        const hr = houseByVar[variable];
        const sr = senateByVar[variable];
        const ref = hr ?? sr;
        if (whipped) {
          // Deterministic bloc verdicts. Bars show the yes-seat share; badges show PASS/FAIL.
          const cb = candByVar[variable];
          const house = cb ? blocOutcome(cb, houseSeats) : { share: undefined as number | undefined, pass: false };
          const senate = cb ? blocOutcome(cb, senateSeats) : { share: undefined as number | undefined, pass: false };
          const sign = cb ? presSigns(cb, presWinner) : false;
          const presSupport = cb ? (cb.parties[getPrimaryParty(presWinner)]?.observedPct ?? undefined) : undefined;
          return {
            variable, ref,
            // Passing both chambers first, then the weaker chamber's yes-seat share.
            congress: (house.pass && senate.pass ? 1 : 0) + Math.min(house.share ?? 0, senate.share ?? 0) / 100,
            likely: house.pass && senate.pass,
            houseProb: house.share, senateProb: senate.share,
            signs: '', presPct: presSupport,
            presProb: presSupport !== undefined ? presSupport / 100 : undefined,
            housePass: house.pass, senatePass: senate.pass, presSign: sign,
          };
        }
        const houseProb  = houseField
          ? hr?.[houseField] as number | undefined
          : candByVar[variable] ? passProbability(candByVar[variable], houseSeats) : undefined;
        const senateProb = fromSeats
          ? (candByVar[variable] ? passProbability(candByVar[variable], senateSeats) : undefined)
          : sr?.[senateProbField] as number | undefined;
        // See VoteModelRow.presSignsByParty: keyed on `presWinner`, the president this table
        // names in its own header, not on the fixed columns' full-depth winners.
        const signs      = (isFD ? (sr?.[fdSignField] as string | undefined) : sr?.presSignsByParty?.[presParty]) ?? '';
        const presPct    = isFD ? (sr?.[fdPctField] as number | undefined) : sr?.presPctByParty?.[presParty];
        // The president's coalition-support % is the chance they sign (>50% → signs).
        const presProb   = presPct !== undefined ? presPct / 100 : undefined;
        // A bill passes Congress only as easily as its harder chamber.
        const both = [houseProb, senateProb].filter((x): x is number => x != null);
        const congress = both.length ? Math.min(...both) : undefined;
        return { variable, ref, houseProb, senateProb, signs, presPct, presProb, congress,
                 likely: congress !== undefined && congress >= LIKELY,
                 housePass: undefined as boolean | undefined, senatePass: undefined as boolean | undefined, presSign: undefined as boolean | undefined };
      })
      .filter((r): r is typeof r & { ref: VoteModelRow } => !!r.ref);
  }, [allVars, domain, houseByVar, senateByVar, candByVar, houseField, senateProbField, fdSignField, fdPctField, isFD, presParty, whipped, houseSeats, senateSeats, presWinner, fromSeats]);

  const sorted = useMemo(() => {
    const arr = [...rows];
    const dir = sort.dir === 'desc' ? -1 : 1;
    if (sort.key === 'bill') {
      arr.sort((a, b) => dir * a.ref.question.localeCompare(b.ref.question));
      return arr;
    }
    const pick = (r: typeof rows[number]) =>
      sort.key === 'congress' ? r.congress : sort.key === 'house' ? r.houseProb : sort.key === 'senate' ? r.senateProb : r.presPct;
    arr.sort((a, b) => {
      const av = pick(a), bv = pick(b);
      if (av == null && bv == null) return 0;
      if (av == null) return 1;   // undefined always sorts to the bottom
      if (bv == null) return -1;
      return dir * (av - bv);
    });
    return arr;
  }, [rows, sort]);

  // Issue areas, the highest share of bills likely to pass both chambers first; bills keep the
  // chosen sort inside each area.
  const groups = useMemo(() => {
    const by: Record<string, typeof sorted> = {};
    for (const r of sorted) (by[r.ref.domain] ??= []).push(r);
    const mean = (rs: typeof sorted) => rs.reduce((a, r) => a + (r.congress ?? 0), 0) / rs.length;
    return Object.entries(by)
      .map(([name, rs]) => ({ name, rows: rs, likely: rs.filter(r => r.likely).length, mean: mean(rs) }))
      .sort((a, b) => b.likely / b.rows.length - a.likely / a.rows.length || b.mean - a.mean || a.name.localeCompare(b.name));
  }, [sorted]);

  function toggleSort(key: SortKey) {
    setSort(s => s.key === key ? { key, dir: s.dir === 'desc' ? 'asc' : 'desc' } : { key, dir: 'desc' });
  }
  const arrow = (key: SortKey) => sort.key === key ? (sort.dir === 'desc' ? ' ↓' : ' ↑') : '';
  const sortBtn = (key: SortKey, label: string, extra = '') =>
    <button
      type="button"
      onClick={() => toggleSort(key)}
      className={`uppercase tracking-widest hover:text-foreground transition-colors ${sort.key === key ? 'text-foreground font-semibold' : ''} ${extra}`}
    >
      {label}{arrow(key)}
    </button>;

  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-4">
        {domains.map(d => (
          <Button
            key={d}
            onClick={() => setDomain(d)}
            variant={domain === d ? 'default' : 'secondary'}
            size="sm"
          >
            {d}
          </Button>
        ))}
      </div>

      <div className={`hidden md:grid grid-cols-[1fr_150px_150px_150px] gap-x-3 items-center px-3 py-1 text-xs text-muted-foreground border-b border-border mb-1`}>
        <span className="flex items-baseline gap-3">
          {sortBtn('bill', 'Bill', 'text-left')}
          {sortBtn('congress', 'Both chambers', 'text-left')}
        </span>
        {sortBtn('house', 'House')}
        {sortBtn('senate', 'Senate')}
        <button
          type="button"
          onClick={() => toggleSort('pres')}
          className="uppercase tracking-widest truncate font-bold hover:opacity-80 transition-opacity"
          style={{ color: presColor }}
          title={presWinner}
        >
          {presLabel}{arrow('pres')}
        </button>
      </div>

      <div className="space-y-5">
        {groups.map(g => (
        <div key={g.name}>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 px-3 pb-1.5 mb-1 border-b border-border/60">
            <h5 className="text-sm font-semibold text-foreground">{g.name}</h5>
            <span className="text-xs text-muted-foreground tabular-nums">
              {g.likely} of {g.rows.length} {whipped ? 'pass' : 'likely to pass'} both chambers
            </span>
          </div>
          <div className="space-y-0.5">
        {g.rows.map(({ variable, ref, houseProb, senateProb, presProb, housePass, senatePass, presSign }) => {
          const houseLabel   = getBayesianLabel([houseProb]);
          const senateLabel  = getBayesianLabel([senateProb]);

          const chamberSplit = whipped
            ? (housePass !== senatePass)
            : (getDirection(houseLabel) !== 'uncertain' &&
               getDirection(senateLabel) !== 'uncertain' &&
               getDirection(houseLabel) !== getDirection(senateLabel));

          return (
            <div
              key={variable}
              className={`flex flex-col md:grid ${GRID} gap-x-3 items-start md:items-center py-2 px-3 rounded text-sm ${
                chamberSplit
                  ? 'bg-amber-50 border border-amber-200'
                  : 'bg-white border border-border/50 hover:bg-slate-50'
              }`}
            >
              <div className="min-w-0">
                <span className="text-foreground">{ref.question}</span>
              </div>

              <div className="mt-2 md:mt-0 w-full flex items-center justify-between gap-3 border-t border-border/40 pt-2 md:border-0 md:pt-0 md:block">
                <span className="md:hidden text-xs font-semibold text-muted-foreground uppercase tracking-wide shrink-0">House</span>
                <div className="flex flex-col gap-1 items-end md:items-start">
                  <ProbBar prob={houseProb} />
                  {whipped ? <WhippedBadge pass={!!housePass} kind="pass" /> : <VerdictBadge label={houseLabel} />}
                </div>
              </div>

              <div className="mt-2 md:mt-0 w-full flex items-center justify-between gap-3 border-t border-border/40 pt-2 md:border-0 md:pt-0 md:block">
                <span className="md:hidden text-xs font-semibold text-muted-foreground uppercase tracking-wide shrink-0">Senate</span>
                <div className="flex flex-col gap-1 items-end md:items-start">
                  <ProbBar prob={senateProb} />
                  {whipped ? <WhippedBadge pass={!!senatePass} kind="pass" /> : <VerdictBadge label={senateLabel} />}
                </div>
              </div>

              <div className="mt-2 md:mt-0 w-full flex items-center justify-between gap-3 border-t border-border/40 pt-2 md:border-0 md:pt-0 md:block">
                <span className="md:hidden text-xs font-semibold uppercase tracking-wide shrink-0" style={{ color: presColor }}>{presLabel}</span>
                {presProb !== undefined ? (
                  <div className="flex flex-col gap-1 items-end md:items-start">
                    <ProbBar prob={presProb} />
                    {whipped ? <WhippedBadge pass={!!presSign} kind="sign" /> : <SignBadge prob={presProb} />}
                  </div>
                ) : (
                  <span className="text-slate-300 text-xs">—</span>
                )}
              </div>
            </div>
          );
        })}
          </div>
        </div>
        ))}
      </div>
    </div>
  );
}

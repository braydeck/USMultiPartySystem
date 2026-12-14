import { useMemo } from 'react';
import { Card } from '@/components/ui/card';
import { F5_ORDER, PARTY_COLORS, PARTY_NAMES } from '../../constants/parties';
import { RangeKey, SeatRangeStrip } from '../shared/SeatRangeStrip';
import { UNCERTAINTY_STOPS, uncertaintyAt } from '../../lib/uncertainty';
import type { StateUncertainty } from '../../lib/uncertainty';
import { DEFAULT_GAP_STOP, DEFAULT_STOP_INDEX } from '../../lib/participationStops';
import { SHOW_CROSSOVER } from '../../constants/features';
import { useDcStatehood, withoutDC } from '../../lib/dc';
import { MINOR_HEADING, TABLE_HEADER, BODY_PROSE, CARD_HINT } from '../../constants/typography';

// Local like HouseGridChart's copy: used here only to label bootstrap cells on hover.
const FIPS_TO_ABBR: Record<string, string> = {
  '01':'AL','02':'AK','04':'AZ','05':'AR','06':'CA','08':'CO','09':'CT','10':'DE','11':'DC',
  '12':'FL','13':'GA','15':'HI','16':'ID','17':'IL','18':'IN','19':'IA','20':'KS','21':'KY',
  '22':'LA','23':'ME','24':'MD','25':'MA','26':'MI','27':'MN','28':'MS','29':'MO','30':'MT',
  '31':'NE','32':'NV','33':'NH','34':'NJ','35':'NM','36':'NY','37':'NC','38':'ND','39':'OH',
  '40':'OK','41':'OR','42':'PA','44':'RI','45':'SC','46':'SD','47':'TN','48':'TX','49':'UT',
  '50':'VT','51':'VA','53':'WA','54':'WV','55':'WI','56':'WY',
};

const pct = (x: number) => Math.round(x * 100);
const partyOf = (code: string) => code.split('_')[0];
const partyName = (code: string) => PARTY_NAMES[partyOf(code)] ?? partyOf(code);
const partyColor = (code: string) => PARTY_COLORS[partyOf(code)] ?? '#64748b';

// Sequential single-hue ramp: dark = the winner reproduces itself, pale = closer to a coin
// flip. Confidence is not a good/bad axis, so no red-green encoding.
const BANDS = [
  { label: '≥90%', min: 0.90, color: '#3730a3' },
  { label: '70–90%', min: 0.70, color: '#6366f1' },
  { label: '50–70%', min: 0.50, color: '#a5b4fc' },
  { label: '<50%', min: 0, color: '#e0e7ff' },
];
const bandOf = (p: number) => BANDS.find(b => p >= b.min) ?? BANDS[BANDS.length - 1];

interface Race { abbr: string; p: number; party: string }

/** Half the 95% seat band as a share of the delegation, which is where House uncertainty
 *  actually differs by party: absolute widths look alike, relative ones do not. */
function BandWidths({ rows, max }: { rows: { party: string; rel: number }[]; max: number }) {
  return (
    <div className="rounded-lg border border-border divide-y divide-border/60">
      {rows.map(r => (
        <div key={r.party} className="flex items-center gap-3 px-3 py-1.5">
          <span className="w-24 shrink-0 text-xs font-medium leading-tight" style={{ color: PARTY_COLORS[r.party] }}>
            {PARTY_NAMES[r.party] ?? r.party}
          </span>
          <span className="h-1.5 flex-1 rounded-full bg-muted overflow-hidden">
            <span
              className="block h-full rounded-full"
              style={{ width: `${(r.rel / max) * 100}%`, backgroundColor: PARTY_COLORS[r.party] }}
            />
          </span>
          <span className="text-2xs tabular-nums text-foreground w-12 text-right">
            ±{Math.round(r.rel * 100)}%
          </span>
        </div>
      ))}
      <div className={`px-3 py-1.5 ${TABLE_HEADER}`}>
        Half the 95% band, as a share of the delegation
      </div>
    </div>
  );
}

function racesOf(states: Record<string, StateUncertainty>): Race[] {
  return Object.entries(states)
    .map(([fips, s]) => ({ abbr: FIPS_TO_ABBR[fips] ?? fips, p: s.pModal, party: s.modal }))
    .sort((a, b) => b.p - a.p);
}

/** 51 senate races as one sorted strip, so two methods can be compared by shape. */
function ConfidenceStrip({ name, races }: { name: string; races: Race[] }) {
  const mean = races.reduce((a, r) => a + r.p, 0) / races.length;
  const counts = BANDS.map(b => races.filter(r => bandOf(r.p) === b).length);
  return (
    <div>
      <div className="flex items-baseline justify-between mb-1.5">
        <span className="text-sm font-semibold text-foreground">{name}</span>
        <span className="text-2xs text-muted-foreground tabular-nums">
          mean {pct(mean)}% · {races.length} races
        </span>
      </div>
      <div className="flex gap-[2px] mb-1.5">
        {races.map(r => (
          <div
            key={r.abbr}
            className="h-7 flex-1 min-w-0 rounded-sm"
            style={{ backgroundColor: bandOf(r.p).color }}
            title={`${r.abbr}: ${partyName(r.party)} in ${pct(r.p)}% of draws`}
          />
        ))}
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1">
        {BANDS.map((b, i) => (
          <span key={b.label} className="inline-flex items-center gap-1 text-2xs text-muted-foreground tabular-nums">
            <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: b.color }} />
            {counts[i]} <span className="text-muted-foreground/70">at {b.label}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function Bar({ v, color, w = 'w-24' }: { v: number; color: string; w?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 ${w}`}>
      <span className="h-1.5 flex-1 rounded-full bg-muted overflow-hidden">
        <span className="block h-full rounded-full" style={{ width: `${pct(v)}%`, backgroundColor: color }} />
      </span>
      <span className="text-2xs tabular-nums text-foreground w-8 text-right">{pct(v)}%</span>
    </span>
  );
}

/** Stacked share of draws won, one bar per counting method. */
function WinnerBar({ dist }: { dist: Record<string, number> }) {
  const parts = Object.entries(dist).sort((a, b) => b[1] - a[1]);
  return (
    <div className="flex h-8 rounded-md overflow-hidden">
      {parts.map(([p, v]) => (
        <div
          key={p}
          className="flex items-center justify-center text-2xs font-semibold text-white overflow-hidden whitespace-nowrap"
          style={{ width: `${v * 100}%`, backgroundColor: partyColor(p) }}
          title={`${partyName(p)}: ${pct(v)}% of draws`}
        >
          {v >= 0.14 && <span>{PARTY_NAMES[p] ?? p} {pct(v)}%</span>}
        </div>
      ))}
    </div>
  );
}

const SCOPE = {
  can: [
    'Which ideological coalitions exist in the American electorate',
    'How different counting rules produce different outcomes from the same ballots',
    'Which policy positions hold majority support across a chamber',
    'Where different electoral systems disagree and why',
    ...(SHOW_CROSSOVER ? ['How intra-party factionalism moves seats'] : []),
  ],
  cannot: [
    'Which party type would win in 2028',
    'Which parties would definitely form or who would run',
    'How strategic voting would change STV, IRV, or Condorcet results. The House tab models local switching under MMP only',
    'How new parties would shift voter alignments over time',
    'Whether these parties could govern together',
    'How media, money, and endorsements would shape the race',
  ],
};

// analysis/efa/exploration/listwise_check/DECISIONS.md, 2026-11-04: 17 of 20 seeds reach one cap-9 solution,
// 8 of 9 clusters stable under resampling; the ninth (Libertarian) sits at the 0.75 line. The whole
// solution's resample ARI is 0.749 (0.632 at cap 10).
const ROBUSTNESS = [
  { label: 'Random starts', body: '17 of 20 random starts reach the same nine-party solution' },
  { label: 'Resampling', body: '8 of 9 parties clear the stability line when the survey is resampled. Libertarian sits on it.' },
  { label: 'Every interval refits the parties', body: 'Each bootstrap draw re-clusters the parties on its resample before counting' },
];

type Bias = 'over' | 'under' | 'unknown' | 'design';

const BIAS_STYLE: Record<Bias, { chip: string; dot: string }> = {
  over:    { chip: 'bg-amber-50 text-amber-800 border-amber-200', dot: '▲' },
  under:   { chip: 'bg-amber-50 text-amber-800 border-amber-200', dot: '▼' },
  unknown: { chip: 'bg-slate-100 text-slate-600 border-slate-200', dot: '◆' },
  design:  { chip: 'bg-slate-100 text-slate-600 border-slate-200', dot: '●' },
};

const ASSUMPTIONS: {
  label: string; lede: string; bias: Bias; tag: string; body: string;
  source?: { href: string; label: string };
}[] = [
  {
    label: 'Members vote like their party’s voters',
    lede: 'Each member votes yes with the probability that the party’s voters support the bill, independently of colleagues.',
    bias: 'design', tag: 'Scope choice',
    body: 'The Legislation tab’s default treats every member as a draw from their party’s voters, so a party whose voters split 55 to 45 splits its votes about the same way. Real legislators vote with their party more often than their voters agree with it. The Whipped setting is the other bound: every member votes with the party’s majority.',
  },
  {
    label: 'Government Distrust is a floor',
    lede: 'The most distrustful voters are the least likely to have returned for the post-election wave the factor is built from.',
    bias: 'under', tag: 'Understates distrust',
    body: 'Scoring requires answers to at least half of each factor\'s items, which restricts the sample to the 49,431 respondents who returned for the post-election wave. That attrition is not random: the returners run about eleven years older and more politically engaged than the full 60,000, and the post-election weights correct the demographic margins but not the engagement gap. Government Distrust is the factor most exposed, because it is built entirely from post-wave items (election fairness, trust in federal and state government), and among voters who did answer, the least engaged are the most distrustful. Read the scores as a floor: the simulation more likely understates distrust than overstates it, especially toward elections and state government.',
  },
  {
    label: 'Sincere voting',
    lede: 'Ballots rank by genuine proximity. No burying strong rivals, no tactical top-ranking.',
    bias: 'unknown', tag: 'Direction unknown',
    body: 'Voters rank candidates by ideological proximity. In real ranked-choice elections, strategic voting (burying strong competitors, propping up weak ones) is common. This simulation shows what sincere preferences would produce. Two views model a response to the rule: local switching under MMP on the House tab, and coalitions under plurality with fusion.',
  },
  {
    label: 'Static ideological space',
    lede: 'The four-factor space is fit to 2024 and held fixed. Platforms and alignments never move.',
    bias: 'unknown', tag: 'Direction unknown',
    body: 'The four-factor space is fit to CES 2024 data and held fixed. In reality, the emergence of new parties would shift voter alignments, party platforms would evolve, and the factor structure itself might change.',
  },
  {
    label: 'Slate discipline is total',
    lede: 'Every voter ranks their party’s slate in the same order, so transfers never leak to a rival before the party is exhausted.',
    bias: 'over', tag: 'Overstates discipline',
    body: 'Same-party candidates share their party’s place on every ballot, so they occupy consecutive ranks, and within that block every voter lists the slate in one fixed order. That is the strong-discipline limit case: real parties control their transfers imperfectly and unevenly, and how well a party manages them is part of how it converts votes into seats. Slate size does respond to local strength, by one rule in both chambers. Each party’s expected vote at the selected turnout is counted in Droop quotas, the share of the vote that guarantees a seat. A party expecting to win k seats runs k+1 candidates, capped at half the seats plus one. A party polling under one quota runs a single candidate. The Senate’s first round applies the same rule with five seats. The fixed 27-candidate presidential field is hand-specified instead, three candidates for each of the nine parties. So mis-nomination is possible, but cross-party slates and factional tickets are not modeled at all.',
  },
  {
    label: 'Full compliance with the ranking instruction',
    lede: 'Every ballot ranks exactly as deep as the instruction asks, so exhaustion comes out higher than a real electorate’s.',
    bias: 'over', tag: 'Overstates exhaustion',
    body: 'Ballots truncate at the instructed depth for every voter. In the 2024 ACT election, where Hare-Clark fills 5-seat electorates and the ballot says to number five boxes, 98.2% of formal voters met that minimum, 68.4% stopped at exactly five, and roughly 30% went past it, with both rates steady across 2012, 2016, 2020 and 2024. Real depth therefore sits at the instruction and above it, so truncating everyone at the instruction understates ranking depth and the below-quota and exhaustion figures at each depth are ceilings rather than point estimates. What supports the shape of the assumption is that ACT exhaustion clusters heavily at preference five, the instructed number, even though its level is lower than modeled here. Two limits on the comparison: the ACT votes under compulsory turnout, so its compliance rate is an upper bound, and its last-parcel surplus rule activates fewer deep preferences than the weighted inclusive Gregory transfers used here, so ballot depth should carry somewhat more weight in this model than in the ACT counts.',
    source: {
      href: 'https://www.parliament.act.gov.au/__data/assets/pdf_file/0009/3052467/Ballot-paper-preference-analysis-impact-of-ballot-paper-instructions.pdf',
      label: 'Elections ACT, Ballot paper instructions under Hare-Clark, March 2026 ↗',
    },
  },
  {
    label: 'The whole Senate is elected at once',
    lede: 'One race per state, filling both seats. Contested states split their delegation.',
    bias: 'design', tag: 'Scope choice',
    body: 'The Senate has staggered six-year terms, so a real election fills only about a third of it. This simulation fills all 100 seats (102 with DC statehood) in one snapshot, because it is modeling what kind of senator each state’s 2024 electorate would choose, not reconstructing the class-by-class calendar. Two contests six years apart cannot be simulated separately, so each state runs one race. The winner takes both seats unless the top two parties’ resample win shares fall within 21 points of each other, and then the state sends one of each. The 21-point cutoff is a judgement set on the gaps themselves. Sorted, the gaps between first and second run to about 18 points under both IRV and Ranked Pairs and then jump past 22, so any cutoff in that empty stretch splits the same states.',
  },
  {
    label: 'House districts are idealized',
    lede: 'Districts follow county lines, and each district’s seats follow its population. No gerrymandering.',
    bias: 'design', tag: 'Scope choice',
    body: 'Districts are built from whole counties, with the largest counties cut by ZIP code, and each district elects 2 to 9 members on the default map in proportion to its people. Real multi-member districts would be drawn by legislatures or commissions, and gerrymandering is not modeled.',
  },
  {
    label: 'Population vs. voters',
    lede: 'The typology is built on the weighted population; the elections run on validated 2024 turnout, sweepable under Turnout.',
    bias: 'design', tag: 'Scope choice',
    body: 'The party typology is built on the full weighted survey population (latent preference). Real electorates are shaped by uneven turnout, so the office simulations default to observed 2024 validated turnout and let you sweep the contraction effect (see the Turnout section). CES also skews somewhat more educated and engaged than the adult population, which the survey weights only partly correct.',
  },
];

// Three large samples and the smallest one, where the smallest sample has the winner that repeats most often. n: data/processed/typology_cluster_assignments.csv, rows per inputstate.
// conf: Condorcet pModal, src/data/uncertaintyTurnoutL5.json senate.cond.states. The top row is the
// largest, so the bars are read against it. Ranks and n include DC among 51.
const SAMPLE_CASES = [
  { state: 'Michigan', n: 1649, rank: '8th-largest sample', conf: 0.79 },
  { state: 'North Carolina', n: 1557, rank: '10th-largest', conf: 0.74 },
  { state: 'Indiana', n: 1079, rank: '18th-largest', conf: 0.77 },
  { state: 'Wyoming', n: 79, rank: 'smallest sample', conf: 0.87 },
];
const SAMPLE_MAX = Math.max(...SAMPLE_CASES.map(c => c.n));

export function CaveatsSection() {
  const u = uncertaintyAt(DEFAULT_STOP_INDEX);
  const [dc] = useDcStatehood();

  const senate = useMemo(() => {
    if (!u) return null;
    return {
      cond: racesOf(withoutDC(u.senate.cond.states, dc)),
      irv: racesOf(withoutDC(u.senate.irv.states, dc)),
      condDisagree: Object.entries(u.senate.cond.states)
        .filter(([, s]) => s.modal !== partyOf(s.observed))
        .map(([f]) => FIPS_TO_ABBR[f] ?? f).sort(),
      irvDisagree: Object.entries(u.senate.irv.states)
        .filter(([, s]) => s.modal !== partyOf(s.observed))
        .map(([f]) => FIPS_TO_ABBR[f] ?? f).sort(),
    };
  }, [u, dc]);

  const house = useMemo(() => {
    const rows = Object.entries(u?.house.seats ?? {})
      .map(([party, iv]) => ({ party, iv, rel: (iv.hi - iv.lo) / 2 / iv.expected }))
      .sort((a, b) => b.iv.expected - a.iv.expected);
    const bands = [...rows].sort((a, b) => b.rel - a.rel);
    return rows.length < 2 ? null : {
      bands,
      widest: bands[0],
      tightest: bands[bands.length - 1],
      first: rows[0],
      second: rows[1],
      pluralityGap: rows[0].iv.lo - rows[1].iv.hi,
      halfSeats: rows.map(r => ({ party: r.party, seats: Math.round((r.iv.hi - r.iv.lo) / 2) })).sort((a, b) => b.seats - a.seats),
    };
  }, [u]);

  const wy = u?.senate.irv.states['56']?.decomp;
  // The two parties with the largest IRV win share in Wyoming.
  const wyParties = wy ? Object.entries(wy).sort((a, b) => b[1].win - a[1].win).slice(0, 2).map(([p]) => p) : [];
  const nDraws = u?.nDraws ?? 1000;
  const nElections = nDraws * UNCERTAINTY_STOPS.length;

  return (
    <div className="space-y-4">
      {/* Claim */}
      <Card className="bg-slate-900 text-white border-slate-700 px-6 py-7">
        <div className="text-xs font-mono text-slate-400 uppercase tracking-widest mb-3">What this is not</div>
        <p className="text-xl font-semibold leading-snug mb-3">
          This is a simulation, not a prediction.
        </p>
        <p className="text-slate-300 text-sm leading-relaxed">
          It measures what electoral rules do to a real distribution of American opinion. Party
          formation, candidate emergence, strategic voting and campaign dynamics are all outside the
          model. Nothing here forecasts 2028.
        </p>
      </Card>

      {/* Scope */}
      <Card className="p-5">
        <div className="grid sm:grid-cols-2 gap-x-6 gap-y-4">
          <div>
            <div className="text-xs font-semibold text-emerald-700 uppercase tracking-widest mb-2">Answers</div>
            <ul className="space-y-1.5">
              {SCOPE.can.map(l => (
                <li key={l} className="flex gap-2 text-sm text-foreground/90 leading-snug">
                  <span className="text-emerald-600 shrink-0">✓</span>{l}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <div className="text-xs font-semibold text-red-700 uppercase tracking-widest mb-2">Cannot answer</div>
            <ul className="space-y-1.5">
              {SCOPE.cannot.map(l => (
                <li key={l} className="flex gap-2 text-sm text-muted-foreground leading-snug">
                  <span className="text-red-400 shrink-0">✗</span>{l}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Card>

      {/* Robustness */}
      <Card className="p-5 bg-emerald-50 border-emerald-200">
        <div className="font-semibold text-emerald-900 mb-1">Eight of the nine parties recur when the survey is resampled</div>
        <p className="text-sm text-emerald-800 leading-relaxed mb-3">
          The nine-party solution was refit from different random starts and on resampled respondents.
        </p>
        <div className="grid sm:grid-cols-3 gap-2 mb-3">
          {ROBUSTNESS.map(r => (
            <div key={r.label} className="rounded-lg bg-white/70 border border-emerald-200 px-3 py-2">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-900">
                <span className="text-emerald-600">✓</span>{r.label}
              </div>
              <p className="text-2xs text-emerald-800/90 leading-snug mt-0.5">{r.body}</p>
            </div>
          ))}
        </div>
        <p className="text-sm text-emerald-800 leading-relaxed">
          Parties are stable ideological types, but which
          individual voter lands in which is a statistical estimate.{' '}
          <a
            href="https://github.com/braydeck/USMultiPartySystem/blob/main/analysis/efa/exploration/listwise_check/DECISIONS.md"
            target="_blank" rel="noopener noreferrer"
            className="underline hover:text-emerald-900"
          >
            Full checks on GitHub ↗
          </a>
        </p>
      </Card>

      {/* Sampling precision */}
      {senate && (
        <Card className="p-5">
          <div className="font-semibold text-foreground mb-1">
            Resampling moves the small delegations and the close races, but relative size is steady.
          </div>
          <p className={`${BODY_PROSE} mb-4`}>
            Each state&apos;s respondents are resampled {nDraws.toLocaleString()} times, with replacement
            and within state, and every chamber re-runs on every draw at all seven participation stops.
            Each draw also refits the nine parties on its own resample, rebuilds the ballots from that
            fit, and counts every chamber on them. Headlines report the most likely result across those draws.
            Figures here describe the app&apos;s default {DEFAULT_GAP_STOP}% stop.
          </p>

          <div className="grid grid-cols-3 gap-3 mb-5">
            {[
              { n: nDraws.toLocaleString(), l: 'resamples per stop' },
              { n: UNCERTAINTY_STOPS.length, l: 'participation stops' },
              { n: nElections.toLocaleString(), l: 'elections counted' },
            ].map(s => (
              <div key={s.l} className="rounded-lg bg-muted/50 border border-border p-3 text-center">
                <div className="text-xl font-bold tabular-nums text-foreground">{s.n}</div>
                <div className="text-2xs text-muted-foreground leading-snug mt-0.5">{s.l}</div>
              </div>
            ))}
          </div>

          {house && (
            <>
              <div className="text-sm font-semibold text-foreground mb-1">
                House delegations shift by up to ±{house.halfSeats[0].seats} seats across resamples
              </div>
              <p className={`${BODY_PROSE} mb-3`}>
                Half the 95% band runs from ±{house.halfSeats[house.halfSeats.length - 1].seats} seats
                ({partyName(house.halfSeats[house.halfSeats.length - 1].party)}) to ±{house.halfSeats[0].seats} seats
                ({partyName(house.halfSeats[0].party)}).{' '}
                {house.pluralityGap > 0
                  ? <>{partyName(house.first.party)}&apos;s floor across resamples sits {house.pluralityGap} seats above{' '}
                    {partyName(house.second.party)}&apos;s ceiling.</>
                  : <>{partyName(house.first.party)}&apos;s and {partyName(house.second.party)}&apos;s ranges overlap by {-house.pluralityGap} seats.</>}
              </p>
              <div className="mb-2">
                <SeatRangeStrip seats={u!.house.seats} order={[...F5_ORDER]} label="Seats across resamples" />
              </div>
              <div className="mb-5"><RangeKey /></div>

              <div className="text-sm font-semibold text-foreground mb-1">
                Sampling puts smaller delegations relative size at risk 
              </div>
              <p className={`${BODY_PROSE} mb-3`}>
                Half the band is ±{Math.round(house.tightest.rel * 100)}% of {partyName(house.tightest.party)}&apos;s{' '}
                {Math.round(house.tightest.iv.expected)} seats and ±{Math.round(house.widest.rel * 100)}% of{' '}
                {partyName(house.widest.party)}&apos;s {Math.round(house.widest.iv.expected)}. Read the large
                delegations as counts and the small ones as ranges.
              </p>
              <div className="mb-5">
                <BandWidths rows={house.bands} max={house.widest.rel} />
              </div>
            </>
          )}

          <div className="text-sm font-semibold text-foreground mb-1">
            A senate seat is one winner, so nothing averages out
          </div>
          <p className={`${BODY_PROSE} mb-3`}>
            Each cell is one state race, sorted by how often its winner repeats across resamples.
          </p>
          <div className="space-y-4 mb-5">
            <ConfidenceStrip name="Condorcet" races={senate.cond} />
            <ConfidenceStrip name="IRV" races={senate.irv} />
          </div>

          <div className="text-sm font-semibold text-foreground mb-1">Sample size does not explain which races are unstable</div>
          {/* Correlations and medians from src/data/uncertaintyTurnoutL5.json (pModal) against rows per inputstate in
              data/processed/typology_cluster_assignments.csv, 51 races including DC. */}
          <p className={`${BODY_PROSE} mb-3`}>
            Log sample size correlates with how often the winner repeats at −0.09 under Condorcet and +0.21 under IRV.
            The 13 least stable Condorcet races have a median sample of 850 respondents, against 715 across all 51.
          </p>
          <div className="rounded-lg border border-border divide-y divide-border/60 mb-5">
            {SAMPLE_CASES.map(c => (
              <div key={c.state} className="grid grid-cols-[7.5rem_1fr_1fr] items-center gap-3 px-3 py-2">
                <div>
                  <div className="text-sm font-medium text-foreground leading-tight">{c.state}</div>
                  <div className="text-3xs text-muted-foreground">{c.rank}</div>
                </div>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 flex-1 rounded-full bg-muted overflow-hidden">
                    <span className="block h-full rounded-full bg-slate-400" style={{ width: `${(c.n / SAMPLE_MAX) * 100}%` }} />
                  </span>
                  <span className="text-2xs tabular-nums text-muted-foreground w-10 text-right">{c.n.toLocaleString()}</span>
                </span>
                <Bar v={c.conf} color="#6366f1" w="w-full" />
              </div>
            ))}
            <div className={`grid grid-cols-[7.5rem_1fr_1fr] gap-3 px-3 py-1.5 ${TABLE_HEADER}`}>
              <span />
              <span>CES respondents</span>
              <span>Winner repeats</span>
            </div>
          </div>

          {wy && wyParties.length === 2 && (
            <>
              <div className="text-sm font-semibold text-foreground mb-1">
                Wyoming under IRV: reaching the final round, and winning it
              </div>
              <p className={`${BODY_PROSE} mb-3`}>
                Wyoming under IRV. {PARTY_NAMES[wyParties[0]]} reaches the final round in {pct(wy[wyParties[0]].final)}% of draws
                and wins {pct(wy[wyParties[0]].winIfFinal ?? 0)}% of those. {PARTY_NAMES[wyParties[1]]} reaches it
                in {pct(wy[wyParties[1]].final)}% and wins {pct(wy[wyParties[1]].winIfFinal ?? 0)}%.
              </p>
              <div className="rounded-lg border border-border p-3 mb-5">
                {[
                  { k: 'final' as const, l: 'Reaches the final round' },
                  { k: 'winIfFinal' as const, l: 'Wins once it gets there' },
                  { k: 'win' as const, l: 'Wins the seat' },
                ].map(row => (
                  <div key={row.k} className="grid grid-cols-[5.5rem_minmax(0,1fr)_minmax(0,1fr)] sm:grid-cols-[9.5rem_minmax(0,1fr)_minmax(0,1fr)] items-center gap-2 sm:gap-3 py-1">
                    <span className="text-xs text-muted-foreground leading-snug">{row.l}</span>
                    {wyParties.map(p => (
                      <span key={p} className="inline-flex min-w-0 items-center gap-2">
                        <span className="text-2xs font-semibold w-16 shrink-0" style={{ color: partyColor(p) }}>
                          {PARTY_NAMES[p]}
                        </span>
                        <Bar v={wy[p]?.[row.k] ?? 0} color={partyColor(p)} w="flex-1" />
                      </span>
                    ))}
                  </div>
                ))}
              </div>
            </>
          )}

          {u && (
            <>
              <div className="text-sm font-semibold text-foreground mb-1">
                {partyName(u.president.cond.modal)} wins the Condorcet count in {pct(u.president.cond.dist[u.president.cond.modal] ?? 0)}% of draws;{' '}
                {partyName(u.president.irv.modal)} wins the instant runoff in {pct(u.president.irv.dist[u.president.irv.modal] ?? 0)}%
              </div>
              <p className={`${BODY_PROSE} mb-3`}>
                Share of the {nDraws.toLocaleString()} draws each party wins the presidency. No draw of
                the {nElections.toLocaleString()} produced a Condorcet cycle, so every one resolved to a winner.
              </p>
              <div className="space-y-2 mb-4">
                {([['IRV', u.president.irv.dist], ['Condorcet', u.president.cond.dist]] as const).map(([label, dist]) => (
                  <div key={label} className="flex items-center gap-3">
                    <span className="text-2xs font-semibold text-muted-foreground w-16 shrink-0">{label}</span>
                    <div className="flex-1"><WinnerBar dist={dist} /></div>
                  </div>
                ))}
              </div>
            </>
          )}

          <details className="border-t border-border/60 pt-3">
            <summary className="text-2xs font-semibold text-muted-foreground hover:text-foreground cursor-pointer select-none">
              How to read the intervals, and where the observed sample disagrees
            </summary>
            <div className="space-y-2 mt-2.5 text-2xs text-muted-foreground leading-relaxed">
              <p>
                These are <strong className="text-foreground">bootstrap percentile intervals</strong>, not
                credible intervals. An election outcome is a complex, discontinuous function of the
                underlying data, so resampling is the right tool for it. Per-party ranges do not sum to the
                chamber size, because two parties cannot both land at their maximum; the most likely and
                expected chambers both do sum correctly.
              </p>
              <p>
                The House bootstrap resolves to chamber totals, not to per-district winners, so there is
                no district-level counterpart to the senate&apos;s reproduction rates. A delegation&apos;s
                band is the net of hundreds of districts moving in both directions, and which particular
                districts moved is not recoverable from it.
              </p>
              <p>
                This captures sampling uncertainty and party-fit uncertainty. Each draw refits the nine parties on its
                resample and rebuilds the ballots and each state&apos;s candidate profiles from that fit, so
                slate sizes and candidate pools follow the refit parties. The four factor scores come from the
                published factor analysis and are not refit, and who actually runs is not resampled.
              </p>
              <p>
                Where the observed sample names a different winner than the likely one, the vote-flow chart
                for that state shows an <strong className="text-foreground">example count</strong> that
                produces the likely winner instead, chosen to be typical of those draws; its individual
                percentages illustrate one path rather than measuring that state.{' '}
                {senate.irvDisagree.length} states are substituted this way under IRV
                ({senate.irvDisagree.join(', ')}). {senate.condDisagree.length} disagree under Condorcet
                ({senate.condDisagree.join(', ')}), where there are no elimination rounds to substitute, so
                the head-to-head view names the likely winner in a note and leaves the observed
                sample&apos;s own margins on screen. Hatching on the map marks something broader and not
                the same set: any race whose winner changes in more than half of resamples.
              </p>
              <p>
                The pattern above holds at the other participation stops; the particular states change.
              </p>
            </div>
          </details>
        </Card>
      )}

      {/* Assumptions */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-border/50 bg-muted">
          <div className="font-semibold text-foreground">
            {ASSUMPTIONS.length} assumptions, and which way each one bends the result
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-2xs text-muted-foreground">
            <span className="inline-flex items-center gap-1.5"><span className="text-amber-600">▲▼</span>Known direction of bias</span>
            <span className="inline-flex items-center gap-1.5"><span className="text-slate-400">◆●</span>Scope or modeling choice, no direction</span>
          </div>
        </div>
        <div className="divide-y divide-border/60">
          {ASSUMPTIONS.map(a => {
            const s = BIAS_STYLE[a.bias];
            return (
              <div key={a.label} className="px-5 py-3.5">
                <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1 mb-1">
                  <span className="font-medium text-foreground text-sm">{a.label}</span>
                  <span className={`inline-flex items-center gap-1 text-3xs font-semibold px-1.5 py-0.5 rounded border ${s.chip}`}>
                    <span aria-hidden="true">{s.dot}</span>{a.tag}
                  </span>
                </div>
                <p className="text-sm text-muted-foreground leading-snug">{a.lede}</p>
                <details className="mt-1">
                  <summary className="text-2xs font-medium text-muted-foreground/80 hover:text-foreground cursor-pointer select-none">
                    Detail
                  </summary>
                  <p className={`${CARD_HINT} leading-relaxed mt-1.5`}>
                    {a.body}
                    {a.source && (
                      <>
                        {' '}
                        <a href={a.source.href} target="_blank" rel="noopener noreferrer"
                          className="underline hover:text-foreground">
                          {a.source.label}
                        </a>
                      </>
                    )}
                  </p>
                </details>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Data & Methods */}
      <Card className="p-5 bg-muted">
        <div className={`${MINOR_HEADING} mb-2`}>Data &amp; Methods</div>
        <div className="space-y-1 text-xs text-muted-foreground">
          <div><span className="font-medium text-muted-foreground">Survey:</span> Cooperative Election Study (CES) 2024, Harvard/YouGov</div>
          <div><span className="font-medium text-muted-foreground">Factor analysis:</span> Polychoric EFA, 41 items → 4 factors, oblique (oblimin) rotation</div>
          <div><span className="font-medium text-muted-foreground">Clustering:</span> Dirichlet Process Gaussian Mixture Model (DPGMM), 9 clusters</div>
          <div><span className="font-medium text-muted-foreground">Ballot scoring:</span> own party (highest GMM posterior) first, other parties by Mahalanobis distance to each party’s center under the pooled within-party covariance{SHOW_CROSSOVER && ' (Party-Line); GMM posterior + Gaussian proximity σ=0.35, equal factor weights (Crossover variants)'}</div>
          <div><span className="font-medium text-muted-foreground">STV counting:</span> exact Droop quota, votes ÷ (seats + 1); weighted inclusive Gregory surplus transfers</div>
          <div><span className="font-medium text-muted-foreground">House alternatives:</span> Party List (Sainte-Laguë), MMP, state reserve</div>
          <div><span className="font-medium text-muted-foreground">Plurality + fusion:</span> party lines merge by overlap of their voters&apos; factor-space shapes (Bhattacharyya coefficient); votes on every line count for the nominee it endorses</div>
          <div><span className="font-medium text-muted-foreground">Legislation, chamber vote model:</span> sum of independent per-party binomials at each party&apos;s observed support</div>
          <div><span className="font-medium text-muted-foreground">Legislation, candidate vote model:</span> per-bill logistic regression on the four factor scores, predicting from party centroids</div>
        </div>
      </Card>
    </div>
  );
}

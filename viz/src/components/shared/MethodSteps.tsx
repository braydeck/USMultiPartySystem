import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HINT, MINOR_HEADING } from '../../constants/typography';
import { SYSTEM_COLORS } from '../../constants/parties';

/**
 * How one counting rule turns ballots into a winner, in three numbered steps, each with a small
 * diagram. Sits under a tab's settings bar and follows the rule the reader has selected.
 */
export type StepMethod = 'condorcet' | 'irv' | 'fusion' | 'stv' | 'list' | 'mmp';

// The House systems stay neutral, as in the House rule table: their system colours collide with party colours.
const HOUSE_INK = '#334155';
const COLOR: Record<StepMethod, string> = {
  condorcet: SYSTEM_COLORS.Condorcet, irv: SYSTEM_COLORS.IRV, fusion: SYSTEM_COLORS.Fusion,
  stv: HOUSE_INK, list: HOUSE_INK, mmp: HOUSE_INK,
};
const TERM: Record<StepMethod, string> = {
  condorcet: 'Condorcet', irv: 'IRV', fusion: 'Plurality + fusion', stv: 'STV', list: 'Party List', mmp: 'MMP',
};

// ---- Diagrams: 64 × 40, neutral strokes in currentColor, the rule's colour for what matters. ----

export const Svg = ({ children, label }: { children: ReactNode; label: string }) => (
  <svg viewBox="0 0 64 40" className="w-16 h-10 shrink-0 text-muted-foreground" role="img" aria-label={label}>
    {children}
  </svg>
);

/** A ballot ranking three candidates. */
function RankedBallot({ c }: { c: string }) {
  return (
    <Svg label="A ballot ranking candidates 1, 2, 3">
      <rect x="14" y="2" width="36" height="36" rx="3" fill="none" stroke="currentColor" strokeOpacity=".5" />
      {[0, 1, 2].map(i => (
        <g key={i}>
          <rect x="19" y={8 + i * 10} width="8" height="7" rx="1" fill={i === 0 ? c : 'none'} stroke={i === 0 ? c : 'currentColor'} />
          <text x="23" y={13.6 + i * 10} fontSize="6" textAnchor="middle" fontWeight="700" fill={i === 0 ? '#fff' : 'currentColor'}>{i + 1}</text>
          <line x1="30" x2="45" y1={11.5 + i * 10} y2={11.5 + i * 10} stroke="currentColor" strokeOpacity=".5" strokeWidth="2" strokeLinecap="round" />
        </g>
      ))}
    </Svg>
  );
}

/** Three candidates, every pair joined: each line is a one-on-one count. */
function Pairs({ c }: { c: string }) {
  const p = [[32, 7], [12, 33], [52, 33]] as const;
  return (
    <Svg label="Every pair of candidates compared one-on-one">
      {[[0, 1], [0, 2], [1, 2]].map(([a, b]) => (
        <line key={`${a}${b}`} x1={p[a][0]} y1={p[a][1]} x2={p[b][0]} y2={p[b][1]}
          stroke={a === 0 ? c : 'currentColor'} strokeOpacity={a === 0 ? 1 : 0.5} strokeWidth="1.5" />
      ))}
      {p.map(([x, y], i) => <circle key={i} cx={x} cy={y} r="5" fill={i === 0 ? c : 'currentColor'} fillOpacity={i === 0 ? 1 : 0.45} />)}
    </Svg>
  );
}

/** A head-to-head grid whose top row wins every pairing. */
function WinGrid({ c }: { c: string }) {
  return (
    <Svg label="The candidate who wins every head-to-head">
      {[0, 1, 2].map(r => [0, 1, 2].map(k => (
        <rect key={`${r}${k}`} x={17 + k * 11} y={4 + r * 11} width="9" height="9" rx="1.5"
          fill={r === k ? 'none' : r === 0 ? c : 'currentColor'} fillOpacity={r === 0 ? 1 : 0.25}
          stroke={r === k ? 'currentColor' : 'none'} strokeOpacity=".3" />
      )))}
    </Svg>
  );
}

/** First-choice bars; the shortest is struck and its votes move to another. */
function Eliminate({ c }: { c: string }) {
  return (
    <Svg label="The last-place candidate is out and its ballots move on">
      <rect x="8" y="10" width="10" height="26" rx="1.5" fill={c} />
      <rect x="27" y="16" width="10" height="20" rx="1.5" fill="currentColor" fillOpacity=".45" />
      <rect x="46" y="28" width="10" height="8" rx="1.5" fill="currentColor" fillOpacity=".2" />
      <path d="M47 25 L55 33 M55 25 L47 33" stroke="currentColor" strokeWidth="1.5" />
      <path d="M51 23 C51 5, 16 2, 13 8" fill="none" stroke={c} strokeWidth="1.5" strokeDasharray="2 2" />
      <path d="M11 5 L13 9 L16 6" fill="none" stroke={c} strokeWidth="1.5" />
    </Svg>
  );
}

/** Two bars against a dashed majority line, one past it. */
function Majority({ c }: { c: string }) {
  return (
    <Svg label="Counting repeats until one candidate holds a majority">
      <rect x="6" y="9" width="40" height="8" rx="1.5" fill={c} />
      <rect x="6" y="23" width="22" height="8" rx="1.5" fill="currentColor" fillOpacity=".45" />
      <line x1="32" x2="32" y1="4" y2="36" stroke="currentColor" strokeDasharray="2 2" />
      <text x="34" y="38" fontSize="10" fill="currentColor">50%</text>
    </Svg>
  );
}

/** Two party shapes overlapping into one line, and one apart. */
function Merge({ c }: { c: string }) {
  return (
    <Svg label="Parties whose voters overlap merge into one ballot line">
      <ellipse cx="18" cy="20" rx="12" ry="11" fill={c} fillOpacity=".35" stroke={c} />
      <ellipse cx="31" cy="20" rx="12" ry="11" fill={c} fillOpacity=".35" stroke={c} />
      <circle cx="53" cy="20" r="7" fill="currentColor" fillOpacity=".3" />
    </Svg>
  );
}

/** A ballot with one mark among party lines. */
function OneMark({ c }: { c: string }) {
  return (
    <Svg label="Each voter marks their own party's line">
      <rect x="14" y="2" width="36" height="36" rx="3" fill="none" stroke="currentColor" strokeOpacity=".5" />
      {[0, 1, 2].map(i => (
        <g key={i}>
          <rect x="19" y={8 + i * 10} width="7" height="7" rx="1" fill="none" stroke={i === 1 ? c : 'currentColor'} />
          <line x1="30" x2="45" y1={11.5 + i * 10} y2={11.5 + i * 10} stroke="currentColor" strokeOpacity=".5" strokeWidth="2" strokeLinecap="round" />
        </g>
      ))}
      <path d="M20 19.5 L22.5 22 L26 16.5" fill="none" stroke={c} strokeWidth="1.8" />
    </Svg>
  );
}

/** Vote bars; the tallest wins. */
function MostVotes({ c }: { c: string }) {
  return (
    <Svg label="The candidate with the most votes wins">
      <rect x="10" y="8" width="11" height="28" rx="1.5" fill={c} />
      <rect x="27" y="14" width="11" height="22" rx="1.5" fill="currentColor" fillOpacity=".45" />
      <rect x="44" y="28" width="11" height="8" rx="1.5" fill="currentColor" fillOpacity=".25" />
    </Svg>
  );
}

/** A district holding several seats: the circles are the members it elects. */
function Districts({ c }: { c: string }) {
  return (
    <Svg label="A district that elects several members">
      <rect x="10" y="4" width="44" height="32" rx="3" fill="none" stroke="currentColor" strokeOpacity=".5" />
      {[0, 1, 2, 3, 4].map(i => <circle key={i} cx={19 + i * 6.5} cy="20" r="2.6" fill={c} />)}
    </Svg>
  );
}

/** A bar past a dashed quota line; its surplus runs on to a second bar. */
function Quota({ c }: { c: string }) {
  return (
    <Svg label="A candidate past the quota passes the extra votes on">
      <rect x="6" y="9" width="38" height="8" rx="1.5" fill={c} />
      <rect x="6" y="23" width="14" height="8" rx="1.5" fill="currentColor" fillOpacity=".45" />
      <line x1="30" x2="30" y1="4" y2="36" stroke="currentColor" strokeDasharray="2 2" />
      <path d="M38 19 C38 24 30 24 24 27" fill="none" stroke={c} strokeWidth="1.5" strokeDasharray="2 2" />
      <path d="M22 24 L25 28 L28 26" fill="none" stroke={c} strokeWidth="1.5" />
    </Svg>
  );
}

/** Seats as blocks, each party's row as long as its vote. */
function SeatBlocks({ c }: { c: string }) {
  return (
    <Svg label="Each party's seats follow its share of the votes">
      {[[0, 5], [1, 3], [2, 2]].map(([r, n]) => Array.from({ length: n }, (_, k) => (
        <rect key={`${r}${k}`} x={10 + k * 9} y={6 + r * 11} width="7" height="8" rx="1.5"
          fill={r === 0 ? c : 'currentColor'} fillOpacity={r === 0 ? 1 : r === 1 ? 0.45 : 0.25} />
      )))}
    </Svg>
  );
}

/** A party list read from the top. */
function ListTop({ c }: { c: string }) {
  return (
    <Svg label="A party's seats go to the top of its list">
      <rect x="14" y="2" width="36" height="36" rx="3" fill="none" stroke="currentColor" strokeOpacity=".5" />
      {[0, 1, 2, 3].map(i => (
        <g key={i}>
          <circle cx="22" cy={11 + i * 8} r="2.6" fill={i < 2 ? c : 'none'} stroke={i < 2 ? c : 'currentColor'} strokeOpacity={i < 2 ? 1 : 0.5} />
          <line x1="28" x2="44" y1={11 + i * 8} y2={11 + i * 8} stroke="currentColor" strokeOpacity=".5" strokeWidth="2" strokeLinecap="round" />
        </g>
      ))}
    </Svg>
  );
}

/** District winners filled in, then top-off seats added until the chamber matches the statewide shares. */
function TopOff({ c }: { c: string }) {
  return (
    <Svg label="Top-off seats added until seats match statewide shares">
      {[0, 1, 2, 3, 4].map(i => <rect key={i} x={6 + i * 10} y="9" width="8" height="8" rx="1.5" fill={c} />)}
      {[0, 1, 2].map(i => <rect key={i} x={6 + i * 10} y="23" width="8" height="8" rx="1.5" fill="none" stroke={c} strokeDasharray="2 1.5" />)}
      <line x1="6" x2="56" y1="20" y2="20" stroke="currentColor" strokeOpacity=".4" />
    </Svg>
  );
}

const RESERVE_STEP = "Large states also fill about a fifth of their seats statewide, awarded to bring each party's seats toward its share of the state's first choices.";

function houseSteps(method: 'stv' | 'list' | 'mmp', reserve: boolean): [ReactNode, string][] {
  const c = COLOR[method];
  const extra = reserve ? ` ${RESERVE_STEP}` : '';
  if (method === 'stv') return [
    [<Districts c={c} />, 'Each district elects several members. Voters rank the candidates.'],
    [<Quota c={c} />, "A candidate who reaches the quota wins, and the votes the winner does not need move to each voter's next choice."],
    [<Eliminate c={c} />, `If no one reaches the quota, the last-place candidate drops out and those votes move on, until the district's seats are full.${extra}`],
  ];
  if (method === 'list') return [
    [<Districts c={c} />, 'Each district elects several members. Voters mark one party.'],
    [<SeatBlocks c={c} />, "Each party's seats follow its share of the district's votes, counted by Sainte-Laguë."],
    [<ListTop c={c} />, `A party's seats go to the candidates at the top of its list.${extra}`],
  ];
  return [
    [<OneMark c={c} />, "Each voter marks one candidate. The mark picks a member in the voter's district and counts toward that candidate's party share in the state."],
    [<MostVotes c={c} />, 'The candidate with the most votes wins each district.'],
    [<TopOff c={c} />, "Top-off seats go to parties until each state's seats match its parties' statewide shares."],
  ];
}

function steps(method: StepMethod, office: 'president' | 'senate' | 'house', scope: 'national' | 'state', reserve: boolean): [ReactNode, string][] {
  if (method === 'stv' || method === 'list' || method === 'mmp') return houseSteps(method, reserve);
  const c = COLOR[method];
  const rank = office === 'president'
    ? 'Voters rank the five finalists from the qualifying round.'
    : "A qualifying round cuts each state's field to five finalists, and voters rank all five.";
  if (method === 'condorcet') return [
    [<RankedBallot c={c} />, rank],
    [<Pairs c={c} />, 'Every pair of finalists goes head to head: each ballot counts for whichever of the two it ranks higher.'],
    [<WinGrid c={c} />, 'The finalist who beats every rival wins. If none does, the largest margins decide.'],
  ];
  if (method === 'irv') return [
    [<RankedBallot c={c} />, rank],
    [<Eliminate c={c} />, 'The finalist with the fewest first choices is out, and those ballots move to their next choice.'],
    [<Majority c={c} />, 'The count repeats until one finalist holds a majority.'],
  ];
  return [
    [<Merge c={c} />, `Parties whose voters overlap most merge into shared ballot lines, until no two lines overlap enough. ${
      scope === 'national' ? 'The same lines run in every state.' : 'Each state forms its own lines.'}`],
    [<OneMark c={c} />, "Each line backs one nominee. Each voter marks their own party's line, which counts for that nominee."],
    [<MostVotes c={c} />, office === 'president'
      ? 'The most votes wins the state and all its electors.'
      : 'The most votes wins the seat.'],
  ];
}

/** Three numbered steps across (stacked on phones), each a badge, a small diagram and its text. */
export function NumberedSteps({ steps, color }: { steps: [ReactNode, ReactNode][]; color: string }) {
  return (
    <ol className="grid gap-3 sm:grid-cols-3">
      {steps.map(([art, text], i) => (
        <li key={i} className="flex items-start gap-2">
          <span className="shrink-0 mt-0.5 w-5 h-5 rounded-full text-3xs font-bold flex items-center justify-center text-white"
            style={{ backgroundColor: color }}>{i + 1}</span>
          {art}
          <span className={`${CARD_HINT} leading-snug`}>{text}</span>
        </li>
      ))}
    </ol>
  );
}

export function MethodSteps({ methods, office, scope = 'national', reserve = false }: {
  methods: StepMethod[];
  office: 'president' | 'senate' | 'house';
  scope?: 'national' | 'state';
  /** House only: the state reserve is on for STV or Party List. */
  reserve?: boolean;
}) {
  return (
    <Card className="p-4 space-y-4">
      {methods.map((m, mi) => (
        <div key={m} className={mi > 0 ? 'pt-4 border-t border-border/50' : undefined}>
          <h4 className={`${MINOR_HEADING} mb-2`} style={{ color: COLOR[m] }}>How {TERM[m]} works</h4>
          <NumberedSteps steps={steps(m, office, scope, reserve)} color={COLOR[m]} />
        </div>
      ))}
    </Card>
  );
}

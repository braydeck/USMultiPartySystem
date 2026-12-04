import { Card } from '@/components/ui/card';
import { CARD_HINT, MINOR_HEADING } from '../../constants/typography';
import { SYSTEM_COLORS } from '../../constants/parties';
import type { FusionScope } from '../../lib/fusion';

/** What it costs a party to run its own candidate under each rule, 0-3 pips. */
const COSTS = [
  { term: 'Condorcet', color: SYSTEM_COLORS.Condorcet, pips: 0, cost: 'Almost nothing',
    why: 'Every head-to-head still counts its voters’ later choices.' },
  { term: 'IRV', color: SYSTEM_COLORS.IRV, pips: 1, cost: 'A little',
    why: 'Votes transfer when its candidate is out, but an early exit can knock out a candidate most voters preferred.' },
  { term: 'Plurality', color: SYSTEM_COLORS.Fusion, pips: 3, cost: 'A lot',
    why: 'Running alone splits the vote with the nearest parties and can hand the race to a rival.' },
];

function Pips({ n, color }: { n: number; color: string }) {
  return (
    <span className="flex gap-0.5" aria-hidden>
      {[0, 1, 2].map(i => (
        <span key={i} className={`w-3 h-1.5 rounded-sm ${i < n ? '' : 'bg-muted-foreground/20'}`}
          style={i < n ? { backgroundColor: color } : undefined} />
      ))}
    </span>
  );
}

/** How plurality with fusion counts, and the negotiation it assumes. Opens both fusion views. */
export function FusionIntroCard({ scope = 'national', office }: {
  scope?: FusionScope;
  office: 'president' | 'senate';
}) {
  const steps = [
    `Parties whose voters overlap most merge into shared ballot lines, until no two lines overlap enough. ${
      scope === 'national' ? 'The same lines run in every state.' : 'Each state forms its own lines.'}`,
    'Each line backs one nominee. Each voter marks one candidate.',
    office === 'president'
      ? 'The most votes wins the state and all its electors.'
      : 'The most votes wins the seat.',
  ];
  return (
    <Card className="p-4 space-y-4">
      <ol className="grid gap-3 sm:grid-cols-3">
        {steps.map((s, i) => (
          <li key={i} className="flex gap-2">
            <span className="shrink-0 w-5 h-5 rounded-full text-3xs font-bold flex items-center justify-center text-white"
              style={{ backgroundColor: SYSTEM_COLORS.Fusion }}>{i + 1}</span>
            <span className={`${CARD_HINT} leading-snug`}>{s}</span>
          </li>
        ))}
      </ol>

      <div className="pt-3 border-t border-border/50">
        <h4 className={`${MINOR_HEADING} mb-1`}>This view assumes the parties negotiate</h4>
        <p className={`${CARD_HINT} mb-3`}>
          What a party loses by running its own candidate:
        </p>
        <div className="grid gap-3 sm:grid-cols-3">
          {COSTS.map(c => (
            <div key={c.term} className="rounded-md border border-border/60 p-2.5">
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className="text-xs font-semibold" style={{ color: c.color }}>{c.term}</span>
                <Pips n={c.pips} color={c.color} />
              </div>
              <div className="text-sm font-medium text-foreground mb-0.5">{c.cost}</div>
              <p className={`${CARD_HINT} leading-snug`}>{c.why}</p>
            </div>
          ))}
        </div>
        <p className={`${CARD_HINT} mt-3`}>
          Under plurality, parties avoid that loss only by agreeing before the election on shared
          nominees. The coalitions here assume they do.
        </p>
      </div>
    </Card>
  );
}

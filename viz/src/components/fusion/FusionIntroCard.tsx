import { Card } from '@/components/ui/card';
import { CARD_HINT, MINOR_HEADING } from '../../constants/typography';
import { gatesText, type FusionScope } from '../../lib/fusion';

/** How plurality with fusion counts, and the negotiation it assumes. Opens both fusion views. */
export function FusionIntroCard({ scope = 'national', office }: {
  scope?: FusionScope;
  office: 'president' | 'senate';
}) {
  return (
    <Card className="p-4 space-y-3">
      <p className={`${CARD_HINT} leading-relaxed max-w-3xl`}>
        Each voter marks one candidate. {gatesText(scope)}{' '}
        {office === 'president'
          ? 'Each state gives all its electors to its plurality winner.'
          : 'Each state elects by plurality.'}
      </p>
      <div className="pt-3 border-t border-border/50 max-w-3xl">
        <h4 className={`${MINOR_HEADING} mb-1.5`}>This view assumes the parties negotiate</h4>
        <p className={`${CARD_HINT} leading-relaxed`}>
          On a ranked ballot, a party can run its own candidate at little cost: if that candidate is
          eliminated, each vote moves to the voter&apos;s next choice. IRV keeps some of the cost,
          because a candidate eliminated early can be one most voters preferred to the winner. Under
          plurality, a party that runs alone splits the vote with the parties nearest it and can hand
          the race to a rival. Parties avoid that only by agreeing before the election to back one
          shared nominee. The coalitions here assume the parties make those agreements, merging by how
          much their voters overlap.
        </p>
      </div>
    </Card>
  );
}

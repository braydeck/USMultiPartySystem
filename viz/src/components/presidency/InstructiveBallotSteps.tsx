import { Card } from '@/components/ui/card';
import { MINOR_HEADING } from '../../constants/typography';
import { NumberedSteps, Svg } from '../shared/MethodSteps';

/**
 * "How the instructive ballot works": three steps in MethodSteps' layout, neutral slate because it is not a
 * counting rule. Generic candidates, so it does not say which route picked the two finalists.
 */
const INK = '#334155';
const GREY = '#cbd5e1';

function RankFinalists() {
  return (
    <Svg label="A ballot ranking five candidates, two of them the national finalists">
      {[0, 1, 2, 3, 4].map(i => {
        const fin = i === 1 || i === 3, y = 6 + i * 7;
        return (
          <g key={i}>
            <rect x="8" y={y - 2.5} width="5" height="5" rx="1" fill={fin ? INK : GREY} />
            <rect x="16" y={y - 2} width={fin ? 40 : 28} height="4" rx="2" fill={fin ? INK : GREY} />
          </g>
        );
      })}
    </Svg>
  );
}

function VoteToHigher() {
  return (
    <Svg label="A ballot's vote goes to the finalist it ranks higher; the other finalist is greyed">
      <rect x="4" y="5" width="22" height="12" rx="2" fill={INK} />
      <rect x="4" y="23" width="22" height="12" rx="2" fill="currentColor" fillOpacity=".25" />
      <rect x="46" y="14" width="14" height="12" rx="2" fill="none" stroke="currentColor" strokeOpacity=".6" />
      <path d="M45 18 L29 11" stroke={INK} strokeWidth="1.8" strokeLinecap="round" fill="none" />
      <path d="M29 11 l6 -0.5 M29 11 l2 5.5" stroke={INK} strokeWidth="1.8" strokeLinecap="round" fill="none" />
      <path d="M45 23 L29 29" stroke="currentColor" strokeOpacity=".35" strokeWidth="1.8" strokeDasharray="2.5 2.5" fill="none" />
    </Svg>
  );
}

function SplitElectors() {
  return (
    <Svg label="A state's ten electors split six and four between the two finalists">
      <rect x="4" y="14" width="33" height="12" rx="2" fill={INK} />
      <rect x="39" y="14" width="21" height="12" rx="2" fill="currentColor" fillOpacity=".25" />
      <text x="20.5" y="23" fontSize="8" textAnchor="middle" fontWeight="700" fill="#fff">6</text>
      <text x="49.5" y="23" fontSize="8" textAnchor="middle" fontWeight="700" fill="currentColor">4</text>
    </Svg>
  );
}

export function InstructiveBallotSteps() {
  return (
    <Card className="p-4">
      <h4 className={`${MINOR_HEADING} mb-2`} style={{ color: INK }}>How the instructive ballot works</h4>
      <NumberedSteps color={INK} steps={[
        [<RankFinalists />, <>Voters <strong className="font-semibold text-foreground">rank</strong> all candidates. A national count names <strong className="font-semibold text-foreground">two finalists</strong>.</>],
        [<VoteToHigher />, <>Each ballot tells electors to <strong className="font-semibold text-foreground">assign</strong> the vote to its <strong className="font-semibold text-foreground">highest-ranked national finalist</strong>.</>],
        [<SplitElectors />, <>States split electors proportionally, so the Electoral College elects the <strong className="font-semibold text-foreground">national count’s winner</strong>.</>],
      ]} />
    </Card>
  );
}

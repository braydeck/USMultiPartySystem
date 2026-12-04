import { useMemo } from 'react';
import { Card } from '@/components/ui/card';
import { CartogramPanel, type CartogramView } from '../presidential/CartogramPanel';
import { FusionGridCard } from './FusionGridCard';
import { CoalitionFormation } from './CoalitionFormation';
import { TwoPartyCard } from './TwoPartyCard';
import { TicketBars } from './BallotLines';
import { CARD_HEADING, CARD_HINT } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { allocateEC, ecWeights, type ECTally } from '../../lib/ecAllocation';
import { ECBar } from '../presidential/ECScenarioCards';
import { FusionIntroCard } from './FusionIntroCard';
import { Button } from '@/components/ui/button';
import type { HouseStateEntry, PresidentialStateWinner } from '../../types';
import { useFusionCell, parseTickets, useFusionData, useFusionSetting } from '../../lib/fusion';

const name = (p: string) => PARTY_NAMES[p] ?? p;

/** Electoral College winners across resamples, coalitions formed again in each. */
function ewText(dist: Record<string, number>, draws: number): string {
  const parts = Object.entries(dist).sort((a, b) => b[1] - a[1])
    .map(([p, v]) => `${p === 'none' ? 'no one' : name(p)} ${Math.round(v * 100)}%`);
  return `Electoral College winner across ${draws} resamples, coalitions formed again in each: ${parts.join(', ')}.`;
}

/** The national race under plurality with fusion at the page's fusion setting: each state's plurality
 *  winner, and the Electoral College under current law (statewide winner-take-all). */
export function useFusionPresidency(stop: string, houseStateMap: Record<string, HouseStateEntry>) {
  const ctl = useFusionSetting();
  const data = useFusionData(stop);
  const cell = useFusionCell(data, ctl.setting);
  const weights = useMemo(() => ecWeights(houseStateMap), [houseStateMap]);
  const tally = useMemo(() => {
    if (!data || !cell) return null;
    const sw: Record<string, PresidentialStateWinner> = {};
    data.states.forEach((fips, i) => {
      const w = cell.pw[i];
      sw[fips] = { stateAbbr: data.abbr[i], winner: w, condorcetWinner: w, pod: '', nRespondents: 0, shares: { [w]: 1 } };
    });
    return allocateEC(sw, weights, 'fptp');
  }, [data, cell, weights]);
  return { ctl, data, cell, tally };
}

/** One sentence: the Electoral College winner, and the popular-vote leader where that differs. */
function headline(tally: ECTally, pv: Record<string, number>): string {
  const [popParty, popPct] = Object.entries(pv).sort((a, b) => b[1] - a[1])[0];
  const w = tally.winner;
  const ev = tally.byParty.find(p => p.code === w)?.ev;
  if (w && w === popParty) return `${name(w)} wins with ${ev} of ${tally.total} electors and ${popPct.toFixed(1)}% of the popular vote.`;
  return `${w
    ? `${name(w)} wins with ${ev} of ${tally.total} electors`
    : `No nominee reaches ${tally.majority} of ${tally.total} electors, so the House decides`}; ${name(popParty)} leads the popular vote with ${popPct.toFixed(1)}%.`;
}

/** The fusion result in brief, for the ranked-ballot page, with a way into the full view. */
export function FusionPresidencySummary({ stop, houseStateMap, onOpen }: {
  stop: string;
  houseStateMap: Record<string, HouseStateEntry>;
  onOpen: () => void;
}) {
  const { cell, tally } = useFusionPresidency(stop, houseStateMap);
  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>Plurality with Fusion</h4>
      <p className={`${CARD_HINT} mb-3`}>
        Parties endorse shared nominees, and each state gives all its electors to its plurality winner.
      </p>
      {cell && tally ? (
        <>
          <p className="text-sm text-foreground mb-2">{headline(tally, cell.pv)}</p>
          <ECBar tally={tally} />
        </>
      ) : <p className={CARD_HINT}>Loading plurality results…</p>}
      <Button variant="secondary" size="sm" className="mt-3" onClick={onOpen}>See the fusion count</Button>
    </Card>
  );
}

/** The presidency under plurality with fusion: one national set of ballot lines, a plurality in
 *  every state, and the Electoral College under current law (statewide winner-take-all). */
export function FusionPresidencyView({ stop, houseStateMap, ranked }: {
  stop: string;
  houseStateMap: Record<string, HouseStateEntry>;
  /** The page's ranked-ballot presidents, as party codes, for comparison. */
  ranked: { irv: string; condorcet: string };
}) {
  const { ctl, data, cell, tally } = useFusionPresidency(stop, houseStateMap);

  const view = useMemo<CartogramView | null>(() => {
    if (!tally) return null;
    const countsByAbbr: Record<string, Record<string, number>> = {};
    const evByAbbr: Record<string, number> = {};
    for (const s of tally.states) { countsByAbbr[s.abbr] = s.electors; evByAbbr[s.abbr] = s.ev; }
    return {
      basis: 'ec', countsByAbbr, apportion: false, evByAbbr,
      totals: tally.byParty.map(p => ({ code: p.code, value: p.ev })),
      majority: tally.majority, format: String,
      perStateSuffix: abbr => ` · ${evByAbbr[abbr] ?? 0} electors`,
      nationalLabel: `${tally.total} electors`,
      summary: `${tally.majority} of ${tally.total} electors wins. `
        + (tally.winner ? `${name(tally.winner)} clears it.` : 'Nobody clears it, so the House decides.'),
      blurb: 'Each state gives all its electors to its plurality winner among the nominees on the ballot.',
      footnote: 'One hexagon = one elector. States are sized by electoral votes.',
      ariaLabel: 'Electoral college cartogram under plurality with fusion',
      subject: 'elector map',
    };
  }, [tally]);

  if (!data || !cell || !tally || !view) {
    return <Card className="p-4"><p className={CARD_HINT}>Loading plurality results…</p></Card>;
  }

  const rankedText = ranked.irv === ranked.condorcet
    ? `On ranked ballots, IRV and Condorcet both elect ${name(ranked.irv)}.`
    : `On ranked ballots, IRV elects ${name(ranked.irv)} and Condorcet elects ${name(ranked.condorcet)}.`;

  return (
    <>
      <FusionIntroCard office="president" />

      <Card className="p-4 space-y-3">
        <div>
          <h4 className={`${CARD_HEADING} mb-1`}>Presidency · Plurality with Fusion</h4>
          <p className="text-sm font-medium text-foreground">{headline(tally, cell.pv)}</p>
          <p className={`${CARD_HINT} mt-1`}>
            {ewText(cell.ewDist, data.bootstrapDraws)} {rankedText}
          </p>
        </div>
        <TicketBars tickets={parseTickets(cell.plv)} />
      </Card>

      <Card className="p-4">
        <CartogramPanel view={view} />
      </Card>

      <CoalitionFormation data={data} cell={cell} />

      <TwoPartyCard data={data} cell={cell} />

      <FusionGridCard data={data} ctl={ctl} office="president" />
    </>
  );
}

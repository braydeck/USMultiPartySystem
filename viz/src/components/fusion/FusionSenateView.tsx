import { useMemo, useState } from 'react';
import { Card } from '@/components/ui/card';
import { SenateMap } from '../senate/SenateMap';
import { FusionControls } from './FusionControls';
import { FusionGridCard } from './FusionGridCard';
import { BallotLines } from './BallotLines';
import { BlocBar, PartySeatList } from './FusionBlocs';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { delegationSeats } from '../../lib/senateDelegations';
import type { StateUncertainty } from '../../lib/uncertainty';
import type { SenateSeat } from '../../types';
import { cellKey, majorityText, parseLines, useFusionData, useFusionSetting } from '../../lib/fusion';

/** The Senate under plurality with fusion, in place of the ranked-ballot cards. `cond` and `irv`
 *  are this page's own Condorcet and IRV states, for the side-by-side chamber. */
export function FusionSenateView({ stop, cond, irv }: {
  stop: string;
  cond?: Record<string, StateUncertainty>;
  irv?: Record<string, StateUncertainty>;
}) {
  const ctl = useFusionSetting();
  const data = useFusionData(stop);
  const cell = data?.cells[cellKey(ctl.setting)];

  // The map reads the same shape as the bootstrap payload, so the app's two-seat rule (leader
  // twice, or leader and runner-up when their resample win shares are close) applies unchanged.
  const { seats, states } = useMemo(() => {
    if (!data || !cell) return { seats: [] as SenateSeat[], states: {} as Record<string, StateUncertainty> };
    const seats: SenateSeat[] = [];
    const states: Record<string, StateUncertainty> = {};
    data.states.forEach((fips, i) => {
      const [dist, observed] = cell.st[i];
      const [modal, pModal] = Object.entries(dist).sort((a, b) => b[1] - a[1])[0];
      seats.push({ stateFips: fips, stateAbbr: data.abbr[i], senatorCode: modal, senatorLabel: modal,
        senatorType: 'pure', primaryCluster: '', secondaryCluster: '' });
      states[fips] = { observed, modal, pModal, pObserved: dist[observed] ?? 0, dist, substituted: observed !== modal };
    });
    return { seats, states };
  }, [data, cell]);

  // Default to the closest race: the state whose leading party wins the fewest resamples.
  const closest = useMemo(() => {
    if (!data || !cell) return 0;
    let best = 0, low = 2;
    cell.st.forEach(([dist], i) => {
      const top = Math.max(...Object.values(dist));
      if (top < low) { low = top; best = i; }
    });
    return best;
  }, [data, cell]);
  const [pick, setPick] = useState<string | null>(null);

  if (!data || !cell) {
    return (
      <>
        <FusionControls ctl={ctl} />
        <Card className="p-4"><p className={CARD_HINT}>Loading plurality results…</p></Card>
      </>
    );
  }

  const si = pick ? Math.max(0, data.states.indexOf(pick)) : closest;
  const total = Object.values(cell.seats).reduce((a, b) => a + b, 0);
  const condSeats = cond ? delegationSeats(cond) : undefined;
  const irvSeats = irv ? delegationSeats(irv) : undefined;
  const [stDist, stPoint, stLines] = cell.st[si];

  return (
    <>
      <FusionControls ctl={ctl} />

      <Card className="p-4 space-y-3">
        <div>
          <h4 className={`${CARD_HEADING} mb-1`}>Senate Chamber · Plurality with Fusion · {total} seats</h4>
          <p className="text-sm font-medium text-foreground">{majorityText(cell.maj)} ({data.senateMajority} of {total}).</p>
        </div>
        <BlocBar label="Plurality with fusion" seats={cell.seats} blocs={data.blocs} total={total} majority={data.senateMajority} />
        {condSeats && <BlocBar label="Condorcet" seats={condSeats} blocs={data.blocs} total={total} majority={data.senateMajority} />}
        {irvSeats && <BlocBar label="IRV" seats={irvSeats} blocs={data.blocs} total={total} majority={data.senateMajority} />}
        <PartySeatList seats={cell.seats} />
        <p className={CARD_HINT}>
          Left: DSA, Progressive, Labor. Center: Civic Union, Solidarity, Order and Opportunity. Right:
          Conservative, Libertarian, Nationalist. The line marks {data.senateMajority} seats. Plurality seats
          come from {data.bootstrapDraws} resamples of each state&apos;s respondents with the parties held fixed.
        </p>
      </Card>

      <Card className="p-4">
        <SenateMap seats={seats} states={states} />
      </Card>

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h4 className={CARD_HEADING}>On the Ballot in {data.abbr[si]}</h4>
          <label className="flex items-center gap-2">
            <span className={FIELD_LABEL}>State</span>
            <select value={data.states[si]} onChange={e => setPick(e.target.value)}
              className="text-sm border rounded px-2 py-1 bg-background">
              {data.states.map((f, i) => ({ f, a: data.abbr[i] }))
                .sort((x, y) => x.a.localeCompare(y.a))
                .map(({ f, a }) => <option key={f} value={f}>{a}</option>)}
            </select>
          </label>
        </div>
        <BallotLines lines={parseLines(stLines)} />
        <p className={`${CARD_HINT} mt-2`}>
          {(() => {
            const ranked = Object.entries(stDist).sort((a, b) => b[1] - a[1]);
            const lead = ranked.map(([p, v]) => `${PARTY_NAMES[p] ?? p} ${Math.round(v * 100)}%`).join(', ');
            return `${PARTY_NAMES[stPoint] ?? stPoint} wins the full sample. Share of resamples won: ${lead}.`;
          })()}
        </p>
      </Card>

      <FusionGridCard data={data} ctl={ctl} office="senate" />
    </>
  );
}

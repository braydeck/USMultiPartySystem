import { useMemo, useState } from 'react';
import { Card } from '@/components/ui/card';
import { SenateMap } from '../senate/SenateMap';
import { FusionGridCard } from './FusionGridCard';
import { useDcStatehood } from '../../lib/dc';
import { CoalitionFormation } from './CoalitionFormation';
import { TicketBars } from './BallotLines';
import { CarriedMatrix, type CarriedRow } from './CarriedMatrix';
import { ChamberBar, PartySeatList } from './ChamberBar';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { delegationSeats, delegations } from '../../lib/senateDelegations';
import type { StateUncertainty } from '../../lib/uncertainty';
import type { SenateSeat } from '../../types';
import {
  fusionSenateWithoutDC, gatesText, useFusionCell, parseLines, parseTickets, useFusionData, useFusionSetting,
} from '../../lib/fusion';

const name = (p: string) => PARTY_NAMES[p] ?? p;

/** The Senate under plurality with fusion, in place of the ranked-ballot cards. `cond` and `irv`
 *  are this page's own Condorcet and IRV states, for the side-by-side chamber. Settings live in the
 *  tab's sticky bar. */
export function FusionSenateView({ stop, cond, irv }: {
  stop: string;
  cond?: Record<string, StateUncertainty>;
  irv?: Record<string, StateUncertainty>;
}) {
  const ctl = useFusionSetting();
  const [dc] = useDcStatehood();
  const raw = useFusionData(stop);
  const data = useMemo(() => fusionSenateWithoutDC(raw, dc), [raw, dc]);
  const cell = useFusionCell(data, ctl.setting);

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

  // Seats by the party that won them, and how many each other party's line helped carry.
  const carried = useMemo((): CarriedRow[] => {
    if (!data || !cell) return [];
    const by: Record<string, { seats: number; states: Set<string>; carried: Record<string, number> }> = {};
    const idx = Object.fromEntries(data.states.map((f, i) => [f, i]));
    for (const d of delegations(states)) {
      const i = idx[d.fips];
      const lines = parseLines(cell.st[i][2]);
      for (const p of d.seats) {
        const line = lines.find(l => l.nominee === p) ?? { nominee: p, endorsers: [] };
        const row = (by[p] ??= { seats: 0, states: new Set(), carried: {} });
        row.seats += 1;
        row.states.add(data.abbr[i]);
        for (const e of line.endorsers) row.carried[e] = (row.carried[e] ?? 0) + 1;
      }
    }
    return Object.entries(by).map(([nominee, r]) => ({ nominee, seats: r.seats, states: r.states.size, carried: r.carried }))
      .sort((a, b) => b.seats - a.seats);
  }, [data, cell, states]);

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
    return <Card className="p-4"><p className={CARD_HINT}>Loading plurality results…</p></Card>;
  }

  const si = pick ? Math.max(0, data.states.indexOf(pick)) : closest;
  const total = Object.values(cell.seats).reduce((a, b) => a + b, 0);
  const condSeats = cond ? delegationSeats(cond) : undefined;
  const irvSeats = irv ? delegationSeats(irv) : undefined;
  const [stDist, stPoint, , stVotes] = cell.st[si];

  return (
    <>
      <Card className="p-4">
        <p className={`${CARD_HINT} leading-relaxed max-w-3xl`}>
          Each voter marks one candidate. {gatesText(ctl.setting.scope)} Each state elects by plurality.
        </p>
      </Card>

      <Card className="p-4 space-y-3">
        <h4 className={CARD_HEADING}>Senate Chamber · Plurality with Fusion · {total} seats</h4>
        <ChamberBar label="Plurality with fusion" seats={cell.seats} total={total} majority={data.senateMajority} />
        {condSeats && <ChamberBar label="Condorcet" seats={condSeats} total={total} majority={data.senateMajority} />}
        {irvSeats && <ChamberBar label="IRV" seats={irvSeats} total={total} majority={data.senateMajority} />}
        <PartySeatList seats={cell.seats} />
      </Card>

      <Card className="p-4">
        <h4 className={`${CARD_HEADING} mb-1`}>Who Endorsed the Winners</h4>
        <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
          The outlined cell in each row counts the seats that party won. Each other cell counts the seats
          in which the column's party endorsed the row's winner.
        </p>
        <CarriedMatrix rows={carried} />
      </Card>

      <Card className="p-4">
        <SenateMap seats={seats} states={states} />
      </Card>

      {ctl.setting.scope === 'national' && <CoalitionFormation data={data} cell={cell} />}

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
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
        <TicketBars tickets={parseTickets(stVotes)} />
        <p className={`${CARD_HINT} mt-3`}>
          {name(stPoint)} wins the full sample. Share of {data.bootstrapDraws} resamples won:{' '}
          {Object.entries(stDist).sort((a, b) => b[1] - a[1])
            .map(([p, v]) => `${name(p)} ${Math.round(v * 100)}%`).join(', ')}.
        </p>
      </Card>

      <FusionGridCard data={data} ctl={ctl} office="senate" />
    </>
  );
}

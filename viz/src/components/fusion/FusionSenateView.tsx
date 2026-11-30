import { useMemo, useState } from 'react';
import { Card } from '@/components/ui/card';
import { SenateMap } from '../senate/SenateMap';
import { FusionGridCard } from './FusionGridCard';
import { TicketBars, TicketChip } from './BallotLines';
import { BlocBar, BlocKey, PartySeatList } from './FusionBlocs';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { delegationSeats, delegations } from '../../lib/senateDelegations';
import type { StateUncertainty } from '../../lib/uncertainty';
import type { SenateSeat } from '../../types';
import {
  cellKey, majorityText, parseLines, parseTickets, useFusionData, useFusionSetting,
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

  // Seats grouped by the ticket that won them: a nominee plus the parties whose lines carried it.
  const tickets = useMemo(() => {
    if (!data || !cell) return [];
    const byKey: Record<string, { nominee: string; endorsers: string[]; seats: number; states: Set<string> }> = {};
    const idx = Object.fromEntries(data.states.map((f, i) => [f, i]));
    for (const d of delegations(states)) {
      const i = idx[d.fips];
      const lines = parseLines(cell.st[i][2]);
      for (const p of d.seats) {
        const line = lines.find(l => l.nominee === p) ?? { nominee: p, endorsers: [] };
        const endorsers = [...line.endorsers].sort();
        const key = [line.nominee, ...endorsers].join('+');
        byKey[key] ??= { nominee: line.nominee, endorsers, seats: 0, states: new Set() };
        byKey[key].seats += 1;
        byKey[key].states.add(data.abbr[i]);
      }
    }
    return Object.values(byKey).sort((a, b) => b.seats - a.seats);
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
  const maxSeats = Math.max(...tickets.map(t => t.seats), 1);

  return (
    <>
      <Card className="p-4">
        <p className={`${CARD_HINT} leading-relaxed max-w-3xl`}>
          Each voter marks one candidate. A party can skip running its own nominee and put an ally&apos;s
          nominee on its ballot line instead, when enough of its voters also sit in the ally&apos;s factor
          space (the Party Overlap chart on the Parties tab). Each state elects by plurality.
        </p>
      </Card>

      <Card className="p-4 space-y-3">
        <div>
          <h4 className={`${CARD_HEADING} mb-1`}>Senate Chamber · Plurality with Fusion · {total} seats</h4>
          <p className="text-sm font-medium text-foreground">{majorityText(cell.maj)} ({data.senateMajority} of {total}).</p>
        </div>
        <BlocKey blocs={data.blocs} majority={data.senateMajority} />
        <BlocBar label="Plurality with fusion" seats={cell.seats} blocs={data.blocs} total={total} majority={data.senateMajority} />
        {condSeats && <BlocBar label="Condorcet" seats={condSeats} blocs={data.blocs} total={total} majority={data.senateMajority} />}
        {irvSeats && <BlocBar label="IRV" seats={irvSeats} blocs={data.blocs} total={total} majority={data.senateMajority} />}
        <PartySeatList seats={cell.seats} />
      </Card>

      <Card className="p-4">
        <h4 className={`${CARD_HEADING} mb-1`}>Winning Tickets</h4>
        <p className={`${CARD_HINT} mb-3`}>Seats by the nominee who won them and the parties whose lines carried that nominee.</p>
        <div className="space-y-1.5">
          {tickets.map(t => (
            <div key={[t.nominee, ...t.endorsers].join('+')} className="grid grid-cols-[minmax(0,1fr)_minmax(0,2fr)] items-center gap-3">
              <TicketChip nominee={t.nominee} endorsers={t.endorsers} />
              <div className="flex items-center gap-2">
                <div className="h-4 rounded-sm bg-slate-400" style={{ width: `${(t.seats / maxSeats) * 100}%`, minWidth: '0.5rem' }} />
                <span className="text-xs tabular-nums text-foreground whitespace-nowrap">
                  {t.seats} seat{t.seats === 1 ? '' : 's'} · {t.states.size} state{t.states.size === 1 ? '' : 's'}
                </span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-4">
        <SenateMap seats={seats} states={states} />
      </Card>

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

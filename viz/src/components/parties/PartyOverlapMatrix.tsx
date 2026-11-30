import { useMemo } from 'react';
import { PartyFlowHeatmap } from '../shared/PartyFlowMatrix';
import { ToggleGroup } from '../shared/ToggleGroup';
import { useUrlState } from '../../hooks/useUrlState';
import { overlapRows, similarityOrder } from '../../lib/partyOverlap';
import { orderRows } from '../../lib/partyFlow';
import { CARD_HEADING, CARD_HINT } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { Card } from '@/components/ui/card';

const AXES = { row: 'voters of', col: 'also fit' };
const SORTS = ['similarity', 'ideology'] as const;
type Sort = typeof SORTS[number];
const SORT_LABELS: Record<Sort, string> = { similarity: 'Similarity', ideology: 'Ideology' };
const VIEWS = ['all', 'spillover'] as const;
type View = typeof VIEWS[number];
const VIEW_LABELS: Record<View, string> = { all: 'All voters', spillover: 'Spillover only' };

/** How much each party's voters also fit every other party, read off the same cluster
 *  membership probabilities that build the ranked ballots. Uses all four factors at once, so
 *  no overlap is created or hidden by projecting onto two axes. */
export function PartyOverlapMatrix({ selected = [] }: { selected?: string[] }) {
  const [sort, setSort] = useUrlState<Sort>('ovsort', 'similarity', { allowed: [...SORTS] });
  const [view, setView] = useUrlState<View>('ovview', 'all', { allowed: [...VIEWS] });
  const allRows = useMemo(() => overlapRows(), []);
  const rows = useMemo(() => (view === 'spillover' ? overlapRows(true) : allRows), [view, allRows]);
  // Similarity order comes from the all-voter rows in both views, so toggling the view keeps
  // every party in place.
  const ordered = useMemo(() => {
    if (sort === 'ideology') return orderRows(rows, 'ideology');
    const seq = similarityOrder(allRows);
    return [...rows].sort((a, b) => seq.indexOf(a.party) - seq.indexOf(b.party));
  }, [rows, allRows, sort]);
  const example = useMemo(() => {
    const prg = rows.find(r => r.party === 'PRG');
    const top = prg && [...prg.segments].sort((a, b) => b.share - a.share)[0];
    if (!prg || !top) return '';
    return view === 'spillover'
      ? `Of Progressive voters' fit outside their party, ${Math.round(top.share * 100)}% goes to ${PARTY_NAMES[top.party]}.`
      : `Progressive voters fit Progressive ${Math.round((prg.selfShare ?? 0) * 100)}% on average and ${PARTY_NAMES[top.party]} ${Math.round(top.share * 100)}%.`;
  }, [rows, view]);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div className="max-w-2xl">
          <h4 className={`${CARD_HEADING} mb-1`}>Party Overlap</h4>
          <p className={`${CARD_HINT} leading-relaxed`}>
            {view === 'spillover'
              ? 'Each row shows where a party\'s voters fit outside it, summing to 100%.'
              : 'Home is each party\'s voters\' average fit to their own party.'}{' '}
            {example}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ToggleGroup label="Show" value={view} onChange={setView} options={VIEWS} labels={VIEW_LABELS} />
          <ToggleGroup label="Order" value={sort} onChange={setSort} options={SORTS} labels={SORT_LABELS} />
        </div>
      </div>
      <PartyFlowHeatmap rows={ordered} axes={AXES} selfLabel="Home" selected={selected} />
    </Card>
  );
}

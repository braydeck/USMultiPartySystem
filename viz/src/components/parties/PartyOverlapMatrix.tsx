import { useMemo } from 'react';
import { PartyFlowHeatmap } from '../shared/PartyFlowMatrix';
import { ToggleGroup } from '../shared/ToggleGroup';
import { useUrlState } from '../../hooks/useUrlState';
import { secondChoiceRows, similarityOrder } from '../../lib/partyOverlap';
import { orderRows } from '../../lib/partyFlow';
import { CARD_HEADING, CARD_HINT } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { Card } from '@/components/ui/card';

const AXES = { row: 'voters of', col: 'second choice' };
const SORTS = ['similarity', 'ideology'] as const;
type Sort = typeof SORTS[number];
const SORT_LABELS: Record<Sort, string> = { similarity: 'Similarity', ideology: 'Ideology' };

/** Which party each party's voters fit next best after their own, as a share of those voters.
 *  Second choices come from the same cluster membership probabilities that build the ranked
 *  ballots, so they use all four factors at once. */
export function PartyOverlapMatrix({ selected = [] }: { selected?: string[] }) {
  const [sort, setSort] = useUrlState<Sort>('ovsort', 'similarity', { allowed: [...SORTS] });
  const rows = useMemo(() => secondChoiceRows(), []);
  const ordered = useMemo(() => {
    if (sort === 'ideology') return orderRows(rows, 'ideology');
    const seq = similarityOrder(rows);
    return [...rows].sort((a, b) => seq.indexOf(a.party) - seq.indexOf(b.party));
  }, [rows, sort]);
  const example = useMemo(() => {
    const prg = rows.find(r => r.party === 'PRG');
    const top = prg && [...prg.segments].sort((a, b) => b.share - a.share)[0];
    return prg && top
      ? `${Math.round(top.share * 100)}% of Progressive voters have ${PARTY_NAMES[top.party]} as their second choice.`
      : '';
  }, [rows]);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div className="max-w-2xl">
          <h4 className={`${CARD_HEADING} mb-1`}>Party Overlap</h4>
          <p className={`${CARD_HINT} leading-relaxed`}>
            Each row splits one party's voters by their second choice, the party they fit best after
            their own. {example}
          </p>
        </div>
        <ToggleGroup label="Order" value={sort} onChange={setSort} options={SORTS} labels={SORT_LABELS} />
      </div>
      <PartyFlowHeatmap rows={ordered} axes={AXES} selected={selected} />
    </Card>
  );
}

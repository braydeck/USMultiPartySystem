import { useMemo } from 'react';
import { PartyFlowHeatmap } from '../shared/PartyFlowMatrix';
import { ToggleGroup } from '../shared/ToggleGroup';
import { useUrlState } from '../../hooks/useUrlState';
import { alsoInRows, similarityOrder } from '../../lib/partyOverlap';
import { orderRows } from '../../lib/partyFlow';
import { CARD_HEADING, CARD_HINT } from '../../constants/typography';
import { PARTY_NAMES } from '../../constants/parties';
import { useIsPhone } from '../../hooks/useIsPhone';
import { PartyCode } from '../shared/PartyRowLabel';
import { Card } from '@/components/ui/card';

const AXES = { row: 'voters of', col: 'also sit in' };
const SORTS = ['similarity', 'ideology'] as const;
type Sort = typeof SORTS[number];
const SORT_LABELS: Record<Sort, string> = { similarity: 'Similarity', ideology: 'Ideology' };

/** Where parties overlap in factor space: the share of each party's voters who also sit in another
 *  party's space, on all four factors at once. */
export function PartyOverlapMatrix({ selected = [] }: { selected?: string[] }) {
  const [sort, setSort] = useUrlState<Sort>('ovsort', 'similarity', { allowed: [...SORTS] });
  const phone = useIsPhone();
  const rows = useMemo(() => alsoInRows(), []);
  const ordered = useMemo(() => {
    if (sort === 'ideology') return orderRows(rows, 'ideology');
    const seq = similarityOrder(rows);
    return [...rows].sort((a, b) => seq.indexOf(a.party) - seq.indexOf(b.party));
  }, [rows, sort]);
  const example = useMemo(() => {
    const prg = rows.find(r => r.party === 'PRG');
    const top = prg && [...prg.segments].sort((a, b) => b.share - a.share)[0];
    return prg && top
      ? `${Math.round(top.share * 100)}% of Progressive voters also sit in ${PARTY_NAMES[top.party]}'s factor space.`
      : '';
  }, [rows]);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div className="max-w-2xl">
          <h4 className={`${CARD_HEADING} mb-1`}>Party Overlap</h4>
          <p className={`${CARD_HINT} leading-relaxed`}>
            Each cell is the share of the row party&apos;s voters who also sit in the column party&apos;s
            factor space. {example}
          </p>
        </div>
        <ToggleGroup label="Order" value={sort} onChange={setSort} options={SORTS} labels={SORT_LABELS} />
      </div>
      <PartyFlowHeatmap rows={ordered} axes={AXES} selected={selected} compact={phone} />
      {phone && (
        <p className={`${CARD_HINT} mt-3 flex flex-wrap gap-x-3 gap-y-1`}>
          {ordered.map(r => (
            <span key={r.party} className="inline-flex items-center gap-1">
              <PartyCode code={r.party} className="text-3xs font-bold" /> {PARTY_NAMES[r.party]}
            </span>
          ))}
        </p>
      )}
    </Card>
  );
}

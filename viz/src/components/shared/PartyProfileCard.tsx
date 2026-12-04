import type { ClusterProfile } from '../../types';
import { getBlendColor, DISPLAY_FACTORS, PARTY_BLURBS, FACTOR_DOMAINS } from '../../constants/parties';
import { bamForZ, bamForPctile, BAM_TEXT_LOW, BAM_TEXT_HIGH } from '../../lib/bam';
import { popShareLabel } from '../../lib/population';
import { Card } from '@/components/ui/card';
import { CARD_HINT } from '../../constants/typography';

const FACTOR_SHORT_LABEL: Record<string, string> = {
  F1: 'Security',
  F2: 'Government Trust',
  F4: 'Culture',
  F5: 'Economy',
};

/** The two ends of each bar, in plain policy terms, printed under it: low end left, high end right. */
const ENDPOINTS: Record<string, { low: string; high: string }> = {
  F1: { low: 'Civil liberties', high: 'Law and order' },
  F2: { low: 'Trusts government', high: 'Distrusts government' },
  F4: { low: 'Culturally progressive', high: 'Culturally conservative' },
  F5: { low: 'More social spending', high: 'Less social spending' },
};

/** Within half a standard deviation of the average adult: no lean worth naming. */
const NEAR_AVERAGE = 'near average';

/** Each end as an adjective, for the descriptor beside the factor name. */
const POLE_ADJ: Record<string, { low: string; high: string }> = {
  F1: { low: 'civil libertarian', high: 'law-and-order' },
  F2: { low: 'trusting of government', high: 'distrustful of government' },
  F4: { low: 'culturally progressive', high: 'culturally conservative' },
  F5: { low: 'fiscally liberal', high: 'fiscally conservative' },
};

/** How far the party sits from the average adult, in standard deviations, toward which end. */
function leanLabel(f: string, z: number): string {
  const az = Math.abs(z);
  if (az < 0.5) return NEAR_AVERAGE;
  const adj = z >= 0 ? POLE_ADJ[f].high : POLE_ADJ[f].low;
  if (az < 1.0) return `slightly ${adj}`;
  if (az < 1.5) return `moderately ${adj}`;
  if (az < 2.0) return `strongly ${adj}`;
  return `very strongly ${adj}`;
}

interface Props {
  cluster: ClusterProfile;
  mode?: 'strength' | 'percentile';
}

function FactorRow({ f, z, pctile, mode }: { f: string; z: number; pctile?: number; mode: 'strength' | 'percentile' }) {
  const usePct = mode === 'percentile' && pctile != null;
  const isHigh = usePct ? pctile >= 50 : z >= 0;
  const near = !usePct && Math.abs(z) < 0.5;
  const fill = usePct ? bamForPctile(pctile) : bamForZ(z);
  const lean = isHigh ? BAM_TEXT_HIGH : BAM_TEXT_LOW;
  const ends = ENDPOINTS[f];
  // Bars run from the centre toward the end the party leans to: in standard deviations (full
  // half-width at 2.5), or from the median adult to the party's percentile.
  const width = usePct ? Math.abs(pctile - 50) : Math.min(Math.abs(z) / 2.5 * 50, 50);
  const right = usePct
    // The Government Trust row already names government, so the long phrase drops it here.
    ? `more ${(isHigh ? POLE_ADJ[f].high : POLE_ADJ[f].low).replace(' of government', '')} than ${Math.round(isHigh ? pctile : 100 - pctile)}% of adults`
    : leanLabel(f, z);
  const endClass = (side: boolean) => !near && side === isHigh ? 'font-semibold' : 'text-muted-foreground';
  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-x-1.5 text-xs mb-0.5">
        <span className="text-foreground font-medium whitespace-nowrap" title={FACTOR_DOMAINS[f]}>{FACTOR_SHORT_LABEL[f]}</span>
        <span className="text-muted-foreground"
          title={near ? 'Within half a standard deviation of the average American adult' : undefined}>· {right}</span>
      </div>
      <div className="relative h-2 bg-muted rounded-full overflow-hidden">
        <div className={`absolute top-0 h-full ${isHigh ? 'rounded-r-full' : 'rounded-l-full'}`}
          style={{ left: isHigh ? '50%' : `${50 - width}%`, width: `${width}%`, backgroundColor: fill }} />
        <div className="absolute top-0 left-1/2 w-px h-full bg-slate-400" />
      </div>
      <div className="flex justify-between gap-2 mt-0.5 text-2xs leading-tight">
        <span className={endClass(false)} style={!near && !isHigh ? { color: lean } : undefined}>{ends.low}</span>
        <span className={`text-right ${endClass(true)}`} style={!near && isHigh ? { color: lean } : undefined}>{ends.high}</span>
      </div>
    </div>
  );
}

export function PartyProfileCard({ cluster, mode = 'strength' }: Props) {
  const color = getBlendColor(cluster.party);
  const row = cluster as unknown as Record<string, number>;
  return (
    <Card className="overflow-hidden" style={{ borderColor: color + '55' }}>
      <div className="px-4 py-3 flex items-center justify-between" style={{ backgroundColor: color + '18' }}>
        <div>
          <span className="text-xs font-bold font-mono" style={{ color }}>{cluster.party}</span>
          <div className="text-sm font-semibold text-foreground">{cluster.partyName}</div>
        </div>
        <span className="text-xs text-muted-foreground" title="share of the adult population">{popShareLabel(cluster.party)}</span>
      </div>
      <div className="px-4 py-3 space-y-3">
        {DISPLAY_FACTORS.map(f => row[`z_${f}`] == null ? null : (
          <FactorRow key={f} f={f} z={row[`z_${f}`]} pctile={row[`pctile_${f}`] ?? undefined} mode={mode} />
        ))}
      </div>
      {PARTY_BLURBS[cluster.party] && (
        <div className="px-4 pb-3 pt-1 border-t border-border/40">
          <p className={`${CARD_HINT} leading-relaxed`}>{PARTY_BLURBS[cluster.party]}</p>
        </div>
      )}
    </Card>
  );
}

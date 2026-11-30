import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import { TABLE_HEADER } from '../../constants/typography';

/** One chamber as party segments in left-right order, with the majority line marked. */
export function ChamberBar({ label, seats, total, majority }: {
  label: string;
  seats: Record<string, number>;
  total: number;
  majority: number;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 mb-1">
        <span className="text-xs font-semibold text-foreground">{label}</span>
        <span className={TABLE_HEADER}>{majority} to win</span>
      </div>
      <div className="relative h-7 flex rounded-sm overflow-hidden bg-muted">
        {partyOrder().filter(p => (seats[p] ?? 0) > 0).map(p => {
          const n = seats[p];
          const c = PARTY_COLORS[p] ?? '#6b7280';
          return (
            <div key={p} className="h-full flex items-center justify-center text-3xs font-bold tabular-nums border-r border-background/60"
              style={{ width: `${(n / total) * 100}%`, backgroundColor: c, color: getContrastText(c) }}
              title={`${PARTY_NAMES[p] ?? p}: ${n}`}>
              {n / total >= 0.05 ? `${p} ${n}` : ''}
            </div>
          );
        })}
        <div className="absolute inset-y-0 w-0.5 bg-foreground" style={{ left: `${(majority / total) * 100}%` }}
          title={`${majority} to win`} />
      </div>
    </div>
  );
}

/** Every party with its seat count, zeros included, in left-right order. */
export function PartySeatList({ seats }: { seats: Record<string, number> }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {partyOrder().map(p => (
        <span key={p} className="text-xs tabular-nums rounded px-1.5 py-0.5 border"
          style={{ borderColor: (PARTY_COLORS[p] ?? '#6b7280') + '88', color: (seats[p] ?? 0) ? PARTY_COLORS[p] : undefined }}>
          {PARTY_NAMES[p] ?? p} <span className="font-semibold">{seats[p] ?? 0}</span>
        </span>
      ))}
    </div>
  );
}

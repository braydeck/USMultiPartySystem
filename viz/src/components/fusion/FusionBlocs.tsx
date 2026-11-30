import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import { TABLE_HEADER } from '../../constants/typography';
import { BLOCS, BLOC_LABELS, type Bloc } from '../../lib/fusion';

/** One chamber as three bloc segments against the majority line, with every party listed. */
export function BlocBar({ label, seats, blocs, total, majority }: {
  label: string;
  seats: Record<string, number>;
  blocs: Record<Bloc, string[]>;
  total: number;
  majority: number;
}) {
  const bt = Object.fromEntries(BLOCS.map(b => [b, blocs[b].reduce((a, p) => a + (seats[p] ?? 0), 0)])) as Record<Bloc, number>;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 mb-1">
        <span className="text-xs font-semibold text-foreground">{label}</span>
        <span className={TABLE_HEADER}>
          {BLOCS.map(b => `${BLOC_LABELS[b]} ${bt[b]}`).join(' · ')}
        </span>
      </div>
      <div className="relative h-7 flex rounded-sm overflow-hidden bg-muted">
        {BLOCS.flatMap(b => blocs[b]).filter(p => (seats[p] ?? 0) > 0).map(p => {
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
          title={`Majority: ${majority}`} />
      </div>
    </div>
  );
}

/** Which parties make up each bloc, as swatches, with the majority line explained once. */
export function BlocKey({ blocs, majority }: { blocs: Record<Bloc, string[]>; majority: number }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
      {BLOCS.map(b => (
        <span key={b} className="inline-flex items-center gap-1.5">
          <span className="font-semibold text-foreground">{BLOC_LABELS[b]}</span>
          {blocs[b].map(p => (
            <span key={p} className="inline-flex items-center gap-0.5 text-muted-foreground">
              <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: PARTY_COLORS[p] ?? '#6b7280' }} />
              {PARTY_NAMES[p] ?? p}
            </span>
          ))}
        </span>
      ))}
      <span className="inline-flex items-center gap-1 text-muted-foreground">
        <span className="w-0.5 h-3 bg-foreground" /> {majority} seats to win
      </span>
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

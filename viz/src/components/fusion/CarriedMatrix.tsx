import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import { TABLE_HEADER } from '../../constants/typography';

const name = (p: string) => PARTY_NAMES[p] ?? p;
const color = (p: string) => PARTY_COLORS[p] ?? '#6b7280';

export interface CarriedRow {
  nominee: string;
  seats: number;
  states: number;
  /** Seats this nominee won on a line the party shared, by endorsing party. */
  carried: Record<string, number>;
}

/** One row per winning party; each column counts the row's seats that the column party's line
 *  helped carry. The row party's own column (outlined) holds its total. Shading follows the share
 *  of the row's seats. */
export function CarriedMatrix({ rows }: { rows: CarriedRow[] }) {
  const used = new Set(rows.flatMap(r => [r.nominee, ...Object.keys(r.carried)]));
  const cols = partyOrder().filter(p => used.has(p));
  return (
    <div className="overflow-x-auto">
      <div className="grid gap-px items-center"
        style={{ gridTemplateColumns: `minmax(4.5rem, 9rem) repeat(${cols.length}, minmax(1.4rem, 2.25rem))`,
          maxWidth: `${9 + cols.length * 2.25}rem` }}>
        <span className={TABLE_HEADER}>Winner</span>
        {cols.map(c => (
          <span key={c} className="text-4xs sm:text-3xs font-semibold text-center" style={{ color: color(c) }} title={name(c)}>{c}</span>
        ))}
        {rows.map(r => (
          <Row key={r.nominee} r={r} cols={cols} />
        ))}
      </div>
    </div>
  );
}

function Row({ r, cols }: { r: CarriedRow; cols: string[] }) {
  return (
    <>
      <span className="pr-2 min-w-0 leading-tight" title={name(r.nominee)}>
        <span className="block text-xs font-semibold truncate" style={{ color: color(r.nominee) }}>{name(r.nominee)}</span>
        <span className="block text-4xs text-muted-foreground tabular-nums">
          {r.states} state{r.states === 1 ? '' : 's'}
        </span>
      </span>
      {cols.map(c => {
        const own = c === r.nominee;
        const n = own ? r.seats : r.carried[c] ?? 0;
        const share = n / r.seats;
        const bg = own ? color(c) : n ? color(c) + Math.round(40 + share * 140).toString(16).padStart(2, '0') : undefined;
        return (
          <span key={c} className={`h-6 rounded-sm flex items-center justify-center text-3xs font-semibold tabular-nums ${n ? '' : 'bg-muted'} ${own ? 'ring-2 ring-foreground ring-inset' : ''}`}
            style={{ backgroundColor: bg, color: own || share > 0.6 ? getContrastText(color(c)) : 'var(--foreground)' }}
            title={own ? `${name(c)} won ${n} seats` : `${name(c)}'s line helped carry ${n} of ${name(r.nominee)}'s ${r.seats} seats`}>
            {n || ''}
          </span>
        );
      })}
    </>
  );
}

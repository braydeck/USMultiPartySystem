import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import { TABLE_HEADER } from '../../constants/typography';
import type { Ticket } from '../../lib/fusion';

const name = (p: string) => PARTY_NAMES[p] ?? p;
const color = (p: string) => PARTY_COLORS[p] ?? '#6b7280';

/** A nominee and the parties carrying them, as colour swatches: the nominee's party first and
 *  larger, then each endorsing party's line. */
export function TicketChip({ nominee, endorsers }: { nominee: string; endorsers: string[] }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1 align-middle min-w-0">
      <span className="rounded px-1.5 py-0.5 text-xs font-semibold"
        style={{ backgroundColor: color(nominee), color: getContrastText(color(nominee)) }}>
        {name(nominee)}
      </span>
      {endorsers.map(e => (
        <span key={e} className="rounded px-1 py-0.5 text-3xs font-semibold border"
          style={{ borderColor: color(e), color: color(e) }} title={`Also on the ${name(e)} line`}>
          + {name(e)}
        </span>
      ))}
    </span>
  );
}

/** Each nominee's vote as one bar, split by the ballot line it was cast on. A voter whose own party
 *  endorsed the nominee is counted on that party's line. `support` (% of voters whose favorite party
 *  is each party) adds each coalition's combined support beside its chips. Parties on no line are
 *  listed underneath. */
export function TicketBars({ tickets, support, supportOf }: {
  tickets: Ticket[];
  support?: Record<string, number>;
  /** Support per ticket, when it cannot be summed from `support` (a party on different lines by state). */
  supportOf?: (t: Ticket) => number;
}) {
  const sup = supportOf ?? (support ? (t: Ticket) => t.lines.reduce((a, l) => a + (support[l.party] ?? 0), 0) : undefined);
  const max = Math.max(...tickets.map(t => t.total), 1);
  const onBallot = new Set(tickets.flatMap(t => t.lines.map(l => l.party)));
  const off = partyOrder().filter(p => !onBallot.has(p));
  return (
    <div className="space-y-2">
      <div className={`${TABLE_HEADER}`}>Vote by ballot line, % of all votes</div>
      {tickets.map(t => (
        <div key={t.nominee} className="space-y-1">
          <div className="flex items-center justify-between gap-2">
            <span className="flex flex-wrap items-center gap-x-2 gap-y-1 min-w-0">
              <TicketChip nominee={t.nominee} endorsers={t.lines.slice(1).map(l => l.party)} />
              {sup && (
                <span className="text-3xs text-muted-foreground tabular-nums whitespace-nowrap"
                  title="Share of voters whose favorite party is in this coalition">
                  support {sup(t).toFixed(1)}%
                </span>
              )}
            </span>
            <span className="text-sm font-semibold tabular-nums text-foreground whitespace-nowrap">
              {t.total.toFixed(1)}%{sup && <span className="text-3xs font-normal text-muted-foreground"> of votes</span>}
            </span>
          </div>
          <div className="flex h-5 rounded-sm overflow-hidden bg-muted" style={{ width: `${(t.total / max) * 100}%`, minWidth: '2rem' }}>
            {t.lines.filter(l => l.pct > 0).map((l, i) => (
              <div key={l.party} className="h-full flex items-center justify-center text-3xs font-semibold tabular-nums whitespace-nowrap overflow-hidden"
                style={{
                  width: `${(l.pct / t.total) * 100}%`,
                  backgroundColor: i === 0 ? color(l.party) : color(l.party) + '55',
                  color: i === 0 ? getContrastText(color(l.party)) : 'var(--foreground)',
                  borderLeft: i === 0 ? undefined : `2px solid ${color(l.party)}`,
                }}
                title={`${name(l.party)} line: ${l.pct.toFixed(1)}%`}>
                {l.pct / max >= 0.12 ? `${l.party} line ${l.pct.toFixed(1)}` : ''}
              </div>
            ))}
          </div>
        </div>
      ))}
      {off.length > 0 && (
        <p className="text-xs text-muted-foreground">
          Not on the ballot: {off.map(name).join(', ')}. Their voters choose among the candidates above.
        </p>
      )}
    </div>
  );
}

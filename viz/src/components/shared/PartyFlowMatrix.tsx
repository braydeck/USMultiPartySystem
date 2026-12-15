import { PARTY_COLORS, PARTY_NAMES, getContrastText } from '../../constants/parties';
import { TABLE_HEADER } from '../../constants/typography';
import { CIVIDIS_COLORS, cividisForFrac, cividisText } from '../../lib/cividis';
import { PartyCode } from './PartyRowLabel';
import type { FlowExtra, FlowRow } from '../../lib/partyFlow';

const name = (p: string) => PARTY_NAMES[p] ?? p;
const color = (p: string) => PARTY_COLORS[p] ?? '#6b7280';
const pct = (x: number) => Math.round(x * 100);

// Sticky so a horizontally scrolled cell keeps its row name. Without it the matrix scrolls the
// labels off the left edge on narrow screens and a cell in the middle of the grid is unreadable.
// Needs an opaque background: cells pass BEHIND the label, not under a translucent tint.
const LABEL_COL = 'w-32 shrink-0 sticky left-0 z-10 bg-card';
const EXTRA_COL = 'w-12 shrink-0';

/** What a row is and what a column is, rendered on the matrix itself rather than in prose. */
export interface FlowAxes { row: string; col: string }

/** A derived statistic beside the matrix. With a meter it reads as a filled bar plus its value,
 *  so the reader compares positions instead of decoding an abstract number. */
function ExtraCell({ extra, row }: { extra: FlowExtra; row: FlowRow }) {
  const title = extra.hint ? `${extra.label} ${extra.value(row)} — ${extra.hint}` : extra.label;
  // With a meter, the bar alone carries the reading: a fixed 0-100 scale needs no number beside
  // it, and the number was the part that made this column hard to interpret.
  return extra.meter ? (
    <span className={`${EXTRA_COL} h-7 flex items-center`} title={title}>
      <span className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
        <span className="block h-full rounded-full bg-slate-500"
          style={{ width: `${Math.round(extra.meter(row) * 100)}%` }} />
      </span>
    </span>
  ) : (
    <span className={`${EXTRA_COL} h-7 flex items-center justify-center text-xs tabular-nums text-foreground`}
      title={title}>
      {extra.value(row)}
    </span>
  );
}

/** Stacked bars, one row per party. Full party name to the left, and the wide segments
 *  carry their own label so the bar reads without the legend. */
export function PartyFlowBars({ rows, axes, extras = [] }: {
  rows: FlowRow[]; axes: FlowAxes; extras?: FlowExtra[];
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-end gap-2">
        <span className={`${LABEL_COL} ${TABLE_HEADER}`}>↓ {axes.row}</span>
        {extras.map(e => (
          <span key={e.label} className={`${EXTRA_COL} text-center ${TABLE_HEADER}`} title={e.hint}>
            {e.label}
          </span>
        ))}
        <span className={`flex-1 ${TABLE_HEADER}`}>→ {axes.col}</span>
      </div>
      {rows.map(row => {
        const segs = row.selfShare != null
          ? [{ party: row.party, share: row.selfShare }, ...row.segments]
          : row.segments;
        return (
          <div key={row.party} className="flex items-center gap-2">
            <span className={`${LABEL_COL} text-xs font-medium truncate`}
              style={{ color: color(row.party) }} title={row.hint ? `${name(row.party)} — ${row.hint}` : name(row.party)}>
              {name(row.party)}
            </span>
            {extras.map(e => <ExtraCell key={e.label} extra={e} row={row} />)}
            <div className="flex h-7 flex-1 rounded overflow-hidden border border-border">
              {segs.map(s => {
                const c = color(s.party);
                const isSelf = s.party === row.party;
                return (
                  <div
                    key={s.party}
                    className="relative flex items-center justify-center overflow-hidden"
                    style={{
                      width: `${s.share * 100}%`,
                      backgroundColor: c,
                      opacity: isSelf ? 1 : 0.8,
                      minWidth: s.share > 0.03 ? undefined : 2,
                    }}
                    title={`${name(s.party)}: ${pct(s.share)}%`}
                  >
                    {s.share >= 0.10 && (
                      <span className="text-3xs font-bold whitespace-nowrap px-1 chip-text"
                        style={{ color: getContrastText(c) }}>
                        {s.party} {pct(s.share)}%
                      </span>
                    )}
                    {s.share >= 0.05 && s.share < 0.10 && (
                      <span className="text-3xs font-semibold chip-text" style={{ color: getContrastText(c) }}>
                        {pct(s.share)}%
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** The same matrix as a grid. Rows read across, and the shared cividis scale makes cells
 *  comparable between rows, which stacked bars cannot do: a 14% segment looks identical in
 *  every bar regardless of what it sits beside.
 *
 *  Columns follow the row order, so the self cells fall on the diagonal and leave it empty.
 *  Any party that lends votes without holding a row of its own is appended after them. */
export function PartyFlowHeatmap({ rows, axes, selfLabel, extras = [], selected = [], compact = false }: {
  rows: FlowRow[];
  axes: FlowAxes;
  extras?: FlowExtra[];
  /** Header for the separated own-share column. Omit when rows carry no `selfShare`. */
  selfLabel?: string;
  /** Parties to emphasize; the rest fade but stay for context. Empty fades nothing. */
  selected?: string[];
  /** Phone layout: code row labels in a narrow column, nine tall narrow cells sharing the width. */
  compact?: boolean;
}) {
  const labelCol = compact ? 'w-[34px] shrink-0' : LABEL_COL;
  const cellW = compact ? 'flex-1 min-w-0' : 'flex-1 min-w-6';
  const cellH = compact ? 'h-10 text-2xs' : 'h-7 text-3xs';
  const dim = (p: string) => selected.length > 0 && !selected.includes(p);
  const rowOrder = rows.map(r => r.party);
  // Parties that lend votes without holding a row of their own (possible under the state filter).
  const lenderOnly = [...new Set(rows.flatMap(r => r.segments.filter(s => s.share > 0).map(s => s.party)))]
    .filter(p => !rowOrder.includes(p));
  const cols = [...rowOrder, ...lenderOnly];
  const max = Math.max(...rows.flatMap(r => r.segments.map(s => s.share)), 0.0001);
  const hasSelf = rows.some(r => r.selfShare != null);

  return (
    <div className={compact ? '' : 'overflow-x-auto'}>
      <div className={compact ? 'w-full' : 'inline-block min-w-full'}>
        {compact && (
          <p className={`${TABLE_HEADER} mb-1`}>↓ {axes.row} · → {axes.col}</p>
        )}
        <div className="flex items-end gap-px mb-1">
          <span className={`${labelCol} ${TABLE_HEADER} leading-tight pr-2`}>
            {!compact && <>↓ {axes.row}<br />→ {axes.col}</>}
          </span>
          {extras.map(e => (
            <span key={e.label} className={`${EXTRA_COL} text-center ${TABLE_HEADER}`} title={e.hint}>
              {e.label}
            </span>
          ))}
          {hasSelf && <span className={`w-11 shrink-0 text-center ${TABLE_HEADER}`}>{selfLabel ?? 'Own'}</span>}
          {hasSelf && <span className="w-2 shrink-0" />}
          {cols.map(c => (
            <span key={c} className={`${cellW} flex justify-center text-3xs font-bold transition-opacity`}
              style={{ opacity: dim(c) ? 0.28 : 1 }} title={name(c)}>
              <PartyCode code={c} />
            </span>
          ))}
        </div>

        {rows.map(row => {
          const byParty: Record<string, number> = {};
          for (const s of row.segments) byParty[s.party] = s.share;
          return (
            <div key={row.party} className="flex items-stretch gap-px mb-px transition-opacity"
              style={{ opacity: dim(row.party) ? 0.28 : 1 }}>
              <span className={`${labelCol} ${compact ? 'text-2xs font-bold' : 'text-xs font-medium'} truncate self-center`}
                style={{ color: color(row.party) }} title={row.hint ? `${name(row.party)} — ${row.hint}` : name(row.party)}>
                {compact ? row.party : name(row.party)}
              </span>
              {extras.map(e => <ExtraCell key={e.label} extra={e} row={row} />)}
              {hasSelf && (
                <span
                  className="w-11 shrink-0 h-7 flex items-center justify-center rounded-sm text-3xs font-bold tabular-nums"
                  style={{ backgroundColor: color(row.party), color: getContrastText(color(row.party)) }}
                  title={`${name(row.party)}: ${pct(row.selfShare ?? 0)}% ${(selfLabel ?? 'Own').toLowerCase()}`}
                >
                  {pct(row.selfShare ?? 0)}%
                </span>
              )}
              {hasSelf && <span className="w-2 shrink-0" />}
              {cols.map(c => {
                if (c === row.party) {
                  return (
                    <span key={c} className={`${cellW} ${cellH.split(' ')[0]} rounded-sm bg-muted/40`}
                      title={hasSelf
                        ? `${name(row.party)} — own votes are in the ${selfLabel ?? 'Own'} column`
                        : `${name(row.party)} — own share left out`} />
                  );
                }
                const share = byParty[c] && byParty[c] >= 0.005 ? byParty[c] : undefined;
                const bg = share ? cividisForFrac(share / max) : undefined;
                return (
                  <span
                    key={c}
                    className={`${cellW} ${cellH} flex items-center justify-center rounded-sm font-semibold tabular-nums`}
                    style={bg
                      ? { backgroundColor: bg, color: cividisText(bg) }
                      : { backgroundColor: 'var(--muted)' }}
                    title={`${name(row.party)} ← ${name(c)}: ${pct(share ?? 0)}%`}
                  >
                    {share ? Math.max(1, pct(share)) : ''}
                  </span>
                );
              })}
            </div>
          );
        })}

        <div className={`flex items-center gap-2 mt-2 ${TABLE_HEADER}`}>
          <span>0%</span>
          <span className="h-2 w-24 rounded-sm"
            style={{ backgroundImage: `linear-gradient(90deg, ${CIVIDIS_COLORS.join(', ')})` }} />
          <span>{pct(max)}%</span>
          {hasSelf && <span className="normal-case tracking-normal">{selfLabel ?? 'Own'} column on its own scale</span>}
        </div>
      </div>
    </div>
  );
}

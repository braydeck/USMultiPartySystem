import { useEffect, useState } from 'react';
import { useIsPhone } from '../../hooks/useIsPhone';
import { PARTY_NAMES } from '../../constants/parties';
import { cividisForFrac, cividisText } from '../../lib/cividis';
import { type RowMark, SigTag, PartyCode } from './PartyRowLabel';
import { FactorTags } from './DistributionCells';

// A single-number-per-party heatmap: items on rows, parties on columns + a US baseline column.
// Shade = value (cividis). Each cell carries the signature tags — C (internally cohesive, lower
// left) and M/D (mainstream/deviant vs the U.S., lower right). Divergent rows (parties far apart)
// are marked on the row label. Columns collapse to the selected parties (kept in the PC order the
// caller passes); it shares the cividis grid language with the race/ethnicity HeatmapCell.

export interface HeatRow {
  key: string;
  question: string;
  pcts: Record<string, number>;
  overall: number | null;
  maxVal: number;
  unit: string;
  marks: Record<string, RowMark>;
  highlighted: boolean;     // divergent: parties far apart (maxGap ≥ minGap)
  factorShorts?: string[];
}

function Cell({ row, code }: { row: HeatRow; code: string }) {
  const v = row.pcts[code];
  if (v == null) return <div className="h-9 rounded-[2px] bg-muted/40" />;  // selected but no data for this item
  const frac = row.maxVal ? v / row.maxVal : 0;
  const bg = cividisForFrac(frac);
  const fg = cividisText(bg);
  const m = row.marks[code];
  const cohesive = !!m?.dot;
  const mark = m?.mark ?? null;
  const disp = row.unit === '%' ? Math.round(v) : (v % 1 === 0 ? v : v.toFixed(1));
  const tags = [cohesive ? 'C' : null, mark].filter(Boolean).join('·');
  return (
    <div
      className="relative h-9 rounded-[2px] flex items-start justify-center pt-1"
      style={{ backgroundColor: bg, color: fg }}
      title={`${PARTY_NAMES[code] ?? code}: ${disp}${row.unit === '%' ? '%' : ' ' + row.unit}${tags ? ` · ${tags}` : ''}`}
    >
      <span className="text-3xs font-semibold tabular-nums">{disp}</span>
      {/* C lower-left, M/D lower-right — boxed tags, matching the distribution-row labels */}
      {cohesive && <span className="absolute left-0.5 bottom-0.5"><SigTag kind="C" /></span>}
      {mark && <span className="absolute right-0.5 bottom-0.5"><SigTag kind={mark} /></span>}
    </div>
  );
}

function nameList(codes: string[]): string {
  const n = codes.map((c) => PARTY_NAMES[c] ?? c);
  if (n.length <= 1) return n.join('');
  if (n.length === 2) return `${n[0]} and ${n[1]}`;
  return `${n.slice(0, -1).join(', ')}, and ${n[n.length - 1]}`;
}

// Phone layout (below 640px, ruled 2026-12-15): each position's text on its own line with the US
// average beside it, the party cells full width under it, party header pinned under the app header,
// and the C/M/D badges replaced by a sentence that opens on tap.
function PhoneHeatmap({ rows, selected }: { rows: HeatRow[]; selected: string[] }) {
  const [top, setTop] = useState(48);
  useEffect(() => {
    // Pin below the app header and, on the Parties tab, the sticky party-selection bar.
    const h = document.querySelector('header');
    const bar = document.querySelector<HTMLElement>('[data-sticky-bar]');
    const on = () => {
      const barBottom = bar ? parseFloat(getComputedStyle(bar).top) + bar.offsetHeight : 0;
      setTop(Math.round(Math.max(h ? h.getBoundingClientRect().height : 0, barBottom)));
    };
    on();
    const ro = new ResizeObserver(on);
    if (h) ro.observe(h);
    if (bar) ro.observe(bar);
    return () => ro.disconnect();
  }, []);
  const COLS = `repeat(${selected.length}, minmax(0, 1fr))`;
  const fmt = (r: HeatRow, v: number) => (r.unit === '%' ? Math.round(v) : (v % 1 === 0 ? v : v.toFixed(1)));
  return (
    <div className="px-2 py-2" data-q1>
      <div className="text-xs text-muted-foreground px-1 pb-1">Tap a position for which parties are united on it.</div>
      <div className="sticky z-10 bg-slate-50 py-1 border-b border-border/40" style={{ top }}>
        <div className="grid gap-px" style={{ gridTemplateColumns: COLS }}>
          {selected.map((p) => (
            <span key={p} className="text-2xs font-bold flex justify-center" title={PARTY_NAMES[p] ?? p}><PartyCode code={p} /></span>
          ))}
        </div>
      </div>
      {rows.map((r) => {
        const united = selected.filter((p) => r.marks[p]?.dot);
        const far = selected.filter((p) => r.marks[p]?.mark === 'D');
        const near = selected.filter((p) => r.marks[p]?.mark === 'M');
        return (
          <details key={r.key} className="border-t border-border/30 py-1.5 group">
            <summary className="list-none cursor-pointer [&::-webkit-details-marker]:hidden">
              <div className="flex items-start justify-between gap-2 pb-1">
                <span className={`text-xs leading-snug ${r.highlighted ? 'font-medium' : ''}`}>
                  {r.highlighted && <span className="text-amber-500 mr-1" title="Parties diverge on this item">◆</span>}
                  {r.factorShorts && r.factorShorts.length > 0 && <span className="[&>span]:text-3xs"><FactorTags shorts={r.factorShorts} /></span>}
                  <span className="break-words">{r.question}</span>
                </span>
                {r.overall != null && (
                  <span className="text-xs font-semibold tabular-nums text-slate-600 whitespace-nowrap">
                    US {fmt(r, r.overall)}{r.unit === '%' ? '%' : ` ${r.unit}`}
                  </span>
                )}
              </div>
              <div className="grid gap-px" style={{ gridTemplateColumns: COLS }}>
                {selected.map((p) => {
                  const v = r.pcts[p];
                  if (v == null) return <div key={p} className="h-8 rounded-[2px] bg-muted/40" />;
                  const bg = cividisForFrac(r.maxVal ? v / r.maxVal : 0);
                  return (
                    <div key={p} className="h-8 rounded-[2px] flex items-center justify-center text-2xs font-semibold tabular-nums"
                      style={{ backgroundColor: bg, color: cividisText(bg) }}>{fmt(r, v)}</div>
                  );
                })}
              </div>
            </summary>
            <div className="text-xs leading-snug text-slate-700 pt-1.5 px-1 space-y-0.5">
              <div><b>United:</b> {united.length ? `${nameList(united)}.` : 'none.'}</div>
              {near.length > 0 && <div><b>Near the US:</b> {nameList(near)}.</div>}
              <div><b>Far from the US:</b> {far.length ? `${nameList(far)}.` : 'none.'}</div>
            </div>
          </details>
        );
      })}
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground mt-2 pt-1.5 border-t border-border/40 px-1">
        {[0, .25, .5, .75, 1].map((t) => <span key={t} className="w-3.5 h-2.5 rounded-[2px]" style={{ backgroundColor: cividisForFrac(t) }} />)}
        <span>low → high support</span>
      </div>
    </div>
  );
}

export function SignatureHeatmap({ rows, selected }: { rows: HeatRow[]; selected: string[] }) {
  const phone = useIsPhone();
  if (phone) return <PhoneHeatmap rows={rows} selected={selected} />;
  // Columns collapse to the selected parties (already PC-ordered by the caller). Widths are
  // capped so cells stay compact with few parties instead of ballooning to fill the card.
  const COLS = `minmax(200px,360px) 40px repeat(${selected.length}, minmax(44px,64px))`;
  return (
    <div className="px-3 py-2 overflow-x-auto">
      <div className="min-w-fit">
        {/* header */}
        <div className="grid gap-px items-end pb-1 sticky top-0 z-10 bg-slate-50/95" style={{ gridTemplateColumns: COLS }}>
          <span className="text-4xs uppercase tracking-widest text-muted-foreground">Position</span>
          <span className="text-4xs font-bold text-center text-slate-500">US</span>
          {selected.map((p) => (
            <span key={p} className="text-4xs font-bold px-0.5 flex justify-center" title={PARTY_NAMES[p] ?? p}>
              <PartyCode code={p} />
            </span>
          ))}
        </div>

        {rows.map((r) => (
          <div key={r.key} className="grid gap-px items-center py-1 border-t border-border/30" style={{ gridTemplateColumns: COLS }}>
            <div className={`text-3xs leading-snug pr-2 ${r.highlighted ? 'font-medium' : ''}`}>
              {r.highlighted && <span className="text-amber-500 mr-1" title="Parties diverge on this item">◆</span>}
              {r.factorShorts && r.factorShorts.length > 0 && <FactorTags shorts={r.factorShorts} />}
              <span className="break-words">{r.question}</span>
            </div>
            {/* US baseline — shaded on the same cividis scale so its contrast with the
                parties is visible; a subtle inset ring marks it as the reference column. */}
            {r.overall != null ? (() => {
              const bg = cividisForFrac(r.maxVal ? r.overall / r.maxVal : 0);
              return (
                <div className="h-9 rounded-[2px] flex items-center justify-center text-3xs font-semibold tabular-nums ring-1 ring-inset ring-slate-500/50"
                  style={{ backgroundColor: bg, color: cividisText(bg) }}
                  title={`U.S. average: ${Math.round(r.overall)}${r.unit === '%' ? '%' : ' ' + r.unit}`}>
                  {r.unit === '%' ? Math.round(r.overall) : r.overall}
                </div>
              );
            })() : <div className="h-9" />}
            {selected.map((p) => <Cell key={p} row={r} code={p} />)}
          </div>
        ))}

        {/* legend */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-3xs text-muted-foreground mt-2 pt-1.5 border-t border-border/40">
          <span className="flex items-center gap-1">
            {[0, .33, .66, 1].map((t) => <span key={t} className="w-3 h-2.5" style={{ backgroundColor: cividisForFrac(t) }} />)}
            shade = % support
          </span>
          <span className="flex items-center gap-1"><SigTag kind="C" /> cohesive (party united)</span>
          <span className="flex items-center gap-1"><SigTag kind="M" /> mainstream (near US)</span>
          <span className="flex items-center gap-1"><SigTag kind="D" /> deviance (far from US)</span>
          <span className="flex items-center gap-1 text-amber-600"><span className="text-amber-500">◆</span> parties diverge</span>
        </div>
      </div>
    </div>
  );
}

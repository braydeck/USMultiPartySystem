import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import * as d3 from 'd3';
import { Button } from '@/components/ui/button';
import { PARTY_COLORS, PARTY_NAMES, F5_ORDER } from '../../constants/parties';
import {
  loadCartogram, placeLabels, seatParties,
  type Cartogram, type StateGeometry,
} from '../../lib/hexCartogram';
import type { DistrictResult } from '../../types';
import { CARD_HINT, FOOTNOTE } from '../../constants/typography';
import { useIsPhone } from '../../hooks/useIsPhone';
import { stateName } from '../shared/HexStateCartogram';

/**
 * One hexagon = one seat, laid out on a population-scaled cartogram of the states.
 *
 * The geometry is fixed and comes from `viz/public/hexmap/`; only the fills respond to
 * the House controls, so switching STV/party list or moving turnout recolours the same
 * map rather than rebuilding it.
 *
 * Cartogram concept and state outlines: Congressional District Hexmap by Daniel Donner
 * for The Downballot (https://the-db.co/maps), CC BY 4.0.
 */

/**
 * ── The look of the map, in one place ────────────────────────────────────────
 *
 * Widths are multiples of the hex circumradius, carried over from the print prototype
 * where the hierarchy was calibrated. They are converted to screen pixels and drawn with
 * a non-scaling stroke, so the map keeps the same weights whatever size the card is —
 * with pixel floors, because the app renders this about five times smaller than the
 * poster it was tuned on and a sub-pixel line just disappears.
 *
 * The hierarchy is state > district > seat, carried by colour as much as by weight:
 * black means district, grey means seat. Drawing both in white was the original reason
 * districts were hard to pick out — a district border read as nothing more than a
 * slightly fatter seat line, and no amount of extra weight fixes a colour collision.
 */

/** Line widths, as multiples of the hex circumradius. */
const W_SEAT_R = 0.1;      // between two seats
const W_DISTRICT_R = 0.3;   // between two districts
const W_CASING_R = 0.5;     // the white casing under a district line
const W_STATE_R = 0.0001;      // a state's own border
const W_MINI_R = 0.7;         // a miniature's border, as a multiple of the state border

/** Pixel floors, so a line never thins to nothing on a small card. */
const MIN_SEAT = 0.55, MIN_DISTRICT = 1.9, MIN_STATE = 1.45;

const CASING_RATIO = W_CASING_R / W_DISTRICT_R;

/**
 * District borders sat at 1.6x the print calibration, which the floors then compounded:
 * the district line came out around 3px against a state outline of 1.1px or less, so the
 * internal divisions shouted over the party colours, which are the point of the map.
 */
const DISTRICT_EMPHASIS = 0.8;

/**
 * The dark rim just inside a state's border, drawn at the district line's weight and
 * clipped to the outline so about half its width shows. This, not W_STATE_R, is most of
 * what a reader sees as the state border — W_STATE_R is the thin line on top of it.
 * Set to 0 for a state border that is only W_STATE_R.
 */
const STATE_RIM = 1;

/** Line colours. */
const C_SEAT = '#c2ccd8';     // between two seats, in a state and in a miniature alike
const C_CASING = '#ffffff';   // under a district line
const C_DISTRICT = '#111827'; // between two districts
const C_STATE = '#0b1220';    // a state's own border
const C_MINI = '#64748b';     // a miniature's border, drawn dashed

/** Fill for a seat with no winner. */
const C_EMPTY = '#e2e8f0';

/**
 * Fill for a seat outside the highlighted set. Grey rather than near-transparent: the
 * unlit seats still have to hold the shape of the country, or a party with a narrow
 * footprint lights up a handful of hexes floating in white space.
 */
const C_MUTED = '#e7ecf2';

/**
 * A seat is a group of sub-cells, so its fill carries a hairline of its own colour to
 * close the seams between them. Multiple of the seat line's width.
 */
const W_SEAM = 0.5;

/** Target on-screen size of a state label. Placement drops any that cannot clear. */
const LABEL_PX = 11;

/** Tallest the map may get, as a share of the viewport, so it fits a laptop screen. */
const MAX_MAP_VH = 68;

/** A fixed heavy stroke is wider than Alaska's panhandle, so taper the outline by size. */
const stateTaper = (seats: number) => Math.min(1, Math.max(0.4, Math.sqrt(seats / 10)));

/**
 * District ids carry the state FIPS ("06-02"), which is how the pipeline keys them and
 * means nothing to a reader — the state is already named alongside. Show just its half.
 */
const districtNumber = (id: string) => id.split('-')[1] ?? id;

interface HoverInfo { districtId: string; abbr: string; x: number; y: number }

interface Props {
  wyoming: 'double' | 'triple';
  /** 'reserve' swaps in the reserve districting and its statewide band */
  variant?: 'base' | 'reserve';
  /** live results keyed by state FIPS — the source of every fill colour */
  districtResults: Record<string, DistrictResult[]>;
  /** state abbreviation, or null for the whole map */
  selected: string | null;
  onSelectState: (abbr: string) => void;
  /** parties to keep lit; empty means every seat shows its own colour */
  highlight?: ReadonlySet<string>;
  /** rendered under the map; the caller owns the wording */
  footnote?: React.ReactNode;
  /** controls placed above the map, aligned to its edge rather than the card's */
  toolbar?: React.ReactNode;
}

export function HexCartogram({ wyoming, variant = 'base', districtResults, selected, onSelectState, highlight, footnote, toolbar }: Props) {
  const [cg, setCg] = useState<Cartogram | null>(null);
  const [err, setErr] = useState(false);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  // Touch equivalent of `hover`: a tap pins the readout, tapping elsewhere clears it.
  const [tapped, setTapped] = useState<HoverInfo | null>(null);
  const phone = useIsPhone();
  const pointerType = useRef('mouse');
  const districtAt = useRef<string | null>(null);
  const [width, setWidth] = useState(1000);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const [boxEl, setBoxEl] = useState<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const zoomRef = useRef<d3.ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  const [zt, setZt] = useState<d3.ZoomTransform>(d3.zoomIdentity);

  useEffect(() => {
    let live = true;
    loadCartogram(variant === 'reserve' ? `${wyoming}-reserve` : wyoming)
      .then(c => { if (live) { setCg(c); setErr(false); } })
      .catch(() => { if (live) setErr(true); });
    return () => { live = false; };
  }, [wyoming, variant]);

  // The box only renders once the tiling has loaded, so the observer attaches when the
  // element exists (callback ref -> state), not on mount.
  const setBox = useCallback((el: HTMLDivElement | null) => {
    boxRef.current = el;
    setBoxEl(el);
  }, []);
  useEffect(() => {
    if (!boxEl) return;
    setWidth(boxEl.clientWidth || 1000);
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width || 1000));
    ro.observe(boxEl);
    return () => ro.disconnect();
  }, [boxEl]);

  useEffect(() => {
    if (!tapped) return;
    const away = (e: PointerEvent) => {
      if (!boxRef.current?.contains(e.target as Node)) setTapped(null);
    };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [tapped]);

  const electedByDistrict = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (const rows of Object.values(districtResults)) {
      for (const d of rows) out[d.districtId] = d.elected;
    }
    return out;
  }, [districtResults]);

  const districtById = useMemo(() => {
    const out: Record<string, DistrictResult> = {};
    for (const rows of Object.values(districtResults)) for (const d of rows) out[d.districtId] = d;
    return out;
  }, [districtResults]);

  // Fills: seats of one party in one state merge into a single path, so a scenario
  // change rewrites ten paths per state rather than one per seat.
  const fills = useMemo(() => {
    if (!cg) return [];
    return cg.states.map(st => {
      const parties = seatParties(st, electedByDistrict, F5_ORDER);
      const byParty = new Map<string, string[]>();
      parties.forEach((p, i) => {
        const key = p ?? '';
        const at = byParty.get(key);
        if (at) at.push(st.seatPaths[i]); else byParty.set(key, [st.seatPaths[i]]);
      });
      return { abbr: st.abbr, groups: [...byParty].map(([p, ds]) => ({ party: p, d: ds.join('') })) };
    });
  }, [cg, electedByDistrict]);

  // One party per miniature seat, in F5 order, so a state's statewide delegation reads
  // left to right and top down the same way a district does.
  const minis = useMemo(() => {
    if (!cg) return [];
    const rank = new Map<string, number>(F5_ORDER.map((p, i) => [p as string, i]));
    return cg.states.map(st => {
      if (!st.mini) return [];
      const elected = electedByDistrict[st.mini.district];
      if (!elected) return st.mini.seatPaths.map(() => '');
      const sorted = [...elected].sort(
        (x, y) => (rank.get(x) ?? F5_ORDER.length) - (rank.get(y) ?? F5_ORDER.length)
          || x.localeCompare(y),
      );
      return st.mini.seatPaths.map((_, k) => sorted[k] ?? '');
    });
  }, [cg, electedByDistrict]);

  const tiles = useMemo(() => {
    if (!cg) return null;
    const b = cg.bbox;
    const pad = cg.meta.R * 1.2;
    return { x: b.x0 - pad, y: b.y0 - pad, w: b.x1 - b.x0 + 2 * pad, h: b.y1 - b.y0 + 2 * pad };
  }, [cg]);

  // Label size is pinned in screen pixels and converted back to map units, because
  // legibility is a property of the reader's screen, not of the cartogram's extent.
  const labelUnits = tiles ? (LABEL_PX * tiles.w) / width : 1;
  const labels = useMemo(
    () => (cg && tiles ? placeLabels(cg, labelUnits) : []),
    [cg, tiles, labelUnits],
  );

  // Labels are placed against the tiles and can land outside them — Massachusetts sits
  // past Cape Cod — so the frame is widened afterwards to keep every one on screen.
  const view = useMemo(() => {
    if (!tiles) return null;
    const m = labelUnits * 0.6;
    let [x0, y0, x1, y1] = [tiles.x, tiles.y, tiles.x + tiles.w, tiles.y + tiles.h];
    for (const l of labels) {
      x0 = Math.min(x0, l.box[0] - m); y0 = Math.min(y0, l.box[1] - m);
      x1 = Math.max(x1, l.box[2] + m); y1 = Math.max(y1, l.box[3] + m);
    }
    return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  }, [tiles, labels, labelUnits]);

  // d3-zoom in viewBox units: d3.pointer inverts the screen CTM, so an SVG with a
  // viewBox reports user-space coordinates and the extent below is in the same space.
  useEffect(() => {
    if (!svgRef.current || !view) return;
    const z = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([1, 14])
      .extent([[view.x, view.y], [view.x + view.w, view.y + view.h]])
      .translateExtent([[view.x, view.y], [view.x + view.w, view.y + view.h]])
      // A plain wheel scrolls the page. The map is tall enough that on a laptop it can
      // fill the viewport, and swallowing the wheel there traps the reader: they try to
      // scroll away and zoom instead. Ctrl/⌘+wheel still zooms, which is also what a
      // trackpad pinch sends, and the +/− buttons and drag-to-pan are unaffected.
      .filter(e => e.type !== 'wheel' || (e as WheelEvent).ctrlKey || (e as WheelEvent).metaKey)
      .on('zoom', e => setZt(e.transform));
    zoomRef.current = z;
    d3.select(svgRef.current).call(z).on('dblclick.zoom', null);
  }, [view]);

  const zoomTo = useCallback((box: { x0: number; y0: number; x1: number; y1: number } | null) => {
    if (!svgRef.current || !zoomRef.current || !view) return;
    const sel = d3.select(svgRef.current).transition().duration(500);
    if (!box) { sel.call(zoomRef.current.transform, d3.zoomIdentity); return; }
    const k = Math.min(10, 0.82 / Math.max((box.x1 - box.x0) / view.w, (box.y1 - box.y0) / view.h));
    const cx = (box.x0 + box.x1) / 2, cy = (box.y0 + box.y1) / 2;
    sel.call(zoomRef.current.transform, d3.zoomIdentity
      .translate(view.x + view.w / 2, view.y + view.h / 2).scale(k).translate(-cx, -cy));
  }, [view]);

  useEffect(() => {
    if (!cg) return;
    zoomTo(selected ? (cg.byAbbr[selected]?.bbox ?? null) : null);
  }, [selected, cg, zoomTo]);

  if (err) return <p className={`${CARD_HINT} italic py-8 text-center`}>Could not load the seat cartogram.</p>;
  if (!cg || !view) return <div className="py-24 text-center text-sm text-muted-foreground">Loading the seat map…</div>;

  const tap = (e: React.MouseEvent, districtId: string, abbr: string) => {
    if (pointerType.current === 'mouse' || !districtId) return;
    const r = boxRef.current?.getBoundingClientRect();
    setTapped({ districtId, abbr, x: e.clientX - (r?.left ?? 0), y: e.clientY - (r?.top ?? 0) });
  };

  const pxPerUnit = width / view.w;
  const rPx = cg.meta.R * pxPerUnit;
  // Zooming makes the hexes bigger, so the lines have to grow with them or the borders
  // thin out to nothing against a much larger tile. Square-rooted and capped: matching
  // the zoom outright would have a district line swallow the seats it separates.
  const boost = Math.min(2.6, Math.sqrt(zt.k));
  const wSeat = Math.max(MIN_SEAT, W_SEAT_R * rPx) * boost;
  const wDistrict = Math.max(MIN_DISTRICT, W_DISTRICT_R * rPx) * boost * DISTRICT_EMPHASIS;
  const wCasing = wDistrict * CASING_RATIO;
  const wStateBase = Math.max(MIN_STATE, W_STATE_R * rPx) * boost;
  // Labels live inside the zoom transform, so undo it to hold their on-screen size.
  const labelSize = labelUnits / zt.k;

  const hoverDistrict = hover ? districtById[hover.districtId] : undefined;
  const tapDistrict = tapped ? districtById[tapped.districtId] : undefined;
  const readout = (h: HoverInfo, d: DistrictResult, full: boolean) => (
    <>
      <span className="font-semibold">
        {full ? stateName(h.abbr) : h.abbr}
        {h.districtId.endsWith('-RES')
          ? ' · Statewide'
          : ` · District ${districtNumber(h.districtId)}`}
      </span>
      {' · '}{d.seatCount} seat{d.seatCount === 1 ? '' : 's'}
      <div className="flex flex-wrap gap-1 mt-1">
        {F5_ORDER.filter(p => d.elected.includes(p)).map(p => (
          <span key={p} className="px-1 rounded text-3xs font-bold text-white"
            style={{ backgroundColor: PARTY_COLORS[p] ?? '#6b7280' }}
            title={PARTY_NAMES[p]}>
            {p} {d.elected.filter(x => x === p).length}
          </span>
        ))}
      </div>
    </>
  );

  // Bound the height rather than the width: the cartogram is about 1.4:1, so at full
  // width it runs taller than a laptop viewport and the reader never sees it whole.
  // Capping the *container* keeps `width` truthful — a max-height on the SVG would
  // letterbox the drawing while the box stayed full width, and every stroke that is
  // sized from px-per-degree would come out wrong.
  const maxW = `${(MAX_MAP_VH * view.w) / view.h}vh`;

  return (
    <div className="space-y-2 mx-auto w-full" style={{ maxWidth: maxW }}>
      {toolbar && <div className="flex justify-end">{toolbar}</div>}
      <div
        ref={setBox}
        className="relative rounded-lg bg-white border border-border"
        aria-label="House seat cartogram" role="img"
      >
        {hover && hoverDistrict && (
          <div
            className="absolute z-10 bg-white border border-border rounded px-2 py-1 text-xs text-foreground shadow-sm pointer-events-none"
            style={{ left: Math.min(hover.x + 12, width - 260), top: hover.y - 8 }}
            role="status"
            aria-live="polite"
          >
            {readout(hover, hoverDistrict, false)}
          </div>
        )}
        {!hover && tapped && tapDistrict && (
          <div className={`absolute left-2 z-10 bg-white border border-border rounded px-2 py-1 text-xs text-foreground shadow-md pointer-events-none ${tapped.y > (boxRef.current?.clientHeight ?? 0) / 2 ? 'top-2 max-w-[calc(100%-9rem)]' : 'bottom-2 max-w-[calc(100%-1rem)]'}`}
            role="status" aria-live="polite">
            {readout(tapped, tapDistrict, true)}
          </div>
        )}
        <div className="absolute top-2 right-2 z-10 flex gap-1">
          <Button onClick={() => svgRef.current && zoomRef.current
            && d3.select(svgRef.current).transition().duration(250).call(zoomRef.current.scaleBy, 1.5)}
            variant="secondary" size="icon" className="h-7 w-7" title="Zoom in" aria-label="Zoom in">+</Button>
          <Button onClick={() => svgRef.current && zoomRef.current
            && d3.select(svgRef.current).transition().duration(250).call(zoomRef.current.scaleBy, 1 / 1.5)}
            variant="secondary" size="icon" className="h-7 w-7" title="Zoom out" aria-label="Zoom out">−</Button>
          <Button onClick={() => zoomTo(null)} variant="secondary" size="sm" className="px-2 h-7"
            title="Reset zoom" aria-label="Reset zoom">US</Button>
        </div>
        <svg
          ref={svgRef}
          viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
          style={{ width: '100%', height: 'auto', display: 'block', cursor: 'grab' }}
          onPointerDown={e => { pointerType.current = e.pointerType; }}
          onMouseLeave={() => setHover(null)}
        >
          <defs>
            {cg.states.filter(s => s.clip).map(s => (
              <clipPath key={s.abbr} id={`hexclip-${s.abbr}`}><path d={s.outline} /></clipPath>
            ))}
            {cg.states.filter(s => s.mini).map(s => (
              <clipPath key={`m-${s.abbr}`} id={`miniclip-${s.abbr}`}>
                <path d={s.mini!.outline} />
              </clipPath>
            ))}
          </defs>

          <g transform={`translate(${zt.x},${zt.y}) scale(${zt.k})`}>
          {/* Statewide seats: a miniature of the state parked beside it, one full-size
              hexagon per seat. Drawn before the states so a state always wins an overlap. */}
          <g>
            {cg.states.map((st, i) => (st.mini ? (
              <g
                key={st.abbr}
                opacity={selected !== null && selected !== st.abbr ? 0.34 : 1}
                onClick={e => {
                  tap(e, st.mini!.district, st.abbr);
                  onSelectState(st.abbr);
                }}
                onMouseMove={e => {
                  if (pointerType.current !== 'mouse') return;
                  const r = boxRef.current?.getBoundingClientRect();
                  setHover({ districtId: st.mini!.district, abbr: st.abbr,
                    x: e.clientX - (r?.left ?? 0), y: e.clientY - (r?.top ?? 0) });
                }}
                onMouseLeave={() => setHover(null)}
                style={{ cursor: 'pointer' }}
              >
                <g clipPath={`url(#miniclip-${st.abbr})`}>
                  {st.mini.seatPaths.map((d, k) => {
                    const party = minis[i][k];
                    const lit = !highlight?.size || highlight.has(party);
                    return (
                      <path key={k} d={d}
                        fill={!party ? C_EMPTY : lit ? (PARTY_COLORS[party] ?? '#6b7280') : C_MUTED}
                        stroke={!party ? C_EMPTY : lit ? (PARTY_COLORS[party] ?? '#6b7280') : C_MUTED}
                        strokeWidth={wSeat * W_SEAM} strokeLinejoin="round"
                        vectorEffect="non-scaling-stroke" />
                    );
                  })}
                  <path d={st.mini.seatEdges} fill="none" stroke={C_SEAT}
                    strokeWidth={wSeat} strokeLinejoin="round" strokeLinecap="round"
                    vectorEffect="non-scaling-stroke" />
                </g>
                <path d={st.mini.outline} fill="none" stroke={C_MINI}
                  strokeWidth={wStateBase * W_MINI_R}
                  strokeDasharray={`${wStateBase * 2.5} ${wStateBase * 1.8}`}
                  strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
              </g>
            ) : null))}
          </g>

          {cg.states.map((st, i) => (
            <StateTiles
              key={st.abbr}
              st={st}
              groups={fills[i].groups}
              highlight={highlight}
              dim={selected !== null && selected !== st.abbr}
              wSeat={wSeat} wDistrict={wDistrict} wCasing={wCasing}
              onHover={(districtId, e) => {
                if (pointerType.current !== 'mouse') return;
                const r = boxRef.current?.getBoundingClientRect();
                setHover({ districtId, abbr: st.abbr, x: e.clientX - (r?.left ?? 0), y: e.clientY - (r?.top ?? 0) });
              }}
              onLeave={() => setHover(null)}
              onClick={e => {
                tap(e, districtAt.current ?? '', st.abbr);
                onSelectState(st.abbr);
              }}
              onDistrictDown={did => { districtAt.current = did; }}
            />
          ))}

          {/* State outlines last and unclipped: clipping them would halve the stroke. */}
          <g fill="none" stroke={C_STATE} strokeLinejoin="round" strokeLinecap="round" pointerEvents="none">
            {cg.states.map(st => (
              <path
                key={st.abbr}
                d={st.outline}
                strokeWidth={wStateBase * stateTaper(st.seatCount) * (selected === st.abbr ? 1.9 : 1)}
                opacity={selected !== null && selected !== st.abbr ? 0.35 : 1}
                vectorEffect="non-scaling-stroke"
              />
            ))}
          </g>

          <g pointerEvents="none">
            {!phone && labels.map(l => (
              <g key={l.abbr} opacity={selected !== null && selected !== l.abbr ? 0.4 : 1}>
                {l.leader && (
                  <line x1={l.leader[0]} y1={l.leader[1]} x2={l.leader[2]} y2={l.leader[3]}
                    stroke="#94a3b8" strokeWidth={Math.max(0.6, wStateBase * 0.4)} vectorEffect="non-scaling-stroke" />
                )}
                <text
                  x={l.x} y={l.y}
                  textAnchor={l.anchor}
                  dominantBaseline={l.baseline === 'auto' ? undefined : l.baseline}
                  fontSize={labelSize}
                  style={{ fontWeight: 700, fill: '#334155', paintOrder: 'stroke' }}
                  stroke="#ffffff" strokeWidth={labelSize * 0.22} strokeLinejoin="round"
                >
                  {l.abbr}
                </text>
              </g>
            ))}
          </g>
          </g>
        </svg>
      </div>
      {phone && <p className={CARD_HINT}>Tap a state for details.</p>}
      <p className={FOOTNOTE}>
        {footnote}
        {footnote ? ' ' : ''}
        Cartogram concept and state outlines:{' '}
        <a href="https://the-db.co/maps" target="_blank" rel="noreferrer" className="underline">
          Congressional District Hexmap
        </a>{' '}by Daniel Donner for The Downballot, CC BY 4.0.
      </p>
    </div>
  );
}

/** One state: fills, seat lines, district casing and district lines, all clipped to it. */
function StateTiles({ st, groups, highlight, dim, wSeat, wDistrict, wCasing, onHover, onLeave, onClick, onDistrictDown }: {
  st: StateGeometry;
  groups: { party: string; d: string }[];
  highlight?: ReadonlySet<string>;
  dim: boolean;
  wSeat: number; wDistrict: number; wCasing: number;
  onHover: (districtId: string, e: React.MouseEvent) => void;
  onLeave: () => void;
  onClick: (e: React.MouseEvent) => void;
  onDistrictDown: (districtId: string) => void;
}) {
  const clip = st.clip ? `url(#hexclip-${st.abbr})` : undefined;
  return (
    <g clipPath={clip} opacity={dim ? 0.34 : 1} onClick={onClick} style={{ cursor: 'pointer' }}>
      <g>
        {groups.map(g => {
          const lit = !highlight?.size || highlight.has(g.party);
          return (
            <path key={g.party || 'none'} d={g.d}
              fill={!g.party ? C_EMPTY : lit ? (PARTY_COLORS[g.party] ?? '#6b7280') : C_MUTED}
              stroke={!g.party ? C_EMPTY : lit ? (PARTY_COLORS[g.party] ?? '#6b7280') : C_MUTED}
              strokeWidth={wSeat * W_SEAM} strokeLinejoin="round"
              vectorEffect="non-scaling-stroke" />
          );
        })}
      </g>
      <path d={st.seatEdges} fill="none" stroke={C_SEAT} strokeWidth={wSeat}
        strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      <path d={st.districtEdges} fill="none" stroke={C_CASING} strokeWidth={wCasing}
        strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      <path d={st.districtEdges} fill="none" stroke={C_DISTRICT} strokeWidth={wDistrict}
        strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      {STATE_RIM > 0 && (
        <>
          <path d={st.outerEdges} fill="none" stroke={C_CASING}
            strokeWidth={wCasing * STATE_RIM} strokeLinejoin="round" strokeLinecap="round"
            vectorEffect="non-scaling-stroke" />
          <path d={st.outerEdges} fill="none" stroke={C_DISTRICT}
            strokeWidth={wDistrict * STATE_RIM} strokeLinejoin="round" strokeLinecap="round"
            vectorEffect="non-scaling-stroke" />
        </>
      )}

      {/* Transparent hit targets last so hover reads the district under the cursor. */}
      <g fill="transparent">
        {st.districts.map((did, i) => (
          <path key={did} d={st.districtPaths[i]}
            onMouseMove={e => onHover(did, e)} onMouseLeave={onLeave}
            onPointerDown={() => onDistrictDown(did)} />
        ))}
      </g>
    </g>
  );
}

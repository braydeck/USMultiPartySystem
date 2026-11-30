import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import {
  BLOCS, BLOC_COLORS, BLOC_LABELS, FUSION_TAU_LEVELS, FUSION_W, FUSION_W_LABELS, blocOf, cellKey, majorityBloc,
  type Bloc, type FusionCell, type FusionData, type FusionSetting, type FusionTau, type FusionW,
  type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

function winnerBloc(d: FusionData, c: FusionCell, office: Office): Bloc | 'none' {
  if (office === 'senate') return majorityBloc(c.maj) ?? 'none';
  return c.ew ? (blocOf(d.blocs, c.ew) ?? 'none') : 'none';
}

/** How much the result depends on the settings: every threshold × willingness cell for the current
 *  closeness measure and nominee rule, coloured by the bloc that wins. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setTau, setWDSA, setWSTY } = ctl;
  const at = (s: FusionSetting) => data.cells[cellKey(s)];
  const all = FUSION_TAU_LEVELS.flatMap(tau => FUSION_W.flatMap(wDSA => FUSION_W.map(wSTY =>
    at({ ...setting, tau, wDSA, wSTY }))));
  const counts: Record<string, number> = {};
  for (const c of all) {
    const b = winnerBloc(data, c, office);
    counts[b] = (counts[b] ?? 0) + 1;
  }
  const pct = (n: number) => `${Math.round((n / all.length) * 100)}%`;
  const what = office === 'senate' ? 'a Senate majority alone' : 'an Electoral College majority';
  const noneLabel = office === 'senate' ? 'No bloc alone' : 'No majority (House decides)';

  const grid = (party: 'DSA' | 'STY') => (
    <div>
      <div className={`${TABLE_HEADER} mb-1`}>{party === 'DSA' ? 'DSA' : 'Solidarity'} endorses →</div>
      <div className="inline-grid gap-px" style={{ gridTemplateColumns: `auto repeat(${FUSION_W.length}, 4.5rem)` }}>
        <span />
        {FUSION_W.map(w => <span key={w} className="text-3xs text-center text-muted-foreground px-1">{FUSION_W_LABELS[w]}</span>)}
        {FUSION_TAU_LEVELS.map((tau, ti) => (
          <Row key={tau} label={ti === 0 ? 'Less closeness needed' : ti === FUSION_TAU_LEVELS.length - 1 ? 'More needed' : ''}>
            {FUSION_W.map(w => {
              const s: FusionSetting = party === 'DSA' ? { ...setting, tau, wDSA: w } : { ...setting, tau, wSTY: w };
              const b = winnerBloc(data, at(s), office);
              const current = s.tau === setting.tau && s.wDSA === setting.wDSA && s.wSTY === setting.wSTY;
              return (
                <button key={w} type="button"
                  onClick={() => { setTau(tau as FusionTau); if (party === 'DSA') setWDSA(w as FusionW); else setWSTY(w as FusionW); }}
                  className={`h-5 rounded-sm ${current ? 'ring-2 ring-foreground ring-offset-1' : ''}`}
                  style={{ backgroundColor: BLOC_COLORS[b] }}
                  title={b === 'none' ? noneLabel : `${BLOC_LABELS[b]} wins`}
                  aria-label={`Closeness level ${ti + 1}, endorses ${FUSION_W_LABELS[w]}: ${b === 'none' ? 'no bloc alone' : BLOC_LABELS[b]}`} />
              );
            })}
          </Row>
        ))}
      </div>
    </div>
  );

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>How Much the Settings Matter</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        Across all {all.length} combinations of closeness needed and how DSA and Solidarity endorse, for this closeness measure
        and nominee rule, the bloc winning {what}:{' '}
        {BLOCS.map(b => `${BLOC_LABELS[b].toLowerCase()} ${pct(counts[b] ?? 0)}`).join(', ')}
        {counts.none ? `, none ${pct(counts.none)}` : ''}. Each grid holds the other party&apos;s
        setting at its current value; the outlined cell is the one shown.
      </p>
      <div className="flex flex-wrap gap-8">
        {grid('DSA')}
        {grid('STY')}
      </div>
      <div className={`flex flex-wrap gap-3 mt-3 ${TABLE_HEADER}`}>
        {[...BLOCS, 'none' as const].map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: BLOC_COLORS[b] }} />
            {b === 'none' ? noneLabel : BLOC_LABELS[b]}
          </span>
        ))}
      </div>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <span className="text-3xs text-muted-foreground pr-2 self-center whitespace-nowrap">{label}</span>
      {children}
    </>
  );
}

import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, partyOrder } from '../../constants/parties';
import {
  FUSION_RULES, FUSION_RULE_LABELS, FUSION_V, fusionCell, majorityParty,
  type FusionData, type FusionSetting, type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

const NONE = '#cbd5e1';
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** How much the result depends on the settings: every nominee rule × coalition bar at the current
 *  ballot check, coloured by the party that wins outright. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setRule, setV } = ctl;
  const winner = (s: FusionSetting) => {
    const c = fusionCell(data, s);
    return (office === 'senate' ? majorityParty(c.maj) : c.ew) ?? 'none';
  };
  const all = FUSION_RULES.flatMap(rule => FUSION_V.map(V => winner({ ...setting, rule, V })));
  const counts: Record<string, number> = {};
  for (const b of all) counts[b] = (counts[b] ?? 0) + 1;
  const pct = (n: number) => `${Math.round((n / all.length) * 100)}%`;
  const what = office === 'senate' ? 'a Senate majority alone' : 'an Electoral College majority';
  const noneLabel = office === 'senate' ? 'Takes a coalition' : 'No majority (House decides)';
  const winners = partyOrder().filter(p => counts[p]);
  const legend = [...winners, ...(counts.none ? ['none'] : [])];
  const swatch = (b: string) => (b === 'none' ? NONE : PARTY_COLORS[b]);
  const title = (b: string) => (b === 'none' ? noneLabel : `${name(b)} wins`);

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>How Much the Settings Matter</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        Across both nominee rules and all {FUSION_V.length} coalition sizes, the party winning {what}:{' '}
        {winners.map(p => `${name(p)} ${pct(counts[p])}`).join(', ') || 'none'}
        {counts.none ? `; ${noneLabel.toLowerCase()} ${pct(counts.none)}` : ''}. The outlined cell is the one shown.
      </p>
      <div className="inline-grid gap-px" style={{ gridTemplateColumns: `auto repeat(${FUSION_V.length}, 1.75rem)` }}>
        <span className="text-4xs text-muted-foreground pr-1 self-end">Nominee ↓ · Size →</span>
        {FUSION_V.map(V => <span key={V} className="text-4xs text-center text-muted-foreground">{V}%</span>)}
        {FUSION_RULES.map(rule => (
          <Row key={rule} label={FUSION_RULE_LABELS[rule]}>
            {FUSION_V.map(V => {
              const b = winner({ ...setting, rule, V });
              const current = rule === setting.rule && V === setting.V;
              const label = `${FUSION_RULE_LABELS[rule]}, ${V}% coalition size: ${title(b)}`;
              return (
                <button key={V} type="button" onClick={() => { setRule(rule); setV(V); }}
                  className={`h-5 rounded-sm ${current ? 'ring-2 ring-foreground ring-offset-1' : ''}`}
                  style={{ backgroundColor: swatch(b) }} title={label} aria-label={label} />
              );
            })}
          </Row>
        ))}
      </div>
      <div className={`flex flex-wrap gap-3 mt-3 ${TABLE_HEADER}`}>
        {legend.map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: swatch(b) }} />
            {b === 'none' ? noneLabel : name(b)}
          </span>
        ))}
      </div>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <span className="text-4xs text-muted-foreground pr-1 self-center whitespace-nowrap">{label}</span>
      {children}
    </>
  );
}

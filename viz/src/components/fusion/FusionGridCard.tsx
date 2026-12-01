import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, TABLE_HEADER } from '../../constants/typography';
import { PARTY_COLORS, PARTY_NAMES, getContrastText, partyOrder } from '../../constants/parties';
import {
  FUSION_MODELS, FUSION_MODEL_LABELS, FUSION_PULL, FUSION_RULES, FUSION_RULE_LABELS, fusionCell, majorityParty,
  type FusionData, type FusionSetting, type useFusionSetting,
} from '../../lib/fusion';

type Office = 'senate' | 'president';

const NONE = '#cbd5e1';
const name = (p: string) => PARTY_NAMES[p] ?? p;

/** The winner at every setting: a bar of how often each party wins across them, then the grid itself
 *  (nominee rule × vote of voters without a candidate, by endorsement pull), coloured by the party
 *  that wins outright. Click a cell to select it. */
export function FusionGridCard({ data, ctl, office }: {
  data: FusionData;
  ctl: ReturnType<typeof useFusionSetting>;
  office: Office;
}) {
  const { setting, setRule, setModel, setPull } = ctl;
  const winner = (s: FusionSetting) => {
    const c = fusionCell(data, s);
    return (office === 'senate' ? majorityParty(c.maj) : c.ew) ?? 'none';
  };
  const rows = FUSION_RULES.flatMap(rule => FUSION_MODELS.map(model => ({ rule, model })));
  const all = rows.flatMap(({ rule, model }) => FUSION_PULL.map(pull => winner({ ...setting, rule, model, pull })));
  const counts: Record<string, number> = {};
  for (const b of all) counts[b] = (counts[b] ?? 0) + 1;
  const pct = (n: number) => `${Math.round((n / all.length) * 100)}%`;
  const what = office === 'senate' ? 'a Senate majority alone' : 'an Electoral College majority';
  const noneLabel = office === 'senate' ? 'Takes a coalition' : 'No majority (House decides)';
  const legend = [...partyOrder().filter(p => counts[p]), ...(counts.none ? ['none'] : [])];
  const swatch = (b: string) => (b === 'none' ? NONE : PARTY_COLORS[b]);
  const title = (b: string) => (b === 'none' ? noneLabel : `${name(b)} wins`);

  return (
    <Card className="p-4">
      <h4 className={`${CARD_HEADING} mb-1`}>Winner at Each Setting</h4>
      <p className={`${CARD_HINT} mb-3 max-w-3xl`}>
        The party winning {what} under each nominee rule, vote of voters without a candidate, and endorsement
        pull. Click a cell to show it; the outlined cell is the one shown.
      </p>
      <div className="max-w-xl mb-1 flex h-6 rounded-sm overflow-hidden" role="img"
        aria-label={legend.map(b => `${b === 'none' ? noneLabel : name(b)} ${pct(counts[b])}`).join(', ')}>
        {legend.map(b => (
          <div key={b} className="h-full flex items-center justify-center text-3xs font-semibold tabular-nums overflow-hidden whitespace-nowrap"
            style={{ width: `${(counts[b] / all.length) * 100}%`, backgroundColor: swatch(b),
              color: b === 'none' ? 'var(--foreground)' : getContrastText(swatch(b)) }}
            title={`${title(b)} at ${counts[b]} of ${all.length} settings`}>
            {counts[b] / all.length >= 0.12 ? pct(counts[b]) : ''}
          </div>
        ))}
      </div>
      <div className={`flex flex-wrap gap-x-3 gap-y-1 mb-4 ${TABLE_HEADER}`}>
        {legend.map(b => (
          <span key={b} className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-sm" style={{ backgroundColor: swatch(b) }} />
            {b === 'none' ? noneLabel : name(b)} <span className="tabular-nums">{pct(counts[b])}</span>
          </span>
        ))}
      </div>
      <div className="grid gap-1 max-w-xl" style={{ gridTemplateColumns: `auto repeat(${FUSION_PULL.length}, minmax(0, 1fr))` }}>
        <span className="text-2xs text-muted-foreground pr-2 self-end">Endorsement pull →</span>
        {FUSION_PULL.map(pull => <span key={pull} className="text-3xs sm:text-xs font-medium text-center text-muted-foreground tabular-nums">{pull}%</span>)}
        {rows.map(({ rule, model }) => (
          <Row key={`${rule}-${model}`} label={`${FUSION_RULE_LABELS[rule]} · ${FUSION_MODEL_LABELS[model]}`}>
            {FUSION_PULL.map(pull => {
              const b = winner({ ...setting, rule, model, pull });
              const current = rule === setting.rule && model === setting.model && pull === setting.pull;
              const label = `${FUSION_RULE_LABELS[rule]}, ${FUSION_MODEL_LABELS[model].toLowerCase()}, ${pull}% pull: ${title(b)}`;
              return (
                <button key={pull} type="button" onClick={() => { setRule(rule); setModel(model); setPull(pull); }}
                  className={`h-9 rounded ${current ? 'ring-2 ring-foreground ring-offset-2' : ''}`}
                  style={{ backgroundColor: swatch(b) }} title={label} aria-label={label} />
              );
            })}
          </Row>
        ))}
      </div>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <span className="text-2xs sm:text-xs font-medium text-foreground pr-2 self-center whitespace-nowrap">{label}</span>
      {children}
    </>
  );
}

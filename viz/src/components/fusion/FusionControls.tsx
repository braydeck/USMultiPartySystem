import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_EXTRA, FUSION_EXTRA_LABELS, FUSION_F, FUSION_RULES, FUSION_RULE_LABELS, FUSION_S, FUSION_S_LABELS,
  FUSION_V, FUSION_W, FUSION_W_LABELS, type useFusionSetting,
} from '../../lib/fusion';

type Ctl = ReturnType<typeof useFusionSetting>;

/** A slider over a few fixed stops, with the current value in words beside it. */
function StepSlider<T extends string>({ label, value, options, onChange, ends, text, aria }: {
  label: string;
  value: T;
  options: readonly T[];
  onChange: (v: T) => void;
  ends: [string, string];
  text: string;
  aria: string;
}) {
  const i = options.indexOf(value);
  return (
    <div className="flex items-center gap-2">
      <span className={FIELD_LABEL}>{label}</span>
      <div className="flex flex-col gap-0.5 w-[120px]">
        <input type="range" min={0} max={options.length - 1} step={1} value={i}
          onChange={e => onChange(options[Number(e.target.value)])}
          className="w-full accent-indigo-600 cursor-pointer" aria-label={aria} />
        <div className="flex justify-between text-4xs text-muted-foreground leading-none">
          <span>{ends[0]}</span>
          <span>{ends[1]}</span>
        </div>
      </div>
      <span className="text-xs text-foreground max-w-[200px] leading-tight">{text}</span>
    </div>
  );
}

/** The nominee rule and followability, for the sticky bar's main row. */
export function FusionMainControls({ ctl }: { ctl: Ctl }) {
  const { setting, setRule, setF } = ctl;
  return (
    <>
      <span title={setting.rule === 'electability'
        ? 'A line nominates its member who does best head-to-head among all voters in the race.'
        : 'A line nominates its member with the most first preferences.'}>
        <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
          options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
      </span>
      <StepSlider label="Voters who follow" value={setting.F} options={FUSION_F} onChange={setF}
        ends={['50%', '80%']} aria="Share of a party's voters who must vote for the nominee it endorses"
        text={`A party endorses only if ${setting.F}% of its voters would vote for the nominee.`} />
    </>
  );
}

/** Viability, senior partner, the extra filter and the two holdout parties, for the folding row. */
export function FusionAdvancedControls({ ctl }: { ctl: Ctl }) {
  const { setting, setV, setS, setExtra, setWDSA, setWSTY } = ctl;
  return (
    <>
      <StepSlider label="Viability" value={setting.V} options={FUSION_V} onChange={setV}
        ends={['0%', '20%']} aria="First preferences a nominee's party needs to head a line"
        text={`A nominee's party needs ${setting.V}% of first preferences.`} />
      <StepSlider label="Senior partner" value={setting.S} options={FUSION_S} onChange={setS}
        ends={['¼', 'all']} aria="Nominee's first preferences relative to the line's largest party"
        text={setting.S === '1'
          ? 'The nominee comes from the largest party on its line.'
          : `The nominee's party has at least ${FUSION_S_LABELS[setting.S]} the votes of its line's largest.`} />
      <span title={`Factor overlap: ≥20% of the endorser's voters sit in the nominee's factor space. Bill votes: the two parties' majorities vote the same way on ≥70% of the Legislation bills.`}>
        <ToggleGroup label="Also require" value={setting.extra} onChange={setExtra}
          options={FUSION_EXTRA} labels={FUSION_EXTRA_LABELS} />
      </span>
      <span title="Reluctantly: every bar raised halfway to 100%. Never: DSA always runs its own nominee.">
        <ToggleGroup label="DSA endorses" value={setting.wDSA} onChange={setWDSA}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
      <span title="Reluctantly: every bar raised halfway to 100%. Never: Solidarity always runs its own nominee.">
        <ToggleGroup label="Solidarity endorses" value={setting.wSTY} onChange={setWSTY}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
    </>
  );
}

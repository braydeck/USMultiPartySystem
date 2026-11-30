import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_EXTRA, FUSION_EXTRA_LABELS, FUSION_F, FUSION_RULES, FUSION_RULE_LABELS, FUSION_S, FUSION_S_LABELS,
  FUSION_V, type FusionExtra, type useFusionSetting,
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
        text={`A party endorses only if ${setting.F}% of its voters rank the nominee first among the candidates.`} />
    </>
  );
}

const CLOSENESS_TEXT: Record<FusionExtra, string> = {
  none: 'Endorsements follow ballot rankings only.',
  overlap: "Also needs 20% of the endorser's voters inside the nominee's factor space.",
  record: "Also needs the two parties' majorities to vote alike on 70% of the bills.",
};

/** Viability, senior partner and the closeness test, for the folding row. */
export function FusionAdvancedControls({ ctl }: { ctl: Ctl }) {
  const { setting, setV, setS, setExtra } = ctl;
  return (
    <>
      <StepSlider label="Viability" value={setting.V} options={FUSION_V} onChange={setV}
        ends={['0%', '20%']} aria="First preferences a party needs to run its own nominee"
        text={setting.V === '0'
          ? 'Every party can run its own nominee.'
          : `Parties under ${setting.V}% of first preferences run no nominee; they endorse an ally or sit out.`} />
      <StepSlider label="Senior partner" value={setting.S} options={FUSION_S} onChange={setS}
        ends={['¼', 'all']} aria="A shared line's nominee, as a share of the largest party on the line"
        text={setting.S === '1'
          ? 'A shared line nominates its largest party.'
          : `A shared line's nominee needs ${FUSION_S_LABELS[setting.S]} the first preferences of the largest party on it.`} />
      <div className="flex flex-wrap items-center gap-2">
        <ToggleGroup label="Closeness test" value={setting.extra} onChange={setExtra}
          options={FUSION_EXTRA} labels={FUSION_EXTRA_LABELS} />
        <span className="text-xs text-foreground max-w-[200px] leading-tight">{CLOSENESS_TEXT[setting.extra]}</span>
      </div>
    </>
  );
}

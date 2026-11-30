import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import { FUSION_RULES, FUSION_RULE_LABELS, FUSION_V, type useFusionSetting } from '../../lib/fusion';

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

/** The nominee rule and coalition size, for the sticky bar's main row. */
export function FusionMainControls({ ctl }: { ctl: Ctl }) {
  const { setting, setRule, setV } = ctl;
  return (
    <>
      <span title={setting.rule === 'electability'
        ? 'A line nominates its member who does best head-to-head among all voters in the race.'
        : 'A line nominates its member with the most first preferences.'}>
        <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
          options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
      </span>
      <StepSlider label="Coalition size" value={setting.V} options={FUSION_V} onChange={setV}
        ends={[`${FUSION_V[0]}%`, `${FUSION_V[FUSION_V.length - 1]}%`]}
        aria="Share of voters each coalition must have"
        text={`Each coalition must have the support of ${setting.V}% of voters.`} />
    </>
  );
}

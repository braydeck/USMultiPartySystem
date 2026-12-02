import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_FLOORS, FUSION_MODELS, FUSION_MODEL_LABELS, FUSION_PULL, FUSION_RULES, FUSION_RULE_LABELS, FUSION_SCOPES,
  FUSION_SCOPE_LABELS, type useFusionSetting,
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

/** Coalition scope (Senate only), the overlap floor, the nominee rule, how voters without a
 *  candidate vote, and endorsement pull, for the sticky bar. */
export function FusionMainControls({ ctl, scope = false }: { ctl: Ctl; scope?: boolean }) {
  const { setting, setScope, setFloor, setRule, setModel, setPull } = ctl;
  return (
    <>
      {scope && (
        <span title={setting.scope === 'national'
          ? 'Parties strike one national deal, and the same coalitions run in every state.'
          : 'Each state\'s parties form their own coalitions.'}>
          <ToggleGroup label="Coalitions" value={setting.scope} onChange={setScope}
            options={FUSION_SCOPES} labels={FUSION_SCOPE_LABELS} />
        </span>
      )}
      <StepSlider label="Overlap to merge" value={setting.floor} options={FUSION_FLOORS} onChange={setFloor}
        ends={['Any', '30']} aria="Least overlap two coalitions' factor-space shapes need to merge"
        text={setting.floor === '0'
          ? 'Any two coalitions can merge.'
          : `Coalitions merge only if their shapes overlap by at least ${setting.floor} of 100.`} />
      <span title={setting.rule === 'acceptable'
        ? "A line nominates the member its own voters rank highest on average."
        : "A line nominates the member whose voters' factor-space shape best fits the coalition's."}>
        <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
          options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
      </span>
      <span title={setting.model === 'rank'
        ? 'A voter whose own party has no candidate votes for the candidate they rank highest.'
        : "A voter whose own party has no candidate splits their vote across the candidates by how well they fit each party."}>
        <ToggleGroup label="No candidate of their own" value={setting.model} onChange={setModel}
          options={FUSION_MODELS} labels={FUSION_MODEL_LABELS} />
      </span>
      <StepSlider label="Endorsement pull" value={setting.pull} options={FUSION_PULL} onChange={setPull}
        ends={['0%', '50%']} aria="Share of a party's voters who follow its endorsement against their own ranking"
        text={setting.pull === '0'
          ? 'Voters follow their own rankings, not their party.'
          : `${setting.pull}% of a party's voters who would not vote for its endorsed candidate do anyway.`} />
    </>
  );
}

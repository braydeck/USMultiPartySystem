import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import { FUSION_FLOORS, FUSION_PULL, FUSION_SCOPES, FUSION_SCOPE_LABELS, type useFusionSetting } from '../../lib/fusion';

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

/** Coalition scope (Senate only), the overlap floor, and endorsement pull, for the sticky bar. The nominee
 *  rule (best fit) and the vote of voters without a candidate (next choice) are fixed on the page. */
export function FusionMainControls({ ctl, scope = false }: { ctl: Ctl; scope?: boolean }) {
  const { setting, setScope, setFloor, setPull } = ctl;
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
        ends={['21', '28']} aria="Least overlap two coalitions' factor-space shapes need to merge"
        text={`Coalitions merge only if their shapes overlap by at least ${setting.floor} of 100.`} />
      <StepSlider label="Endorsement pull" value={setting.pull} options={FUSION_PULL} onChange={setPull}
        ends={['0%', '100%']} aria="Endorsement pull: share of a party's voters who vote its line even when they rank another nominee higher; 100% (the default) means every voter follows their party's line"
        text={setting.pull === '100'
          ? "Voters vote their own party's line, which counts for the nominee it endorses."
          : setting.pull === '0'
            ? 'Each voter votes for the nominee they rank highest, whatever their party endorses.'
            : `${setting.pull}% of a party's voters who would not vote for its endorsed nominee vote its line anyway.`} />
    </>
  );
}

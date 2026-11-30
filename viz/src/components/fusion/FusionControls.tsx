import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_INPUTS, FUSION_INPUT_LABELS, FUSION_INPUT_HINTS, FUSION_RULES, FUSION_RULE_LABELS,
  FUSION_TAU_LEVELS, FUSION_W, FUSION_W_LABELS, cutoffText, useFusionData, type useFusionSetting,
} from '../../lib/fusion';

type Ctl = ReturnType<typeof useFusionSetting>;

/** The two choices that change the story most, for the sticky bar's main row. */
export function FusionMainControls({ ctl }: { ctl: Ctl }) {
  const { setting, setInput, setRule } = ctl;
  return (
    <>
      <span title={FUSION_INPUT_HINTS[setting.input]}>
        <ToggleGroup label="Closeness from" value={setting.input} onChange={setInput}
          options={FUSION_INPUTS} labels={FUSION_INPUT_LABELS} />
      </span>
      <span title={setting.rule === 'electability'
        ? 'The ally who beats every other ally head-to-head carries the shared line.'
        : 'The ally with the most first choices carries the shared line.'}>
        <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
          options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
      </span>
    </>
  );
}

/** The cutoff and the two holdout parties, for the sticky bar's folding second row. */
export function FusionAdvancedControls({ ctl, stop }: { ctl: Ctl; stop: string }) {
  const { setting, setTau, setWDSA, setWSTY } = ctl;
  const data = useFusionData(stop);
  const tauIdx = FUSION_TAU_LEVELS.indexOf(setting.tau);
  const tau = data?.taus[setting.input][tauIdx];
  return (
    <>
      <div className="flex items-center gap-2">
        <span className={FIELD_LABEL}>Closeness needed</span>
        <div className="flex flex-col gap-0.5 w-[200px]">
          <input type="range" min={0} max={FUSION_TAU_LEVELS.length - 1} step={1} value={tauIdx}
            onChange={e => setTau(FUSION_TAU_LEVELS[Number(e.target.value)])}
            className="w-full accent-indigo-600 cursor-pointer" aria-label="Closeness needed to endorse" />
          <div className="flex justify-between text-4xs text-muted-foreground leading-none">
            <span>Less · more endorsing</span>
            <span>More · fewer</span>
          </div>
        </div>
        {tau != null && (
          <span className="text-xs text-foreground max-w-[220px] leading-tight">
            A party endorses an ally {cutoffText(setting.input, tau)}.
          </span>
        )}
      </div>
      <span title="How DSA treats the cutoff: Reluctantly needs twice the closeness; Never always runs its own nominee.">
        <ToggleGroup label="DSA endorses" value={setting.wDSA} onChange={setWDSA}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
      <span title="How Solidarity treats the cutoff: Reluctantly needs twice the closeness; Never always runs its own nominee.">
        <ToggleGroup label="Solidarity endorses" value={setting.wSTY} onChange={setWSTY}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
    </>
  );
}

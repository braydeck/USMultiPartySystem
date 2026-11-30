import { ToggleGroup } from '../shared/ToggleGroup';
import { FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_RULES, FUSION_RULE_LABELS, FUSION_TAU_LEVELS, FUSION_W, FUSION_W_LABELS, cutoffText,
  useFusionData, type useFusionSetting,
} from '../../lib/fusion';

type Ctl = ReturnType<typeof useFusionSetting>;

/** The nominee rule and the closeness cutoff, for the sticky bar's main row. */
export function FusionMainControls({ ctl, stop }: { ctl: Ctl; stop: string }) {
  const { setting, setRule, setTau } = ctl;
  const data = useFusionData(stop);
  const tauIdx = FUSION_TAU_LEVELS.indexOf(setting.tau);
  const tau = data?.taus.overlap[tauIdx];
  return (
    <>
      <span title={setting.rule === 'electability'
        ? 'Parties endorse only an ally who beats them head-to-head; the line goes to its strongest member.'
        : 'Parties endorse only a larger ally; the line goes to its largest member.'}>
        <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
          options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
      </span>
      <div className="flex items-center gap-2">
        <span className={FIELD_LABEL}>Overlap needed</span>
        <div className="flex flex-col gap-0.5 w-[168px]">
          <input type="range" min={0} max={FUSION_TAU_LEVELS.length - 1} step={1} value={tauIdx}
            onChange={e => setTau(FUSION_TAU_LEVELS[Number(e.target.value)])}
            className="w-full accent-indigo-600 cursor-pointer" aria-label="Overlap needed to endorse" />
          <div className="flex justify-between text-4xs text-muted-foreground leading-none">
            <span>Less · more endorsing</span>
            <span>More · fewer</span>
          </div>
        </div>
        {tau != null && (
          <span className="text-xs text-foreground max-w-[240px] leading-tight">
            A party endorses an ally {cutoffText(tau)}.
          </span>
        )}
      </div>
    </>
  );
}

/** The two holdout parties, for the sticky bar's folding second row. */
export function FusionAdvancedControls({ ctl }: { ctl: Ctl }) {
  const { setting, setWDSA, setWSTY } = ctl;
  return (
    <>
      <span title="Reluctantly: DSA needs twice the overlap. Never: DSA always runs its own nominee.">
        <ToggleGroup label="DSA endorses" value={setting.wDSA} onChange={setWDSA}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
      <span title="Reluctantly: Solidarity needs twice the overlap. Never: Solidarity always runs its own nominee.">
        <ToggleGroup label="Solidarity endorses" value={setting.wSTY} onChange={setWSTY}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </span>
    </>
  );
}

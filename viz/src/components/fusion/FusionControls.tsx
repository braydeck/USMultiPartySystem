import { ToggleGroup } from '../shared/ToggleGroup';
import { Card } from '@/components/ui/card';
import { CARD_HEADING, CARD_HINT, FIELD_LABEL } from '../../constants/typography';
import {
  FUSION_INPUTS, FUSION_INPUT_LABELS, FUSION_INPUT_HINTS, FUSION_RULES, FUSION_RULE_LABELS,
  FUSION_TAU_LEVELS, FUSION_W, FUSION_W_LABELS, type useFusionSetting,
} from '../../lib/fusion';

/** Settings for the plurality + fusion views; shared URL state across Senate and Presidency. */
export function FusionControls({ ctl }: { ctl: ReturnType<typeof useFusionSetting> }) {
  const { setting, setInput, setRule, setTau, setWDSA, setWSTY } = ctl;
  const tauIdx = FUSION_TAU_LEVELS.indexOf(setting.tau);
  return (
    <Card className="p-4 space-y-3">
      <div>
        <h4 className={`${CARD_HEADING} mb-1`}>Plurality with Fusion</h4>
        <p className={`${CARD_HINT} leading-relaxed max-w-3xl`}>
          Each voter marks one candidate. A party can skip running its own nominee and endorse an
          ally&apos;s, putting that nominee on its ballot line, when it is close enough to the ally.
          Voters pick their highest-ranked nominee on the ballot.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div>
          <ToggleGroup label="Closeness from" value={setting.input} onChange={setInput}
            options={FUSION_INPUTS} labels={FUSION_INPUT_LABELS} />
          <p className={`${CARD_HINT} mt-1`}>{FUSION_INPUT_HINTS[setting.input]}</p>
        </div>
        <div>
          <ToggleGroup label="Nominee" value={setting.rule} onChange={setRule}
            options={FUSION_RULES} labels={FUSION_RULE_LABELS} />
          <p className={`${CARD_HINT} mt-1`}>
            {setting.rule === 'electability'
              ? 'The ally who beats every other ally head-to-head carries the line.'
              : 'The ally with the most first choices carries the line.'}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex items-center gap-2">
          <span className={FIELD_LABEL}>Endorsement bar</span>
          <div className="flex flex-col gap-0.5 w-[168px]">
            <input type="range" min={0} max={FUSION_TAU_LEVELS.length - 1} step={1} value={tauIdx}
              onChange={e => setTau(FUSION_TAU_LEVELS[Number(e.target.value)])}
              className="w-full accent-indigo-600 cursor-pointer" aria-label="Endorsement bar" />
            <div className="flex justify-between text-4xs text-muted-foreground leading-none">
              <span>Endorse widely</span>
              <span>Rarely</span>
            </div>
          </div>
        </div>
        <ToggleGroup label="DSA willing" value={setting.wDSA} onChange={setWDSA}
          options={FUSION_W} labels={FUSION_W_LABELS} />
        <ToggleGroup label="Solidarity willing" value={setting.wSTY} onChange={setWSTY}
          options={FUSION_W} labels={FUSION_W_LABELS} />
      </div>
      <p className={CARD_HINT}>
        Willingness scales how close a party has to be before it endorses; at 0 it always runs its own
        nominee.
      </p>
    </Card>
  );
}

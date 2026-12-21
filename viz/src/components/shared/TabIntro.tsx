import type { ReactNode } from 'react';
import { Card } from '@/components/ui/card';
import { InfoTip } from './InfoTip';
import { MINOR_HEADING } from '../../constants/typography';

/**
 * The opening of a chamber or office page: a one-sentence lede, then three plain columns saying what the
 * Constitution fixes, what this page runs, and why the design is built that way. The citations sit behind
 * the "?" beside the first column header. Columns stack on phones.
 */
export interface TabIntroProps {
  lede: string;
  requirement: string;
  /** Citations for the requirement, shown in the "?" popover. */
  citation: string;
  does: { lead: string; text: ReactNode }[];
  why: string;
  /** An optional second paragraph in the Why column, under its own small subhead. */
  whyMore?: { heading: string; text: string };
}

export function TabIntro({ lede, requirement, citation, does, why, whyMore }: TabIntroProps) {
  return (
    <section aria-label="About this page" className="space-y-3">
      <p className="text-sm leading-relaxed text-foreground max-w-3xl">{lede}</p>
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-5 md:grid-cols-3 md:gap-6 md:divide-x md:divide-border">
          <div>
            <h5 className={`${MINOR_HEADING} mb-1.5`}>
              Constitutional requirement
              <InfoTip label="Constitutional citations">{citation}</InfoTip>
            </h5>
            <p className="text-sm leading-relaxed text-slate-700">{requirement}</p>
          </div>
          <div className="md:pl-6">
            <h5 className={`${MINOR_HEADING} mb-1.5`}>What this page does</h5>
            <ul className="space-y-1.5 text-sm leading-relaxed text-slate-700">
              {does.map(d => (
                <li key={d.lead}><strong className="font-semibold text-slate-900">{d.lead}</strong> {d.text}</li>
              ))}
            </ul>
          </div>
          <div className="md:pl-6">
            <h5 className={`${MINOR_HEADING} mb-1.5`}>Why</h5>
            <p className="text-sm leading-relaxed text-slate-700">{why}</p>
            {whyMore && (
              <>
                <h6 className="mt-3 mb-1 text-xs font-semibold text-slate-900">{whyMore.heading}</h6>
                <p className="text-sm leading-relaxed text-slate-700">{whyMore.text}</p>
              </>
            )}
          </div>
        </div>
      </Card>
    </section>
  );
}

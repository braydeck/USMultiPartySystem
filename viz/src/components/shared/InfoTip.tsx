import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import * as TooltipPrimitive from '@radix-ui/react-tooltip';
import { Tooltip, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

/**
 * A small circled "?" that explains a column or a row. Opens on mouse hover and on keyboard focus, and
 * toggles on tap or click (phones have no hover), so a definition never lives only behind hover. Closes on
 * Escape and on any press outside the button and its popover.
 *
 * Built on the shadcn tooltip (Radix) for placement and collision handling; the open state is owned here
 * because Radix's tooltip does not open on touch.
 */
export function InfoTip({ children, label = 'What this means', className }: {
  children: ReactNode;
  label?: string;
  className?: string;
}) {
  const [hover, setHover] = useState(false);
  const [pinned, setPinned] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const open = hover || pinned;

  const close = useCallback(() => { setHover(false); setPinned(false); }, []);

  useEffect(() => {
    if (!open) return;
    const onPress = (e: PointerEvent) => {
      const t = e.target as Node;
      if (triggerRef.current?.contains(t) || contentRef.current?.contains(t)) return;
      close();
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close(); };
    document.addEventListener('pointerdown', onPress);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('pointerdown', onPress); document.removeEventListener('keydown', onKey); };
  }, [open, close]);

  return (
    <Tooltip open={open}>
      <TooltipTrigger asChild>
        <button ref={triggerRef} type="button" aria-label={label} aria-expanded={open}
          onPointerEnter={e => { if (e.pointerType === 'mouse') setHover(true); }}
          onPointerLeave={e => { if (e.pointerType === 'mouse') setHover(false); }}
          onFocus={e => { if (e.currentTarget.matches(':focus-visible')) setHover(true); }}
          onBlur={() => setHover(false)}
          onClick={() => (open ? close() : setPinned(true))}
          className={cn(
            'inline-flex items-center justify-center w-[15px] h-[15px] rounded-full border border-slate-400 bg-white',
            'text-3xs font-bold leading-none text-slate-600 normal-case tracking-normal align-[1px] ml-1 p-0',
            'hover:bg-slate-900 hover:text-white hover:border-slate-900 focus-visible:bg-slate-900 focus-visible:text-white',
            'focus-visible:border-slate-900 focus-visible:outline-none',
            'relative before:absolute before:content-[""] before:-inset-[5px]',
            open && 'bg-slate-900 text-white border-slate-900', className)}>
          ?
        </button>
      </TooltipTrigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content ref={contentRef} role="tooltip" side="bottom" align="center" sideOffset={6} collisionPadding={8}
          onPointerDownOutside={e => e.preventDefault()}
          className="z-50 w-[min(15rem,calc(100vw-1rem))] rounded-lg bg-slate-900 px-2.5 py-2 text-xs font-normal normal-case
            leading-snug tracking-normal text-white shadow-lg whitespace-normal text-left">
          {children}
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </Tooltip>
  );
}

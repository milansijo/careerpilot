import { AnimatePresence, motion } from "motion/react";
import { STEPS } from "./plan";

type Props = { step: number; beginner: boolean; onStop: () => void };

export default function Progress({ step, beginner, onStop }: Props) {
  const steps = beginner ? STEPS.with(1, { doing: "Starting from zero", finished: "Beginner level set" }) : STEPS;

  return (
    <div>
      <div className="relative overflow-hidden" aria-live="polite">
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.h1
            key={step}
            className="max-w-[15ch] text-balance pb-2 font-display text-[clamp(2.4rem,7.2vw,6rem)] font-semibold leading-[1.1] tracking-[-0.035em]"
            initial={{ y: "70%", opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: "-70%", opacity: 0 }}
            transition={{ duration: 0.45, ease: [0.2, 0.8, 0.2, 1] }}
          >
            {steps[step]?.doing}
          </motion.h1>
        </AnimatePresence>
      </div>
      <ul className="mt-6 min-h-44 space-y-2 text-lg">
        {steps.slice(0, step).map(({ finished }) => (
          <motion.li
            key={finished}
            className="flex items-start gap-3"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
          >
            <svg viewBox="0 0 24 24" className="mt-1 size-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M4 12.5l5.5 5.5L20 6.5" />
            </svg>
            {finished}
          </motion.li>
        ))}
      </ul>
      <p className="mt-6">
        This usually takes less than a minute.{" "}
        <button type="button" onClick={onStop} className="font-semibold underline decoration-2 underline-offset-4">
          Stop
        </button>
      </p>
    </div>
  );
}

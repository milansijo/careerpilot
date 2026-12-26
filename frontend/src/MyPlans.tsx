import { useState } from "react";
import type { SavedPlan } from "./storage";

type Props = { plans: SavedPlan[]; onOpen: (saved: SavedPlan) => void; onRemove: (id: string) => void };

/** Every plan kept in this browser. */
export default function MyPlans({ plans, onOpen, onRemove }: Props) {
  const [removing, setRemoving] = useState("");

  return (
    <main id="plans" className="mx-auto max-w-6xl px-5 py-12 sm:px-8 sm:py-16">
      <h2 className="font-display text-3xl font-semibold tracking-tight">My plans</h2>
      <p className="mt-2 max-w-[60ch] text-lg text-slate">
        Kept in this browser only, not on a server. Clearing your browser data deletes them.
      </p>
      <ul className="mt-6">
        {plans.map((saved) => {
          const { id, plan, done, made, source } = saved;
          const total = plan.weeks.reduce((sum, { tasks }) => sum + tasks.length, 0);
          const from = source ? `From ${source}` : plan.beginner ? "Complete beginner" : "";
          const date = made ? new Date(made).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "";
          const name = `${plan.job}, ${plan.weeks.length} weeks`;
          return (
            <li key={id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t-2 border-mist py-4 text-lg">
              <button type="button" onClick={() => onOpen(saved)} className="group min-w-0 flex-1 basis-60 text-left">
                <span className="block font-semibold wrap-anywhere first-letter:uppercase group-hover:underline">{name}</span>
                <span className="block text-base text-slate wrap-anywhere">
                  {[`${done.size} of ${total} tasks done`, from, date].filter(Boolean).join(". ")}
                </span>
              </button>
              {removing === id ? (
                <span className="flex gap-5">
                  <button type="button" onClick={() => onRemove(id)} className="py-2 font-semibold underline decoration-coral decoration-2 underline-offset-4">
                    Remove for good
                  </button>
                  <button type="button" onClick={() => setRemoving("")} className="py-2 font-semibold hover:underline">
                    Keep
                  </button>
                </span>
              ) : (
                <button type="button" aria-label={`Remove ${name}`} onClick={() => setRemoving(id)} className="py-2 text-slate hover:text-ink hover:underline">
                  Remove
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </main>
  );
}

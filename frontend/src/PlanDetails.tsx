import { AnimatePresence, motion } from "motion/react";
import CourseLink, { Arrow } from "./CourseLink";
import type { Plan } from "./plan";

type Props = {
  plan: Plan;
  week: number;
  /** Finished tasks as `week-task` index pairs. */
  done: Set<string>;
  onWeek: (week: number) => void;
  onToggle: (id: string) => void;
};

export default function PlanDetails({ plan, week, done, onWeek, onToggle }: Props) {
  const current = plan.weeks[week]!;

  return (
    <main className="mx-auto max-w-6xl px-5 sm:px-8">
      <section aria-label={`Week ${week + 1}`} className="py-12 sm:py-16">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={week}
            className="grid gap-10 md:grid-cols-[1fr_1.1fr] md:gap-16"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.22 }}
          >
            <div>
              <p className="text-lg text-slate">Week {week + 1}, {current.level}</p>
              <h2 className="mt-1 text-balance font-display text-4xl font-semibold leading-[1.08] tracking-[-0.025em] sm:text-5xl">
                {current.title}
              </h2>
              <p className="mt-4 max-w-[42ch] text-lg text-slate">{current.goal}</p>
              <div className="mt-8 max-w-md space-y-3">
                {current.resources.map((resource) => (
                  <CourseLink key={resource.url + resource.use} resource={resource} />
                ))}
              </div>
            </div>

            <div>
              <ul className="space-y-3">
                {current.tasks.map(({ text, link }, i) => {
                  const id = `${week}-${i}`;
                  const checked = done.has(id);
                  return (
                    <li
                      key={id}
                      className={`rounded-2xl border-2 text-lg transition-colors ${checked ? "border-butter bg-butter" : "border-sky hover:bg-mist"}`}
                    >
                      <label
                        className={`flex items-center gap-4 rounded-2xl p-5 has-focus-visible:outline-3 has-focus-visible:outline-offset-3 has-focus-visible:outline-ink ${link ? "pb-1" : ""}`}
                      >
                        <input type="checkbox" className="peer sr-only" checked={checked} onChange={() => onToggle(id)} />
                        <span
                          aria-hidden="true"
                          className={`grid size-7 shrink-0 place-items-center rounded-lg border-2 border-ink ${checked ? "bg-ink text-white" : "bg-white"}`}
                        >
                          <motion.svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round">
                            <motion.path
                              d="M4 12.5l5.5 5.5L20 6.5"
                              initial={false}
                              animate={{ pathLength: checked ? 1 : 0, opacity: checked ? 1 : 0 }}
                              transition={{ duration: 0.2 }}
                            />
                          </motion.svg>
                        </span>
                        {text}
                      </label>
                      {link && (
                        <a
                          href={link.url}
                          target="_blank"
                          rel="noreferrer"
                          className="mb-3 ml-16 mr-5 inline-flex items-center gap-1 py-1 text-base text-slate underline decoration-1 underline-offset-4 hover:text-ink"
                        >
                          {link.name}
                          <Arrow className="size-4" />
                          <span className="sr-only">Opens in a new tab</span>
                        </a>
                      )}
                    </li>
                  );
                })}
              </ul>
              <div className="mt-6 flex justify-between text-lg font-semibold">
                {week > 0 ? <button type="button" onClick={() => onWeek(week - 1)} className="py-2 hover:underline">Week {week}</button> : <span />}
                {week < plan.weeks.length - 1 && (
                  <button type="button" onClick={() => onWeek(week + 1)} className="py-2 hover:underline">
                    Next: week {week + 2}
                  </button>
                )}
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </section>

      <section className="grid gap-10 border-t-2 border-mist py-12 sm:py-16 md:grid-cols-[1fr_1.1fr] md:gap-16">
        <div>
          <h2 className="font-display text-3xl font-semibold tracking-[-0.02em]">What you bring</h2>
          {plan.have.length ? (
            <ul className="mt-6 flex flex-wrap gap-2">
              {plan.have.map((skill) => (
                <li key={skill} className="rounded-xl bg-sky px-4 py-2 text-lg">
                  {skill}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-6 max-w-[42ch] text-lg text-slate">{plan.beginner ? "Nothing yet, and that's fine. The plan starts from zero." : "Your resume doesn't show skills for this job yet."}</p>
          )}
        </div>
        <div>
          <h2 className="font-display text-3xl font-semibold tracking-[-0.02em]">What you'll learn</h2>
          <div className="mt-4">
            {plan.learn.map(({ skill, why, week: learnedIn }) => (
              <details key={skill} name="skill" className="group border-b-2 border-mist">
                <summary className="flex list-none items-center justify-between gap-4 py-4 text-lg font-semibold [&::-webkit-details-marker]:hidden">
                  {skill}
                  <svg viewBox="0 0 24 24" className="size-5 shrink-0 transition-transform duration-200 group-open:rotate-45" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true">
                    <path d="M12 5v14M5 12h14" />
                  </svg>
                </summary>
                <p className="max-w-[52ch] pb-5 text-lg text-slate">
                  {why}{" "}
                  <button type="button" onClick={() => onWeek(learnedIn - 1)} className="font-semibold text-ink underline decoration-2 underline-offset-4">
                    See week {learnedIn}
                  </button>
                </p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <section className="mb-16 grid gap-10 rounded-[2rem] bg-ink p-8 text-white sm:p-14 md:grid-cols-[1.4fr_1fr] md:gap-16">
        <div>
          <p className="text-lg text-sky">Your final project</p>
          <h2 className="mt-2 text-balance font-display text-4xl font-semibold leading-[1.08] tracking-[-0.025em] sm:text-6xl">
            {plan.capstone.title}
          </h2>
          <p className="mt-5 max-w-[48ch] text-lg text-sky">{plan.capstone.brief}</p>
          <div className="mt-8 max-w-md space-y-3">
            {plan.capstone.resources.map((resource) => (
              <CourseLink key={resource.url} resource={resource} dark />
            ))}
          </div>
        </div>
        <ul className="text-lg md:self-end">
          {plan.capstone.proves.map((item) => (
            <li key={item} className="border-t border-white/25 py-3">
              {item}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}

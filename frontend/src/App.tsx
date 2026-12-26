import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import MyPlans from "./MyPlans";
import PlanDetails from "./PlanDetails";
import Progress from "./Progress";
import Start from "./Start";
import Steps from "./Steps";
import { createPlan } from "./api";
import { STEPS, describeLevels } from "./plan";
import { type SavedPlan, findPlan, loadPlans, planKey, removePlan, savePlan } from "./storage";

type Screen = "start" | "progress" | "plan";

export default function App() {
  // What is stored, read again each time the start screen opens
  const [plans, setPlans] = useState(loadPlans);
  const [open, setOpen] = useState<SavedPlan | undefined>(plans[0]);
  const [stored, setStored] = useState(true);
  const [screen, setScreen] = useState<Screen>(open ? "plan" : "start");
  const [resume, setResume] = useState<File>();
  const [problem, setProblem] = useState("");
  const [job, setJob] = useState("");
  const [beginner, setBeginner] = useState(false);
  // Whether to make a new plan even if there is one for this resume and job
  const [again, setAgain] = useState(false);
  const [step, setStep] = useState(0);
  const [dragging, setDragging] = useState(false);
  const top = useRef<HTMLElement>(null);
  const request = useRef<AbortController>(undefined);

  useEffect(() => {
    if (open) setStored(savePlan(open));
  }, [open]);

  function chooseResume(file: File | undefined) {
    if (!file) return;
    const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
    setProblem(isPdf ? "" : `${file.name} isn't a PDF. Save your resume as a PDF and add it again.`);
    setResume(isPdf ? file : undefined);
  }

  function setWeek(week: number) {
    setOpen((old) => old && { ...old, week });
  }

  function openWeek(next: number) {
    setWeek(next);
    top.current?.scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
    });
  }

  function toggle(id: string) {
    const done = new Set(open?.done);
    if (!done.delete(id)) done.add(id);
    setOpen((old) => old && { ...old, done });
  }

  function showPlan(saved: SavedPlan) {
    setOpen(saved);
    setAgain(false);
    setScreen("plan");
    scrollTo({ top: 0 });
  }

  function showStart(message = "") {
    setProblem(message);
    setPlans(loadPlans());
    setScreen("start");
    scrollTo({ top: 0 });
  }

  /** Open the plan for this resume and job, or make one if there is none or `fresh` is set. */
  async function makePlan(file: File | undefined, job: string, fresh: boolean) {
    const key = await planKey(file, job);
    const existing = fresh ? undefined : findPlan(key);
    if (existing) return showPlan(existing);

    const current = new AbortController();
    request.current = current;
    setProblem("");
    setBeginner(!file);
    setStep(0);
    setScreen("progress");
    try {
      const next = await createPlan(file, job.trim(), setStep, current.signal);
      if (current.signal.aborted) return;
      const made = Date.now();
      showPlan({ id: `${made}`, key, source: file?.name ?? "", made, plan: next, done: new Set(), week: 0 });
    } catch (error) {
      if (current.signal.aborted) return;
      showStart((error as Error).message);
    }
  }

  async function makeDifferentPlan({ plan, key, source }: SavedPlan) {
    setJob(plan.job);
    setAgain(true);
    if (plan.beginner) return makePlan(undefined, plan.job, true);
    // The resume isn't stored, so after a refresh it has to be added again
    if (resume && key && key === (await planKey(resume, plan.job))) return makePlan(resume, plan.job, true);
    setResume(undefined);
    showStart(`Add ${source || "your resume"} again to make a different plan. Your present plan is kept.`);
  }

  function startOver() {
    // Also stops the agents if they are still working
    request.current?.abort();
    setAgain(false);
    showStart();
  }

  const shown = screen === "plan" ? open?.plan : undefined;
  const { done, week } = open ?? { done: new Set<string>(), week: 0 };
  const total = shown?.weeks.reduce((sum, { tasks }) => sum + tasks.length, 0);

  return (
    <MotionConfig reducedMotion="user">
      <header
        ref={top}
        className={`flex flex-col bg-sky ${screen === "plan" ? "" : "min-h-dvh"}`}
        onDragOver={(event) => {
          if (screen !== "start") return;
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          if (screen !== "start") return;
          event.preventDefault();
          setDragging(false);
          chooseResume(event.dataTransfer.files[0]);
        }}
      >
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-6 sm:px-8">
          <p className="font-display text-xl font-semibold tracking-tight">CareerPilot</p>
          {screen === "plan" && (
            <button type="button" onClick={startOver} className="text-lg font-semibold hover:underline">
              Start over
            </button>
          )}
          {screen === "start" && plans.length > 0 && (
            <a href="#plans" className="text-lg font-semibold hover:underline">
              My plans ({plans.length})
            </a>
          )}
        </div>

        <div className={`mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center px-5 sm:px-8 ${screen === "plan" ? "pb-10 pt-6" : "py-6"}`}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={screen} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}>
              {screen === "start" && (
                <Start
                  resume={resume?.name ?? ""}
                  job={job}
                  problem={problem}
                  onResume={chooseResume}
                  onJob={(next) => {
                    setProblem("");
                    setJob(next);
                  }}
                  onSubmit={(asBeginner) => makePlan(asBeginner ? undefined : resume, job, again)}
                />
              )}
              {screen === "progress" && <Progress step={step} beginner={beginner} onStop={startOver} />}
              {shown && (
                <>
                  <h1 className="max-w-[18ch] text-balance font-display wrap-anywhere text-[clamp(2.6rem,7.2vw,6rem)] font-semibold leading-[1.02] tracking-[-0.035em]">
                    Your <span className="whitespace-nowrap">{shown.weeks.length}-week</span> path to {shown.job}
                  </h1>
                  <p className="mt-5 max-w-[64ch] text-lg">
                    {describeLevels(shown.weeks)} Every course is free, and each week takes about 8 hours.
                  </p>
                  {shown.requirement && (
                    <p className="mt-4 max-w-[60ch] rounded-2xl bg-butter px-5 py-4 text-lg">
                      <strong className="font-semibold">Before you start:</strong> {shown.requirement}
                    </p>
                  )}
                  <p className="mt-2 text-lg">
                    {done.size
                      ? `${done.size} of ${total} tasks done.`
                      : shown.beginner
                        ? "This plan is for a complete beginner and starts from zero."
                        : shown.have.length
                          ? `You have ${shown.have.length} of the ${shown.have.length + shown.learn.length} skills already.`
                          : "This field is new to you, so the plan starts with the basics."}
                  </p>
                  <p className="mt-2 text-lg">
                    {stored ? "Saved in this browser only." : "This browser can't save plans, so this one is gone when you close the page."}{" "}
                    <button type="button" onClick={() => open && makeDifferentPlan(open)} className="font-semibold underline decoration-2 underline-offset-4">
                      Make a different plan
                    </button>
                  </p>
                </>
              )}
            </motion.div>
          </AnimatePresence>
        </div>

        <div className="mx-auto w-full max-w-6xl px-5 sm:px-8">
          <Steps
            count={shown?.weeks.length ?? 8}
            busy={screen === "progress"}
            lit={screen === "progress" ? Math.round((step / STEPS.length) * 8) : dragging ? 8 : 0}
            weeks={shown?.weeks.map(({ title, tasks }, n) => ({ title, done: tasks.filter((_, i) => done.has(`${n}-${i}`)).length, total: tasks.length }))}
            selected={week}
            onSelect={setWeek}
          />
        </div>
      </header>

      {screen === "start" && plans.length > 0 && (
        <MyPlans
          plans={plans}
          onOpen={showPlan}
          onRemove={(id) => {
            if (open?.id === id) setOpen(undefined);
            removePlan(id);
            setPlans(loadPlans());
          }}
        />
      )}
      {shown && <PlanDetails plan={shown} week={week} done={done} onWeek={openWeek} onToggle={toggle} />}
    </MotionConfig>
  );
}

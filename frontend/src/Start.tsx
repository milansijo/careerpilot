import { useState } from "react";
import JobPicker from "./JobPicker";

type Props = {
  resume: string;
  job: string;
  /** Why the file was refused or the last plan failed. */
  problem: string;
  onResume: (file: File | undefined) => void;
  onJob: (job: string) => void;
  /** Called with true to plan for a complete beginner, without a resume. */
  onSubmit: (beginner: boolean) => void;
};

export default function Start({ resume, job, problem, onResume, onJob, onSubmit }: Props) {
  // Which button was last pressed
  const [tried, setTried] = useState<"resume" | "beginner">();
  const noResume = tried === "resume" && !resume;
  const noJob = tried !== undefined && !job.trim();
  const missing = [noResume && "add your resume", noJob && "choose a job"].filter(Boolean);
  const error = problem || (missing.length ? `First, ${missing.join(" and ")}.` : "");

  function submit(beginner: boolean) {
    setTried(beginner ? "beginner" : "resume");
    if (job.trim() && (beginner || resume)) onSubmit(beginner);
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        submit(false);
      }}
    >
      <h1 className="max-w-[15ch] font-display text-[clamp(2.4rem,7.2vw,6rem)] font-semibold leading-[1.34] tracking-[-0.035em]">
        Use{" "}
        <label
          className={`inline-flex max-w-full items-baseline gap-[0.2em] rounded-[0.22em] bg-white px-[0.22em] align-baseline transition-shadow focus-within:ring-[3px] focus-within:ring-ink hover:bg-mist ${
            noResume ? "ring-[3px] ring-coral" : ""
          }`}
        >
          <input
            type="file"
            accept="application/pdf,.pdf"
            className="sr-only"
            aria-label="Your resume, as a PDF"
            onChange={(event) => onResume(event.target.files?.[0])}
          />
          <svg viewBox="0 0 24 24" className="size-[0.62em] shrink-0 self-center" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            {resume ? <path d="M4 12.5l5.5 5.5L20 6.5" /> : <path d="M12 19V5m-6.5 6.5L12 5l6.5 6.5" />}
          </svg>
          <span>my resume</span>
        </label>{" "}
        to plan my path to <JobPicker value={job} onChange={onJob} invalid={noJob} />
      </h1>

      <div className="mt-8 flex flex-wrap items-center gap-3">
        <button
          type="submit"
          className="rounded-2xl bg-coral px-7 py-4 text-lg font-semibold transition-transform duration-200 hover:-translate-y-0.5 active:translate-y-0"
        >
          Make my plan
        </button>
        <button
          type="button"
          onClick={() => submit(true)}
          className="rounded-2xl bg-white px-7 py-4 text-lg font-semibold transition-transform duration-200 hover:-translate-y-0.5 active:translate-y-0"
        >
          Start as a complete beginner
        </button>
      </div>
      <p className="mt-4 max-w-[60ch] text-base wrap-anywhere">
        {resume
          ? `Using ${resume}. Google Gemini reads it to make your plan.`
          : "Add your resume as a PDF. Beginners only need a job."}
      </p>
      <p role="alert" className="mt-3 min-h-6 max-w-[60ch] font-semibold">
        {error}
      </p>
    </form>
  );
}

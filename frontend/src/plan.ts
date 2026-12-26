// The same shape as finish_plan() returns in app/server.py
export type Link = { name: string; by: string; url: string };

/** A free course and which part of it to do. */
export type Resource = Link & { use: string };

export type Level = "beginner" | "intermediate" | "advanced";

export type Week = {
  title: string;
  level: Level;
  goal: string;
  resources: Resource[];
  tasks: { text: string; link: Link | null }[];
};

export type Plan = {
  job: string;
  /** Made without a resume, starting from zero. */
  beginner?: boolean;
  /** What the law requires for this job besides learning, if anything. */
  requirement?: string;
  have: string[];
  learn: { skill: string; why: string; week: number }[];
  weeks: Week[];
  capstone: { title: string; brief: string; proves: string[]; resources: Resource[] };
};

export const JOBS = [
  "data analyst",
  "data scientist",
  "software engineer",
  "machine learning engineer",
  "web developer",
  "backend developer",
  "full-stack developer",
  "mobile app developer",
  "devops engineer",
  "cloud architect",
  "cybersecurity analyst",
  "product manager",
];

// One entry per agent, in the order they run in app/server.py
export const STEPS = [
  { doing: "Checking the job", finished: "Job checked" },
  { doing: "Reading your resume", finished: "Resume read" },
  { doing: "Finding your skill gaps", finished: "Skill gaps found" },
  { doing: "Choosing courses", finished: "Courses chosen" },
  { doing: "Planning your weeks", finished: "Weeks planned" },
  { doing: "Writing your plan", finished: "Plan written" },
];

/** Such as "Weeks 1–3 are beginner, 4–9 intermediate and 10–12 advanced." */
export function describeLevels(weeks: Week[]) {
  const stages: { level: Level; from: number; to: number }[] = [];
  weeks.forEach(({ level }, i) => {
    const last = stages.at(-1);
    if (last?.level === level) last.to = i + 1;
    else stages.push({ level, from: i + 1, to: i + 1 });
  });
  const first = stages[0]!;
  const several = first.to > first.from;
  const parts = stages.map(({ level, from, to }, i) => {
    const verb = i ? "" : several ? "are " : "is ";
    return `${from === to ? from : `${from}–${to}`} ${verb}${level}`;
  });
  return `${several ? "Weeks" : "Week"} ${new Intl.ListFormat("en-GB").format(parts)}.`;
}

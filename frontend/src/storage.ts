import type { Plan } from "./plan";

export type SavedPlan = {
  id: string;
  /** Stands for the resume and job it was made from, if known. */
  key: string;
  /** Name of the resume file, or empty without one. */
  source: string;
  /** When it was made, in milliseconds. */
  made: number;
  plan: Plan;
  /** Finished tasks as `week-task` index pairs. */
  done: Set<string>;
  /** The open week. */
  week: number;
};

// Plans are kept in this browser only. Raise the number when their shape changes.
const KEY = "careerpilot.plans.1";
// Held a single plan
const OLD_KEY = "careerpilot.plan.2";

/** All plans, the last used first. */
export function loadPlans(): SavedPlan[] {
  try {
    const text = localStorage.getItem(KEY);
    const items: unknown = text ? JSON.parse(text) : [JSON.parse(localStorage.getItem(OLD_KEY) ?? "null")];
    return Array.isArray(items) ? items.flatMap((item) => read(item) ?? []) : [];
  } catch {
    return [];
  }
}

/** Add a plan or update it. Returns false if the browser can't store it. */
export function savePlan(saved: SavedPlan): boolean {
  return write([saved, ...loadPlans().filter(({ id }) => id !== saved.id)]);
}

export function removePlan(id: string) {
  write(loadPlans().filter((saved) => saved.id !== id));
}

/** The last used plan for this resume and job. */
export function findPlan(key: string): SavedPlan | undefined {
  return key ? loadPlans().find((saved) => saved.key === key) : undefined;
}

/** A fingerprint of the resume and job. The resume can't be read back from it. */
export async function planKey(resume: File | undefined, job: string): Promise<string> {
  try {
    const name = job.trim().replace(/\s+/g, " ").toLowerCase();
    if (!resume) return `beginner ${name}`;
    const hash = await crypto.subtle.digest("SHA-256", await resume.arrayBuffer());
    return `${Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("")} ${name}`;
  } catch {
    // The file was moved, or the page isn't on a secure address
    return "";
  }
}

function write(plans: SavedPlan[]): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify(plans.map((saved) => ({ ...saved, done: [...saved.done] }))));
    localStorage.removeItem(OLD_KEY);
    return true;
  } catch {
    // Storage is blocked or full: the plan still works until the page is closed
    return false;
  }
}

function read(item: Omit<SavedPlan, "done"> & { done: string[] }): SavedPlan | undefined {
  try {
    const { id = "first", key = "", source = "", made = 0, plan, done, week } = item;
    if (!isPlan(plan)) return undefined;
    return { id, key, source, made, plan, done: new Set(done), week: plan.weeks[week] ? week : 0 };
  } catch {
    return undefined;
  }
}

function isPlan(plan: Plan): boolean {
  return (
    typeof plan.job === "string" &&
    Array.isArray(plan.have) &&
    Array.isArray(plan.learn) &&
    Array.isArray(plan.capstone.proves) &&
    Array.isArray(plan.capstone.resources) &&
    plan.weeks.length > 1 &&
    plan.weeks.every(({ tasks, resources }) => Array.isArray(tasks) && Array.isArray(resources))
  );
}

import type { Plan } from "./plan";

type Message = { step?: number; plan?: Plan; error?: string };

const UNREACHABLE = "CareerPilot couldn't be reached. Check your connection and try again.";

/** Ask the agents for a plan, for a complete beginner if there is no resume. Throws an Error whose message can be shown to the user. */
export async function createPlan(resume: File | undefined, job: string, onStep: (step: number) => void, signal: AbortSignal): Promise<Plan> {
  const body = new FormData();
  body.append("job", job);
  if (resume) body.append("resume", resume);
  else body.append("beginner", "true");

  let response: Response;
  try {
    response = await fetch("/api/plans", { method: "POST", body, signal });
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!response.ok || !response.body) {
    const problem = await response.json().catch(() => null);
    throw new Error(typeof problem?.detail === "string" ? problem.detail : UNREACHABLE);
  }

  // One JSON message per line: a step each time an agent starts, then the plan
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read().catch(() => ({ done: true, value: undefined }));
    if (done) throw new Error("The connection was lost before your plan was ready. Try again.");
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop()!;
    for (const line of lines) {
      const message: Message = JSON.parse(line);
      if (message.error) throw new Error(message.error);
      if (message.plan) return message.plan;
      if (message.step !== undefined) onStep(message.step);
    }
  }
}

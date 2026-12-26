import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { type SavedPlan, findPlan, loadPlans, planKey, removePlan, savePlan } from "./storage.ts";

const plan = {
  job: "data analyst",
  have: ["Python"],
  learn: [{ skill: "SQL", why: "Used daily.", week: 1 }],
  weeks: [1, 2].map((n) => ({
    title: `Title ${n}`,
    goal: "Goal",
    level: "beginner" as const,
    tasks: [{ text: "One", link: null }, { text: "Two", link: null }],
    resources: [{ name: "SQL", by: "Kaggle", url: "https://example.com", use: "Part 1" }],
  })),
  capstone: { title: "Project", brief: "Brief", proves: ["SQL"], resources: [] },
};

const saved = (id: string, changes: Partial<SavedPlan> = {}): SavedPlan => ({
  id,
  key: "key",
  source: "cv.pdf",
  made: 1,
  plan,
  done: new Set(),
  week: 0,
  ...changes,
});
const ids = () => loadPlans().map(({ id }) => id);
const resume = (text: string, name = "cv.pdf") => new File([text], name);

let items: Map<string, string>;

beforeEach(() => {
  items = new Map();
  globalThis.localStorage = {
    getItem: (key: string) => items.get(key) ?? null,
    setItem: (key: string, value: string) => void items.set(key, value),
    removeItem: (key: string) => void items.delete(key),
  } as Storage;
});

test("a saved plan comes back with its ticks and open week", () => {
  const mine = saved("a", { done: new Set(["0-1", "1-0"]), week: 1 });
  savePlan(mine);
  assert.deepEqual(loadPlans(), [mine]);
});

test("a new plan is kept next to the others, and the last used comes first", () => {
  savePlan(saved("a"));
  savePlan(saved("b"));
  assert.deepEqual(ids(), ["b", "a"]);
  savePlan(saved("a", { week: 1 }));
  assert.deepEqual(ids(), ["a", "b"]);
  assert.equal(loadPlans()[0]?.week, 1);
});

test("only the removed plan goes away", () => {
  savePlan(saved("a"));
  savePlan(saved("b"));
  removePlan("b");
  assert.deepEqual(ids(), ["a"]);
});

test("the same resume and job lead to the same plan", async () => {
  const key = await planKey(resume("Knows SQL"), "Data analyst");
  savePlan(saved("a", { key }));
  assert.equal(findPlan(await planKey(resume("Knows SQL", "copy.pdf"), "  data  ANALYST "))?.id, "a");
  assert.equal(findPlan(await planKey(resume("Knows Python"), "data analyst")), undefined);
  assert.equal(findPlan(await planKey(resume("Knows SQL"), "nurse")), undefined);
  assert.equal(findPlan(await planKey(undefined, "data analyst")), undefined);
});

test("the resume itself is not stored", async () => {
  savePlan(saved("a", { key: await planKey(resume("Secret address"), "nurse") }));
  assert.ok(![...items.values()].join().includes("Secret"));
});

test("a resume that can't be compared never matches a plan", async () => {
  const broken = { arrayBuffer: () => Promise.reject(new Error("moved")) } as unknown as File;
  const key = await planKey(broken, "nurse");
  savePlan(saved("a", { key }));
  assert.equal(findPlan(key), undefined);
});

test("the plan from before there were several is kept", () => {
  items.set("careerpilot.plan.2", JSON.stringify({ plan, done: ["0-1"], week: 1 }));
  assert.equal(loadPlans().length, 1);
  assert.deepEqual(loadPlans()[0]?.done, new Set(["0-1"]));
  savePlan(saved("b"));
  assert.equal(loadPlans().length, 2);
  // Once removed, it doesn't come back
  for (const id of ids()) removePlan(id);
  assert.deepEqual(loadPlans(), []);
});

test("damaged data is skipped, and the other plans still open", () => {
  savePlan(saved("a"));
  const [key, value] = [...items][0]!;
  const good = JSON.parse(value)[0];
  const bad = (changes: object) => ({ ...good, id: "bad", plan: { ...plan, ...changes } });
  items.set(key, JSON.stringify([null, {}, bad({ weeks: [] }), bad({ weeks: [{}] }), bad({ learn: undefined }), bad({ capstone: null }), good]));
  assert.deepEqual(ids(), ["a"]);
  for (const text of ["{oops", "null", "{}"]) {
    items.set(key, text);
    assert.deepEqual(loadPlans(), [], text);
  }
});

test("an open week that doesn't exist falls back to the first", () => {
  savePlan(saved("a", { week: 7 }));
  assert.equal(loadPlans()[0]?.week, 0);
});

test("the page still works when the browser blocks storage", () => {
  const blocked = () => {
    throw new Error("blocked");
  };
  globalThis.localStorage = { getItem: blocked, setItem: blocked, removeItem: blocked } as unknown as Storage;
  assert.equal(savePlan(saved("a")), false);
  removePlan("a");
  assert.deepEqual(loadPlans(), []);
});

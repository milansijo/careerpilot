import assert from "node:assert/strict";
import { test } from "node:test";
import { type Level, type Week, describeLevels } from "./plan.ts";

const weeks = (...levels: Level[]) => levels.map((level) => ({ level })) as Week[];

test("describes which weeks belong to which level", () => {
  assert.equal(
    describeLevels(weeks("beginner", "beginner", "intermediate", "advanced", "advanced")),
    "Weeks 1–2 are beginner, 3 intermediate and 4–5 advanced.",
  );
});

test("describes a plan that skips the beginner level", () => {
  assert.equal(describeLevels(weeks("intermediate", "advanced")), "Week 1 is intermediate and 2 advanced.");
});

import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { runInNewContext } from "node:vm";

// Test the calculations in the shipped page without any DOM or network.
const source = readFileSync("dashboard.html", "utf8");
const functionBody = (name, next) =>
  source.slice(
    source.indexOf("function " + name + "("),
    source.indexOf("function " + next + "("),
  );
const { dots, simulate } = runInNewContext(
  functionBody("dots", "chart") +
    functionBody("simulate", "update") +
    ";({dots,simulate})",
);

test("DOTS fixtures and weight bounds", () => {
  assert.equal(dots("M", 98, 700).toFixed(2), "434.70");
  assert.equal(dots("F", 65, 340).toFixed(1), "358.9");
  assert.equal(dots("F", 155, 500), dots("F", 150, 500));
  assert.equal(dots("M", 33, 200), dots("M", 40, 200));
});

test("strict wins and deterministic draws", () => {
  assert.equal(simulate(0, 4), 0);
  assert.equal(simulate(1, 119), 10000);
  assert.equal(simulate(0.9, 9), simulate(0.9, 9));
});

test("Monte Carlo agrees with independent field probability", () => {
  for (const [p, n] of [
    [0.9, 9],
    [0.98, 44],
    [0.99, 119],
    [0.5, 4],
  ]) {
    assert.ok(Math.abs(simulate(p, n) / 10000 - p ** n) < 0.02);
  }
});

const meetSource = source.slice(
  source.indexOf("function fieldOdds("),
  source.indexOf("const archive = report.meets"),
);
const { fieldOdds, nextTotal } = runInNewContext(
  meetSource + ";({fieldOdds,nextTotal})",
);
const fixture = {
  rows: [
    [52, 4, 1, 6, [0, 1, 45000, 1, 50000, 2], [-1, 2, 45000, 1, 50000, 1]],
  ],
};
test("ties lose and fields with no rival count as wins", () => {
  const r = fieldOdds(fixture, 52, 4, 50000);
  assert.equal(r.odds, 0.5);
  assert.equal(r.target(0.25), 0);
  assert.equal(r.target(0.5), 45001);
  assert.equal(r.target(0.99), 50001);
  assert.equal(r.rivals, 1.5);
  assert.equal(r.solo, 0.25);
});
test("minimum award field caps even an unbeatable performance", () => {
  const r = fieldOdds(fixture, 52, 5, 55000);
  assert.equal(r.qualified, 0.5);
  assert.equal(r.odds, 0.5);
  assert.equal(r.target(0.75), null);
  assert.equal(r.expected, 550);
});
test("reverse targets clear ties and use 2.5 kg steps", () => {
  assert.equal(nextTotal(70001, 1), "702.5 kg");
  assert.equal(nextTotal(70000, 1), "700.0 kg");
  assert.equal(nextTotal(0, 1), "Any valid total");
});
test("default meet odds reproduce the published example", () => {
  const m = JSON.parse(readFileSync("meets.json", "utf8"));
  const d = m.division["USPA T|M|Raw|Open"],
    g = m.classes["USPA T|M|Raw|Open|100"];
  assert.equal((100 * fieldOdds(d, 60, 4, 45954).odds).toFixed(1), "42.1");
  assert.equal((100 * fieldOdds(g, 60, 4, 74000).odds).toFixed(1), "80.0");
});

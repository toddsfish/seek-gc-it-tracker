"use strict";
// Unit tests for lib.js (pure page logic). Run: node --test tests/
const { test } = require("node:test");
const assert = require("node:assert/strict");
const lib = require("../lib.js");

const job = (id, extra = {}) => ({ job_id: id, job_title: "Cloud Engineer", business_name: "Acme",
  area: "Southport", work_type: "Full time", keywords: ["cloud", "engineer"], ...extra });

test("exposes TrackerLib on globalThis for the browser", () => {
  assert.equal(globalThis.TrackerLib, lib);
});

test("esc escapes HTML and blanks null", () => {
  assert.equal(lib.esc("<b>&</b>"), "&lt;b&gt;&amp;&lt;/b&gt;");
  assert.equal(lib.esc(null), "");
  assert.equal(lib.esc(undefined), "");
  assert.equal(lib.esc(42), "42");
});

test("fdate formats ISO, blanks empty and invalid", () => {
  assert.equal(lib.fdate("2026-12-01T10:00:00Z"), "2026-12-01");
  assert.equal(lib.fdate(""), "");
  assert.equal(lib.fdate("not a date"), "");
});

test("prevDate picks newest date strictly before current", () => {
  assert.equal(lib.prevDate(["2026-12-01", "2026-12-04", "2026-12-03"], "2026-12-04"), "2026-12-03");
  assert.equal(lib.prevDate(["2026-12-04"], "2026-12-04"), null);
  assert.equal(lib.prevDate(undefined, "2026-12-04"), null);
});

test("idSet stringifies ids and tolerates missing jobs", () => {
  assert.deepEqual([...lib.idSet([{ job_id: 1 }, { job_id: "2" }])], ["1", "2"]);
  assert.equal(lib.idSet(undefined).size, 0);
});

test("isNew needs a previous snapshot", () => {
  const prev = new Set(["1"]);
  assert.equal(lib.isNew({ job_id: 1 }, prev), false);
  assert.equal(lib.isNew({ job_id: 2 }, prev), true);
  assert.equal(lib.isNew({ job_id: 2 }, null), false);
});

test("filterJobs with no filters returns all", () => {
  const jobs = [job(1), job(2)];
  assert.deepEqual(lib.filterJobs(jobs), jobs);
});

test("filterJobs newOnly applies only with prevIds", () => {
  const jobs = [job(1), job(2)];
  assert.deepEqual(lib.filterJobs(jobs, { newOnly: true, prevIds: new Set(["1"]) }).map(j => j.job_id), [2]);
  assert.equal(lib.filterJobs(jobs, { newOnly: true, prevIds: null }).length, 2);
});

test("filterJobs by keyword, tolerating missing keywords", () => {
  const jobs = [job(1), job(2, { keywords: ["devops"] }), job(3, { keywords: undefined })];
  assert.deepEqual(lib.filterJobs(jobs, { kw: "devops" }).map(j => j.job_id), [2]);
});

test("filterJobs by work type", () => {
  const jobs = [job(1), job(2, { work_type: "Contract" })];
  assert.deepEqual(lib.filterJobs(jobs, { workType: "Contract" }).map(j => j.job_id), [2]);
});

test("filterJobs term searches title, employer, area, suburb, keywords", () => {
  const jobs = [
    job(1),
    job(2, { business_name: "Initech" }),
    job(3, { suburb: "Robina" }),
    job(4, { keywords: undefined, job_title: "Analyst" }),
  ];
  assert.deepEqual(lib.filterJobs(jobs, { term: "initech" }).map(j => j.job_id), [2]);
  assert.deepEqual(lib.filterJobs(jobs, { term: "robina" }).map(j => j.job_id), [3]);
  assert.deepEqual(lib.filterJobs(jobs, { term: "analyst" }).map(j => j.job_id), [4]);
  assert.deepEqual(lib.filterJobs(jobs, { term: "zzz" }), []);
});

test("sortJobs sorts in place both directions, missing values as blank", () => {
  const rows = [{ k: "b" }, { k: "a" }, {}, { k: "b" }];
  assert.deepEqual(lib.sortJobs(rows, "k", 1).map(r => r.k), [undefined, "a", "b", "b"]);
  assert.deepEqual(lib.sortJobs(rows, "k", -1).map(r => r.k), ["b", "b", "a", undefined]);
});

test("summary counts distinct employers and pay labels", () => {
  const jobs = [job(1, { pay_range: "$100k" }), job(2), job(3, { business_name: "" })];
  assert.deepEqual(lib.summary(jobs), { employers: 1, withPay: 1 });
});

test("workTypes is sorted, unique, non-empty", () => {
  const jobs = [job(1, { work_type: "Part time" }), job(2), job(3, { work_type: "" }), job(4)];
  assert.deepEqual(lib.workTypes(jobs), ["Full time", "Part time"]);
});

// --- chartGeometry -----------------------------------------------------------
const SIZE = { width: 448, height: 134 };   // inner area 400 x 100 after CHART_PAD
const hist = (...pairs) => pairs.map(([date, total_jobs]) => ({ date, total_jobs }));

test("chartGeometry needs at least 2 valid points", () => {
  assert.equal(lib.chartGeometry(undefined, SIZE), null);
  assert.equal(lib.chartGeometry(hist(["2026-12-01", 5]), SIZE), null);
  assert.equal(lib.chartGeometry([null, { date: 1, total_jobs: 2 }, { date: "2026-12-02", total_jobs: "x" }], SIZE), null);
});

test("chartGeometry maps time to x (gaps kept) and count to y", () => {
  // Unsorted input; 2026-12-02 missing → 12-03 sits at 2/3 of the width.
  const g = lib.chartGeometry(hist(["2026-12-04", 40], ["2026-12-01", 20], ["2026-12-03", 0]), SIZE);
  assert.deepEqual(g.points.map(p => [p.date, p.x, p.y, p.total]), [
    ["2026-12-01", 36, 60, 20],
    ["2026-12-03", 302.7, 110, 0],
    ["2026-12-04", 436, 10, 40],
  ]);
  assert.equal(g.path, "M36,60L302.7,110L436,10");
  assert.deepEqual(g.yTicks.map(t => t.label), ["0", "10", "20", "30", "40"]);
  assert.deepEqual(g.yTicks.map(t => t.y), [110, 85, 60, 35, 10]);
  assert.deepEqual(g.xLabels.map(l => l.label), ["2026-12-01", "2026-12-03", "2026-12-04"]);
  assert.deepEqual(g.xLabels.map(l => l.anchor), ["start", "middle", "end"]);
});

test("chartGeometry rounds y max up and survives all-zero data", () => {
  assert.equal(lib.chartGeometry(hist(["2026-12-01", 79], ["2026-12-02", 1]), SIZE).yTicks.at(-1).label, "80");
  assert.equal(lib.chartGeometry(hist(["2026-12-01", 0], ["2026-12-02", 0]), SIZE).yTicks.at(-1).label, "10");
});

test("chartGeometry same-date points do not divide by zero", () => {
  const g = lib.chartGeometry(hist(["2026-12-01", 5], ["2026-12-01", 6]), SIZE);
  assert.deepEqual(g.points.map(p => p.x), [36, 36]);
});

test("chartGeometry plots another field via key", () => {
  const h = [{ date: "2026-12-01", avg_new: 2 }, { date: "2026-12-02", avg_new: 4, total_jobs: 99 }];
  const g = lib.chartGeometry(h, SIZE, "avg_new");
  assert.deepEqual(g.points.map(p => p.total), [2, 4]);
  assert.equal(g.yTicks.at(-1).label, "10");
});

test("rollingMean is a trailing mean over up to window values", () => {
  assert.deepEqual(lib.rollingMean([2, 4, 6], 2), [2, 3, 5]);
  assert.deepEqual(lib.rollingMean([1, 2], 7), [1, 1.5]);
  assert.deepEqual(lib.rollingMean([1, 1, 2], 3), [1, 1, 1.3]);
  assert.deepEqual(lib.rollingMean([], 7), []);
});

test("newAdsSeries skips days without a count and smooths the rest", () => {
  const h = [
    { date: "2026-07-11", new_jobs: null },
    { date: "2026-07-12", total_jobs: 0 },
    { date: "2026-07-13", new_jobs: 4 },
    { date: "2026-07-14", new_jobs: 2 },
    null,
  ];
  assert.deepEqual(lib.newAdsSeries(h, 7), [
    { date: "2026-07-13", new_jobs: 4, avg_new: 4 },
    { date: "2026-07-14", new_jobs: 2, avg_new: 3 },
  ]);
  assert.deepEqual(lib.newAdsSeries(undefined), []);
});

test("newAdsSeries defaults to a 7-day window", () => {
  const h = Array.from({ length: 8 }, (_, i) => ({ date: `2026-12-0${i + 1}`, new_jobs: i === 0 ? 70 : 0 }));
  assert.equal(lib.newAdsSeries(h).at(-1).avg_new, 0);   // day 1 has left the window
});

// --- dropZeroAnomalies -------------------------------------------------------
const totals = h => h.map(p => p.total_jobs);
const days = (...vals) => vals.map((v, i) => ({ date: `2026-07-${String(10 + i)}`, total_jobs: v }));

test("dropZeroAnomalies removes an isolated zero between non-zero days", () => {
  assert.deepEqual(totals(lib.dropZeroAnomalies(days(62, 0, 60))), [62, 60]);
});

test("dropZeroAnomalies removes isolated zeros at either edge", () => {
  assert.deepEqual(totals(lib.dropZeroAnomalies(days(0, 50, 51, 0))), [50, 51]);
  assert.deepEqual(lib.dropZeroAnomalies(days(0)), []);
});

test("dropZeroAnomalies keeps runs of consecutive zeros", () => {
  assert.deepEqual(totals(lib.dropZeroAnomalies(days(5, 0, 0, 4))), [5, 0, 0, 4]);
  assert.deepEqual(totals(lib.dropZeroAnomalies(days(0, 0))), [0, 0]);
});

test("dropZeroAnomalies sorts by date and skips invalid entries", () => {
  const h = [{ date: "2026-07-12", total_jobs: 60 }, null, { date: "2026-07-10", total_jobs: 62 },
    { date: "2026-07-11", total_jobs: 0 }, { date: "2026-07-13", total_jobs: "x" }];
  assert.deepEqual(lib.dropZeroAnomalies(h).map(p => p.date), ["2026-07-10", "2026-07-12"]);
  assert.deepEqual(lib.dropZeroAnomalies(undefined), []);
});

test("chartGeometry spreads x labels across long histories", () => {
  const days = Array.from({ length: 158 }, (_, i) => [new Date(Date.UTC(2026, 6, 1 + i)).toISOString().slice(0, 10), 50]);
  const labels = lib.chartGeometry(hist(...days), SIZE).xLabels.map(l => l.label);
  assert.equal(labels.length, 6);
  assert.equal(labels[0], "2026-07-01");
  assert.equal(labels.at(-1), "2026-12-05");
});

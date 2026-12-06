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

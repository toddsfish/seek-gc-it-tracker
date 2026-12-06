"use strict";
// Pure page logic: no DOM, no fetch, so node:test can cover it.
// Browser: classic <script> (CSP script-src 'self') → globalThis.TrackerLib.
// Node tests: require("../lib.js").
(function (root) {
  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };

  // HTML-escape text for innerHTML templates. null/undefined → "".
  const esc = s => (s == null ? "" : String(s)).replace(/[&<>]/g, c => ESCAPES[c]);

  // ISO timestamp → "YYYY-MM-DD"; blank or unparseable → "".
  const fdate = s => {
    if (!s) { return ""; }
    const d = new Date(s);
    return isNaN(d) ? "" : d.toISOString().slice(0, 10);
  };

  // Newest snapshot date strictly before `current`, or null.
  // e.g. prevDate(["2026-12-01","2026-12-03"], "2026-12-03") → "2026-12-01"
  const prevDate = (dates, current) => {
    const earlier = (dates || []).filter(d => d < current).sort().reverse();
    return earlier.length ? earlier[0] : null;
  };

  const idSet = jobs => new Set((jobs || []).map(j => String(j.job_id)));

  // A job is new when a previous snapshot exists and lacks its id.
  const isNew = (job, prevIds) => !!(prevIds && !prevIds.has(String(job.job_id)));

  // Table filters. `newOnly` applies only when a previous snapshot exists.
  const filterJobs = (jobs, { term = "", kw = "", workType = "", newOnly = false, prevIds = null } = {}) => {
    const onlyNew = newOnly && !!prevIds;
    return jobs.filter(j => {
      if (onlyNew && !isNew(j, prevIds)) { return false; }
      if (kw && !(j.keywords || []).includes(kw)) { return false; }
      if (workType && j.work_type !== workType) { return false; }
      if (!term) { return true; }

      const hay = (j.job_title + " " + j.business_name + " " + j.area + " " + (j.suburb || "") + " " +
        (j.keywords || []).join(" ")).toLowerCase();
      return hay.includes(term);
    });
  };

  // In-place sort by field; dir 1 = ascending, -1 = descending. Missing values sort as "".
  const sortJobs = (rows, key, dir) => rows.sort((a, b) => {
    const x = a[key] || "";
    const y = b[key] || "";
    return x < y ? -dir : x > y ? dir : 0;
  });

  // Header card counts.
  const summary = jobs => ({
    employers: new Set(jobs.map(j => j.business_name).filter(Boolean)).size,
    withPay: jobs.filter(j => j.pay_range).length,
  });

  const workTypes = jobs => [...new Set(jobs.map(j => j.work_type).filter(Boolean))].sort();

  const lib = { esc, fdate, prevDate, idSet, isNew, filterJobs, sortJobs, summary, workTypes };
  root.TrackerLib = lib;
  if (typeof module === "object") { module.exports = lib; }
})(globalThis);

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

  // --- History chart geometry (data → SVG coordinates; rendering stays in app.js) ---
  const CHART_PAD = { top: 10, right: 12, bottom: 24, left: 36 };
  const Y_TICKS = 4;
  const X_LABELS = 6;
  const Y_STEP = 10;
  const DAY_SUFFIX = "T00:00:00Z";

  const round1 = v => Math.round(v * 10) / 10;

  // Round the y-axis top up to a multiple of Y_STEP, e.g. 79 → 80, 0 → 10.
  const niceMax = n => (n <= 0 ? Y_STEP : Math.ceil(n / Y_STEP) * Y_STEP);

  // Evenly spaced indexes including first and last, e.g. (158, 6) → [0, 31, 63, 94, 126, 157].
  const spreadIndexes = (len, count) => {
    const n = Math.min(count, len);
    const idx = [];
    for (let k = 0; k < n; k++) { idx.push(Math.round(k * (len - 1) / (n - 1))); }
    return idx;
  };

  // history: [{date: "YYYY-MM-DD", [key]: N}]; key defaults to total_jobs. x is
  // proportional to time, so missing days show as gaps. Returns null when fewer
  // than 2 valid points.
  const chartGeometry = (history, { width, height }, key = "total_jobs") => {
    const pts = (history || [])
      .filter(h => h && typeof h.date === "string" && Number.isFinite(h[key]))
      .map(h => ({ date: h.date, total_jobs: h[key] }))
      .sort((a, b) => (a.date < b.date ? -1 : 1));
    if (pts.length < 2) { return null; }

    const pad = CHART_PAD;
    const innerW = width - pad.left - pad.right;
    const innerH = height - pad.top - pad.bottom;
    const yMax = niceMax(Math.max(...pts.map(p => p.total_jobs)));
    const times = pts.map(p => Date.parse(p.date + DAY_SUFFIX));
    const span = (times[times.length - 1] - times[0]) || 1;   // same-date points: avoid divide by 0
    const yOf = v => round1(pad.top + innerH - (v / yMax) * innerH);

    const points = pts.map((p, i) => ({
      x: round1(pad.left + ((times[i] - times[0]) / span) * innerW),
      y: yOf(p.total_jobs),
      date: p.date,
      total: p.total_jobs,
    }));
    const path = points.map((p, i) => `${i ? "L" : "M"}${p.x},${p.y}`).join("");

    const yTicks = [];
    for (let k = 0; k <= Y_TICKS; k++) {
      const value = (yMax * k) / Y_TICKS;
      yTicks.push({ y: yOf(value), label: String(value) });
    }
    // Edge labels anchor inward so they are not clipped by the SVG viewBox.
    const last = points.length - 1;
    const anchorOf = i => (i === 0 ? "start" : i === last ? "end" : "middle");
    const xLabels = spreadIndexes(points.length, X_LABELS)
      .map(i => ({ x: points[i].x, label: points[i].date, anchor: anchorOf(i) }));

    return { width, height, pad, points, path, yTicks, xLabels };
  };

  // Drop isolated 0-job days (failed scrapes, e.g. 2026-07-12): a 0 whose every
  // neighbour is non-zero. Runs of 2+ zeros are kept as a possible real reading.
  // e.g. totals [62, 0, 60] → [62, 60]; [5, 0, 0, 4] unchanged. Display only.
  const dropZeroAnomalies = history => {
    const pts = (history || [])
      .filter(h => h && Number.isFinite(h.total_jobs))
      .sort((a, b) => (a.date < b.date ? -1 : 1));
    return pts.filter((h, i) => {
      if (h.total_jobs !== 0) { return true; }
      const neighbours = [pts[i - 1], pts[i + 1]].filter(Boolean);
      return neighbours.some(n => n.total_jobs === 0);
    });
  };

  // --- New ads per day: daily counts smoothed by a trailing rolling mean ---
  const NEW_ADS_WINDOW = 7;

  // Trailing mean over up to `window` values, e.g. ([2, 4, 6], 2) → [2, 3, 5].
  const rollingMean = (values, window) => values.map((_, i) => {
    const slice = values.slice(Math.max(0, i - window + 1), i + 1);
    return round1(slice.reduce((a, b) => a + b, 0) / slice.length);
  });

  // Manifest history → [{date, new_jobs, avg_new}], skipping days without a count
  // (first snapshot, failed scrapes, manifests written before new_jobs existed).
  const newAdsSeries = (history, window = NEW_ADS_WINDOW) => {
    const days = (history || []).filter(h => h && Number.isFinite(h.new_jobs));
    const avg = rollingMean(days.map(h => h.new_jobs), window);
    return days.map((h, i) => ({ date: h.date, new_jobs: h.new_jobs, avg_new: avg[i] }));
  };

  const lib = { esc, fdate, prevDate, idSet, isNew, filterJobs, sortJobs, summary, workTypes, chartGeometry,
    rollingMean, newAdsSeries, dropZeroAnomalies };
  root.TrackerLib = lib;
  if (typeof module === "object") { module.exports = lib; }
})(globalThis);

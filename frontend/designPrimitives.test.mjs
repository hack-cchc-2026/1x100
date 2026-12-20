import test from "node:test";
import assert from "node:assert/strict";
import {
  buildSessionTracker,
  buildSlaCategorySegments,
  buildSpecialtyBarRows,
  buildUnitTracker,
} from "./src/lib/analyticsLayout.ts";

test("buildSessionTracker maps control states to tones and highlights active step", () => {
  const items = buildSessionTracker(
    [
      { instance_id: "c1", title: "Cerámicas", control_state: "CONFORMANT" },
      { instance_id: "c2", title: "Silicona", control_state: "OBSERVED" },
      { instance_id: "c3", title: "Desagüe", control_state: "INCOMPLETE" },
      { instance_id: "c4", title: "Tablero", control_state: "PENDING" },
    ],
    "c3"
  );
  assert.deepEqual(
    items.map((i) => [i.id, i.tone, Boolean(i.active)]),
    [
      ["c1", "ok", false],
      ["c2", "danger", false],
      ["c3", "warn", true],
      ["c4", "neutral", false],
    ]
  );
});

test("buildUnitTracker reflects blocked, awaiting and ready units accurately", () => {
  const units = buildUnitTracker([
    {
      unit_id: "DEPTO-302",
      handover_status: "BLOCKED_FOR_HANDOVER",
      open_observations: 2,
      open_critical: 1,
      awaiting_validation: 0,
      overdue_sla: 0,
      completeness_pct: 60,
      completeness_label: "60%",
      compliance_pct: 80,
      compliance_label: "80%",
      latest_session_id: null,
      latest_session_status: null,
      latest_inspector_id: null,
      latest_updated_at: null,
      latest_report_id: null,
      latest_report_version: null,
      latest_report_state: null,
      blocking_summaries: [],
      origin: "FIELD_INSPECTION",
    },
    {
      unit_id: "DEPTO-303",
      handover_status: "READY_FOR_HANDOVER",
      open_observations: 1,
      open_critical: 0,
      awaiting_validation: 1,
      overdue_sla: 0,
      completeness_pct: 100,
      completeness_label: "100%",
      compliance_pct: 90,
      compliance_label: "90%",
      latest_session_id: null,
      latest_session_status: null,
      latest_inspector_id: null,
      latest_updated_at: null,
      latest_report_id: null,
      latest_report_version: null,
      latest_report_state: null,
      blocking_summaries: [],
      origin: "FIELD_INSPECTION",
    },
    {
      unit_id: "DEPTO-304",
      handover_status: "READY_FOR_HANDOVER",
      open_observations: 0,
      open_critical: 0,
      awaiting_validation: 0,
      overdue_sla: 0,
      completeness_pct: 100,
      completeness_label: "100%",
      compliance_pct: 100,
      compliance_label: "100%",
      latest_session_id: null,
      latest_session_status: null,
      latest_inspector_id: null,
      latest_updated_at: null,
      latest_report_id: null,
      latest_report_version: null,
      latest_report_state: null,
      blocking_summaries: [],
      origin: "FIELD_INSPECTION",
    },
  ]);
  assert.deepEqual(
    units.map((u) => [u.id, u.tone]),
    [
      ["DEPTO-302", "danger"],
      ["DEPTO-303", "warn"],
      ["DEPTO-304", "ok"],
    ]
  );
});

test("buildSlaCategorySegments computes cumulative percentage positions", () => {
  assert.deepEqual(
    buildSlaCategorySegments({ on_track: 0, due_soon: 0, overdue: 0, no_sla: 0 }),
    []
  );
  const segs = buildSlaCategorySegments({
    on_track: 2,
    due_soon: 1,
    overdue: 1,
    no_sla: 0,
  });
  assert.equal(segs.length, 3);
  assert.equal(segs[0].startPct, 0);
  assert.equal(segs[0].endPct, 50);
  assert.equal(segs[1].startPct, 50);
  assert.equal(segs[1].endPct, 75);
  assert.equal(segs[2].startPct, 75);
  assert.equal(segs[2].endPct, 100);
});

test("buildSpecialtyBarRows sorts descending by open count and scales bars", () => {
  const rows = buildSpecialtyBarRows(
    [
      { specialty: "ELECTRICIDAD", open_count: 0, critical_count: 0, awaiting_validation_count: 0, overdue_count: 0, closed_count: 0 },
      { specialty: "GASFITERIA_SELLOS", open_count: 1, critical_count: 0, awaiting_validation_count: 0, overdue_count: 0, closed_count: 1 },
      { specialty: "REVESTIMIENTOS", open_count: 3, critical_count: 2, awaiting_validation_count: 0, overdue_count: 1, closed_count: 1 },
    ],
    (s) => s
  );
  assert.equal(rows.length, 2);
  assert.equal(rows[0].key, "REVESTIMIENTOS");
  assert.equal(rows[0].pctOfMax, 100);
  assert.equal(rows[1].key, "GASFITERIA_SELLOS");
  assert.equal(rows[1].pctOfMax, 50);
});

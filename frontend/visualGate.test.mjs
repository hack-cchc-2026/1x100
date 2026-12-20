import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  photoReviewMode,
  formatVisualRejectionAlert,
  hitlCloseBlockers,
  parseVisualAlignmentResponse,
  staleControlReviewOpIds,
} from "./src/lib/visualGate.ts";
import { analyzeGrayscaleQuality, computeBlobSha256 } from "./src/lib/photoCheck.ts";

test("parseVisualAlignmentResponse parses 422 payload and builds Spanish rejection alert", () => {
  const payload = {
    aligned: false,
    confidence: 0.15,
    detected_subject: "Taza de café sobre escritorio",
    rejection_reason:
      "La foto no corresponde a cordón de silicona en la unión de tina o vanitorio con muro. Detectado: Taza de café sobre escritorio. Toma nuevamente la foto guiándote por la referencia.",
    retry_guidance: "Acércate al encuentro entre tina y muro enfocando el cordón.",
    expected_subject: "cordón de silicona en la unión de tina o vanitorio con muro",
    guide_id: "silicona",
    verdict: "WRONG_OBJECT",
    visual_validation_status: "rejected_evidence",
  };
  const parsed = parseVisualAlignmentResponse(422, payload, "Sello silicona tina");
  assert.ok(parsed);
  assert.equal(parsed.aligned, false);
  assert.equal(parsed.verdict, "WRONG_OBJECT");
  assert.equal(parsed.guide_id, "silicona");
  assert.equal(parsed.visual_validation_status, "rejected_evidence");

  const alert = formatVisualRejectionAlert(parsed, "Sello silicona tina");
  assert.ok(alert.includes("La foto no corresponde"));
  assert.ok(alert.includes("Taza de café"));
  assert.ok(alert.includes("referencia"));
});

test("hitlCloseBlockers prevents HITL closure when after photo or visual validation is invalid", () => {
  const baseObs = {
    observation_id: "obs_1",
    unit_id: "DEPTO-302",
    room_code: "BANO_PRINCIPAL",
    step_code: "SELLO_SILICONA_TINA",
    specialty: "TERMINACIONES_HUMEDAS",
    subcontractor_id: "SUB-01",
    recommended_action: "Reaplicar",
    severity: "CRITICAL",
    status: "CLOSURE_SUBMITTED",
    review_status: "CLOSURE_EVIDENCE_ATTACHED",
    summary: "Falla",
    inspector_note: "Sello discontinuo",
    acoustic_classification: null,
    evidence_before_url: "/evidence/before.jpg",
    evidence_after_url: "/evidence/after.jpg",
    evidence_pending: false,
    instance_id: "inst_1",
    visual_validation_status: "aligned",
    requires_recapture: false,
    contract_match_verified: true,
    contract_code: "C-01",
    clause_ref: "3.2",
    reviewed_by: null,
    review_decision_note: "",
    delivery_status: "DISPATCHED",
  };

  assert.deepEqual(hitlCloseBlockers(baseObs), []);

  assert.ok(hitlCloseBlockers({ ...baseObs, evidence_after_url: "" }).length >= 1);
  assert.ok(hitlCloseBlockers({ ...baseObs, status: "REJECTED_CLOSURE" }).length >= 1);
  assert.ok(hitlCloseBlockers({ ...baseObs, requires_recapture: true }).length >= 1);
  assert.ok(
    hitlCloseBlockers({ ...baseObs, visual_validation_status: "pending_visual_verification" }).length >= 1
  );
  assert.ok(
    hitlCloseBlockers({ ...baseObs, visual_validation_status: "pending_sync" }).length >= 1
  );
  assert.ok(
    hitlCloseBlockers(baseObs, [{ instance_id: "inst_1", requires_recapture: true }]).length >= 1
  );
});

test("staleControlReviewOpIds unblocks IDB queue for retaken control only", () => {
  const queue = [
    { op_id: "op_1", kind: "EVALUATE_CONTROL", session_id: "s1", instance_id: "c1", payload: {}, captured_at_local: "t1", sync_state: "NEEDS_REVIEW" },
    { op_id: "op_2", kind: "EVALUATE_CONTROL", session_id: "s1", instance_id: "c2", payload: {}, captured_at_local: "t2", sync_state: "NEEDS_REVIEW" },
    { op_id: "op_3", kind: "CREATE_REPORT", session_id: "s1", payload: {}, captured_at_local: "t3", sync_state: "NEEDS_REVIEW" },
  ];
  assert.deepEqual(staleControlReviewOpIds(queue, "c1"), ["op_1"]);
});

test("local offline quality gate rejects pitch-dark/blank images and hashes blobs with SHA-256", async () => {
  const dark = new Float32Array(160 * 120).fill(5);
  const res = analyzeGrayscaleQuality(dark, 160, 120);
  assert.equal(res.isAcceptable, false);
  assert.ok(res.issues.length >= 1);

  const sha = await computeBlobSha256(new Blob([new Uint8Array([1, 2, 3, 4])]));
  assert.equal(sha.length, 64);
  assert.match(sha, /^[0-9a-f]{64}$/);
});

test("UI wires visual rejection alert, highlighted VisualGuideCard, and HITL modal close lock", () => {
  const inspectorSrc = readFileSync(new URL("./src/components/InspectorWorkspace.tsx", import.meta.url), "utf8");
  const guideSrc = readFileSync(new URL("./src/components/VisualGuideCard.tsx", import.meta.url), "utf8");
  const managerSrc = readFileSync(new URL("./src/components/ManagerWorkspace.tsx", import.meta.url), "utf8");
  const appSrc = readFileSync(new URL("./src/App.tsx", import.meta.url), "utf8");

  assert.ok(inspectorSrc.includes('role="alert"') && inspectorSrc.includes("formatVisualRejectionAlert"));
  assert.ok(inspectorSrc.includes("highlighted={Boolean(visualRejection"));
  assert.ok(guideSrc.includes("visual-guide-highlighted"));
  assert.ok(managerSrc.includes("hitlCloseBlockers(pendingDecision.obs)"));
  assert.ok(managerSrc.includes("disabled={submitting || modalCloseBlockers.length > 0}"));
  assert.ok(appSrc.includes('check.visualValidationStatus = "pending_sync"'));
  assert.ok(appSrc.includes("photo_sha256"));
  assert.ok(appSrc.includes("offline_sync"));
});

test("only a successful double read verifies a capture", () => {
  const good = {verdict: "MATCH", aligned: true, visual_validation_status: "aligned", second_read: true};
  assert.equal(photoReviewMode(200, good), "verified");
  assert.equal(photoReviewMode(200, {verdict: "OFF"}), "manual");
  assert.equal(photoReviewMode(503, good), "pending");
  for (const invalid of [null, {}, {...good, second_read: false}, {...good, aligned: false},
                          {...good, verdict: "UNAVAILABLE"}, {...good, verdict: "UNCERTAIN"}]) {
    assert.equal(photoReviewMode(200, invalid), "pending");
  }
});

import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import {
  buildEntrySections,
  buildHeaderMeta,
  canUserSwitchRole,
  initialAppRole,
} from "./src/lib/accessUi.ts";

test("entry screen places Iniciar sesión first and hides demo when flag is off", () => {
  const offNull = buildEntrySections(null);
  assert.deepEqual(offNull.sections, ["login"]);
  assert.equal(offNull.showDemo, false);
  assert.equal(offNull.emailDefaultValue, "");

  const offDisabled = buildEntrySections({
    enabled: false,
    site_id: "OBRA-LOS-CASTANOS",
    accounts: [],
    guest: true,
  });
  assert.deepEqual(offDisabled.sections, ["login"]);
  assert.equal(offDisabled.showDemo, false);
});

test("entry screen renders login, divider, and Probar como demo below without prefilling email", () => {
  const on = buildEntrySections({
    enabled: true,
    site_id: "OBRA-LOS-CASTANOS",
    accounts: [
      { account: "inspector", label: "Inspector demo", email: "inspector.demo@aguila-demo.test" },
    ],
    guest: true,
  });
  assert.deepEqual(on.sections, ["login", "divider", "demo"]);
  assert.equal(on.showDemo, true);
  assert.equal(on.emailDefaultValue, "");
});

test("role isolation locks INSPECTOR and SITE_MANAGER while ADMIN can test both", () => {
  const inspector = { role: "INSPECTOR", site_id: "OBRA-LOS-CASTANOS" };
  assert.equal(canUserSwitchRole(inspector), false);
  assert.equal(initialAppRole(inspector, "manager"), "inspector");

  const manager = { role: "SITE_MANAGER", site_id: "OBRA-LOS-CASTANOS" };
  assert.equal(canUserSwitchRole(manager), false);
  assert.equal(initialAppRole(manager, "inspector"), "manager");

  const admin = { role: "ADMIN", site_id: "OBRA-LOS-CASTANOS", can_switch_role: true };
  assert.equal(canUserSwitchRole(admin), true);
  assert.equal(initialAppRole(admin, null), null);
  assert.equal(initialAppRole(admin, "inspector"), "inspector");
  assert.equal(initialAppRole(admin, "manager"), "manager");
});

test("header exposes Modo Demo with Salir / Iniciar sesión real and ADMIN switch", () => {
  assert.deepEqual(buildHeaderMeta({ demoMode: true }), {
    modeBadge: "Modo Demo",
    showRoleSwitch: false,
    exitLabel: "Salir / Iniciar sesión real",
  });
  assert.deepEqual(buildHeaderMeta({ canSwitchRole: true }), {
    modeBadge: "ADMIN",
    showRoleSwitch: true,
    exitLabel: "Salir",
  });
  assert.deepEqual(buildHeaderMeta({}), {
    modeBadge: null,
    showRoleSwitch: false,
    exitLabel: "Salir",
  });
});

test("LandingPage starts into /app login and AccessGate places login before Probar como demo", () => {
  const landing = fs.readFileSync(new URL("./src/components/LandingPage.tsx", import.meta.url), "utf8");
  assert.equal(landing.includes("Iniciar Demo"), false);
  assert.match(landing, />\s*Iniciar\b/);

  const gate = fs.readFileSync(new URL("./src/AccessGate.tsx", import.meta.url), "utf8");
  const loginIdx = gate.indexOf('id="login-title"');
  const demoIdx = gate.indexOf('id="demo-access-title"');
  assert.ok(loginIdx > 0 && demoIdx > loginIdx);
});

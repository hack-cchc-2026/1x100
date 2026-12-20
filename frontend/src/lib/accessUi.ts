export type AccountRole = "INSPECTOR" | "SITE_MANAGER" | "QUALITY_LEAD" | "ADMIN";
export type WorkspaceRole = "inspector" | "manager";

export type Identity = {
  development?: boolean;
  actor_id?: string;
  role?: AccountRole;
  site_id: string;
  // Solo con AGUILA_DEMO_LOGIN=true en el servidor: cuenta demo o invitado.
  demo?: boolean;
  demo_data_version?: string;
  // Solo ADMIN (o development) puede probar ambos roles en una misma cuenta.
  can_switch_role?: boolean;
};

export type DemoOptions = {
  enabled: boolean;
  site_id: string;
  accounts: { account: string; label: string; email: string }[];
  guest: boolean;
};

export function canUserSwitchRole(identity: Identity): boolean {
  return Boolean(
    identity.development || identity.can_switch_role || identity.role === "ADMIN"
  );
}

export function initialAppRole(
  identity: Identity,
  savedRole: WorkspaceRole | null
): WorkspaceRole | null {
  if (canUserSwitchRole(identity)) {
    return savedRole;
  }
  return identity.role === "INSPECTOR" ? "inspector" : "manager";
}

export function buildEntrySections(demo: DemoOptions | null): {
  sections: Array<"login" | "divider" | "demo">;
  showDemo: boolean;
  emailDefaultValue: string;
} {
  const showDemo = Boolean(demo?.enabled && (demo.guest || demo.accounts.length > 0));
  return {
    sections: showDemo ? ["login", "divider", "demo"] : ["login"],
    showDemo,
    emailDefaultValue: "",
  };
}

export function buildHeaderMeta({
  demoMode = false,
  canSwitchRole = false,
  development = false,
}: {
  demoMode?: boolean;
  canSwitchRole?: boolean;
  development?: boolean;
}): {
  modeBadge: "Modo Demo" | "ADMIN" | null;
  showRoleSwitch: boolean;
  exitLabel: string;
} {
  if (demoMode) {
    return {
      modeBadge: "Modo Demo",
      showRoleSwitch: false,
      exitLabel: "Salir / Iniciar sesión real",
    };
  }
  if (canSwitchRole && !development) {
    return {
      modeBadge: "ADMIN",
      showRoleSwitch: true,
      exitLabel: "Salir",
    };
  }
  if (development) {
    return {
      modeBadge: null,
      showRoleSwitch: true,
      exitLabel: "Cambiar rol",
    };
  }
  return {
    modeBadge: null,
    showRoleSwitch: false,
    exitLabel: "Salir",
  };
}

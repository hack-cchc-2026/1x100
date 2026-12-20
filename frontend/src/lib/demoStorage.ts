type DemoIdentity = { development?: boolean; demo?: boolean; demo_data_version?: string };

// Un despliegue normal conserva las capturas pendientes. El operador rota la versión
// solo cuando empieza otra demo, sin borrar las bases que aún contienen trabajo.
export function demoStorageKey(identity: DemoIdentity, key: string): string {
  const version = identity.demo_data_version;
  if (!(identity.development || identity.demo) || !version || !/^[A-Za-z0-9_-]{1,64}$/.test(version)) {
    return key;
  }
  return `demo:${version}:${key}`;
}

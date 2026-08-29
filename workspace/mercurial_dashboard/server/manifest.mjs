// manifest.mjs — pure helpers: system/manifest.json -> /api/manifest projection.

// Projects one manifest agent entry into the /api/manifest response shape.
// Untagged agents (sync_workspace.py hasn't re-run yet since stream tagging
// shipped, or a legacy hand-edited entry) default `stream` to 'platform'.
export function projectManifestAgent(id, a) {
  return {
    id,
    name:         a.name ?? id,
    role:         a.role ?? '',
    status:       a.status ?? 'active',
    schedule:     a.automation?.schedule,
    soul:         a.soul,
    boundaries:   a.constraints ?? a.boundaries ?? [],
    project:      a.project,
    hasAutomation: !!a.automation,
    stream:       a.stream ?? 'platform',
    division:     a.division ?? 'unassigned',
    reportsTo:    a.reports_to ?? null,
  };
}

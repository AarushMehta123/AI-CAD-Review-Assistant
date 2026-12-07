"use client";

import { Badge } from "@/components/ui/Badge";
import type { AnalysisModuleKey, ModuleInfo } from "@/types/api";

/**
 * Analysis module selection.
 *
 * Modules that are not implemented remain selectable: the user is configuring
 * an analysis, and the workspace will report honestly which parts could run.
 * The "Planned" badge and its goal reference set that expectation up front.
 */
export function ModuleSelector({
  modules,
  selected,
  onChange,
  error,
}: {
  modules: ModuleInfo[];
  selected: AnalysisModuleKey[];
  onChange: (next: AnalysisModuleKey[]) => void;
  error?: string;
}) {
  function toggle(key: AnalysisModuleKey) {
    onChange(
      selected.includes(key)
        ? selected.filter((m) => m !== key)
        : [...selected, key],
    );
  }

  return (
    <fieldset>
      <legend className="text-xs font-medium text-primary">
        Analysis modules
      </legend>
      <p className="mt-1 text-xs text-muted">
        Choose what the platform should evaluate. None of these compute results
        yet; each reports its implementation status in the workspace.
      </p>

      <div className="mt-3 space-y-2">
        {modules.map((module) => {
          const checked = selected.includes(module.module);
          const id = `module-${module.module}`;
          return (
            <label
              key={module.module}
              htmlFor={id}
              className="flex cursor-pointer gap-3 rounded-md border border-line bg-panel p-3 hover:bg-hover"
            >
              <input
                id={id}
                type="checkbox"
                checked={checked}
                onChange={() => toggle(module.module)}
                className="mt-0.5 size-4 shrink-0 accent-[color:var(--accent)]"
              />
              <span className="min-w-0">
                <span className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium text-primary">
                    {module.label}
                  </span>
                  {module.implemented ? (
                    <Badge tone="ok">Available</Badge>
                  ) : (
                    <Badge tone="planned">Planned - {module.planned_in}</Badge>
                  )}
                </span>
                <span className="mt-1 block text-xs leading-relaxed text-secondary">
                  {module.description}
                </span>
                {module.depends_on.length > 0 ? (
                  <span className="mt-1 block text-[11px] text-muted">
                    Requires: {module.depends_on.join(", ")}
                  </span>
                ) : null}
              </span>
            </label>
          );
        })}
      </div>

      {error ? <p className="mt-2 text-xs text-danger">{error}</p> : null}
    </fieldset>
  );
}

"use client";

import { Grid, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { Suspense, useMemo, useState } from "react";

import { useModelMesh } from "@/hooks/useModelMesh";
import { useThicknessMap, type ThicknessState } from "@/hooks/useThicknessMap";
import { cn } from "@/lib/cn";
import { formatNumber } from "@/lib/format";
import { BracketMesh } from "./BracketMesh";
import { IssueMarkers, SEVERITY_COLOUR, type ViewerIssue } from "./IssueMarkers";
import { ModelMesh } from "./ModelMesh";
import { LEGEND_STOPS, rgb, scaleFor, triangleColours, type ThicknessScale } from "./thicknessColours";

type Mode = "shaded" | "wireframe" | "thickness";

/**
 * The workspace viewport.
 *
 * With an `uploadId`, it shows that model: tessellated by the backend's OCCT
 * engine and served as display triangles. Without one, it shows clearly
 * labelled reference geometry. It never substitutes the reference part for a
 * model that failed to load - a failure is shown as a failure.
 *
 * Given `issues`, it marks where each design finding sits on the part; given
 * `minWallMm`, it can colour the part by measured wall thickness against that
 * process limit. Without either it behaves exactly as a plain viewer.
 */
export function CadViewport({
  uploadId,
  filename,
  className,
  compact = false,
  issues,
  selectedIssueId = null,
  onSelectIssue,
  minWallMm,
}: {
  uploadId?: string | null;
  filename?: string;
  className?: string;
  compact?: boolean;
  issues?: ViewerIssue[];
  selectedIssueId?: string | null;
  onSelectIssue?: (id: string | null) => void;
  minWallMm?: number | null;
}) {
  const [mode, setMode] = useState<Mode>("shaded");
  const [interacted, setInteracted] = useState(false);
  const model = useModelMesh(uploadId);
  const analysisView = issues !== undefined;
  const thickness = useThicknessMap(uploadId, mode === "thickness");

  const showingModel = model.status === "ready";
  const showingReference = model.status === "idle";
  const located = useMemo(() => (issues ?? []).filter((i) => i.locations.length > 0), [issues]);
  const selected = located.find((i) => i.id === selectedIssueId) ?? null;

  // The map is only used if it describes exactly the mesh on screen.
  const thicknessScale = useMemo(
    () =>
      thickness.status === "ready" ? scaleFor(minWallMm ?? null, thickness.map.median_mm) : null,
    [thickness, minWallMm],
  );
  const colours = useMemo(() => {
    if (mode !== "thickness" || thickness.status !== "ready" || !showingModel || !thicknessScale) return null;
    if (thickness.map.triangles !== model.triangles) return null;
    return triangleColours(thickness.map.thickness_mm, thicknessScale);
  }, [mode, thickness, showingModel, model, thicknessScale]);
  const mismatch =
    mode === "thickness" && thickness.status === "ready" && showingModel && thickness.map.triangles !== model.triangles;

  // Look at the selected finding, or the middle of the part.
  const target: [number, number, number] = (() => {
    if (showingModel && selected) {
      const first = selected.locations[0];
      return model.toScene(first.x, first.y, first.z);
    }
    return [0, showingModel ? (model.geometry.boundingBox?.max.y ?? 2) / 2 : 0.5, 0];
  })();

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-lg border border-line bg-[var(--viewport-bg)]",
        compact ? "h-[22rem]" : "h-[30rem]",
        className,
      )}
    >
      <Canvas
        shadows
        dpr={[1, 2]}
        camera={{ position: [6.2, 3.8, 6.6], fov: 40 }}
        gl={{ antialias: true }}
        onPointerMissed={() => onSelectIssue?.(null)}
      >
        <color attach="background" args={["#0e141c"]} />
        <fog attach="fog" args={["#0e141c", 14, 30]} />

        <ambientLight intensity={mode === "thickness" ? 1.0 : 0.6} />
        <directionalLight position={[6, 9, 5]} intensity={mode === "thickness" ? 0.9 : 1.5} castShadow shadow-mapSize={[1024, 1024]} />
        <directionalLight position={[-6, 4, -5]} intensity={0.5} color="#8fb8ff" />

        <Suspense fallback={null}>
          {showingModel ? (
            <>
              <ModelMesh
                geometry={model.geometry}
                triangles={model.triangles}
                wireframe={mode === "wireframe"}
                colours={colours}
              />
              {located.length > 0 ? (
                <IssueMarkers
                  issues={located}
                  selectedId={selected?.id ?? null}
                  toScene={model.toScene}
                  scale={model.scale}
                  onSelect={(id) => onSelectIssue?.(id)}
                />
              ) : null}
            </>
          ) : showingReference ? (
            <BracketMesh wireframe={mode === "wireframe"} />
          ) : null}
        </Suspense>

        <Grid
          position={[0, showingModel ? -0.002 : -0.9, 0]}
          args={[40, 40]}
          cellSize={0.5}
          cellThickness={0.6}
          cellColor="#1e2a38"
          sectionSize={2.5}
          sectionThickness={1}
          sectionColor="#2f4763"
          fadeDistance={30}
          fadeStrength={1.2}
          infiniteGrid
        />

        <OrbitControls
          target={target}
          enablePan={false}
          minPolarAngle={0.2}
          maxPolarAngle={Math.PI / 2.05}
          minDistance={2}
          maxDistance={16}
          enableDamping
          // A slow turn shows the part is live; the first touch, or choosing a
          // finding, stops it so the view stays where the user wants it.
          autoRotate={showingModel && !interacted && !selected}
          autoRotateSpeed={0.8}
          onStart={() => setInteracted(true)}
        />
      </Canvas>

      <ViewportOverlay
        model={model}
        filename={filename}
        mode={mode}
        setMode={setMode}
        analysisView={analysisView}
        thickness={thickness}
        thicknessScale={thicknessScale}
        mismatch={mismatch}
        selected={selected}
        locatedCount={located.length}
        onClearSelection={() => onSelectIssue?.(null)}
      />
    </div>
  );
}

// --- overlay ------------------------------------------------------------------
type ModelState = ReturnType<typeof useModelMesh>;

const CHIP = "rounded border border-line bg-[#0e141c]/80 px-2 py-1 text-[10px] text-muted";
const BUTTON =
  "pointer-events-auto rounded border px-2.5 py-1 text-[11px] transition-colors";

function ViewportOverlay({
  model,
  filename,
  mode,
  setMode,
  analysisView,
  thickness,
  thicknessScale,
  mismatch,
  selected,
  locatedCount,
  onClearSelection,
}: {
  model: ModelState;
  filename?: string;
  mode: Mode;
  setMode: (mode: Mode) => void;
  analysisView: boolean;
  thickness: ThicknessState;
  thicknessScale: ThicknessScale | null;
  mismatch: boolean;
  selected: ViewerIssue | null;
  locatedCount: number;
  onClearSelection: () => void;
}) {
  const canView = model.status === "ready" || model.status === "idle";
  return (
    <div className="pointer-events-none absolute inset-0 flex flex-col justify-between p-3">
      <div className="flex items-start justify-between gap-2">
        <span className={cn(CHIP, "uppercase tracking-wider")}>
          {model.status === "idle" ? "Reference geometry \u00b7 no model loaded" : "Your model"}
        </span>
        {canView ? (
          analysisView && model.status === "ready" ? (
            <div className="flex gap-1" role="group" aria-label="View mode">
              {(
                [
                  ["shaded", "Shaded"],
                  ["wireframe", "Wireframe"],
                  ["thickness", "Wall thickness"],
                ] as [Mode, string][]
              ).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={mode === value}
                  onClick={() => setMode(value)}
                  className={cn(
                    BUTTON,
                    mode === value
                      ? "border-[#8fb8ff]/60 bg-[#8fb8ff]/15 text-[#e6edf5]"
                      : "border-line bg-[#0e141c]/80 text-secondary hover:text-primary",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setMode(mode === "wireframe" ? "shaded" : "wireframe")}
              className={cn(BUTTON, "border-line bg-[#0e141c]/80 text-secondary hover:text-primary")}
            >
              {mode === "wireframe" ? "Shaded" : "Wireframe"}
            </button>
          )
        ) : null}
      </div>

      {model.status === "loading" ? (
        <div role="status" className="flex flex-col items-center gap-2 text-center">
          <span className="size-5 animate-spin rounded-full border-2 border-[#8fb8ff]/30 border-t-[#8fb8ff]" />
          <span className="text-xs text-[#b6c2cf]">Preparing 3D view&hellip;</span>
        </div>
      ) : null}

      {model.status === "error" ? (
        <div role="alert" className="mx-auto max-w-sm rounded-md border border-[#e57767]/40 bg-[#0e141c]/90 px-4 py-3 text-center">
          <p className="text-xs font-medium text-[#f1ece4]">3D preview unavailable</p>
          <p className="mt-1 text-[11px] leading-relaxed text-[#b6ab9c]">{model.message}</p>
        </div>
      ) : null}

      {/* Centred under the part: on wide screens the corners are covered by the
          workspace's floating panels, so anything placed there is hidden. */}
      {mode === "thickness" || selected ? (
        <div className="absolute inset-x-0 bottom-12 flex flex-col items-center gap-2 px-3">
          {mode === "thickness" ? (
            <ThicknessLegend state={thickness} scale={thicknessScale} mismatch={mismatch} />
          ) : null}
          {selected ? (
            <div className="pointer-events-auto w-[12.5rem] rounded-md border border-line bg-[#0e141c]/90 px-2.5 py-2 text-center">
              <div className="flex items-center justify-center gap-2">
                <span className="size-2 shrink-0 rounded-full" style={{ background: SEVERITY_COLOUR[selected.severity] }} />
                <span className="text-[11px] font-medium leading-snug text-[#e6edf5]">{selected.title}</span>
              </div>
              <p className="mt-1 text-[10px] leading-relaxed text-[#9aa4b2]">
                {selected.locations.length === 1
                  ? selected.locations[0].label
                  : `${selected.locations.length} places, e.g. ${selected.locations[0].label}`}
              </p>
              <button type="button" onClick={onClearSelection} className="mt-1 text-[10px] text-[#8fb8ff] hover:underline">
                Show all findings
              </button>
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="flex flex-wrap items-end justify-between gap-2">
        <div className="flex flex-col items-start gap-2">
          {analysisView && locatedCount > 0 && model.status === "ready" && !selected ? (
            <span className={CHIP}>
              {locatedCount} finding(s) marked on the part &middot; click a marker
            </span>
          ) : null}
          <span className={cn(CHIP, "numeric")}>
            {filename ?? (model.status === "idle" ? "drag to orbit \u00b7 scroll to zoom" : "")}
          </span>
        </div>
        {model.status === "ready" ? (
          <span className={cn(CHIP, "numeric text-[#b6c2cf]")} title="True size of the model (X by Y by Z)">
            {formatNumber(model.sizeMm.x)} &times; {formatNumber(model.sizeMm.y)} &times;{" "}
            {formatNumber(model.sizeMm.z)} mm
          </span>
        ) : null}
      </div>
    </div>
  );
}

function ThicknessLegend({
  state,
  scale,
  mismatch,
}: {
  state: ThicknessState;
  scale: ThicknessScale | null;
  mismatch: boolean;
}) {
  if (state.status === "loading") {
    return <span className={CHIP}>Measuring wall thickness&hellip;</span>;
  }
  if (state.status === "error" || mismatch) {
    return (
      <span className={cn(CHIP, "max-w-xs text-[#e8b4ab]")}>
        {mismatch ? "The thickness map does not match this mesh; reload the page." : state.status === "error" ? state.message : ""}
      </span>
    );
  }
  if (state.status !== "ready" || !scale) return null;
  return (
    // Narrow enough for the gap between the workspace's floating panels.
    <div
      className="pointer-events-auto w-[12.5rem] rounded-md border border-line bg-[#0e141c]/90 px-2.5 py-2"
      title={`${state.map.method} ${state.map.note}`}
    >
      <p className="text-center text-[10px] font-medium uppercase tracking-wider text-[#b6c2cf]">
        Wall thickness, mm
      </p>
      <div className="mt-1.5 grid grid-cols-2 gap-x-2 gap-y-1">
        {LEGEND_STOPS(scale).map((stop) => (
          <span key={stop.short} className="flex items-center gap-1.5 text-[10px] text-[#c9d1d9]">
            <span className="h-2.5 w-3.5 shrink-0 rounded-sm" style={{ background: rgb(stop.colour) }} />
            {stop.short}
          </span>
        ))}
      </div>
      <p className="mt-1.5 text-center text-[9.5px] leading-snug text-[#8b95a1]">
        {scale.fromProcess ? `Red: at or under the ${formatNumber(scale.limit)} mm process minimum. ` : ""}
        Thinnest {formatNumber(state.map.min_mm ?? 0)}, typical {formatNumber(state.map.median_mm ?? 0)}.
      </p>
    </div>
  );
}

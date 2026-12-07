"use client";

import { useFrame } from "@react-three/fiber";
import { useRef, useState } from "react";
import type { Mesh } from "three";

import type { FindingLocation, Severity } from "@/types/api";

export interface ViewerIssue {
  id: string;
  title: string;
  severity: Severity;
  locations: FindingLocation[];
}

const SEVERITY_COLOUR: Record<Severity, string> = {
  high: "#e5484d",
  medium: "#f5a524",
  low: "#4fb3a5",
  info: "#9aa4b2",
};

/**
 * Severity-coloured markers at each finding's location on the part.
 *
 * Drawn without depth testing, so they show through the material: a sealed
 * void, or the middle of a hole, is inside the part and would otherwise never
 * be visible. Sized to the feature they mark, within limits that keep a tiny
 * hole visible and a large void from swallowing the view.
 */
export function IssueMarkers({
  issues,
  selectedId,
  toScene,
  scale,
  onSelect,
}: {
  issues: ViewerIssue[];
  selectedId: string | null;
  toScene: (x: number, y: number, z: number) => [number, number, number];
  scale: number;
  onSelect: (id: string | null) => void;
}) {
  return (
    <group>
      {issues.flatMap((issue) =>
        issue.locations.map((location, index) => (
          <Marker
            key={`${issue.id}-${index}`}
            position={toScene(location.x, location.y, location.z)}
            radius={markerRadius(location.size_mm, scale)}
            colour={SEVERITY_COLOUR[issue.severity]}
            selected={selectedId === issue.id}
            dimmed={selectedId !== null && selectedId !== issue.id}
            onClick={() => onSelect(selectedId === issue.id ? null : issue.id)}
          />
        )),
      )}
    </group>
  );
}

function Marker({
  position,
  radius,
  colour,
  selected,
  dimmed,
  onClick,
}: {
  position: [number, number, number];
  radius: number;
  colour: string;
  selected: boolean;
  dimmed: boolean;
  onClick: () => void;
}) {
  const halo = useRef<Mesh>(null);
  const [hovered, setHovered] = useState(false);

  // A slow pulse on the selected finding's markers draws the eye to them.
  useFrame(({ clock }) => {
    if (!halo.current) return;
    const pulse = selected ? 1.6 + 0.35 * Math.sin(clock.elapsedTime * 3) : 1.45;
    halo.current.scale.setScalar(pulse);
  });

  const opacity = dimmed ? 0.25 : 0.95;
  return (
    <group position={position}>
      <mesh
        renderOrder={20}
        onClick={(event) => {
          event.stopPropagation();
          onClick();
        }}
        onPointerOver={(event) => {
          event.stopPropagation();
          setHovered(true);
          document.body.style.cursor = "pointer";
        }}
        onPointerOut={() => {
          setHovered(false);
          document.body.style.cursor = "";
        }}
      >
        <sphereGeometry args={[radius * (hovered ? 1.2 : 1), 20, 14]} />
        <meshBasicMaterial color={colour} transparent opacity={opacity} depthTest={false} />
      </mesh>
      <mesh ref={halo} renderOrder={19}>
        <sphereGeometry args={[radius, 20, 14]} />
        <meshBasicMaterial
          color={colour}
          transparent
          opacity={selected ? 0.28 : dimmed ? 0.05 : 0.14}
          depthTest={false}
          depthWrite={false}
        />
      </mesh>
    </group>
  );
}

/** Half the feature's size in scene units, kept within a visible range. */
function markerRadius(sizeMm: number | null | undefined, scale: number): number {
  const fromFeature = sizeMm ? (sizeMm * scale) / 2 : 0.08;
  return Math.min(0.32, Math.max(0.055, fromFeature));
}

export { SEVERITY_COLOUR };

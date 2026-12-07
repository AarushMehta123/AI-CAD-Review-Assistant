"use client";

import { useEffect, useMemo } from "react";
import { BufferAttribute, EdgesGeometry, type BufferGeometry } from "three";

/** Above this many triangles, feature edges cost more than they help. */
const EDGE_TRIANGLE_LIMIT = 300_000;

/**
 * An uploaded model, drawn the way CAD tools draw parts: shaded faces with
 * crisp feature edges, or a wireframe of the tessellation on request.
 */
export function ModelMesh({
  geometry,
  triangles,
  wireframe,
  colours = null,
}: {
  geometry: BufferGeometry;
  triangles: number;
  wireframe: boolean;
  /** One RGB triple per vertex, e.g. a wall-thickness map; null for plain shading. */
  colours?: Float32Array | null;
}) {
  // Only edges where faces meet at more than 25 degrees: the silhouette and
  // real feature lines, not every triangle seam on a curved surface.
  const edges = useMemo(
    () => (triangles <= EDGE_TRIANGLE_LIMIT ? new EdgesGeometry(geometry, 25) : null),
    [geometry, triangles],
  );
  useEffect(() => () => edges?.dispose(), [edges]);

  // Colours live on the shared geometry, so they are added and removed here
  // rather than left behind for the next view mode.
  useEffect(() => {
    if (!colours) return;
    geometry.setAttribute("color", new BufferAttribute(colours, 3));
    return () => {
      geometry.deleteAttribute("color");
    };
  }, [geometry, colours]);

  return (
    <group>
      <mesh geometry={geometry} castShadow receiveShadow>
        {wireframe ? (
          <meshBasicMaterial color="#5aa2ff" wireframe transparent opacity={0.45} />
        ) : colours ? (
          // Matte, so the map's colours read true instead of being lit away.
          <meshStandardMaterial key="mapped" vertexColors metalness={0} roughness={0.85} />
        ) : (
          <meshStandardMaterial key="plain" color="#c9d1d9" metalness={0.35} roughness={0.45} />
        )}
      </mesh>
      {edges && !wireframe ? (
        <lineSegments geometry={edges}>
          <lineBasicMaterial color="#1b2530" transparent opacity={0.55} />
        </lineSegments>
      ) : null}
    </group>
  );
}

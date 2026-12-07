"use client";

import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

/**
 * Reference geometry for the viewport.
 *
 * An L-bracket with a boss and mounting holes, built procedurally so the scene
 * has a plausible machined part to display when no model is loaded. It is
 * never shown in place of a model that failed to load, and the viewport labels
 * it as reference geometry so the distinction is never ambiguous.
 */
export function BracketMesh({ wireframe }: { wireframe: boolean }) {
  const group = useRef<THREE.Group>(null);

  // Built once: rebuilding CSG-ish geometry every frame would be wasteful.
  const { plate, rib, boss, holes } = useMemo(() => {
    const plate = new THREE.BoxGeometry(3.2, 0.28, 2.0);
    const rib = new THREE.BoxGeometry(0.28, 1.6, 2.0);
    const boss = new THREE.CylinderGeometry(0.42, 0.42, 0.5, 32);

    const holes: [number, number, number][] = [
      [-1.1, 0, -0.6],
      [-1.1, 0, 0.6],
      [0.15, 0, 0],
    ];
    return { plate, rib, boss, holes };
  }, []);

  // Slow turntable rotation, the way CAD software previews a part.
  useFrame((_, delta) => {
    if (group.current) group.current.rotation.y += delta * 0.25;
  });

  const surface = wireframe ? (
    <meshBasicMaterial color="#5aa2ff" wireframe transparent opacity={0.55} />
  ) : (
    <meshStandardMaterial
      color="#c8d2de"
      metalness={0.55}
      roughness={0.35}
      transparent
      opacity={0.92}
    />
  );

  return (
    <group ref={group} position={[0, 0.35, 0]}>
      <mesh geometry={plate} castShadow receiveShadow>
        {surface}
      </mesh>
      <mesh geometry={rib} position={[-1.46, 0.94, 0]} castShadow>
        {surface}
      </mesh>
      <mesh geometry={boss} position={[1.05, 0.39, 0]} castShadow>
        {surface}
      </mesh>

      {/* Through-holes, shown as recessed rings rather than boolean cuts. */}
      {holes.map(([x, y, z], i) => (
        <mesh
          key={i}
          position={[x, y + 0.16, z]}
          rotation={[Math.PI / 2, 0, 0]}
        >
          <ringGeometry args={[0.14, 0.2, 24]} />
          <meshBasicMaterial color="#5aa2ff" side={THREE.DoubleSide} />
        </mesh>
      ))}

      {/* Edge highlight keeps the silhouette readable against the grid. */}
      <lineSegments>
        <edgesGeometry args={[plate]} />
        <lineBasicMaterial color="#7fb5ff" transparent opacity={0.7} />
      </lineSegments>
    </group>
  );
}

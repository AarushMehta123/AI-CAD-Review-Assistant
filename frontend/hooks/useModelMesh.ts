"use client";

import { useEffect, useState } from "react";
import type { BufferGeometry } from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";

import { api } from "@/lib/api";
import type { Vec3 } from "@/types/api";

export type ModelMeshState =
  | { status: "idle" }
  | { status: "loading" }
  | {
      status: "ready";
      geometry: BufferGeometry;
      sizeMm: Vec3;
      triangles: number;
      /** Model millimetres to scene coordinates: the same transform as the mesh. */
      toScene: (x: number, y: number, z: number) => [number, number, number];
      /** Scene units per millimetre. */
      scale: number;
    }
  | { status: "error"; message: string };

/**
 * Fetch an upload's display mesh and prepare it for the scene.
 *
 * The backend sends millimetres in CAD convention (Z up). The scene is Y up,
 * so the model is stood upright, rested on the grid and centred over it, then
 * scaled to a comfortable on-screen size. That scaling is purely visual: the
 * true size is measured before it and returned as `sizeMm`.
 */
export function useModelMesh(uploadId: string | null | undefined): ModelMeshState {
  // Results are keyed by the upload they belong to, so "loading" can be derived
  // during render instead of being set synchronously inside the effect.
  const [result, setResult] = useState<{ id: string; state: ModelMeshState } | null>(null);

  useEffect(() => {
    if (!uploadId) return;

    const controller = new AbortController();
    let geometry: BufferGeometry | null = null;

    (async () => {
      try {
        const response = await fetch(api.meshUrl(uploadId), {
          signal: controller.signal,
          credentials: "include",
        });
        if (!response.ok) {
          const message = await errorMessage(response);
          setResult({ id: uploadId, state: { status: "error", message } });
          return;
        }
        const buffer = await response.arrayBuffer();
        if (controller.signal.aborted) return;
        geometry = new STLLoader().parse(buffer);
        setResult({ id: uploadId, state: { status: "ready", geometry, ...prepare(geometry) } });
      } catch (err) {
        if (controller.signal.aborted) return;
        const message = err instanceof Error ? err.message : "The model could not be loaded.";
        setResult({ id: uploadId, state: { status: "error", message } });
      }
    })();

    return () => {
      controller.abort();
      geometry?.dispose();
    };
  }, [uploadId]);

  if (!uploadId) return { status: "idle" };
  if (!result || result.id !== uploadId) return { status: "loading" };
  return result.state;
}

/** Target size of the model's largest dimension, in scene units. */
const DISPLAY_SIZE = 4;

function prepare(geometry: BufferGeometry): {
  sizeMm: Vec3;
  triangles: number;
  toScene: (x: number, y: number, z: number) => [number, number, number];
  scale: number;
} {
  geometry.rotateX(-Math.PI / 2); // CAD Z-up -> scene Y-up
  geometry.computeBoundingBox();
  const box = geometry.boundingBox!;

  // Read the real size before any display scaling. Scene axes map back to CAD
  // axes as: scene X = CAD X, scene Z = CAD Y, scene Y = CAD Z.
  const sizeMm = {
    x: box.max.x - box.min.x,
    y: box.max.z - box.min.z,
    z: box.max.y - box.min.y,
  };

  // Centre over the origin and rest the lowest point on the grid.
  const offset = [-(box.min.x + box.max.x) / 2, -box.min.y, -(box.min.z + box.max.z) / 2];
  geometry.translate(offset[0], offset[1], offset[2]);
  const largest = Math.max(sizeMm.x, sizeMm.y, sizeMm.z) || 1;
  const scale = DISPLAY_SIZE / largest;
  geometry.scale(scale, scale, scale);
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();

  // The same steps applied to a single point, so a finding's location lands
  // exactly where that part of the model is drawn. Rotating -90 degrees about
  // X maps CAD (x, y, z) to scene (x, z, -y).
  const toScene = (x: number, y: number, z: number): [number, number, number] => [
    (x + offset[0]) * scale,
    (z + offset[1]) * scale,
    (-y + offset[2]) * scale,
  ];

  return { sizeMm, triangles: geometry.getAttribute("position").count / 3, toScene, scale };
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { error?: { message?: string; detail?: string } };
    return [body.error?.message, body.error?.detail].filter(Boolean).join(" ") || `HTTP ${response.status}`;
  } catch {
    return `The model could not be loaded (HTTP ${response.status}).`;
  }
}

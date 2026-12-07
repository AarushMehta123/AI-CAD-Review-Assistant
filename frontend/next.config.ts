import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pin the workspace root to this package. Without it, Turbopack walks up and
  // finds a lockfile in the user's home directory and warns about it.
  turbopack: {
    root: path.resolve(__dirname),
  },
};

export default nextConfig;

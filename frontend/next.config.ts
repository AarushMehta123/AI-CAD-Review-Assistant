import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pin the workspace root to this package. Without it, Turbopack walks up and
  // finds a lockfile in the user's home directory and warns about it.
  turbopack: {
    root: path.resolve(__dirname),
  },

  // Hosted builds proxy the API under this site's own origin. The browser only
  // ever talks to one site, so the HttpOnly session cookie is first-party and
  // survives third-party-cookie blocking. Set BACKEND_ORIGIN to the API's URL,
  // e.g. https://your-name-ai-cad-review-api.hf.space
  async rewrites() {
    const backend = process.env.BACKEND_ORIGIN?.replace(/\/+$/, "");
    if (!backend) return [];
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;

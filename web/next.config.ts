import type { NextConfig } from "next";

// The browser always calls /api/v1 on this same origin; Next forwards it to FastAPI. This
// lets the demo phone reach the API through the laptop's address alone (no CORS, no
// second host to configure). Read at server start, not baked into the client bundle.
const API_TARGET = process.env.API_PROXY_TARGET ?? "http://localhost:8080";

// Dev only: hostnames allowed to load /_next dev assets cross-origin, e.g. an ngrok
// tunnel used for a remote demo. Comma-separated, hostname without the scheme.
const DEV_ORIGINS = (process.env.DEV_ALLOWED_ORIGINS ?? "").split(",").map((o) => o.trim()).filter(Boolean);

const nextConfig: NextConfig = {
  allowedDevOrigins: DEV_ORIGINS,
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${API_TARGET}/api/v1/:path*` }];
  },
};

export default nextConfig;

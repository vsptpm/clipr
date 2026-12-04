import type { NextConfig } from "next";

const apiPort = process.env.NEXT_PUBLIC_CLIPR_API_PORT || "8010";

const config: NextConfig = {
  distDir: process.env.CLIPR_WEB_DIST_DIR || ".next",
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `http://127.0.0.1:${apiPort}/api/:path*` }];
  },
};

export default config;

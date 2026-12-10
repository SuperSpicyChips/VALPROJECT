import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Build plain HTML/CSS/JS into out/. No server needed, so any static host
  // (Vercel, Netlify, Cloudflare Pages, GitHub Pages) can serve it. Keep it
  // that way unless a feature really needs a server.
  output: "export",
};

export default nextConfig;

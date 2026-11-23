/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
      {
        source: "/analyze",
        destination: "http://localhost:8000/analyze",
      },
      {
        source: "/status/:path*",
        destination: "http://localhost:8000/status/:path*",
      },
      {
        source: "/guide/:path*",
        destination: "http://localhost:8000/guide/:path*",
      },
      {
        source: "/quiz/:path*",
        destination: "http://localhost:8000/quiz/:path*",
      },
      {
        source: "/adapt/:path*",
        destination: "http://localhost:8000/adapt/:path*",
      },
    ];
  },
};

export default nextConfig;

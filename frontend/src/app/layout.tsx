import "./globals.css";
import Navbar from "@/components/Navbar";

export const metadata = {
  title: "Codebase Onboarding Crew",
  description: "AI-powered codebase architecture mapping, history digging, and 7-day onboarding guide.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0d1117] text-[#e6edf3] min-h-screen">
        <Navbar />
        <main className="max-w-6xl mx-auto px-4 py-8">{children}</main>
      </body>
    </html>
  );
}

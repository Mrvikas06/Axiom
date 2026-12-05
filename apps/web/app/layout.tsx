import type { Metadata } from "next";
import { Manrope, IBM_Plex_Mono } from "next/font/google";
import "./globals.css";

const manrope = Manrope({ subsets: ["latin"], variable: "--font-sans" });
const ibmPlexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "AXIOM — Agentic Evidence & Verification",
  description: "Claim-centric multi-agent research, verification, and conflict detection.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${manrope.variable} ${ibmPlexMono.variable}`}>
      <body className="min-h-screen bg-[#F8FAFD] text-[#1F1F1F] font-sans antialiased selection:bg-[#0B57D0]/15 selection:text-[#0B57D0]">
        {children}
      </body>
    </html>
  );
}

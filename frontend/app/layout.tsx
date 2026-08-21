import type { Metadata } from "next";
import { Instrument_Serif, Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Header } from "@/components/Header";
import { MockBanner } from "@/components/MockBanner";

const serif = Instrument_Serif({
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
  variable: "--font-serif",
  display: "swap",
});

const sans = Inter({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Rehearsal — Earnings call Q&A",
    template: "%s — Rehearsal",
  },
  description:
    "Given a company’s prepared earnings-call remarks, can LLM agents predict what sell-side analysts will actually ask?",
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"),
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${serif.variable} ${sans.variable} ${mono.variable}`}>
      <body className="font-sans bg-ink text-paper antialiased">
        <Header />
        <MockBanner />
        <main className="mx-auto w-full max-w-6xl px-6 pb-24 pt-10">{children}</main>
      </body>
    </html>
  );
}

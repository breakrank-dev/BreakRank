import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { SiteFooter } from "./_components/site-footer";
import { SiteHeader } from "./_components/site-header";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "BreakRank",
  description:
    "BreakRank ranks the breaking changes in a Python library's new release by how likely they " +
    "are to affect real code. Look up one release, or paste a requirements.txt to see what " +
    "changed since the versions you pin.",
};

export const viewport: Viewport = {
  themeColor: "#0a0b0d",
  colorScheme: "dark",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-small focus:font-medium focus:text-accent-ink"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main id="content" className="relative isolate flex-1">
          <div aria-hidden className="page-glow pointer-events-none absolute inset-x-0 top-0 -z-10 h-96" />
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}

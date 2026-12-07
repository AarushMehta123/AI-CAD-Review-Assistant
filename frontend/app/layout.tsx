import type { Metadata } from "next";
import { Geist, Geist_Mono, IBM_Plex_Sans_Condensed } from "next/font/google";

import { AuthProvider } from "@/components/auth/AuthProvider";
import { ThemeScript } from "@/components/layout/ThemeScript";
import "./globals.css";
import "./blueprint-anim.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

/**
 * Condensed display face for headings.
 *
 * Reads like the lettering in a drawing's title block, which suits the
 * blueprint theme and sits well beside the monospaced measurements.
 */
const plexCondensed = IBM_Plex_Sans_Condensed({
  variable: "--font-plex-condensed",
  subsets: ["latin"],
  weight: ["500", "600"],
});

export const metadata: Metadata = {
  title: {
    default: "AI Engineering Design Assistant",
    template: "%s | AI Engineering Design Assistant",
  },
  description:
    "Upload CAD models and review them for manufacturability and cost considerations. Capstone prototype.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} ${plexCondensed.variable} h-full`}
    >
      <head>
        <ThemeScript />
      </head>
      <body className="grain min-h-full">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}

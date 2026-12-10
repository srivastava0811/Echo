import type { Metadata } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { AppShell } from "@/components/layout/app-shell";
import { THEME_INIT_SCRIPT } from "@/providers/theme-provider";
import "./globals.css";

export const metadata: Metadata = {
  title: "Echo — Browser Automation Platform",
  description:
    "Echo — Show It Once. Automate It Forever. Record browser demonstrations, validate schemas, and inspect structured interactions.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${GeistSans.variable} ${GeistMono.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen bg-app font-sans text-[14px] text-ink-primary">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { GeistSans } from "geist/font/sans";
import { ThemeProvider } from "next-themes";
import "./studio.css";

export const metadata: Metadata = { title: "Clipr Studio", description: "A workspace for editing short-form video." };
export const viewport: Viewport = { themeColor: [
  { media: "(prefers-color-scheme: light)", color: "#f4f4f1" },
  { media: "(prefers-color-scheme: dark)", color: "#101113" },
] };

export default function Layout({ children }: { children: ReactNode }) {
  // The provider sets the appearance class on <html> before first paint, so the server markup differs there by design.
  return <html lang="en" suppressHydrationWarning><body className={GeistSans.variable}>
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem storageKey="clipr-appearance" disableTransitionOnChange>
      {children}
    </ThemeProvider>
  </body></html>;
}

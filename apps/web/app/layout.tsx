import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { GeistSans } from "geist/font/sans";
import "./studio.css";

export const metadata: Metadata = { title: "Clipr Studio", description: "A workspace for editing short-form video." };
export const viewport: Viewport = { themeColor: "#101113" };

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body className={GeistSans.variable}>{children}</body></html>;
}

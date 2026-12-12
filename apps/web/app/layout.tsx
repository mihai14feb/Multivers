import type { Metadata, Viewport } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { ReactNode } from "react";
import { ToastProvider } from "@/components/ui/toast";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: { default: "Multivers", template: "%s · Multivers" },
  description: "Variantele oficiale ale piesei tale, clipurile lor și aprobarea artistului, într-un singur loc.",
};

export const viewport: Viewport = { colorScheme: "dark", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ro" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body className="is-studio">
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { headers } from "next/headers";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { LanguageProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "TraceLine — Digital Evidence Timeline Generator",
  description: "NLP-Powered Digital Evidence Chronological Timeline Generator",
};

// Nonce-based CSP requires per-request rendering so all scripts receive the
// nonce generated in middleware.
export const dynamic = "force-dynamic";

// Applied before hydration so the first paint already matches the stored or
// system theme (no flash of the wrong scheme).
const themeInitScript = `(function(){try{var t=localStorage.getItem('traceline-theme');var d=t==='dark'||(!t&&window.matchMedia('(prefers-color-scheme: dark)').matches);if(d){document.documentElement.classList.add('dark');}}catch(e){}})();`;

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const nonce = (await headers()).get("x-nonce") || undefined;
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="min-h-screen bg-[#f6f5f1] dark:bg-[#111110] text-[#1c1b1a] dark:text-[#ecebe7] antialiased">
        <LanguageProvider><AuthProvider>{children}</AuthProvider></LanguageProvider>
      </body>
    </html>
  );
}

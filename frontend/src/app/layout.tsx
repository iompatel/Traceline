import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";

export const metadata: Metadata = {
  title: "TraceLine — Digital Evidence Timeline Generator",
  description: "NLP-Powered Digital Evidence Chronological Timeline Generator",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#fbfbfd] text-[#1d1d1f] antialiased selection:bg-blue-500/20 selection:text-blue-700">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Cognira — Intelligent RAG Platform",
  description: "Ask your documents anything with AI-powered retrieval",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-background text-foreground antialiased min-h-screen">
        {children}
      </body>
    </html>
  );
}

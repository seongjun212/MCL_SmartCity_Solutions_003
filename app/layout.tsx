import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MCL 공동 상황도",
  description: "Virtual data based collaborative drone situation map PoC",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}

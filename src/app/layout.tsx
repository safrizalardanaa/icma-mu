import type { Metadata } from "next";
import "./presentation.css";

export const metadata: Metadata = {
  title: "BSL + MO-BPBO | 11th ICMA-MU Mahidol University",
  description:
    "Multi-Objective Birds of Prey Based Algorithm for Stock Portfolio Optimization Using Multidimensional Black-Scholes-Litterman Model",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="stylesheet" href="/assets/vendor/katex/katex.min.css" />
      </head>
      <body>{children}</body>
    </html>
  );
}

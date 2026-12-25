import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: { default: "ResearchRAG | Document intelligence", template: "%s · ResearchRAG" } };

const theme = `(function(){
  let t;
  try { t=localStorage.getItem('rr-theme'); } catch {}
  document.documentElement.dataset.theme=t==='dark'||t==='light'?t:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
})();`;

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en" suppressHydrationWarning>
    <head><script dangerouslySetInnerHTML={{__html: theme}} /></head>
    <body>{children}</body>
  </html>;
}

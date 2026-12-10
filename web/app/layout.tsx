import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "valproject", template: "%s · valproject" },
  description: "Where every pro player is signed, and how rosters change. A free fan project.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <Link href="/" className="site-name">
            valproject
          </Link>
          <nav>
            <Link href="/teams">Teams</Link>
          </nav>
        </header>

        <main>{children}</main>

        <footer className="site-footer">
          <p>
            Contract data: Riot Games&apos; Global Contract Database, copied once a day. Handles
            only.
          </p>
          {/* Riot's required fan-content notice. Wording checked 2026-12-10 at
              https://www.riotgames.com/en/legal. Keep it visible on every page.
              When GRID data first appears on the site, credit GRID here too
              (check their current required wording first). */}
          <p>
            valproject was created under Riot Games&apos; &quot;Legal Jibber Jabber&quot; policy
            using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
          </p>
          <p>A free, non-commercial fan project. No ads, no paywall, no betting.</p>
        </footer>
      </body>
    </html>
  );
}

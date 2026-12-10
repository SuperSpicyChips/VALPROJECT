// The teams list. This is the worked example for your first pages:
// it reads data at build time and turns it into plain HTML.

import type { Metadata } from "next";
import Link from "next/link";
import { getTeamContracts, getTeams, LEAGUE_NAMES, type League } from "@/lib/contracts";

export const metadata: Metadata = { title: "Teams" };

const LEAGUE_ORDER: League[] = ["AMERICAS", "EMEA", "PACIFIC", "CN"];

export default function TeamsPage() {
  const teams = getTeams();

  return (
    <>
      <h1>Teams</h1>
      {LEAGUE_ORDER.map((league) => {
        const inLeague = teams
          .filter((t) => t.league === league)
          .sort((a, b) => a.name.localeCompare(b.name));

        if (inLeague.length === 0) {
          return (
            <section key={league}>
              <h2>{LEAGUE_NAMES[league]}</h2>
              <p className="muted">No contract data for this league yet.</p>
            </section>
          );
        }

        return (
          <section key={league}>
            <h2>{LEAGUE_NAMES[league]}</h2>
            <ul className="team-grid">
              {inLeague.map((team) => {
                const players = getTeamContracts(team.id).filter((c) => c.role === "player");
                return (
                  <li key={team.id}>
                    <Link href={`/teams/${team.id}`}>{team.name}</Link>
                    <div className="muted">
                      {team.tag} · {players.length} {players.length === 1 ? "player" : "players"} signed
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </>
  );
}

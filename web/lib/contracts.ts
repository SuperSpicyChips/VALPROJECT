// Types and helpers for data/contracts.json.
//
// That file is made by normalize/gcd_contracts.py from Riot's Global Contract
// Database (GCD) and copied here by scripts/fetch-data.mjs before every build.
// It holds handles only, never legal names.
//
// Everything here runs at build time (next build), not in the browser.

import { readFileSync } from "node:fs";
import path from "node:path";

export type League = "AMERICAS" | "CN" | "EMEA" | "PACIFIC";

export type Role = "player" | "head_coach" | "assistant_coach";
export type Residency = "resident" | "non_resident";
export type RosterStatus = "active" | "reserve" | "staff" | "ineligible" | "ineligible_loan";

// Every record says where it came from and when we last fetched it.
type Provenance = {
  source: "riot_gcd";
  fetched_at: string; // ISO time, UTC
};

export type LeagueInfo =
  | { league: League; available: false }
  | (Provenance & {
      league: League;
      available: true;
      sheet_last_update: string | null; // Riot's own date on the tab, DD/MM/YYYY
      content_since: string; // when this exact content first appeared
      source_url: string;
    });

export type Team = Provenance & {
  id: string; // our ID, e.g. "t0001"
  name: string; // as written in the GCD, usually upper case
  tag: string | null;
  league: League;
};

export type Player = Provenance & {
  id: string; // our ID, e.g. "p0001"
  handle: string;
};

export type Contract = Provenance & {
  player_id: string;
  team_id: string;
  league: League;
  role: Role;
  end_year: number | null; // the GCD gives a year only; null when blank
  residency: Residency | null; // null when the GCD doesn't say
  roster_status: RosterStatus | null; // null when the GCD doesn't say
};

export type ContractsFile = {
  about: string;
  leagues: LeagueInfo[];
  teams: Team[];
  players: Player[];
  contracts: Contract[];
};

let cached: ContractsFile | null = null;

export function loadContracts(): ContractsFile {
  if (!cached) {
    const file = path.join(process.cwd(), "data", "contracts.json");
    cached = JSON.parse(readFileSync(file, "utf-8")) as ContractsFile;
  }
  return cached;
}

export function getTeams(): Team[] {
  return loadContracts().teams;
}

export function getTeam(id: string): Team | undefined {
  return getTeams().find((t) => t.id === id);
}

export function getPlayers(): Player[] {
  return loadContracts().players;
}

export function getPlayer(id: string): Player | undefined {
  return getPlayers().find((p) => p.id === id);
}

/** Everyone under contract with one team: players first, then staff. */
export function getTeamContracts(teamId: string): Contract[] {
  const order: Record<Role, number> = { player: 0, head_coach: 1, assistant_coach: 2 };
  return loadContracts()
    .contracts.filter((c) => c.team_id === teamId)
    .sort((a, b) => order[a.role] - order[b.role]);
}

/** A person's current contract, or undefined if the GCD doesn't list them. */
export function getPlayerContract(playerId: string): Contract | undefined {
  return loadContracts().contracts.find((c) => c.player_id === playerId);
}

export function getLeagues(): LeagueInfo[] {
  return loadContracts().leagues;
}

// Words for the page. Keep raw codes out of the UI.
export const LEAGUE_NAMES: Record<League, string> = {
  AMERICAS: "Americas",
  CN: "China",
  EMEA: "EMEA",
  PACIFIC: "Pacific",
};

export const ROLE_LABELS: Record<Role, string> = {
  player: "Player",
  head_coach: "Head coach",
  assistant_coach: "Assistant coach",
};

export const RESIDENCY_LABELS: Record<Residency, string> = {
  resident: "Resident",
  non_resident: "Non-resident",
};

export const ROSTER_STATUS_LABELS: Record<RosterStatus, string> = {
  active: "Active",
  reserve: "Reserve",
  staff: "Staff",
  ineligible: "Ineligible",
  ineligible_loan: "Ineligible (on loan)",
};

/** A code's label from one of the maps above, or "Not stated" when the GCD left it blank. */
export function labelOrNotStated<K extends string>(labels: Record<K, string>, value: K | null): string {
  return value ? labels[value] : "Not stated";
}

/** "2026-12-10T21:17:47Z" -> "10 Dec 2026" */
export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

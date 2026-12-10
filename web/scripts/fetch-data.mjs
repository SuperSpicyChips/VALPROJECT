// Copies contracts.json into web/data/ before `next dev` and `next build`.
//
// The file lives in the PRIVATE repo SuperSpicyChips/valproject-data
// (normalized/contracts.json). It holds handles only, but the repo next to it
// holds legal names, so we read just this one file and check its shape.
//
// Where it comes from, first match wins:
//   1. CONTRACTS_FILE=<path>   a local copy, e.g. your clone of valproject-data
//   2. DATA_REPO_TOKEN=<token> a read-only GitHub token (this is what Vercel uses)
//   3. web/data/contracts.json already there from an earlier run (dev only)
//
// Never print the token.

import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const REPO = "SuperSpicyChips/valproject-data";
const FILE = "normalized/contracts.json";
const OUT = path.join(import.meta.dirname, "..", "data", "contracts.json");

// The only keys allowed anywhere in the file. Anything else stops the build,
// as a second guard against personal data reaching the site.
const ALLOWED = {
  top: ["about", "leagues", "teams", "players", "contracts"],
  leagues: ["league", "available", "sheet_last_update", "content_since", "source_url", "source", "fetched_at"],
  teams: ["id", "name", "tag", "league", "source", "fetched_at"],
  players: ["id", "handle", "source", "fetched_at"],
  contracts: ["player_id", "team_id", "league", "role", "end_year", "residency", "roster_status", "source", "fetched_at"],
};

function check(data) {
  const bad = (where, key) => {
    throw new Error(`contracts.json: unexpected key "${key}" in ${where}; refusing to build`);
  };
  for (const key of Object.keys(data)) if (!ALLOWED.top.includes(key)) bad("top level", key);
  for (const list of ["leagues", "teams", "players", "contracts"]) {
    if (!Array.isArray(data[list])) throw new Error(`contracts.json: "${list}" is missing`);
    for (const record of data[list]) {
      for (const key of Object.keys(record)) if (!ALLOWED[list].includes(key)) bad(list, key);
    }
  }
}

async function fromGitHub(token) {
  const url = `https://api.github.com/repos/${REPO}/contents/${FILE}`;
  const res = await fetch(url, {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github.raw+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "valproject-site-build",
    },
  });
  if (!res.ok) throw new Error(`GitHub returned HTTP ${res.status} for ${REPO}/${FILE}`);
  return res.text();
}

async function main() {
  let text;
  let from;
  if (process.env.CONTRACTS_FILE) {
    text = readFileSync(process.env.CONTRACTS_FILE, "utf-8");
    from = "CONTRACTS_FILE";
  } else if (process.env.DATA_REPO_TOKEN) {
    text = await fromGitHub(process.env.DATA_REPO_TOKEN);
    from = `${REPO} on GitHub`;
  } else if (existsSync(OUT)) {
    console.log("fetch-data: no CONTRACTS_FILE or DATA_REPO_TOKEN set; using existing data/contracts.json");
    return;
  } else {
    throw new Error(
      "No contract data. Set CONTRACTS_FILE to a local contracts.json, or DATA_REPO_TOKEN to a read-only GitHub token. See web/README.md.",
    );
  }
  const data = JSON.parse(text);
  check(data);
  mkdirSync(path.dirname(OUT), { recursive: true });
  writeFileSync(OUT, text);
  console.log(
    `fetch-data: ${data.teams.length} teams, ${data.players.length} people, ${data.contracts.length} contracts from ${from}`,
  );
}

main().catch((err) => {
  console.error(`fetch-data: ${err.message}`);
  process.exit(1);
});

# Your assignments

Two pages for you to write. I (Claude) built the plumbing and one example
page; you build these, open a pull request, and I review it.

Before you start, read these in order. They are short.

1. `lib/contracts.ts`: the data types and the helper functions you'll call.
2. `app/teams/page.tsx`: the worked example. It's a list page with no URL
   parameters, but the pattern (call helpers, return JSX) is the same.
3. `README.md` in this folder: how to run the site on your computer.

## How to work

```powershell
git checkout main
git pull
git checkout -b team-page          # a new branch for this assignment
cd web
npm run dev                        # leave it running; the page reloads as you save
```

Commit small steps as you go (`git add`, `git commit -m "..."`). When it
works, run `npm run lint` and `npm run build`, push the branch, and open a
pull request. Tell me in the project thread and I'll review it.

Ask me for a hint whenever you're stuck for more than about 20 minutes. Being
stuck that long is a sign something is missing from these instructions, not
that you're doing badly.

## Assignment 1: team page, `/teams/[id]`

**Goal:** visiting `/teams/t0001` shows that team's roster. The teams list
already links to these URLs, so right now they're 404s.

**What to make:** a new file `app/teams/[id]/page.tsx`. The folder name
`[id]` (with the brackets) makes it a *dynamic route*: one file serves every
team, and the part of the URL in that position arrives as `id`.

The page should show:

- The team name as the heading, then its tag and league (use `LEAGUE_NAMES`).
- A table of everyone under contract, from `getTeamContracts(id)`, with
  columns: Handle, Role, Status, Contract ends, Residency.
  - Handle links to `/players/<player_id>` (that page is assignment 2).
  - Role, Status and Residency use the label maps in `lib/contracts.ts`, so
    the page says "Head coach", not `head_coach`.
  - When a value is `null`, show "Not stated". Never leave a blank cell
    or guess; `null` means the GCD didn't say.
- A line under the table: "From Riot's Global Contract Database, last checked
  <date>", using `formatDate(team.fetched_at)`.

**Things you'll need to figure out (hints):**

1. Because the site is built ahead of time, Next.js has to know every team
   ID during the build. Export a function called `generateStaticParams` that
   returns one `{ id: ... }` object per team. `getTeams()` gives you the list
   and `.map()` turns it into that shape.
2. Your page component receives the URL parameter. In Next.js 16, `params`
   is a *Promise*, so the component is `async` and you `await` it. Type the
   props as `PageProps<"/teams/[id]">`; Next.js makes that type for you, so
   you don't import it.
3. `getTeam(id)` can return `undefined`. Call `notFound()` (import it from
   `next/navigation`) in that case. TypeScript will then know `team` is
   defined below that line. Try deleting the check and see what it says.
4. In JSX, a ternary (`a ? b : c`) or `??` is how you show "Not stated" for
   `null`.

**Done when:**

- `npm run build` lists `/teams/[id]` with one entry per team (32 today).
- `/teams/t0001` shows the roster and `/teams/nope` shows the not-found page.
- A team whose coach has a blank status (look through EMEA) shows "Not
  stated", not an empty cell.
- `npm run lint` passes.

**Why it's built this way:** every page is plain HTML made once a day, so
the site is fast, free to host, and has no server to break. The data only
changes daily, so nothing needs to be computed per visit.

## Assignment 2: player page, `/players/[id]`

Same pattern, on your own this time: `app/players/[id]/page.tsx`.

The page should show the handle as the heading, then their current team
(linked to the team page), role, roster status, contract end year and
residency, with "Not stated" for `null`. Coaches have pages too; the
helpers treat everyone with a handle the same.

Then add a short note saying what this page *doesn't* have yet: match
history and past teams come later from GRID match data and our own
snapshots. Saying what's missing is a project rule; never fill a gap with
made-up data.

**Stretch goal:** give both pages a proper browser-tab title by exporting
`generateMetadata` (see how `app/teams/page.tsx` sets `metadata`, and look
up `generateMetadata` in the Next.js docs). The tab should read
"100 THIEVES · valproject".

## What I'll look at in review

- Does it build, lint and show the right data?
- Are `null` values handled everywhere?
- Is anything shown that the data doesn't actually say?
- Readability: names, small pieces, no copy-paste you could avoid.

# Site (`web/`)

Next.js 16, TypeScript, App Router. Every page is built ahead of time into
plain HTML (`output: "export"` in `next.config.ts`), so there is no server and
no database yet. Any static host can serve the `out/` folder. We use Vercel's
free Hobby tier for now.

## Where the data comes from

`scripts/fetch-data.mjs` runs before `npm run dev` and `npm run build`. It
copies `contracts.json` into `web/data/` (ignored by git). That file is made
by `normalize/gcd_contracts.py` in the daily Action of the private repo
`SuperSpicyChips/valproject-data`, and holds handles only. The script refuses
the file if it has any key it doesn't expect.

It looks in this order:

1. `CONTRACTS_FILE`: path to a local copy, for example your clone of
   valproject-data at `normalized/contracts.json`.
2. `DATA_REPO_TOKEN`: a read-only GitHub token for valproject-data. Vercel uses this.
3. A `web/data/contracts.json` left from an earlier run.

## Run it on your computer

```powershell
cd web
npm install
# Windows PowerShell. Pull your valproject-data clone first so the file is fresh.
$env:CONTRACTS_FILE = "C:\path\to\valproject-data\normalized\contracts.json"
npm run dev
```

Open http://localhost:3000. `npm run build` makes the static site in `out/`;
`npm run lint` checks the code.

## Deploy on Vercel (one-time setup)

1. **Make a read-only token for the data repo.** GitHub → Settings →
   Developer settings → Personal access tokens → Fine-grained tokens →
   Generate new token. Repository access: *Only select repositories* →
   `valproject-data`. Permissions: *Contents: Read-only* (nothing else).
   Pick an expiry date and note it, because the build fails when it expires.
2. **Import the project.** On vercel.com, sign in with GitHub, *Add New →
   Project*, import `SuperSpicyChips/VALPROJECT`. Name the project
   `valproject` (the address becomes `valproject.vercel.app`; Riot's rules
   forbid their trademarks in domain names). Set *Root Directory* to `web`.
   Leave the framework as Next.js.
3. **Add the token.** Before deploying, open *Environment Variables* and add
   `DATA_REPO_TOKEN` with the token as its value. Then *Deploy*.
4. **Make a deploy hook** so the site rebuilds when the data changes. Project
   *Settings → Git → Deploy Hooks*: name it `daily-data`, branch `main`,
   create, copy the URL. Anyone with that URL can trigger builds, so treat
   it like a password.
5. **Give the hook to the data repo.** In GitHub, `valproject-data` →
   *Settings → Secrets and variables → Actions → New repository secret*:
   name `VERCEL_DEPLOY_HOOK_URL`, value the URL from step 4.

After that, every push to `main` in this repo redeploys the site, and the
daily data Action triggers a rebuild whenever `contracts.json` changes.

Moving to another host later: build with `npm run build`, serve `out/`, set
`DATA_REPO_TOKEN` there, and point the data Action at that host's build hook.

import Link from "next/link";
import { formatDate, getLeagues, LEAGUE_NAMES } from "@/lib/contracts";

export default function Home() {
  const leagues = getLeagues();

  return (
    <>
      <h1>Who&apos;s signed where</h1>
      <p>
        Current contracts for the four VCT partner leagues, copied once a day from Riot&apos;s
        Global Contract Database. <Link href="/teams">Browse teams</Link>.
      </p>
      <p className="note">
        The contract database lists signed players and staff only. Someone missing from it may be
        a free agent, or may play outside the partner leagues, so this site doesn&apos;t call
        anyone a free agent yet.
      </p>

      <h2>How fresh the data is</h2>
      <table>
        <thead>
          <tr>
            <th>League</th>
            <th>Riot last updated the sheet</th>
            <th>We last checked</th>
          </tr>
        </thead>
        <tbody>
          {leagues.map((l) => (
            <tr key={l.league}>
              <td>{LEAGUE_NAMES[l.league]}</td>
              {l.available ? (
                <>
                  <td>{l.sheet_last_update ?? "Not stated"}</td>
                  <td>{formatDate(l.fetched_at)}</td>
                </>
              ) : (
                <td colSpan={2}>No data yet</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        &quot;Riot last updated&quot; is the date Riot writes on each tab (day/month/year). A
        league whose date is months old may be out of date.
      </p>
    </>
  );
}

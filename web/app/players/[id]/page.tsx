import { getPlayers, getPlayer, getPlayerContract, getTeam, LEAGUE_NAMES, ROLE_LABELS, ROSTER_STATUS_LABELS, RESIDENCY_LABELS, formatDate, labelOrNotStated } from "@/lib/contracts";
import { notFound } from "next/navigation";
import Link from "next/link";

export function generateStaticParams() {
  return getPlayers().map(player => ({ id: player.id }));
}

export default async function PlayerPage(props: PageProps<"/players/[id]">) {
  const { id } = await props.params;
  const player = getPlayer(id);
  if (!player) {
    notFound();
  }
  const contract = getPlayerContract(id);
  if (!contract) {
    return (
      <>
        <h1>{player.handle}</h1>
        <p>Not listed in Riot&apos;s Global Contract Database right now.</p>
      </>
    );
  }
  const team = getTeam(contract.team_id);
  return (
    <>
      <h1>{player.handle}</h1>
      <p>
        <Link href={`/teams/${contract.team_id}`}>{team?.name ?? "Not stated"}</Link> ·{" "}
        {LEAGUE_NAMES[contract.league]}
      </p>

      <table>
        <tbody>
          <tr>
            <th>Role</th>
            <td>{ROLE_LABELS[contract.role]}</td>
          </tr>
          <tr>
            <th>Contract ends</th>
            <td>{contract.end_year ?? "Not stated"}</td>
          </tr>
          <tr>
            <th>Residency</th>
            <td>{labelOrNotStated(RESIDENCY_LABELS, contract.residency)}</td>
          </tr>
          <tr>
            <th>Status</th>
            <td>{labelOrNotStated(ROSTER_STATUS_LABELS, contract.roster_status)}</td>
          </tr>
        </tbody>
      </table>
      <p className="muted">
        From Riot&apos;s Global Contract Database, last checked {formatDate(contract.fetched_at)}
      </p>
      <p className="muted">
        Match history and past teams not on page yet. They will be added later.
      </p>
    </>
  );
}
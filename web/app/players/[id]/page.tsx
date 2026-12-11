import { getPlayers, getPlayer, getPlayerContract, getTeam, ROLE_LABELS, ROSTER_STATUS_LABELS, RESIDENCY_LABELS } from "@/lib/contracts";
import { notFound } from "next/navigation";
import Link from "next/link";

export function generateStaticParams() {
  return getPlayers().map(player => ({ id: player.id }));
}

export default async function PlayerPage(props: PageProps<"/players/[id]">) {
  const { id } = await props.params;
  const player = getPlayer(id);
  const contract = getPlayerContract(id);
  if (!player) {
    notFound();
  }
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
        <Link href={`/teams/${contract.team_id}`}>{team?.name ?? "Not stated"}</Link>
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
            <td>{contract.residency ? RESIDENCY_LABELS[contract.residency] : "Not stated"}</td>
          </tr>
          <tr>
            <th>Status</th>
            <td>{contract.roster_status ? ROSTER_STATUS_LABELS[contract.roster_status] : "Not stated"}</td>
          </tr>
        </tbody>
      </table>
      <p className="muted">
        Match history and past teams not on page yet. They will be added later.
      </p>
    </>
  );
}
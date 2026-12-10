import { getTeams, getTeam, getTeamContracts, LEAGUE_NAMES, ROLE_LABELS, getPlayer, ROSTER_STATUS_LABELS, RESIDENCY_LABELS, formatDate } from "@/lib/contracts";
import { notFound } from "next/navigation";
import Link from "next/link";

// 2. Tell Next.js every team ID
export function generateStaticParams() {
  return getTeams().map(team => ({ id: team.id }));
}

// 3. The page itself
export default async function TeamPage(props: PageProps<"/teams/[id]">) {
  const { id } = await props.params;
  const team = getTeam(id);
  const contracts = getTeamContracts(id);
  if (!team) {
    notFound();
  }
  return (
    <>
      <h1>{team.name}</h1>
      <p className="muted">{team.tag ?? "Not stated"} · {LEAGUE_NAMES[team.league]}</p>

      <table>
        <thead>
          <tr>
            <th>Handle</th>
            <th>Role</th>
            <th>Status</th>
            <th>Contract ends</th>
            <th>Residency</th>
          </tr>
        </thead>
        <tbody>
          {contracts.map((contract) => (
            <tr key={contract.player_id}>
              <td>
                <Link href={`/players/${contract.player_id}`}>{getPlayer(contract.player_id)?.handle}</Link>
              </td>
              <td>{ROLE_LABELS[contract.role]}</td>
              <td>{contract.roster_status ? ROSTER_STATUS_LABELS[contract.roster_status] : "Not stated"}</td>
              <td>{contract.end_year ?? "Not stated"}</td>
              <td>{contract.residency ? RESIDENCY_LABELS[contract.residency] : "Not stated"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <p className="muted"> From Riot&apos;s Global Contract Database, last checked {formatDate(team.fetched_at)}</p>

    </>
  );
}
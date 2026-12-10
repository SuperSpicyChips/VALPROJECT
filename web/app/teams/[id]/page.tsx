import { getTeams, getTeam, getTeamContracts, LEAGUE_NAMES, ROLE_LABELS, getPlayer } from "@/lib/contracts";
import { notFound } from "next/navigation";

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
      <p className="muted">{team.tag ?? "Not stated"} · {LEAGUE_NAMES[team.league] ?? "Not stated"}</p>

      <table>
        <thead>
          <tr>
            <th>Handle</th>
            <th>Role</th>
          </tr>
        </thead>
        <tbody>
          {contracts.map((contract) => (
            <tr key={contract.player_id}>
              <td>{getPlayer(contract.player_id)?.handle}</td>
              <td>{ROLE_LABELS[contract.role]}</td>
            </tr>
          ))}
        </tbody>
      </table>

    </>
  );
}
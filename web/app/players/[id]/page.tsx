import { getPlayers, getPlayer, getPlayerContract, getTeam } from "@/lib/contracts";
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
    </>
  );
}
import { getPlayers, getPlayer } from "@/lib/contracts";
import { notFound } from "next/navigation";


export function generateStaticParams() {
  return getPlayers().map(player => ({ id: player.id }));
}


export default async function PlayerPage(props: PageProps<"/players/[id]">) {
  const { id } = await props.params;
  const player = getPlayer(id);
  if (!player) {
    notFound();
  }
  return (
    <>
      <h1>{player.name}</h1>
    </>
  );
}
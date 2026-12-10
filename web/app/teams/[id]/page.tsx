import {getTeams} from "@/lib/contracts";

// 2. Tell Next.js every team ID
export function generateStaticParams() {
  return getTeams().map(team => ({ id: team.id }));
}

// 3. The page itself
export default async function TeamPage(props: PageProps<"/teams/[id]">) {
  const { id } = await props.params;
  return <h1>{id}</h1>;
}
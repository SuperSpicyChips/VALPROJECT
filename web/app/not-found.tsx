import Link from "next/link";

export default function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <p>
        Try the <Link href="/teams">teams list</Link>.
      </p>
    </>
  );
}

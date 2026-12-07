import type { Route } from "../lib/router";

export default function Home({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>home</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

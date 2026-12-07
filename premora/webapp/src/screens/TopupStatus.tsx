import type { Route } from "../lib/router";

export default function TopupStatus({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>topupStatus</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

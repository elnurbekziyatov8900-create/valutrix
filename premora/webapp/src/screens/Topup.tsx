import type { Route } from "../lib/router";

export default function Topup({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>topup</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

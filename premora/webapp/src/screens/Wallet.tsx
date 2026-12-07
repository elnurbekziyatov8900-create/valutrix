import type { Route } from "../lib/router";

export default function Wallet({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>wallet</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

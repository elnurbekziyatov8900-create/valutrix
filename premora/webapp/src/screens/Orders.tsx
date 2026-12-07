import type { Route } from "../lib/router";

export default function Orders({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>orders</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

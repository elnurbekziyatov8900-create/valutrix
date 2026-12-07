import type { Route } from "../lib/router";

export default function OrderDetail({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>order</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

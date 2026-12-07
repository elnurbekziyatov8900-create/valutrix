import type { Route } from "../lib/router";

export default function Checkout({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>checkout</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

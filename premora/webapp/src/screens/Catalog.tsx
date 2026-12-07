import type { Route } from "../lib/router";

export default function Catalog({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>catalog</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

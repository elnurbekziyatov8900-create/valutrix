import type { Route } from "../lib/router";

export default function NotFound({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>notFound</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

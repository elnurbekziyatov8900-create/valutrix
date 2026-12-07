import type { Route } from "../lib/router";

export default function Profile({ route }: { route: Route }) {
  return (
    <main className="page">
      <h1>profile</h1>
      <p className="muted">{route.path}</p>
    </main>
  );
}

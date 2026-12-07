import "@fontsource/manrope/400.css";
import "@fontsource/manrope/500.css";
import "@fontsource/manrope/600.css";
import "@fontsource/manrope/700.css";
import "@fontsource/manrope/800.css";
import "./styles/tokens.css";
import "./styles/global.css";
import "./styles/winter.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import { Snowfall } from "./components/winter";
import { applySeason, winterOn } from "./lib/season";
import { setupChrome } from "./lib/telegram";

applySeason();
setupChrome();

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      {winterOn() && <Snowfall />}
      <App />
    </StrictMode>,
  );
}

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import RootRouter from "./RootRouter";
import "./theme.css";
import "./styles.css";

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).catch(() => {
      // Silencioso en modo dev si no aplica.
    });
  });
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RootRouter />
  </StrictMode>
);

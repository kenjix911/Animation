import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

// the chosen look before the first paint (Settings → Look), so the app never flashes the default theme
try { document.documentElement.dataset.theme = localStorage.getItem("theme") || "glass"; } catch { /* storage off */ }

// Collected for the self-screenshot test (SS_SHOTS): any runtime error shows up in its report.
const w = window as unknown as { __errors: string[] };
w.__errors = [];
window.addEventListener("error", (e) => w.__errors.push(String(e.message)));
window.addEventListener("unhandledrejection", (e) => w.__errors.push(String(e.reason)));

createRoot(document.getElementById("root")!).render(<App />);

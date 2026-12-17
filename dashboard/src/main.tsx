import "@fontsource-variable/cairo";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./style.css";

createRoot(document.getElementById("root")!).render(<App />);

// failures report themselves: the kind of the error and its place in the code, nothing about the person
let reported = 0;
const report = (kind: unknown, stack: unknown) => {
  if (import.meta.env.DEV || ++reported > 5) return;
  fetch("/api/v1/client-errors", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source: "dashboard", where: location.hash.split("/")[1] || "home", kind: String(kind).slice(0, 200), stack: String(stack ?? "").slice(0, 2500) }) }).catch(() => {});
};
addEventListener("error", (e) => report(e.error?.name ?? "Error", e.error?.stack?.split("\n").slice(1).join("\n")));
addEventListener("unhandledrejection", (e) => { if (e.reason?.name !== "ApiError" && e.reason?.status === undefined) report(e.reason?.name ?? "Rejection", e.reason?.stack?.split("\n").slice(1).join("\n")); });

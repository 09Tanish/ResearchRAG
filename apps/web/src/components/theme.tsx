"use client";

import { Moon, Sun } from "lucide-react";
import { Button } from "./ui/button";

export function Theme() {
  function toggle() {
    const root = document.documentElement;
    const mode = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = mode;
    try { localStorage.setItem("rr-theme", mode); } catch { /* Session-only theme */ }
  }
  return <Button variant="quiet" type="button" className="theme" onClick={toggle}
    aria-label="Toggle light and dark theme" title="Toggle light and dark theme">
    <Moon aria-hidden size={19} /><Sun aria-hidden size={19} />
  </Button>;
}

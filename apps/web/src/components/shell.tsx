"use client";

import { useRef, useState, type ReactNode } from "react";
import { ArrowRight, Boxes, ChevronDown, CircleUser, Files, FolderOpen, LayoutDashboard, LogOut, Menu, Users, X } from "lucide-react";
import type { Workspace } from "../app/account/data";
import { Brand } from "./brand";
import { Theme } from "./theme";
import { Button } from "./ui/button";

const sections = [
  ["dashboard", "Dashboard", LayoutDashboard],
  ["library", "Documents", Files],
  ["collections", "Collections", FolderOpen],
  ["account", "Workspace settings", Users],
  ["profile", "Profile", CircleUser],
] as const;

export type Section = typeof sections[number][0];
export type Context = { spaces: Workspace[]; active?: Workspace; user: {id: string; display_name: string} };

export function Shell({ context, section, children }: {context: Context; section: Section; children: ReactNode}) {
  const { spaces, active, user } = context;
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const scope = active ? "?workspace=" + active.id : "";
  return <div className="shell" onKeyDown={e => {
    if (e.key === "Escape" && open) { setOpen(false); toggle.current?.focus(); }
  }}>
    <a className="skip" href="#content">Skip to content</a>
    <aside className="rail">
      <div className="rail-head"><Brand />
        <Button ref={toggle} className="menu" variant="quiet" aria-label="Navigation"
          aria-expanded={open} aria-controls="navigation" onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </Button>
      </div>
      <div id="navigation" data-open={open}>
        {spaces.length > 0 && <form className="switch" method="get" action={"/" + section}>
          <label htmlFor="workspace">Workspace</label>
          <div className="switch-row">
            <Boxes size={18} aria-hidden />
            <select id="workspace" name="workspace" required defaultValue={active?.id ?? ""}>
              {!active && <option disabled value="">Choose workspace</option>}
              {spaces.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
            <ChevronDown aria-hidden size={14}/>
            <Button variant="quiet" aria-label="Switch workspace" title="Switch workspace"><ArrowRight size={18}/></Button>
          </div>
        </form>}
        <nav aria-label="Main">
          {sections.map(([path, label, Icon]) => {
            if (!active && path !== "account" && path !== "profile") return null;
            return <a key={path} href={"/" + path + scope} aria-current={section === path ? "page" : undefined}>
              <Icon aria-hidden size={18}/>{label}
            </a>;
          })}
        </nav>
        <div className="rail-bottom">
          <a className="person" href={"/profile" + scope}>
            <span className="avatar" aria-hidden>{user.display_name.slice(0,1).toUpperCase()}</span>
            <span>{user.display_name}<small>{active?.role ?? "My profile"}</small></span>
          </a>
        </div>
      </div>
    </aside>
    <div className="stage">
      <header className="top"><span>{active?.name ?? "ResearchRAG"}</span>
        <Theme />
        <form action="/session" method="post"><Button variant="quiet" name="action" value="logout"><LogOut size={16}/>Sign out</Button></form>
      </header>
      <main className="account" id="content" tabIndex={-1}>{children}</main>
    </div>
  </div>;
}

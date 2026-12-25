"use client";

import { useEffect, useRef } from "react";

export default function Renew() {
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    const node = form.current;
    if (!node || node.dataset.submitted) return;
    node.dataset.submitted = "true";
    node.querySelector("input[name=destination]")?.setAttribute("value", location.pathname + location.search);
    node.submit();
  }, []);
  return <main className="notice"><form action="/session" method="post" ref={form}>
    <input type="hidden" name="action" value="refresh" />
    <input type="hidden" name="destination" />
    <button>Resume session</button>
  </form></main>;
}

"use client";
export default function ErrorPage({reset}: {reset: () => void}) {
  return <main className="notice"><h1>Couldn’t load this page</h1>
    <p role="alert">Check your connection and try again.</p>
    <button onClick={reset}>Try again</button> <a href="/account">Workspaces</a>
  </main>;
}

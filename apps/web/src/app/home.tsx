import { Brand } from "../components/brand";
import { Theme } from "../components/theme";
import Link from "next/link";

const labels = {
  login: "Sign in", signup: "Create account", verify: "Verify email",
  recover: "Send recovery code", reset: "Reset password",
};

export function Home({ mode = "login", error, reset }: { mode?: keyof typeof labels; error?: string; reset?: string }) {
  const code = mode === "reset" || mode === "verify";
  return (
    <main className="welcome">
      <header><Brand/><Theme/></header>
      <section className="entry">
        <div>
          <small>Document intelligence</small>
          <h1>Research you can trace <em>back to the source.</em></h1>
          <p>Organize research drafts, build collections and choose who can read or edit each document.</p>
        </div>
        <form key={mode} action="/session" method="post" className="panel">
          <h2>{labels[mode]}</h2>
          {error && <p role="alert">{error === "logout" ? "Local cookies cleared. Server sign-out could not be confirmed." : error === "service" ? "Service unavailable. Try again." : "Unable to continue. Check your details and try again."}</p>}
          {reset && <p>Password changed. Sign in again.</p>}
          {code && <p>Enter your email and the six-digit code sent to it.</p>}
          <label>Email<input name="email" type="email" autoComplete="email" required /></label>
          {code && <label>Verification code<input name="code" inputMode="numeric" pattern="[0-9]{6,10}" autoComplete="one-time-code" required /></label>}
          {mode !== "recover" && mode !== "verify" && <label>{mode === "login" ? "Password" : "New password (12+ characters)"}<input name="password" type="password" minLength={mode === "login" ? 1 : 12} autoComplete={mode === "login" ? "current-password" : "new-password"} required /></label>}
          <button name="action" value={mode}>{labels[mode]}</button>
          {mode === "login" ? <nav><Link href="/?mode=signup">Create account</Link><Link href="/?mode=recover">Forgot password?</Link></nav> : <Link href="/">Back to sign in</Link>}
        </form>
      </section>
      <footer>Development preview</footer>
    </main>
  );
}

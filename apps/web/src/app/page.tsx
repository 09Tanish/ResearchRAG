import { Home } from "./home";

export default async function Page({ searchParams }: {
  searchParams: Promise<{mode?: string; error?: string; reset?: string}>;
}) {
  const { mode, error, reset } = await searchParams;
  const action = mode === "signup" || mode === "verify" || mode === "reset" || mode === "recover" ? mode : "login";
  return <Home mode={action} error={error} reset={reset} />;
}

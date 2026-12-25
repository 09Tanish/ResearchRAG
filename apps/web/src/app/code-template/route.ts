export function GET() {
  return new Response("<p>Your ResearchRAG verification code is <strong>{{ .Token }}</strong>. Do not share it.</p>", {
    headers: { "Content-Type": "text/html" },
  });
}

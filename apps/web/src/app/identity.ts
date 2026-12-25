import "server-only";

export const origin = process.env.APP_ORIGIN ?? "http://localhost:3000";
export const secure = origin.startsWith("https:");
export const prefix = secure ? "__Host-rr-" : "rr-";
export const api = process.env.API_URL ?? "http://127.0.0.1:8000";
export const auth = process.env.AUTH_URL ?? "http://127.0.0.1:9999";

export function profile(token: string) {
  return fetch(api + "/api/v1/me", {
    headers: { Authorization: "Bearer " + token },
    cache: "no-store", redirect: "error", signal: AbortSignal.timeout(6000),
  });
}

const DEVELOPMENT_API_BASE_URL = "http://localhost:8000/api";

export function resolveApiBaseUrl(value: string | undefined, isDevelopment: boolean): string {
  const configured = value?.trim();
  if (!configured) {
    if (isDevelopment) return DEVELOPMENT_API_BASE_URL;
    throw new Error("VITE_API_BASE_URL must be configured for a production build.");
  }

  let url: URL;
  try {
    url = new URL(configured);
  } catch {
    throw new Error("VITE_API_BASE_URL must be a valid HTTP(S) URL.");
  }

  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
    throw new Error("VITE_API_BASE_URL must be a plain HTTP(S) API URL.");
  }
  if (url.pathname.replace(/\/$/, "") !== "/api") {
    throw new Error("VITE_API_BASE_URL must include the backend /api path.");
  }
  if (!isDevelopment && url.protocol !== "https:") {
    throw new Error("VITE_API_BASE_URL must use HTTPS for a production build.");
  }

  return url.toString().replace(/\/$/, "");
}

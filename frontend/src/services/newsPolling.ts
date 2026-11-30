export const NEWS_REFRESH_INTERVAL_MS = 5 * 60 * 1000;

/** Start one immediate load followed by one interval; returns deterministic cleanup. */
export function startNewsPolling(
  load: (refresh: boolean) => Promise<void>,
  intervalMs = NEWS_REFRESH_INTERVAL_MS,
) {
  let stopped = false;
  const run = (refresh: boolean) => {
    if (!stopped) void load(refresh);
  };

  run(false);
  const intervalId = window.setInterval(() => run(true), intervalMs);
  return () => {
    stopped = true;
    window.clearInterval(intervalId);
  };
}

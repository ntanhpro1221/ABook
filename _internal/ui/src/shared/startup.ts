import { useEffect } from "react";

/** Match the first content/error branch actually rendered by App. */
export function startupCanReveal(info: { remote?: boolean } | undefined, voiceReady: boolean, infoError: unknown, preferencesError: unknown): boolean {
  return Boolean(info ? info.remote || voiceReady || preferencesError : infoError);
}

/** Keep browser chrome on the brand color until the startup fade finishes. */
export function syncThemeColor(): void {
  if (document.getElementById("startup")) return;
  const background = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((meta) => { meta.content = background; });
}

export function revealStartup(): (() => void) | undefined {
  const cover = document.getElementById("startup");
  if (!cover) return;
  const remove = () => { cover.remove(); syncThemeColor(); };
  const ended = (event: TransitionEvent) => { if (event.target === cover && event.propertyName === "opacity") remove(); };
  cover.addEventListener("transitionend", ended);
  const frame = requestAnimationFrame(() => { cover.dataset.ready = ""; });
  // Background tabs may suppress transitionend.
  const timer = window.setTimeout(remove, 1000);
  return () => {
    cancelAnimationFrame(frame);
    window.clearTimeout(timer);
    cover.removeEventListener("transitionend", ended);
  };
}

export function useStartupReveal(ready: boolean): void {
  useEffect(() => (ready ? revealStartup() : undefined), [ready]);
}

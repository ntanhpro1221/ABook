// @vitest-environment happy-dom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("../studio/api", () => ({ api: vi.fn(), mediaUrl: (path: string) => path }));
vi.mock("../listen/EditBook", () => ({ useBookMusic: () => ({ change: { mutate: vi.fn(), isPending: false } }) }));
vi.mock("../listen/MyMusic", () => ({ MyMusicSection: () => null }));
import { MusicViewport, PreviewBar } from "./MusicScreen";
import type { LibraryPreview } from "./preview";
import { TooltipProvider } from "../shared/ui";

const roots: { unmount: () => void; host: HTMLElement }[] = [];
afterEach(async () => {
  for (const { unmount, host } of roots.splice(0)) { await act(async () => unmount()); host.remove(); }
  vi.restoreAllMocks();
});

it.each(["light", "dark"])("reserves a footer outside the scrolling list in %s", async (theme) => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const host = document.createElement("div");
  host.dataset.theme = theme;
  host.style.overflowY = "auto";
  Object.defineProperty(host, "clientHeight", { value: 600 });
  vi.spyOn(host, "getBoundingClientRect").mockReturnValue({ top: 0 } as DOMRect);
  document.body.append(host);
  const preview = { playing: { link: "fixture", title: "Long preview ".repeat(19) }, error: "", stop: vi.fn() } as unknown as LibraryPreview;
  const root = createRoot(host);
  roots.push({ unmount: () => root.unmount(), host });
  await act(async () => root.render(<TooltipProvider><MusicViewport footer={<PreviewBar preview={preview} onOpen={vi.fn()} docked />}><ul><li>Last complete track title</li></ul></MusicViewport></TooltipProvider>));
  const viewport = host.querySelector<HTMLElement>("[data-music-viewport]")!;
  const scroll = host.querySelector<HTMLElement>("[data-music-scroll]")!;
  const footer = host.querySelector<HTMLElement>("[data-music-footer]")!;
  expect(viewport.style.height).toBe("600px");
  expect(scroll.parentElement).toBe(viewport);
  expect(footer.parentElement).toBe(viewport);
  expect(scroll.contains(footer)).toBe(false);
  expect(scroll.className).toContain("overflow-y-auto");
  expect(footer.className).toContain("shrink-0");
  expect(footer.querySelector(".sticky")).toBeNull();
  expect(footer.textContent).toContain(preview.playing!.title);
});

// @vitest-environment happy-dom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { revealStartup, startupCanReveal, syncThemeColor } from "./startup";

let dispose: (() => void) | undefined;
beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => window.setTimeout(() => callback(0), 16));
  vi.stubGlobal("cancelAnimationFrame", (id: number) => window.clearTimeout(id));
  document.head.innerHTML = '<meta name="theme-color" content="brand">';
  document.body.innerHTML = '<div id="root">First content</div><div id="startup"><img alt="" /></div>';
  document.documentElement.style.setProperty("--bg", "content-color");
});
afterEach(() => {
  dispose?.();
  dispose = undefined;
  vi.useRealTimers();
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
  document.head.innerHTML = "";
  document.documentElement.removeAttribute("style");
});

function transition(target: Element, propertyName: string): void {
  const event = new Event("transitionend", { bubbles: true });
  Object.defineProperty(event, "propertyName", { value: propertyName });
  target.dispatchEvent(event);
}

it("keeps branding when preferences fail before the app information arrives", () => {
  expect(startupCanReveal(undefined, false, null, new Error("preferences"))).toBe(false);
});

it("does not expose a loading frame when cached app information has a refresh error", () => {
  expect(startupCanReveal({ remote: false }, false, new Error("refresh"), null)).toBe(false);
});

it("reveals rendered error branches and ready local/remote content", () => {
  expect(startupCanReveal(undefined, false, new Error("app"), null)).toBe(true);
  expect(startupCanReveal({ remote: false }, false, null, new Error("preferences"))).toBe(true);
  expect(startupCanReveal({ remote: false }, true, null, null)).toBe(true);
  expect(startupCanReveal({ remote: true }, false, null, null)).toBe(true);
});

it("keeps the startup surface and browser color until the opacity fade ends", () => {
  const cover = document.getElementById("startup")!;
  dispose = revealStartup();
  syncThemeColor();
  expect(document.querySelector("meta")!.content).toBe("brand");
  expect(cover.hasAttribute("data-ready")).toBe(false);
  vi.advanceTimersByTime(16);
  expect(cover.hasAttribute("data-ready")).toBe(true);
  expect(cover.isConnected).toBe(true);
  transition(cover.querySelector("img")!, "opacity");
  transition(cover, "transform");
  expect(cover.isConnected).toBe(true);
  transition(cover, "opacity");
  expect(cover.isConnected).toBe(false);
  expect(document.querySelector("meta")!.content).toBe("content-color");
});

it("retires a background-tab cover even without transitionend", () => {
  dispose = revealStartup();
  vi.advanceTimersByTime(1000);
  expect(document.getElementById("startup")).toBeNull();
});

it("cancels pending work on cleanup and can restart for a strict-mode remount", () => {
  revealStartup()?.();
  vi.advanceTimersByTime(1100);
  expect(document.getElementById("startup")!.hasAttribute("data-ready")).toBe(false);
  dispose = revealStartup();
  vi.advanceTimersByTime(1000);
  expect(document.getElementById("startup")).toBeNull();
});

it("has no side effects after the startup cover is gone", () => {
  document.getElementById("startup")!.remove();
  expect(revealStartup()).toBeUndefined();
  syncThemeColor();
  expect(document.querySelector("meta")!.content).toBe("content-color");
});

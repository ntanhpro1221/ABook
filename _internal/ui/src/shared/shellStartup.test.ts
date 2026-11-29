// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, expect, it, vi } from "vitest";

const shell = resolve(import.meta.dirname, "../../../shell");
const source = readFileSync(resolve(shell, "src-tauri/src/chrome.js"), "utf8");
const css = readFileSync(resolve(shell, "loading/startup.generated.css"), "utf8");
const rust = readFileSync(resolve(shell, "src-tauri/src/chrome.rs"), "utf8");
const observers: MutationObserver[] = [];
const BrowserMutationObserver = window.MutationObserver;

afterEach(() => {
  observers.forEach((observer) => observer.disconnect());
  observers.length = 0;
  vi.unstubAllGlobals();
  document.documentElement.querySelectorAll(":scope > style").forEach((style) => style.remove());
  delete document.documentElement.dataset.theme;
  delete document.documentElement.dataset.nativeChrome;
  document.head.innerHTML = "";
  document.body.innerHTML = "";
  delete (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__;
  delete (window as unknown as Record<string, unknown>).__ABOOK_CHROME__;
  delete (window as unknown as Record<string, unknown>).__ABOOK_BOOT_THEME__;
});

it("keeps native and HTML surfaces branded until the startup cover retires", async () => {
  let delivered: (records: MutationRecord[]) => void = () => {};
  const invoke = vi.fn().mockResolvedValue({});
  (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__ = { invoke };
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  vi.stubGlobal("requestAnimationFrame", () => 1);
  vi.stubGlobal("ResizeObserver", class { observe() {} });
  vi.stubGlobal("MutationObserver", class extends BrowserMutationObserver {
    constructor(callback: MutationCallback) {
      super((records, observer) => {
        callback(records, observer);
        delivered(records);
      });
      observers.push(this);
    }
  });
  document.body.innerHTML = '<div id="startup"></div>';
  new Function(source.replace("__BOOT_THEME__", '"dark"').replace("__CHROME_CSS__", '""').replace("__STARTUP_CSS__", JSON.stringify(css)))();
  document.dispatchEvent(new Event("DOMContentLoaded"));
  expect(document.documentElement.querySelector(":scope > style")!.textContent).toContain("background:var(--icon-background)");
  expect(invoke).toHaveBeenCalledWith("window_action", { action: "ready", payload: { theme: "dark", startup: true } });
  const themeChanged = new Promise<void>((resolve) => {
    delivered = (records) => {
      if (records.some((record) => record.target === document.documentElement && record.attributeName === "data-theme")) resolve();
    };
  });
  document.documentElement.dataset.theme = "light";
  await themeChanged;
  expect(invoke).toHaveBeenLastCalledWith("window_action", { action: "theme", payload: { theme: "light", startup: true } });
  const coverRetired = new Promise<void>((resolve) => {
    delivered = (records) => {
      if (records.some((record) => record.type === "childList") && !document.getElementById("startup")) resolve();
    };
  });
  document.getElementById("startup")!.remove();
  await coverRetired;
  expect(invoke).toHaveBeenLastCalledWith("window_action", { action: "theme", payload: { theme: "light", startup: false } });
});

it("resolves native startup color from the shared token source", () => {
  expect(rust).toContain('include_str!("../../../ui_design/tokens.json")');
  expect(rust).toContain('tokens["brand"]["iconBackground"]');
  expect(rust).toContain('include_str!("../../loading/startup.generated.css")');
});

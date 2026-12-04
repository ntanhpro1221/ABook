// @vitest-environment happy-dom
import { act, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { usePresence } from "./motion";

let root: Root, host: HTMLDivElement;
function View({ open, completion }: { open: boolean; completion: Promise<void> | null }) {
  const animation = useRef(completion);
  animation.current = completion;
  const presence = usePresence(open, 340, animation);
  return presence.mounted ? <section data-state={presence.state} onAnimationEnd={presence.onAnimationEnd} /> : null;
}
function pending() {
  let finish!: () => void;
  const promise = new Promise<void>(resolve => { finish = resolve; });
  return { promise, finish };
}
beforeEach(() => {
  vi.useFakeTimers();
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => {
  await act(() => root.unmount()); host.remove(); vi.useRealTimers();
});

it("keeps a delayed WAAPI exit mounted beyond the CSS fallback until its rendered completion", async () => {
  const animation = pending();
  await act(() => root.render(<View open completion={null} />));
  await act(() => root.render(<View open={false} completion={animation.promise} />));
  await act(() => vi.advanceTimersByTime(1000));
  expect(host.querySelector("section")?.dataset.state).toBe("closed");
  await act(() => host.querySelector("section")!.dispatchEvent(new Event("animationend", { bubbles: true })));
  expect(host.querySelector("section")).not.toBeNull();
  await act(() => animation.finish());
  expect(host.querySelector("section")).toBeNull();
});

it("an earlier exit completion cannot remove a reopened layer or its next exit", async () => {
  const first = pending(), second = pending();
  await act(() => root.render(<View open completion={null} />));
  await act(() => root.render(<View open={false} completion={first.promise} />));
  await act(() => root.render(<View open completion={null} />));
  await act(() => root.render(<View open={false} completion={second.promise} />));
  await act(() => first.finish());
  expect(host.querySelector("section")).not.toBeNull();
  await act(() => second.finish());
  expect(host.querySelector("section")).toBeNull();
});

it("retains the existing bounded fallback when there is no WAAPI animation", async () => {
  await act(() => root.render(<View open completion={null} />));
  await act(() => root.render(<View open={false} completion={null} />));
  await act(() => vi.advanceTimersByTime(419));
  expect(host.querySelector("section")).not.toBeNull();
  await act(() => vi.advanceTimersByTime(1));
  expect(host.querySelector("section")).toBeNull();
});

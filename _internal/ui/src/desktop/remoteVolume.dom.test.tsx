// @vitest-environment happy-dom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { RemoteVolume } from "./RemotePhone";

it("commits keyboard volume to the remote target and blocks duplicate commands while pending", async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const host = document.createElement("div"); document.body.append(host);
  const root = createRoot(host); const commit = vi.fn();
  try {
    await act(() => root.render(<RemoteVolume value={30} disabled={false} onCommit={commit} />));
    const slider = host.querySelector<HTMLElement>('[role="slider"]')!;
    expect(slider.getAttribute("aria-valuenow")).toBe("30");
    await act(() => slider.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true })));
    expect(commit).toHaveBeenCalledWith(31);
    await act(() => root.render(<RemoteVolume value={31} disabled onCommit={commit} />));
    commit.mockClear();
    await act(() => slider.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true })));
    expect(commit).not.toHaveBeenCalled();
  } finally { await act(() => root.unmount()); host.remove(); }
});

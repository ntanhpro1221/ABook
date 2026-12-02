// @vitest-environment happy-dom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MotionHashRouter } from "@/shared/MotionRouter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TooltipProvider } from "@/shared/ui";
import { S } from "@/shared/strings.generated";
import { PackageRecordingReviewProvider, usePackageRecordingReview } from "./PackageRecordingReview";

let root: Root, host: HTMLDivElement, client: QueryClient;
const keep = vi.fn(), replace = vi.fn();
function OpenFile() {
  const ask = usePackageRecordingReview();
  return <button onClick={() => ask({ title: "Different recording", keep, replace })}>Import</button>;
}
beforeEach(async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.spyOn(HTMLElement.prototype, "animate").mockImplementation(() => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation);
  keep.mockReset(); replace.mockReset(); replace.mockResolvedValue(undefined);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
  client = new QueryClient();
  await act(() => root.render(<QueryClientProvider client={client}><MotionHashRouter><TooltipProvider><PackageRecordingReviewProvider><OpenFile /></PackageRecordingReviewProvider></TooltipProvider></MotionHashRouter></QueryClientProvider>));
});
afterEach(async () => { await act(() => root.unmount()); client.clear(); document.body.replaceChildren(); vi.restoreAllMocks(); });
async function click(text: string) {
  const button = Array.from(document.querySelectorAll("button")).find(node => node.textContent === text);
  expect(button).toBeDefined();
  await act(() => button!.click());
}
it("keeps the current audio until an explicit replacement, and opens it with Keep", async () => {
  await click("Import");
  expect(replace).not.toHaveBeenCalled();
  await click(S.s_giu_nguyen_1b550a12);
  expect(keep).toHaveBeenCalledOnce(); expect(replace).not.toHaveBeenCalled();
});
it("retains the decision after a failed write and allows retry", async () => {
  replace.mockRejectedValueOnce(new Error("Disk unavailable"));
  await click("Import"); await click(S.s_thay_bang_file_nay_3140e07e);
  expect(document.querySelector('[role="dialog"]')).not.toBeNull();
  await click(S.s_thay_bang_file_nay_3140e07e);
  expect(replace).toHaveBeenCalledTimes(2); expect(keep).not.toHaveBeenCalled();
});

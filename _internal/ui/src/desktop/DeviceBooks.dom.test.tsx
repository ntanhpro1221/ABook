// @vitest-environment happy-dom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, it, vi } from "vitest";
import { DeviceBooks } from "./DeviceBooks";
import { api } from "@/studio/api";
import { TooltipProvider } from "@/shared/ui";
import { eventually } from "@/testing/eventually";
import { S } from "@/shared/strings.generated";

vi.mock("@/studio/api", async (original) => ({ ...await original<typeof import("@/studio/api")>(), api: vi.fn() }));

it("groups books by identity and controls the same resumable download job in each row", async () => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  const animate = vi.spyOn(HTMLElement.prototype, "animate").mockImplementation(() => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation);
  const host = document.createElement("div"); document.body.append(host); const root = createRoot(host);
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
  client.setQueryData(["devices", "library"], [
    { id: "book-a", title: "Original fixture A", remote: { device: "a", computer: "Peer A" } },
    { id: "book-b", title: "Original fixture B", remote: { device: "b", computer: "Peer B" } },
  ]);
  const idle = { state: "none", files: 2, filesDone: 0, bytes: 100, bytesDone: 0, error: "" };
  vi.mocked(api).mockImplementation(async (_path, options) => options?.method === "POST"
    ? { ...idle, state: "running", bytesDone: 100, filesDone: 1 } : options?.method === "DELETE"
      ? { ...idle, state: "cancelled", bytesDone: 100, filesDone: 1 } : idle);
  try {
    await act(() => root.render(<MemoryRouter><QueryClientProvider client={client}><TooltipProvider><DeviceBooks device="a" /></TooltipProvider></QueryClientProvider></MemoryRouter>));
    expect(host.textContent).toContain("Original fixture A"); expect(host.textContent).not.toContain("Original fixture B");
    expect(host.querySelector("a")?.getAttribute("href")).toBe("/book/book-a");
    const start = [...host.querySelectorAll<HTMLButtonElement>("button")].find(button => button.textContent === S.s_tai_ve_may_41e0b494)!;
    await act(() => start.click());
    await eventually(() => expect(host.textContent).toContain("99%"));
    expect(api).toHaveBeenCalledWith("/api/listen/books/book-a/download", { method: "POST" });
    const cancel = host.querySelector<HTMLButtonElement>("button")!;
    await act(() => cancel.click());
    await eventually(() => expect(api).toHaveBeenCalledWith("/api/listen/books/book-a/download", { method: "DELETE" }));
  } finally { await act(() => root.unmount()); host.remove(); client.clear(); animate.mockRestore(); }
});

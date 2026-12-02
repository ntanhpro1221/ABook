// @vitest-environment happy-dom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { RemoteDevicesPanel } from "./RemoteDevicesPanel";
import { api } from "@/studio/api";
import { S } from "@/shared/strings.generated";
import { TooltipProvider } from "@/shared/ui";
import type { ReactNode } from "react";
import { eventually } from "@/testing/eventually";

vi.mock("@/studio/api", async (original) => ({ ...await original<typeof import("@/studio/api")>(), api: vi.fn() }));
vi.mock("@/shared/SettingsNav", () => ({ SettingsBlock: ({ children }: { children: ReactNode }) => <div>{children}</div> }));
vi.mock("@/listen/PlayerViews", () => ({ RemoteSleepMenu: () => null, speedLabel: (rate: number) => `${rate}×` }));
vi.mock("@/listen/player", () => ({ usePlayer: () => ({ track: null }) }));
vi.mock("@/listen/clock", () => ({ useClockReader: () => () => ({ time: 0 }) }));
vi.mock("@/listen/source", () => ({ useListenBook: () => ({ data: undefined }) }));
let host: HTMLDivElement, root: ReturnType<typeof createRoot>, client: QueryClient;
const phone = { device: "test-phone", name: "Phone A", kind: "phone", via: "remote", bookId: "test-book", bookTitle: "Original fixture",
  chapterId: 1, chapterTitle: "Chapter 1", position: 0, duration: 300, playing: true, buffering: false, rate: 1,
  books: [], stream: true, acks: [] as { id: string; ok: boolean; message: string }[], age: 0, known: false };
beforeEach(() => {
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.spyOn(HTMLElement.prototype, "animate").mockImplementation(() => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation);
  client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  client.setQueryData(["remote"], { receivedAt: Date.now(), phones: [phone, { ...phone, device: "idle", name: "Idle speaker", via: "cast", bookId: "", chapterId: null }] });
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(() => root.unmount()); host.remove(); client.clear(); vi.restoreAllMocks(); });
async function render() { await act(() => root.render(<QueryClientProvider client={client}><TooltipProvider><RemoteDevicesPanel /></TooltipProvider></QueryClientProvider>)); }

it("keeps idle devices visible and waits for the phone acknowledgement before accepting another command", async () => {
  vi.mocked(api).mockResolvedValue({ id: "command-one" });
  await render();
  expect(host.textContent).toContain("Idle speaker");
  expect(host.textContent).toContain(S.s_chua_co_gi_adba6b1d);
  const row = host.querySelector<HTMLElement>('section[aria-label="Phone A"]')!;
  const pause = [...row.querySelectorAll<HTMLButtonElement>("button")].find(button => button.textContent === S.s_tam_dung_67635815)!;
  await act(() => pause.click());
  expect(api).toHaveBeenCalledWith("/api/remote/test-phone", { method: "POST", body: { action: "pause" } });
  expect(row.textContent).toContain(S.s_dang_cho_4257d45b);
  expect([...row.querySelectorAll<HTMLButtonElement>("button")].every(button => button.disabled)).toBe(true);
  await act(() => client.setQueryData(["remote"], { receivedAt: Date.now(), phones: [{ ...phone, playing: false,
    acks: [{ id: "command-one", ok: false, message: "Renderer unavailable" }] }] }));
  await eventually(() => expect(row.querySelector('[role="alert"]')?.textContent).toBe("Renderer unavailable"));
  expect(host.querySelector('section[aria-label="Phone A"]')).toBe(row);
  expect(row.querySelector('[role="alert"]')?.textContent).toBe("Renderer unavailable");
  expect([...row.querySelectorAll<HTMLButtonElement>("button")].every(button => !button.disabled)).toBe(true);
});

it("shows transport errors and leaves retry available", async () => {
  vi.mocked(api).mockRejectedValue(new Error("Connection refused"));
  await render();
  const pause = [...host.querySelectorAll<HTMLButtonElement>("button")].find(button => button.textContent === S.s_tam_dung_67635815)!;
  await act(() => pause.click());
  expect(host.querySelector('section [role="alert"]')?.textContent).toBe("Connection refused");
  expect(pause.disabled).toBe(false);
});

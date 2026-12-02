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
const playback = vi.hoisted(() => ({ current: { track: null } as Partial<import("@/listen/player").PlayerValue> }));
vi.mock("@/listen/player", () => ({ usePlayer: () => playback.current }));
vi.mock("@/listen/clock", () => ({ useClockReader: () => () => ({ time: 0 }) }));
vi.mock("@/listen/source", () => ({ useListenBook: () => ({ data: undefined }) }));
let host: HTMLDivElement, root: ReturnType<typeof createRoot>, client: QueryClient;
const phone = { device: "test-phone", name: "Phone A", kind: "phone", via: "remote", bookId: "test-book", bookTitle: "Original fixture",
  chapterId: 1, chapterTitle: "Chapter 1", position: 0, duration: 300, playing: true, buffering: false, rate: 1,
  books: [], stream: true, acks: [] as { id: string; ok: boolean; message: string }[], age: 0, known: false };
beforeEach(() => {
  playback.current = { track: null };
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
  vi.spyOn(HTMLElement.prototype, "animate").mockImplementation(() => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation);
  client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  client.setQueryData(["remote"], { receivedAt: 1_000, phones: [phone, { ...phone, device: "idle", name: "Idle speaker", via: "cast", bookId: "", chapterId: null }] });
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
  await act(() => client.setQueryData(["remote"], { receivedAt: 1_000, phones: [{ ...phone, playing: false,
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

it("review: a queued handoff must keep local playback available until the phone ACKs", async () => {
  const close = vi.fn(), resume = vi.fn();
  playback.current = { track: {bookId: "old-book", chapterId: 1, recordId: "record-a", bookTitle: "Old", chapterTitle: "One", narrator: "Fixture"},
    playing: true, pause: vi.fn(), close, resume };
  vi.mocked(api).mockResolvedValue({id: "queued-load"});
  await render();
  const load = [...host.querySelectorAll<HTMLButtonElement>("button")].find(button => button.textContent?.includes("Phone A"))!;
  await act(() => { load.click(); });
  await act(() => client.setQueryData(["remote"], { receivedAt: 1_000, phones: [{ ...phone,
    acks: [{id: "queued-load", ok: false, message: "Chapter not available"}] }] }));
  await eventually(() => expect(host.querySelector('section [role="alert"]')?.textContent).toBe("Chapter not available"));
  expect(close).not.toHaveBeenCalled();
  expect(resume).toHaveBeenCalled();
});

it("review: an old handoff reply must not close a newly selected local book", async () => {
  let resolve!: (value: {id: string}) => void;
  vi.mocked(api).mockImplementation(() => new Promise(done => { resolve = done as typeof resolve; }));
  const close = vi.fn();
  playback.current = { track: {bookId: "old-book", chapterId: 1, recordId: "record-a", bookTitle: "Old", chapterTitle: "One", narrator: "Fixture"},
    playing: true, pause: vi.fn(), close, resume: vi.fn() };
  client.setQueryData(["remote"], {receivedAt: 1_000, phones: [{ ...phone, via: "cast" }]});
  await render();
  const load = [...host.querySelectorAll<HTMLButtonElement>("button")].find(button => button.textContent?.includes("Phone A"))!;
  expect(load).toBeTruthy();
  await act(() => { load.click(); });
  // The UI remains usable while a slow renderer accepts the old book. Opening
  // another local book changes the same shared player before the reply arrives.
  playback.current = {...playback.current, track: {bookId: "new-book", chapterId: 2, recordId: "record-b", bookTitle: "New", chapterTitle: "Two", narrator: "Fixture"}};
  await render();
  await act(() => { resolve({id: "old-command"}); });
  await eventually(() => expect(close).not.toHaveBeenCalled());
});

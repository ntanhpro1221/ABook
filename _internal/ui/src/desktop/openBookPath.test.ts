// Kiểm lệnh gốc; trình bày và Back của toast kiểm riêng trong layoutC11.dom.test.tsx.
vi.mock("@/shared/ToastDetails", () => ({ prepareToast: (args: unknown[]) => args }));
import { beforeAll, expect, it, vi } from "vitest";
import { ReadCancelled, readSessions } from "@/listen/importQueue";
import { eventually } from "@/testing/eventually";

const mocks = vi.hoisted(() => ({ navigate: vi.fn(), invalidate: vi.fn(), api: vi.fn(), success: vi.fn(), error: vi.fn(), warning: vi.fn(), review: vi.fn() }));
vi.mock("react", async (original) => ({ ...await original<typeof import("react")>(), useCallback: (callback: unknown) => callback }));
vi.mock("react-router", async (original) => ({ ...await original<typeof import("react-router")>(), useNavigate: () => mocks.navigate }));
vi.mock("@tanstack/react-query", async (original) => ({ ...await original<typeof import("@tanstack/react-query")>(), useQueryClient: () => ({ invalidateQueries: mocks.invalidate }) }));
vi.mock("@/studio/api", async (original) => ({ ...await original<typeof import("@/studio/api")>(), api: mocks.api }));
vi.mock("./PackageRecordingReview", async (original) => ({ ...await original<typeof import("./PackageRecordingReview")>(), usePackageRecordingReview: () => mocks.review }));
vi.mock("sonner", async (original) => ({ ...await original<typeof import("sonner")>(), toast: Object.assign(vi.fn(), { message: vi.fn(), success: mocks.success, error: mocks.error, warning: mocks.warning }) }));

// App kéo theo gần cả giao diện: lần nạp đầu khi chạy cả bộ test song song từng quá 5 giây (hạn mặc định của một test) - nạp trước, ngoài hạn ấy.
beforeAll(async () => {
  await import("./App");
}, 60_000);

it.each(["older", "conflict"])("asks before replacing a %s recording and sends confirmation only after the explicit choice", async (how) => {
  vi.clearAllMocks();
  mocks.api.mockResolvedValueOnce({ id: "book", how, source: "old.abook" });
  const { useOpenBookPath } = await import("./App");
  await useOpenBookPath()("old.abook");
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.api).toHaveBeenCalledTimes(1);
  expect(mocks.warning).not.toHaveBeenCalled();
  expect(mocks.review).toHaveBeenCalledOnce();
  const choice = mocks.review.mock.calls[0][0];
  expect(choice.title).toBe(how === "older" ? "File này cũ hơn bản đang có" : "File này có bản thu khác");
  expect(mocks.api).toHaveBeenCalledTimes(1);
  mocks.api.mockResolvedValueOnce({ id: "book", how: "updated" });
  await choice.replace();
  await eventually(() => expect(mocks.navigate).toHaveBeenCalledWith("/book/book"));
  expect(mocks.api).toHaveBeenLastCalledWith("/api/listen/open-book-file", { method: "POST", body: { path: "old.abook", allowOlder: true } });
});

it.each(["older", "conflict"])("keeps a %s recording without sending a replacement request", async (how) => {
  vi.clearAllMocks();
  mocks.api.mockResolvedValueOnce({ id: "book", how, source: "old.abook" });
  const { useOpenBookPath } = await import("./App");
  await useOpenBookPath()("old.abook");
  mocks.review.mock.calls[0][0].keep();
  expect(mocks.navigate).toHaveBeenCalledWith("/book/book");
  expect(mocks.api).toHaveBeenCalledTimes(1);
  expect(mocks.success).not.toHaveBeenCalled();
});

it.each([{ id: null, error: "Replacement refused" }, { id: null }])("does not navigate or report success for an invalid replacement result", async (result) => {
  vi.clearAllMocks();
  mocks.api.mockResolvedValueOnce({ id: "book", how: "conflict", source: "old.abook" });
  const { useOpenBookPath } = await import("./App");
  await useOpenBookPath()("old.abook");
  mocks.api.mockResolvedValueOnce(result);
  await expect(mocks.review.mock.calls[0][0].replace()).rejects.toBeInstanceOf(Error);
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.success).not.toHaveBeenCalled();
});

it.each([
  [{ id: "late", how: "new" }, ["listen"]],
  [{ id: "late", how: "studio" }, ["library"]],
])("does not navigate or toast when the API returns after the dialog closed, but the library still shows the imported book", async (book, key) => {
  vi.clearAllMocks();
  let resolve!: (book: unknown) => void;
  mocks.api.mockReturnValue(new Promise((done) => { resolve = done; }));
  const { useOpenBookPath } = await import("./App");
  const sessions = readSessions();
  const opening = useOpenBookPath()("a.abook", sessions.start());
  sessions.cancel();
  resolve(book);
  await expect(opening).rejects.toBeInstanceOf(ReadCancelled);
  expect(mocks.navigate).not.toHaveBeenCalled();
  expect(mocks.invalidate).toHaveBeenCalledTimes(1);
  expect(mocks.invalidate).toHaveBeenCalledWith({ queryKey: key });
  expect(mocks.success).not.toHaveBeenCalled();
  expect(mocks.error).not.toHaveBeenCalled();
});

it("a cancelled open that imported nothing refreshes nothing", async () => {
  vi.clearAllMocks();
  mocks.api.mockResolvedValue({ id: null, error: "hỏng", file: "a.abook" });
  const { useOpenBookPath } = await import("./App");
  const sessions = readSessions();
  const session = sessions.start();
  sessions.cancel();
  await expect(useOpenBookPath()("a.abook", session)).rejects.toBeInstanceOf(ReadCancelled);
  expect(mocks.invalidate).not.toHaveBeenCalled();
  expect(mocks.error).not.toHaveBeenCalled();
});

it("opens a live result and still supports callers outside the dialog", async () => {
  mocks.api.mockResolvedValue({ id: "live", how: "new" });
  const { useOpenBookPath } = await import("./App");
  const opening = useOpenBookPath();
  await expect(opening("a.abook", readSessions().start())).resolves.toBe(true);
  await expect(opening("b.abook")).resolves.toBe(true);
  expect(mocks.navigate).toHaveBeenLastCalledWith("/book/live");
});

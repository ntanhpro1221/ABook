import { startupCanReveal, syncThemeColor, useStartupReveal } from "../shared/startup";
import { Presence } from "../shared/MotionPresence";
import { S } from "../shared/strings.generated";
import { MotionRegion } from "@/shared/MotionRegion";
import { savedTheme, saveTheme } from "@/shared/savedTheme";
import { MotionPresence } from "@/shared/MotionPresence";
import * as DropdownMenu from "@/shared/DropdownMenu";
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { Clapperboard, Compass, FileAudio, Headphones, Laptop, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Route, Routes, useNavigate } from "react-router";
import { Toaster } from "sonner";
import { toast, toastDone } from "@/shared/toast";
import { BookScreen } from "@/listen/BookScreen";
import { ClipProvider } from "@/listen/clip";
import { WebAudioEngine } from "@/listen/engine";
import { RoutedEngine } from "@/listen/readAloud";
import { onDefaultVoiceChosen, restoreDefaultVoice } from "@/listen/readAloudVoice";
import { AddBookButton } from "@/listen/AddBook";
import type { ReadSession } from "@/listen/importQueue";
import { DropToAdd } from "@/listen/DropToAdd";
import { LibraryScreen } from "@/listen/LibraryScreen";
import { MorningRecap } from "@/listen/MorningRecap";
import { ReaderScreen } from "@/listen/ReaderScreen";
import { readerEditing } from "./readerEditing";
import { readLocalSystemIdleMs } from "@/listen/sleepActivity";
import { PlayerProvider, usePlayer } from "@/listen/player";
import { SourceProvider, useSource } from "@/listen/source";
import { DialogActions, Button, ContentSkeleton, Dialog, EmptyState, InlineError, OfflineStrip, TooltipProvider } from "@/shared/ui";
import { useMediaQuery } from "@/shared/media";
import { useToastClearance } from "@/shared/toastClearance";
import type { ListenBook } from "@/listen/model";
import { brokenMusicNote, keptEditsTitle, otherTitleNote, workshopMergeNote } from "@/shared/editsKept";
import { MissingLibrary } from "@/shared/MissingLibrary";
import { MotionHashRouter } from "@/shared/MotionRouter";
import { latestSave } from "@/shared/latestSave";
import { withViewTransition } from "@/shared/motion";
import { setLetterShortcuts } from "@/shared/letterShortcuts";
import { configureFeedback } from "@/shared/feedback";
import { applyReadingSurface, readingSurfaceOr } from "@/shared/readingSurface";
import { setExternalOpener } from "@/shared/openExternal";
import { toastRemoved } from "@/shared/trashUndo";
import { homePage, LISTEN_ONLY_EVENT, listenOnlyLine, listenOnlyOwner, peerPage } from "@/shared/peerStudio";
import { watchUntilBack } from "@/listen/peerBack";
import { api, ApiError, currentPeer, type AppInfo, type Preferences } from "@/studio/api";
import type { LastSleep } from "@/listen/sleep";
import { pickFolder, useAppInfo, useLibrary, usePreferences } from "@/studio/data";
import { LibraryMoveRecovery } from "./LibraryMoveRecovery";
import { PICK_SOURCE } from "@/studio/pickSource";
import { lazyComponent, preloadWhenIdle } from "@/shared/lazyScreen";
import { desktopTextImport, httpSource } from "./httpSource";
import { AudiobookDialogHost } from "./AudiobookDialog";
import { PackageRecordingReviewProvider, usePackageRecordingReview } from "./PackageRecordingReview";
import { AudiobookMenuItem, BookFileMenuItem, ExportJobHost, M4bMenuItem, Mp3MenuItem } from "./ExportBookFileJob";
import { RemoteDownloadMenuItem, RemoteDownloadStatus } from "./RemoteDownload";
import { OpenedInbox } from "./openedInbox";
import { Shell } from "./Shell";

// Studio và Cài đặt (cả Thiết bị, Giọng đọc) ở chunk riêng: mở app chỉ tải Thư viện / trang sách / trình phát; các màn này nạp sẵn lúc rảnh
// ngay sau đó (App), nên bấm sang vẫn tức thì (docs/PERF_WEB.md).
const PAGE_LOADING = <ContentSkeleton count={4} className="page-x mx-auto max-w-[1180px] pt-[32px]" />;
const ProjectsScreen = lazyComponent(() => import("@/studio/ProjectsScreen").then((module) => module.ProjectsScreen), PAGE_LOADING);
const NewProjectScreen = lazyComponent(() => import("@/studio/NewProjectScreen").then((module) => module.NewProjectScreen), PAGE_LOADING);
const ProjectScreen = lazyComponent(() => import("@/studio/ProjectScreen").then((module) => module.ProjectScreen), PAGE_LOADING);
const SettingsScreen = lazyComponent(() => import("./SettingsScreen").then((module) => module.SettingsScreen), PAGE_LOADING);
const MusicScreen = lazyComponent(() => import("@/music/MusicScreen").then((module) => module.MusicScreen), PAGE_LOADING);
const LAZY_SCREENS = [ProjectsScreen, NewProjectScreen, ProjectScreen, SettingsScreen, MusicScreen];

/** Nạp ngay mọi màn tải lười (phòng trưng bày: mở thẳng một màn Studio / Cài đặt rồi chụp - không chụp giữa lúc chunk đang về). */
export function preloadScreens(): Promise<unknown> {
  return Promise.all(LAZY_SCREENS.map((screen) => screen.preload()));
}

function useTheme(theme: string | undefined) {
  // Lần đầu đặt thẳng; đổi sau đó (người dùng chọn, Windows tự chuyển sáng/tối) thì cả cửa sổ mờ chéo sang giao diện mới.
  const applied = useRef(false);
  useEffect(() => {
    const root = document.documentElement;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const boot = window.__ABOOK_BOOT_THEME__ ?? savedTheme();
      const next = theme === undefined && boot ? boot : theme === "dark" || (theme !== "light" && media.matches) ? "dark" : "light";
      if (theme !== undefined) saveTheme(theme);
      if (!applied.current || root.dataset.theme === next) root.dataset.theme = next;
      else withViewTransition(() => (root.dataset.theme = next), "none", undefined, (run) => run());
      syncThemeColor();
      applied.current = theme !== undefined;
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [theme]);
}

function ClipBridge({ children }: { children: ReactNode }) {
  const player = usePlayer();
  return <ClipProvider onStart={() => player.playing && player.toggle()}>{children}</ClipProvider>;
}

const shownNotices = new Set<string>();

/** File trạng thái hỏng đã được giữ lại lúc mở app (máy chủ: notices.keep_broken): báo mỗi dòng một lần - cái gì, đã giữ bản cũ ở đâu
 *  (soát a28 lỗi 1). Không báo thì người dùng chỉ thấy chỗ nghe / cài đặt "tự mất". */
function StartupNotices({ notices }: { notices?: { id: string; text: string }[] }) {
  useEffect(() => {
    for (const notice of notices ?? []) {
      if (shownNotices.has(notice.id)) continue;
      shownNotices.add(notice.id);
      toast.warning(notice.text, { duration: 30000 });
    }
  }, [notices]);
  return null;
}

function EmptyLibrary() {
  const navigate = useNavigate();
  const library = useLibrary({ live: false }).data;
  // Người mới mở app thường có sẵn một file truyện: nghe ngay là việc chính, làm sách nói (Studio) là việc kế. Máy điều khiển từ xa không
  // thêm file được thì Studio vẫn là nút chính.
  const canAdd = Boolean(useSource().textImport);
  const openBookPath = useOpenBookPath();
  if (library?.rootMissing) return <MotionRegion><MissingLibrary root={library.root} fill /></MotionRegion>;
  return (
    <MotionRegion><EmptyState
      icon={Headphones}
      title={S.s_chua_co_sach_30843cb2}
      fill
      // Một nút chính; các lối khác cùng một kiểu chữ-có-biểu-tượng ở hàng dưới (DESIGN: một câu + một nút, không khung đứt nét - soát V25).
      action={
        <div className="flex flex-col items-center gap-3">
          {canAdd ? (
            <AddBookButton variant="primary" size="lg" onBookFile={openBookPath} />
          ) : (
            <Button variant="primary" size="lg" icon={Clapperboard} onClick={() => navigate("/studio/new", PICK_SOURCE)}>{S.s_tao_sach_noi_ab873c7a}</Button>
          )}
          <div className="flex flex-wrap justify-center gap-1">
            {canAdd && (
              <Button variant="ghost" icon={Clapperboard} className="touch-row" onClick={() => navigate("/studio/new", PICK_SOURCE)}>{S.s_tao_sach_noi_ab873c7a}</Button>
            )}
            <OpenBookFileButton variant="ghost" />
          </div>
        </div>
      }
    >{S.s_them_truyen_hoac_tao_sach_noi_4fff75be}</EmptyState></MotionRegion>
  );
}

function StudioMenuItem({ id }: { id: string }) {
  const navigate = useNavigate();
  return (
    <DropdownMenu.Item
      onSelect={() => navigate(`/studio/${id}`)}
      className="flex h-9 cursor-default items-center gap-2 rounded-control px-2 text-sm outline-none data-[highlighted]:bg-hover"
    >
      <Clapperboard className="size-4" />{S.s_mo_trong_studio_b4b3fe3c}</DropdownMenu.Item>
  );
}

/** Cuốn nhập từ file `.abook`: bỏ khỏi thư viện (thư mục giải nén vào Thùng rác). Hộp xác nhận nằm ngoài menu
 *  (RemoveImportedHost) - menu đóng lại ngay khi chọn, hộp trong menu sẽ biến mất theo. */
function RemoveImportedMenuItem({ book }: { book: ListenBook }) {
  return (
    <DropdownMenu.Item
      onSelect={() => window.dispatchEvent(new CustomEvent<ListenBook>("abook-remove-imported", { detail: book }))}
      className="flex h-9 cursor-default items-center gap-2 rounded-control px-2 text-sm text-danger outline-none data-[highlighted]:bg-hover"
    >
      <Trash2 className="size-4" />{S.s_xoa_khoi_thu_vien_cfddb0f5}</DropdownMenu.Item>
  );
}

function removeAsk(book: ListenBook): string {
  return book.stage === "text"
    ? S.s_sach_vao_thung_rac_khoi_phuc_duoc_file_goc_969557e8
    : S.s_sach_vao_thung_rac_khoi_phuc_duoc_file_abo_6d9feb25;
}

function RemoveImportedHost() {
  const [book, setBook] = useState<ListenBook | null>(null);
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const navigate = useNavigate();
  const player = usePlayer();
  useEffect(() => {
    const listener = (event: Event) => setBook((event as CustomEvent<ListenBook>).detail);
    window.addEventListener("abook-remove-imported", listener);
    return () => window.removeEventListener("abook-remove-imported", listener);
  }, []);
  const remove = async () => {
    if (!book) return;
    setBusy(true);
    // Cuốn đang nghe giữ file chương mở - đóng trình phát trước (nó lưu chỗ nghe lúc sách còn đó).
    if (player.track?.bookId === book.id) player.close();
    try {
      const result = await api<{ ok: boolean; undo?: string }>(`/api/listen/books/${book.id}`, { method: "DELETE" });
      setBook(null);
      navigate("/", { replace: true });
      void client.invalidateQueries({ queryKey: ["listen"] });
      // "Hoàn tác" (trash_pending.py): thư mục nằm chờ vài chục giây trước khi vào Thùng rác.
      toastRemoved({
        message: S.s_da_bo_0_khoi_thu_vien_8218fead(book.title),
        title: book.title,
        undo: result.undo,
        onRestored: () => void client.invalidateQueries({ queryKey: ["listen"] }),
      });
    } catch (error) {
      toast.error(S.s_chua_xoa_duoc_b872fff6, { description: (error as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog footer={<DialogActions>
        <Button variant="ghost" onClick={() => setBook(null)}>{S.s_de_sau_9be0a7ab}</Button>
        <Button variant="danger" icon={Trash2} loading={busy} onClick={() => remove()}>{S.s_xoa_khoi_thu_vien_79dbd32b}</Button>
      </DialogActions>}
      open={book !== null}
      onOpenChange={(open) => !open && setBook(null)}
      title={S.s_bo_0_khoi_thu_vien_fe842224(book?.title ?? "")}
      description={book ? removeAsk(book) : ""}
    >

    </Dialog>
  );
}

/** Kết quả mở một file sách (`POST /api/listen/open-book-file`, hay cửa sổ app khi bấm đúp file .abook - desktop.py). */
interface OpenedBook {
  eventId?: string;
  id: string | null;
  how?: "new" | "existing" | "updated" | "repaired" | "project" | "studio" | "older" | "conflict";
  source?: string;
  /** File `.abookproj`: số file nguồn chương không có trong gói (đã bị dời hay xoá ở máy gói). */
  missingSources?: number;
  /** File `.abook` phiên bản 4 mang thay đổi của người nghe (lớp sửa - docs/EDITING.md): số thay đổi. Cuốn là dự án của
   *  máy này (`how` "project") thì chúng đang chờ người dùng đồng ý áp vào dự án. */
  edits?: number;
  /** Cuốn đã nhập sẵn trên máy: phần sửa trong file được hợp vào, thay đổi của máy này thắng khi trùng. */
  merge?: { adopted: number; kept: number; conflicts: number };
  /** File `.abookproj` của dự án máy này: sửa trong xưởng của file đã gộp vào dự án (bản mới hơn thắng). */
  workshop?: { merged: number; kept: number };
  /** File `.abook` có bài nhạc nền hỏng: đã bỏ bài ấy (đoạn ấy im lặng), sách vẫn mở. */
  brokenMusic?: number;
  /** Cuốn đã có (`how` "existing") mang tên khác tên trong file: tên trong file không được lấy. */
  otherTitle?: string;
  error?: string;
  file?: string;
}

// Thông báo mở file = MỘT dòng (DESIGN 6): chỉ cái vừa xảy ra; "xoá file gốc cũng không sao"... là điều người dùng không cần được nhắc mỗi lần mở.
const OPENED_SAID: Record<NonNullable<OpenedBook["how"]>, string> = {
  new: S.s_da_them_e26b2fcb, // có tên sách thì nói “Đã thêm “tên”” (xem dưới)
  existing: S.s_sach_da_co_24cc49e2,
  updated: S.s_da_cap_nhat_9ca1e681,
  older: S.s_file_nay_cu_hon_ban_dang_co_afc4d520,
  conflict: S.s_file_nay_co_ban_thu_khac_6036a451,
  repaired: S.s_da_khoi_phuc_file_037a8437,
  project: S.s_sach_cua_studio_b54d45e2,
  studio: S.s_da_mo_du_an_ef7db505,
};

/** Thư viện mà một file sách vừa mở làm đổi: thư viện Studio (dự án) hay thư viện nghe. */
const openedLibrary = (result: OpenedBook) => ({ queryKey: [result.how === "studio" ? "library" : "listen"] });

function useOpenedBook() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const reviewRecording = usePackageRecordingReview();
  return useCallback(
    (result: OpenedBook): boolean => {
      if (result.error) {
        toast.error(S.s_chua_mo_duoc_file_sach_2cdc21ae, { description: result.file ? `${result.file}: ${result.error}` : result.error });
        return false;
      }
      if (!result.id) return false;
      if (result.how === "older" || result.how === "conflict") {
        reviewRecording({ title: result.how === "older" ? S.s_recording_review_older : S.s_recording_review_conflict, keep: () => navigate(`/book/${result.id}`), replace: async () => {
          const next = await api<OpenedBook>("/api/listen/open-book-file", { method: "POST", body: { path: result.source, allowOlder: true } });
          if (next.error || !next.id) throw new Error(next.error || S.s_chua_mo_duoc_file_sach_2cdc21ae);
          void client.invalidateQueries({ queryKey: ["listen"] });
          navigate(`/book/${next.id}`);
          toast.success(S.s_da_thay_ban_sach_giu_chinh_sua_va_cho_nghe_d3a95558);
        } });
        return true;
      }
      if (result.how === "studio") {
        void client.invalidateQueries(openedLibrary(result));
        navigate(`/studio/${result.id}`);
        if (result.edits) offerFold(client, result.id, result.edits); // file dự án đã được sửa ở máy khác (điện thoại)
        const lost = result.missingSources ?? 0;
        toastDone(OPENED_SAID.studio, lost ? S.s_thieu_0_file_nguon_chuong_thu_lai_chuong_a_6d1a66a9(lost) : undefined);
        return true;
      }
      void client.invalidateQueries(openedLibrary(result));
      navigate(`/book/${result.id}`);
      // Việc đã gộp / giữ nằm ngay trong câu; tên khác hay nhạc hỏng (mở được nhưng thiếu gì đó) là cảnh báo cùng dòng ấy.
      const title = workshopMergeNote(result.workshop) ?? keptEditsTitle(result.merge?.kept) ?? mergedTitle(result) ?? OPENED_SAID[result.how ?? "new"];
      const notes = [otherTitleNote(result.otherTitle), brokenMusicNote(result.brokenMusic)].filter(Boolean).join(" ") || undefined;
      if ((result.how === "new" && title === OPENED_SAID.new) || (result.how === "updated" && title === OPENED_SAID.updated)) {
        // Cuốn mới / cuốn vừa cập nhật: nói tên sách như bên điện thoại (“Đã thêm “tên””, “Đã cập nhật “tên””); tên chưa đọc được thì còn câu trơn.
        const named = (name: string) => (result.how === "updated" ? S.s_da_cap_nhat_0_627a2681(name) : S.s_da_them_0_ea40abe7(name));
        void api<{ title?: string }>(`/api/listen/books/${result.id}`).then((book) => book.title, () => undefined)
          .then((name) => toastDone(name ? named(name) : title, notes));
      } else toastDone(title, notes);
      if (result.how === "project" && result.edits) offerFold(client, result.id, result.edits);
      return true;
    },
    [client, navigate, reviewRecording],
  );
}

/** File đã sửa mở vào cuốn có sẵn trên máy: nói bao nhiêu thay đổi được lấy từ file (phần "giữ nguyên N chỉnh sửa của bạn" ở keptEditsTitle). Không nói gì khi file không mang thay đổi. */
function mergedTitle(result: OpenedBook): string | undefined {
  const adopted = result.merge?.adopted;
  return adopted ? S.s_da_lay_0_thay_doi_tu_file_9d294714(adopted) : undefined;
}

/** File `.abook` mang thay đổi của người nghe, mở ra đúng dự án của máy này: hỏi có áp vào dự án không - thông báo có nút,
 *  không phải hộp chọn chế độ. Chưa áp gì cho tới khi bấm; "Bỏ qua" xoá phần chờ. */
function offerFold(client: QueryClient, id: string, edits: number) {
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["library"] });
    void client.invalidateQueries({ queryKey: ["book", id] });
    void client.invalidateQueries({ queryKey: ["listen"] });
  };
  // Chưa áp gì cho tới khi bấm; để thông báo trôi đi thì phần chờ vẫn nằm đó (một nút duy nhất - không nút "Bỏ qua").
  toast(S.s_0_thay_doi_trong_file_ap_vao_du_an_1aaa143e(edits), {
    duration: 30000,
    action: {
      label: S.s_ap_vao_du_an_1fe4afd5,
      onClick: () =>
        void api<{ applied: number; skipped: number; requests?: number }>(`/api/books/${id}/edits/fold`, { method: "POST", body: {} })
          .then((report) => {
            refresh();
            const asked = report.requests ? S.s_0_viec_cho_lam_7287f8e5(report.requests) : "";
            toastDone(S.s_da_ap_0_thay_doi_vao_du_an_1_d610c92d(report.applied, asked), report.skipped ? S.s_0_thay_doi_khong_con_cho_trong_du_an_nen_b_d95c15fd(report.skipped) : undefined);
          })
          .catch((error: Error) => toast.error(S.s_chua_ap_duoc_thay_doi_a0070248, { description: error.message })),
    },
  });
}

/** Cửa sổ app mở một file sách (bấm đúp .abook trong Explorer, kể cả khi app đang mở): desktop.py báo qua sự kiện. */
/** Âm lượng nhớ qua các lần mở app (soát UX 29-09: đặt 15% rồi mở lại thành 90% - app nghe trước khi ngủ mà lần sau phát
 *  to đột ngột). Lưu vào tuỳ chọn sau khi thôi kéo; mức 0 của nút tắt tiếng thì không lưu - lần mở sau về mức nghe được gần
 *  nhất, không im lặng khó hiểu. */
function VolumeSaver() {
  const { volume } = usePlayer();
  const first = useRef(true);
  const [saver] = useState(() => latestSave((value: number) => api("/api/preferences", { method: "PUT", body: { volume: value } })));
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (volume <= 0) return;
    void saver.save(volume);
  }, [saver, volume]);
  return null;
}

function OpenedBookListener({ local = true }: { local?: boolean }) {
  const opened = useOpenedBook();
  useEffect(() => {
    const inbox = new OpenedInbox<OpenedBook>(opened, (eventId) => api("/api/host/opened/ack", { method: "POST", body: { eventId } }));
    let stopped = false, polling = false;
    const receive = (event: OpenedBook) => inbox.receive(event).catch(() => undefined);
    const listener = (event: Event) => { void receive((event as CustomEvent<OpenedBook>).detail); };
    window.addEventListener("abook-opened", listener);
    // Listener đã gắn mới báo sẵn sàng. GET không lấy mất sự kiện: reload trước ACK vẫn nhận lại.
    const replay = async () => {
      if (polling || stopped) return;
      polling = true;
      try {
        const events = await api<OpenedBook[]>("/api/host/opened");
        for (const event of events) { if (stopped) break; await receive(event); }
      } catch { /* Host đang bận / trang vừa nạp lại: nhịp sau thử tiếp. */ }
      finally { polling = false; }
    };
    if (local) void replay();
    const timer = local ? window.setInterval(() => void replay(), 1000) : undefined;
    return () => { stopped = true; window.clearInterval(timer); window.removeEventListener("abook-opened", listener); };
  }, [local, opened]);
  return null;
}

/** Quyền sửa bị thu hồi giữa phiên (Studio từ xa, hay Studio của máy khác): hỏi lại /api/app để bỏ các nút Studio (api.ts phát sự kiện khi gặp 403 `listenOnly`). */
function ListenOnlyListener() {
  const client = useQueryClient();
  useEffect(() => {
    const refresh = () => void client.invalidateQueries({ queryKey: ["app"] });
    window.addEventListener(LISTEN_ONLY_EVENT, refresh);
    return () => window.removeEventListener(LISTEN_ONLY_EVENT, refresh);
  }, [client]);
  return null;
}

/** App Windows đóng gói: vỏ tìm thấy bản mới sau khi trang đã mở - đọc lại thông tin app để hiện nút "Cập nhật";
 *  tải bản mới hỏng (mất mạng, chữ ký sai) thì nói rõ, bấm lại được. */
function UpdateListener() {
  const client = useQueryClient();
  useEffect(() => {
    const found = () => void client.invalidateQueries({ queryKey: ["app"] });
    // Lời của vỏ đã viết sẵn cho người nghe (không lộ chuỗi lỗi của thư viện) và đã nói bước tiếp theo.
    const failed = (event: Event) => toast.error(S.s_chua_tai_duoc_ban_moi_ce6632c0, { description: (event as CustomEvent<string>).detail });
    window.addEventListener("abook-update", found);
    window.addEventListener("abook-update-failed", failed);
    return () => {
      window.removeEventListener("abook-update", found);
      window.removeEventListener("abook-update-failed", failed);
    };
  }, [client]);
  return null;
}

/** Hộp "Thêm sách từ file…" nhận được .abook / .abookproj (dán đường dẫn, kể cả từ trình duyệt): mở như "Mở file sách". */
export function useOpenBookPath() {
  const opened = useOpenedBook();
  const client = useQueryClient();
  return useCallback(
    async (path: string, session?: ReadSession) => {
      const book = await api<OpenedBook>("/api/listen/open-book-file", { method: "POST", body: { path } });
      try {
        session?.still();
      } catch (cancelled) {
        // Hộp đã đóng: không chuyển trang, nhưng máy đã nhập xong cuốn này - thư viện vẫn phải thấy nó.
        if (book.id && !book.error) void client.invalidateQueries(openedLibrary(book));
        throw cancelled;
      }
      return opened(book);
    },
    [client, opened],
  );
}

/** "Mở file sách": hộp chọn file của Windows (chỉ có trong cửa sổ app), nhập vào thư viện, mở trang sách. */
function OpenBookFileButton({ variant = "ghost" }: { variant?: "ghost" }) {
  const { data: info } = useAppInfo();
  const opened = useOpenedBook();
  const [busy, setBusy] = useState(false);
  if (!info?.dialogs) return null;
  const run = async () => {
    setBusy(true);
    try {
      opened(await api<OpenedBook>("/api/listen/open-book-file", { method: "POST", body: {} }));
    } catch (error) {
      toast.error(S.s_chua_mo_duoc_file_sach_2cdc21ae, { description: (error as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return (
    <Button variant={variant} icon={FileAudio} className="touch-row" loading={busy} disabled={busy} onClick={() => run()}>
      {busy ? S.s_dang_mo_98235c77 : S.s_mo_file_sach_d826dd00}
    </Button>
  );
}

function StudioChipLink({ id }: { id: string }) {
  const navigate = useNavigate();
  return (
    <button type="button" onClick={() => navigate(`/studio/${id}`)} className="font-medium underline underline-offset-2 hover:no-underline">{S.s_mo_studio_84ec0a81}</button>
  );
}

/** Cuốn đang làm trên máy tính đã ghép: mở Studio của máy ấy ngay tại cuốn này, trong app máy này (webui/peer_studio.py). */
function PeerStudioChipLink({ device, book }: { device: string; book: string }) {
  return (
    <button
      type="button"
      onClick={() => window.location.assign(peerPage(window.location.search, device, `/studio/${book}`))}
      className="font-medium underline underline-offset-2 hover:no-underline"
    >{S.s_mo_studio_84ec0a81}</button>
  );
}

/** Cuốn của máy khác mở Studio được ở máy ấy: máy tính đã ghép (không phải điện thoại), biết mã cuốn ở máy ấy. */
function peerStudioOf(book: ListenBook): { device: string; book: string } | null {
  const remote = typeof book.remote === "object" ? book.remote : null;
  return remote?.device && remote.book && remote.kind === "computer" ? { device: remote.device, book: remote.book } : null;
}

/** Trang mở Studio của máy khác mà chưa vào được: máy ấy không trả lời (tự nối lại khi nó trả lời), hay hai máy khác phiên bản. */
function PeerTrouble({ error, retry }: { error: unknown; retry: () => void }) {
  const silent = error instanceof ApiError && error.detail.unreachable === true;
  useEffect(() => (silent ? watchUntilBack(() => api<AppInfo>("/api/app").then(() => true), retry) : undefined), [silent, retry]);
  return (
    <EmptyState
      icon={Laptop}
      title={(error as Error).message || S.s_may_kia_khong_tra_loi_aabbe89f}
      fill
      action={<Button onClick={() => window.location.assign(homePage(window.location.search))}>{S.s_ve_may_nay_d9404884}</Button>}
    >
      <MotionRegion as="span">{silent ? S.s_studio_tu_mo_khi_may_ay_tra_loi_lai_f4f4f246 : null}</MotionRegion>
    </EmptyState>
  );
}

function LibraryRoute() {
  const navigate = useNavigate();
  const { data: info } = useAppInfo();
  const openBookPath = useOpenBookPath();
  return (
    <>
      <LibraryScreen
        empty={<EmptyLibrary />}
        header={
          <AddBookButton onBookFile={openBookPath} />
        }
        recap={<MorningRecap className="mt-6" />}
        onOpenUpcoming={info?.listenOnly ? undefined : (book) => navigate(`/studio/${book.id}`)}
      />
      <DropToAdd onBookFile={openBookPath} />
    </>
  );
}

/** Trang Studio khi thiết bị chỉ được nghe (Studio từ xa, remote_studio.py): nói vì sao và bật ở đâu. */
function StudioClosed({ children }: { children: ReactNode }) {
  const { data: info } = useAppInfo();
  const navigate = useNavigate();
  if (!info?.listenOnly) return <MotionRegion motionKey="open">{children}</MotionRegion>;
  // Cùng một câu ở mọi nơi mở Studio của máy khác: app máy tính (`peer`), trình duyệt và app điện thoại (`machine`).
  return (
    <MotionRegion motionKey="closed"><EmptyState
      icon={Clapperboard}
      title={listenOnlyLine(listenOnlyOwner(info))}
      fill
      action={<Button onClick={() => navigate("/")}>{S.s_ve_thu_vien_992fad7b}</Button>}
    >{S.s_sach_cua_may_ay_van_nghe_duoc_o_thu_vien_04fff8ae}</EmptyState></MotionRegion>
  );
}

function NotFound() {
  const navigate = useNavigate();
  return (
    <EmptyState
      icon={Compass}
      title={S.s_khong_co_trang_nay_8ab9dc44}
      fill
      action={<Button onClick={() => navigate("/")}>{S.s_ve_thu_vien_992fad7b}</Button>}
    >{S.s_duong_dan_co_the_da_cu_hoac_go_nham_006475cb}</EmptyState>
  );
}

export function App() {
  const { data: info, error, refetch } = useAppInfo();
  const retry = useCallback(() => void refetch(), [refetch]);
  const { data: preferences, error: preferencesError, refetch: reloadPreferences } = usePreferences();
  const [voiceReady, setVoiceReady] = useState(false);
  // Lần hẹn giờ cuối (chủ sách 17-11): nhớ qua các lần mở app, lần sau hộp hẹn giờ mở sẵn ở mốc này. Không lưu được thì vẫn dùng cho phiên này.
  // Giữ nút +/- đổi số liên tục: gom như âm lượng, bản máy chủ trả về chỉ áp khi không còn lần lưu mới hơn (soát sleeplast lỗi 1).
  const client = useQueryClient();
  const [lastSleepSaver] = useState(() => latestSave(
    (lastSleep: LastSleep) => api<Preferences>("/api/preferences", { method: "PUT", body: { lastSleep } }),
    { apply: (saved) => client.setQueryData(["preferences"], saved) },
  ));
  const saveLastSleep = useCallback((lastSleep: LastSleep) => lastSleepSaver.save(lastSleep), [lastSleepSaver]);
  useEffect(() => {
    if (!preferences || info?.remote) return;
    restoreDefaultVoice(preferences.readAloudVoice ?? "");
    setVoiceReady(true);
    return onDefaultVoiceChosen((voice) => {
      return api("/api/preferences", { method: "PUT", body: { readAloudVoice: voice } }).then(() => undefined);
    });
  }, [info?.remote, preferences?.readAloudVoice]);
  useTheme(preferences?.theme ?? info?.theme);
  // App đã vẽ màn đầu: nạp sẵn chunk của các màn ít dùng khi rảnh.
  const ready = Boolean(info);
  // Reveal errors too: a failed request must never leave an opaque startup cover.
  useStartupReveal(startupCanReveal(info, voiceReady, error, preferencesError));
  useEffect(() => (ready ? preloadWhenIdle(LAZY_SCREENS) : undefined), [ready]);
  // Cài đặt › Phím tắt: bộ bắt phím của trình phát, Việc cần duyệt, Cần nghe lại đọc cờ này lúc có phím.
  useEffect(() => setLetterShortcuts(preferences?.letterShortcuts !== false), [preferences?.letterShortcuts]);
  // Cài đặt › Giao diện: tiếng chạm (máy tính không rung) và nền vùng đọc theo.
  useEffect(() => configureFeedback({ sounds: preferences?.touchSounds !== false, haptics: false, haptic: null }), [preferences?.touchSounds]);
  useEffect(() => applyReadingSurface(readingSurfaceOr(preferences?.readingSurface)), [preferences?.readingSurface]);
  // Chương có audio phát bằng <audio>; chương chỉ-có-chữ ("Nghe ngay") đi qua bộ máy đọc to (listen/readAloud.ts).
  const engine = useMemo(() => new RoutedEngine(new WebAudioEngine()), []);
  // Màn hẹp (Studio từ xa trên điện thoại): thông báo ở đầu màn như app Android - ở đáy nó đè trình phát nhỏ và thanh
  // điều hướng suốt 8 giây của nút "Hoàn tác" (soát UX 30-09).
  const narrow = useMediaQuery("(max-width: 639px)");
  useToastClearance();
  // Cửa sổ app Windows không mở được liên kết ngoài tự thân: nhờ máy chủ mở bằng trình duyệt mặc định (chỉ ở app đóng gói có hộp thoại).
  useEffect(() => {
    setExternalOpener(info?.dialogs ? (url) => api("/api/open-url", { method: "POST", body: { url } }).then(() => undefined) : null);
  }, [info?.dialogs]);
  // "Thêm sách từ file…" đọc file bằng đường dẫn trên máy này: thiết bị điều khiển từ xa (Studio từ xa) không có.
  // Giọng đọc của máy là việc của máy tính (/api/readaloud/* không mở cho thiết bị ở xa): không hỏi, khỏi một lời 403 ở mỗi trang sách.
  const source = useMemo(
    () => (info?.remote ? { ...httpSource, readAloudVoices: undefined } : { ...httpSource, textImport: desktopTextImport(Boolean(info?.dialogs)) }),
    [info?.remote, info?.dialogs],
  );
  if (!info && error && currentPeer()) return <MotionRegion motionKey="peer-error"><PeerTrouble error={error} retry={retry} /></MotionRegion>;
  // Màn lỗi trước khi có app: dải mất mạng tràn cả bề ngang (không nằm trong lề), lời lỗi thẳng lề màn (page-x 20 / 40) - p-10 cũ là 35 px
  // vì thang khoảng cách 3,5 px, dải mạng thụt vào trong lề (soát 25-10).
  // Lỗi khi chưa có app là cả màn (DESIGN §2 màn trạng thái): khối lỗi đứng giữa cửa sổ, không dính góc trên trái (design_lint R10).
  if (!info && error) return <MotionRegion motionKey="app-error" className="flex h-full flex-col"><OfflineStrip /><div className="page-x flex flex-1 items-center justify-center"><InlineError message={S.s_ban_hay_mo_lai_abook_roi_thu_ket_noi_lai_7d16da25} onRetry={retry} /></div></MotionRegion>;
  if (info && !info.remote && !voiceReady && preferencesError) return <MotionRegion motionKey="preferences-error" className="flex h-full flex-col"><div className="page-x flex flex-1 items-center justify-center"><InlineError message={S.s_ban_hay_thu_tai_lai_cai_dat_giong_doc_7911aec7} onRetry={() => void reloadPreferences()} /></div></MotionRegion>;
  // Khung chờ đúng hình nội dung (DESIGN §2): lưới bìa đủ hai hàng như thư viện đầy, không một hàng rồi trống nửa màn.
  if (!info || (!info.remote && !voiceReady)) return <MotionRegion motionKey="loading" className="h-full"><OfflineStrip /><div className="flex h-full gap-10 p-10"><ContentSkeleton count={3} className="hidden w-44 md:block" label={S.s_dang_tai_dieu_huong_6542cd54} /><ContentSkeleton shape="covers" count={14} className="flex-1 self-start" label={S.s_dang_mo_abook_90234941} /></div></MotionRegion>;
  return (
    <MotionRegion motionKey="ready" className="h-full" fadeThrough><TooltipProvider delayDuration={350} skipDelayDuration={150}>
      <SourceProvider source={source}>
        <PlayerProvider
          engine={engine}
          defaultRate={info.playbackRate}
          defaultVolume={info.volume}
          activityResets={preferences?.sleepActivityResets ?? true}
          fadeSeconds={preferences?.sleepFadeSeconds ?? info.sleepFadeSeconds}
          extendMinutes={preferences?.sleepExtendMinutes ?? info.sleepExtendMinutes}
          systemIdleReader={!info.remote && !currentPeer() ? readLocalSystemIdleMs : undefined}
          sleepSchedule={preferences ? preferences.sleepSchedule : info.sleepSchedule}
          lastSleep={preferences ? preferences.lastSleep : info.lastSleep}
          onLastSleep={info.remote ? undefined : saveLastSleep}
        >
          <ClipBridge>
            <MotionHashRouter>
              <PackageRecordingReviewProvider>
              <OpenedBookListener local={!info.remote} />
              <UpdateListener />
              <ListenOnlyListener />
              {!info.remote && <StartupNotices notices={info.notices} />}
              {!info.remote && <VolumeSaver />}
              {!info.remote && <RemoveImportedHost />}
              <ExportJobHost kind="bookfile" />
              <ExportJobHost kind="m4b" />
              <ExportJobHost kind="mp3" />
              {!info.remote && <ExportJobHost kind="audiobook" />}
              {!info.remote && <ExportJobHost kind="projectfile" />}
              {!info.remote && <AudiobookDialogHost />}
              <Shell>
                <MotionPresence open={Boolean(!info.remote && info.libraryMoveRecovery)}>{info.libraryMoveRecovery && <LibraryMoveRecovery recovery={info.libraryMoveRecovery} />}</MotionPresence>
                <Routes>
                  <Route path="/" element={<LibraryRoute />} />
                  <Route
                    path="/book/:id"
                    element={
                      <BookScreen
                        dangerActions={(book) => <Presence>{book.imported && !info.remote && !book.remote && <RemoveImportedMenuItem book={book} />}</Presence>}
                        extraActions={(book) =>
                          book.imported ? (
                            // Sách của máy khác (remote) thôi hiện khi gỡ máy ấy - không có gì để xoá ở đây; tải về máy được.
                            info.remote ? null : book.remote ? (
                              <RemoteDownloadMenuItem book={book} />
                            ) : (
                              <>
                                {/* Sách chỉ có chữ (EPUB / TXT) thành sách nói: giọng của máy đọc cả cuốn rồi ghép file. */}
                                {<Presence>{book.stage === "text" && <AudiobookMenuItem book={book} />}</Presence>}
                                {/* Sách nhận từ file `.abook` có audio: mang sang trình phát khác như trên điện thoại (soát a99 V4). */}
                                {book.stage !== "text" && (
                                  <>
                                    <Mp3MenuItem book={book} />
                                    <M4bMenuItem book={book} />
                                  </>
                                )}
                                </>
                            )
                          ) : (
                            // Thiết bị chỉ được nghe (remote_studio.LISTEN_ROUTES): xuất file và Studio đều chỉ kết thúc bằng 403 - không hiện.
                            info.listenOnly ? null : (
                              <>
                                <BookFileMenuItem book={book} />
                                <Mp3MenuItem book={book} />
                                <M4bMenuItem book={book} />
                                <StudioMenuItem id={book.id} />
                              </>
                            )
                          )
                        }
                        studioLink={(book) => {
                          const peer = info.remote ? null : peerStudioOf(book);
                          return peer ? <PeerStudioChipLink {...peer} /> : book.imported || info.listenOnly ? null : <StudioChipLink id={book.id} />;
                        }}
                        notice={(book) => (book.remote && !info.remote ? <RemoteDownloadStatus book={book} /> : null)}
                        editing={
                          // Studio từ xa: đổi tên sách / tác giả / bìa / nhạc nền / tên chương / tên nhân vật chạy trên máy tính (ALLOWED); thiết bị
                          // chỉ được nghe thì không sửa gì.
                          info.listenOnly
                            ? false
                            : info.remote
                              ? { remote: listenOnlyOwner(info) }
                              : {
                                  pickFolder: info.dialogs ? () => pickFolder(S.s_chon_noi_luu_2965936c, "").catch(() => null) : undefined,
                                  onOpenStudio: (book) => window.location.assign(`#/studio/${book.id}?tab=music`),
                                }
                        }
                      />
                    }
                  />
                  <Route
                    path="/book/:id/read/:chapterId?"
                    element={
                      <ReaderScreen {...readerEditing(info)} />
                    }
                  />
                  <Route path="/studio" element={<StudioClosed><ProjectsScreen /></StudioClosed>} />
                  <Route path="/studio/new" element={<StudioClosed><NewProjectScreen /></StudioClosed>} />
                  <Route path="/studio/:id" element={<StudioClosed><ProjectScreen /></StudioClosed>} />
                  <Route path="/settings/:group?" element={<SettingsScreen />} />
                  <Route path="/music" element={<MusicScreen />} />
                  <Route path="*" element={<NotFound />} />
                </Routes>
              </Shell>
              </PackageRecordingReviewProvider>
            </MotionHashRouter>
          </ClipBridge>
        </PlayerProvider>
      </SourceProvider>
      <Toaster
        // Cửa sổ hẹp dùng cảm ứng cũng vuốt ngang được, kể cả toast đổi góc theo màn nghe.
        swipeDirections={["left", "right", "top", "bottom"]}
        // Giữ góc khi mở hộp; màn hẹp đặt trên thanh phát và thanh điều hướng.
        position={narrow ? "bottom-center" : "top-right"}
        offset={{ top: "var(--toast-top, calc(env(safe-area-inset-top) + 16px))", right: 16, left: narrow ? 16 : 96, bottom: "var(--toast-bottom, 96px)" }}
        // Dưới 600 px sonner bỏ `offset` mà dùng `mobileOffset` (mặc định 16 px) - thông báo từng đè lên thanh tab dưới ở 390 px.
        mobileOffset={{ top: "var(--toast-top, calc(env(safe-area-inset-top) + 16px))", right: 16, left: 16, bottom: "var(--toast-bottom, 96px)" }}
        visibleToasts={2}
        // Thông báo vài giây che chữ thẻ bên dưới (soát UX a13 #17): nút ✕ để đọc xong là gạt đi ngay, không phải chờ hết hạn.
        closeButton
        // Nhãn trọn (mặc định sonner nối "alt+T" thô): phím tắt nói bằng chữ của app.
        customAriaLabel={S.s_thong_bao_alt_t_0cddce34}
        // Radix tắt chuột của mọi thứ ngoài hộp thoại đang mở: không có dòng này nút trong thông báo không bấm được.
        className="pointer-events-auto"
        toastOptions={{
          closeButtonAriaLabel: S.s_dong_thong_bao_8af6ba92,
          classNames: {
            toast: "!bg-panel !border !border-line !text-fg !shadow-float !rounded-cover",
            description: "!text-fg-2",
            // Nút trong thông báo ("Hoàn tác", "Ở lại đây") theo màu của app - mặc định của sonner là chữ tối trên nền
            // tối ở giao diện tối (soát UX 29-09).
            actionButton: "!bg-accent !text-accent-ink !font-medium !rounded-control",
            cancelButton: "!bg-hover !text-fg !rounded-control",
            closeButton: "!text-fg-2",
          },
        }}
      />
    </TooltipProvider></MotionRegion>
  );
}

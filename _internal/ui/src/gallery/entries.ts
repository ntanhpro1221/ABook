import { click, clickFirst, find, press, type, waitFor } from "./actions";
import type { Scenario } from "./state";
import type { StateStory } from "./StateStories";

// Danh mục phòng trưng bày. Mỗi mục = một URL hash ổn định (#/<platform>/<tên>) -> một trang của app thật (`route`, router hash của app)
// trên dữ liệu giả (`scenario`), rồi vài thao tác như người dùng (`act`) để tới đúng trạng thái cần chụp. Thêm mục: thêm một dòng ở đây.

export type Theme = "light" | "dark";
export type Platform = "desktop";

export interface Entry {
  /** "desktop/library-full": phần sau dấu # của URL, ổn định giữa các lần chạy - tên file ảnh chụp. */
  id: string;
  platform: Platform;
  group: string;
  title: string;
  /** Trang của app (router hash của app), vd "/book/suong-mu-2". */
  route: string;
  scenario?: Partial<Scenario>;
  showcase?: StateStory;
  /** Exercise the real desktop titlebar through a fake window bridge, without a native app. */
  chrome?: boolean;
  /** Giờ của đồng hồ giả (ms) nếu khác mặc định. */
  clock?: number;
  /** Mục localStorage cần có trước khi app dựng. */
  storage?: Record<string, string>;
  /** Thao tác sau khi trang đã dựng (mở menu, bấm phát...). */
  act?: () => Promise<void>;
}


/** Mở mục gập "Nhạc của tôi" (Cài đặt: một lớp; Studio: tab Nhạc nền có thêm lớp ngoài) tới khi thấy công tắc Tự chọn, rồi đưa danh sách vào giữa khung. */
async function openMyMusic(): Promise<void> {
  const shown = () => [...document.querySelectorAll('[role="switch"][aria-label^="Tự chọn: "]')].find((s) => !s.closest('[aria-hidden="true"], [inert]'));
  for (let i = 0; i < 2 && !shown(); i++) await click(/^Nhạc của tôi/);
  shown()?.closest("ul")?.scrollIntoView({ block: "center" });
}
export const FRAMES: Record<Platform, { width: number; height: number }> = {
  desktop: { width: 1440, height: 900 },
};

const SETTINGS_LABELS: Record<string, string> = {
  voice: "Giọng đọc",
  listen: "Nghe",
  sleep: "Hẹn giờ ngủ",
  look: "Giao diện",
  devices: "Thiết bị",
  studio: "Studio",
  advanced: "Nâng cao",
};

const MORNING = Date.UTC(2026, 9, 25, 0, 20); // 7:20 sáng 25-10, giờ Việt Nam

const playerOpen = async () => {
  await click("Mở trình phát");
  // Màn mở qua View Transition dựng ruột sau một nhịp: các bước sau tìm trong nó, chờ nó có mặt (lỗi chạy chập chờn 25-10).
  await waitFor(() => document.querySelector(".now-playing"), "màn Đang nghe");
};
// Compact player bars expose their secondary controls inside Now Playing.
// The bar hides them by its own @container width (rem), not the viewport: at large font a 892 px window is compact too.
// Ask the bar itself whether it still shows the control instead of guessing from a media query.
const compactPlayerOpen = async (control: string | RegExp) => {
  const bar = document.querySelector<HTMLElement>("[data-np-source]");
  if (!bar || !find(control, bar)) await playerOpen();
};
const playerMore = async () => {
  await compactPlayerOpen("Thêm tuỳ chọn");
  await click("Thêm tuỳ chọn");
};
// Máy tính: sách chữ giọng Edge hỏi đồng ý gửi chữ ra ngoài trước lần nghe đầu.
const desktopTextMore = async () => {
  // "Nghe thử" của phần "Nhạc trong sách" cũng ở trang sách: chỉ nút nghe sách
  await click(/^Nghe(?! thử)/, document.querySelector("main")!);
  const consent = await waitFor(() => document.querySelector('[role="dialog"]'), "hộp đồng ý giọng đọc");
  await click("Nghe", consent);
  await playerMore();
};
const DESKTOP: Omit<Entry, "platform">[] = [
  { id: "desktop/titlebar", group: "Cửa sổ", title: "Thanh cửa sổ", route: "/", chrome: true },
  { id: "desktop/titlebar-maximized", group: "Cửa sổ", title: "Cửa sổ phóng to", route: "/", chrome: true, act: () => click("Phóng to").then(() => undefined) },
  { id: "desktop/titlebar-collapsed", group: "Cửa sổ", title: "Thanh bên thu gọn", route: "/", chrome: true, storage: { "abook-sidebar-collapsed": "1" } },
  { id: "desktop/library-full", group: "Thư viện", title: "Thư viện đủ sách", route: "/" },
  { id: "desktop/library-morning", group: "Thư viện", title: "Buổi sáng: thẻ “Tối qua”", route: "/", clock: MORNING, scenario: { night: true } },
  { id: "desktop/library-remote", group: "Thư viện", title: "Sách từ máy ghép", route: "/", scenario: { remoteBooks: true }, act: async () => { document.querySelector('[aria-label="Mở Đường Về Làng Mây"]')?.scrollIntoView({ block: "center" }); } },
  { id: "desktop/library-shelves", group: "Thư viện", title: "Mở bộ sách", route: "/", act: () => click("Mở bộ Thành Phố Sương Mù").then(() => undefined) },
  { id: "desktop/library-search", group: "Thư viện", title: "Tìm sách (không dấu)", route: "/", act: async () => { await click("Tìm sách"); await type("Tìm sách", "hai dang"); } },
  { id: "desktop/library-empty", group: "Thư viện", title: "Thư viện rỗng", route: "/", scenario: { library: "empty", projects: "empty" } },
  { id: "desktop/library-loading", group: "Thư viện", title: "Đang tải thư viện", route: "/", scenario: { library: "loading" } },
  { id: "desktop/library-error", group: "Thư viện", title: "Lỗi đọc thư viện", route: "/", scenario: { library: "error" } },
  { id: "desktop/book", group: "Trang sách", title: "Trang sách đang nghe dở", route: "/book/suong-mu-2" },
  { id: "desktop/book-volumes", group: "Trang sách", title: "Sách nhiều quyển", route: "/book/suong-mu-2", scenario: { volumes: true } },
  { id: "desktop/book-volume-chapters", group: "Trang sách", title: "Chương của quyển", route: "/book/suong-mu-2", scenario: { volumes: true }, act: () => click(/^Tập hai/).then(() => undefined) },
  { id: "desktop/book-volume-editor", group: "Trang sách", title: "Sắp xếp quyển", route: "/book/suong-mu-2", scenario: { volumes: true }, act: () => click("Sắp xếp quyển").then(() => undefined) },
  { id: "desktop/book-menu", group: "Trang sách", title: "Menu của trang sách", route: "/book/suong-mu-2", act: () => clickFirst("Thêm tuỳ chọn").then(() => undefined) },
  { id: "desktop/book-history", group: "Trang sách", title: "Tab Lịch sử nghe", route: "/book/suong-mu-2", act: () => click("Lịch sử").then(() => undefined) },
  { id: "desktop/book-cast", group: "Trang sách", title: "Tab Nhân vật", route: "/book/suong-mu-2", act: () => click("Nhân vật").then(() => undefined) },
  { id: "desktop/book-text", group: "Trang sách", title: "Sách chỉ có chữ (EPUB)", route: "/book/gac-xep" },
  { id: "desktop/book-producing", group: "Trang sách", title: "Sách đang làm dở", route: "/book/dong-ho-cat" },
  { id: "desktop/book-confirm-remove", group: "Trang sách", title: "Hộp xác nhận xoá sách đã nhập", route: "/book/gac-xep", act: async () => {
    await clickFirst("Thêm tuỳ chọn");
    await click(/^Xoá khỏi thư viện/);
  } },
  { id: "desktop/toast", group: "Thông báo", title: "Thông báo (toast) “Đang nghe lại từ đầu”", route: "/book/suong-mu-2", act: () => click(/^Nghe lại từ đầu/).then(() => undefined) },
  { id: "desktop/player-playing", group: "Trình phát", title: "Thanh phát đang phát", route: "/", act: () => click("Phát").then(() => undefined) },
  { id: "desktop/remote-cast", group: "Trình phát", title: "Hộp “Phát trên” loa trong nhà", route: "/", scenario: { castSpeaker: true },
    act: async () => { await press(await waitFor(() => document.querySelector<HTMLElement>("[data-remote-strip]"), "thanh Đang phát trên")); await waitFor(() => document.querySelector("[role=dialog]"), "hộp Phát trên"); } },
  { id: "desktop/player-full", group: "Trình phát", title: "Màn Đang nghe (toàn màn)", route: "/", act: playerOpen },
  { id: "desktop/player-full-chapters", group: "Trình phát", title: "Màn Đang nghe · tab Chương", route: "/", act: async () => {
    await playerOpen(); await click(/^Chương$/, document.querySelector('.now-playing')!);
  } },
  { id: "desktop/player-sleep", group: "Trình phát", title: "Hẹn giờ ngủ", route: "/", act: async () => {
    if (window.matchMedia("(max-width: 640px)").matches) await playerOpen();
    else await playerMore();
    await click(/^Hẹn giờ ngủ/);
  } },
  { id: "desktop/player-more", group: "Trình phát", title: "Menu “…” của thanh phát", route: "/", act: playerMore },
  { id: "desktop/player-audiofx", group: "Trình phát", title: "Âm thanh · lời đọc", route: "/", act: async () => { await playerMore(); await click("Âm thanh"); } },
  { id: "desktop/player-audiofx-music", group: "Trình phát", title: "Âm thanh · nhạc bật", route: "/", scenario: { music: true, packagedMusic: true }, act: async () => { await playerMore(); await click("Âm thanh"); } },
  { id: "desktop/player-audiofx-off", group: "Trình phát", title: "Âm thanh · nhạc tắt", route: "/", scenario: { music: true, packagedMusic: true }, act: async () => { await playerMore(); await click("Âm thanh"); await click("Bật"); } },
  { id: "desktop/player-tone", group: "Trình phát", title: "Âm sắc", route: "/", storage: {"abook.audioFx.tones":JSON.stringify({mine:[{id:"user:dem",name:"Đêm khuya",bands:[3,2,0,-1,-5]},{id:"user:cu",name:"Tai nghe cũ",bands:[0,0,1,-2,-4]}]})}, act: async () => { await playerMore(); await click("Âm thanh"); await click("Âm sắc"); await click("Giọng rõ"); } },
  { id: "desktop/player-devices", group: "Trình phát", title: "Menu thiết bị phát", route: "/", act: async () => {
    await playerMore(); await click("Phát trên máy khác");
  } },
  { id: "desktop/book-record-move", group: "Trang sách", title: "Chuyển hồ sơ", route: "/book/suong-mu-2", act: async () => {
    await clickFirst("Thêm tuỳ chọn"); await click("Chuyển hồ sơ");
  } },
  { id: "desktop/player-speed", group: "Trình phát", title: "Tốc độ đọc", route: "/", storage: {"abook.audioFx.book:suong-mu-2":JSON.stringify({speed:1.15})}, act: async () => {
    await compactPlayerOpen(/^Tốc độ đọc/); await click(/^Tốc độ đọc/);
  } },
  { id: "desktop/player-voice", group: "Trình phát", title: "Hộp giọng đọc", route: "/book/gac-xep", act: async () => {
    await desktopTextMore(); await click(/^Giọng đọc:/);
  } },
  { id: "desktop/player-device-voices", group: "Trình phát", title: "Tên giọng thiết bị", route: "/book/gac-xep", scenario: { deviceVoices: true }, act: async () => {
    await click(/^Nghe(?! thử)/, document.querySelector("main")!);
    await playerMore(); await click(/^Giọng đọc:/);
  } },
  { id: "desktop/player-long-voice-names", group: "Trình phát", title: "Tên giọng dài", route: "/book/gac-xep", scenario: { deviceVoices: true, longVoiceNames: true }, act: async () => {
    await click(/^Nghe(?! thử)/, document.querySelector("main")!);
    await playerMore(); await click(/^Giọng đọc:/);
  } },
  { id: "desktop/player-music", group: "Trình phát", title: "Hộp nhạc nền", route: "/book/gac-xep", scenario: { music: true }, act: async () => {
    await desktopTextMore(); await click("Âm thanh"); await click("Chọn nhạc");
  } },
  { id: "desktop/book-edit-music-level", group: "Trang sách", title: "Sửa sách · mức nhạc nền", route: "/book/suong-mu-2", scenario: { music: true, packagedMusic: true }, act: async () => {
    await clickFirst("Thêm tuỳ chọn"); await click("Sửa thông tin");
    await click("Nhạc nền", document.querySelector('[role="dialog"]')!);
  } },
  { id: "desktop/player-music-level", group: "Trình phát", title: "Hộp nhạc nền · thanh trượt mức", route: "/book/gac-xep", scenario: { music: true }, act: async () => {
    await desktopTextMore(); await click("Âm thanh"); await click("Chọn nhạc");
  } },
  { id: "desktop/player-full-speed", group: "Trình phát", title: "Tốc độ ở màn nghe", route: "/", storage: {"abook.audioFx.book:suong-mu-2":JSON.stringify({speed:1.15})}, act: async () => {
    await playerOpen(); await click(/^Tốc độ đọc/, document.querySelector('.now-playing')!);
  } },
  { id: "desktop/player-full-sleep", group: "Trình phát", title: "Hẹn giờ ở màn nghe", route: "/", act: async () => {
    await playerOpen(); await click(/^Hẹn giờ ngủ/, document.querySelector('.now-playing')!);
  } },
  { id: "desktop/reader", group: "Đọc theo", title: "Đọc theo chương đang nghe", route: "/book/suong-mu-2/read/4" },
  { id: "desktop/reader-text", group: "Đọc theo", title: "Chế độ đọc sách chữ", route: "/book/gac-xep/read/2" },
  { id: "desktop/add-book-1", group: "Thêm sách", title: "Thêm sách · huỷ bộ chọn", route: "/", scenario: { pickCancelled: true }, act: () => click("Thêm sách").then(() => undefined) },
  { id: "desktop/add-book-2", group: "Thêm sách", title: "Thêm sách · xem trước", route: "/", act: () => click("Thêm sách").then(() => undefined) },
  { id: "desktop/add-book-3", group: "Thêm sách", title: "Thêm sách · đã thêm (toast)", route: "/", act: async () => {
    await click("Thêm sách");
    await click("Thêm vào thư viện");
  } },
  { id: "desktop/settings", group: "Cài đặt", title: "Cài đặt (gốc)", route: "/settings" },
  { id: "desktop/settings-device-voices", group: "Cài đặt", title: "Tên giọng thiết bị", route: "/settings/voice",
    scenario: { installedStudio: true, deviceVoices: true }, storage: { "abook.fold.voice.provider.device": "1" } },
  { id: "desktop/settings-long-voice-names", group: "Cài đặt", title: "Tên giọng dài", route: "/settings/voice",
    scenario: { installedStudio: true, deviceVoices: true, longVoiceNames: true }, storage: { "abook.fold.voice.provider.device": "1" } },
  ...(["voice", "listen", "sleep", "look", "devices", "studio", "advanced"] as const).map((group): Omit<Entry, "platform"> => ({
    id: `desktop/settings-${group}`,
    group: "Cài đặt",
    title: `Cài đặt › ${SETTINGS_LABELS[group]}`,
    route: `/settings/${group}`,
    scenario: { installedStudio: true },
  })),
  { id: "desktop/settings-my-music", group: "Cài đặt", title: "Nhạc › Nhạc của tôi (ba bài)", route: "/music", scenario: { installedStudio: true, myMusic: true },
    act: openMyMusic },
  { id: "desktop/music-saved", group: "Nhạc", title: "Nhạc › Đã lưu (+ Nhạc của tôi)", route: "/music", scenario: { myMusic: true } },
  { id: "desktop/music-library", group: "Nhạc", title: "Nhạc › Kho nhạc", route: "/music?tab=library" },
  { id: "desktop/music-library-downloading", group: "Nhạc", title: "Kho nhạc · đang tải hai bài", route: "/music?tab=library", scenario: { musicDownloading: true } },
  { id: "desktop/music-library-filter", group: "Nhạc", title: "Kho nhạc · chip Phong cách mở", route: "/music?tab=library", act: () => click(/^Phong cách/).then(() => undefined) },
  // Thanh "Đang nghe thử" nổi trên danh sách: scripts/check_preview_bar.mjs bấm thật (Chromium) vào phần đệm/khe của thanh - đích bấm phải ở trong thanh.
  { id: "desktop/music-library-previewing", group: "Nhạc", title: "Kho nhạc · đang nghe thử", route: "/music?tab=library", act: () => clickFirst("Nghe thử").then(() => undefined) },
  { id: "desktop/music-track", group: "Nhạc", title: "Kho nhạc · chi tiết bài", route: "/music?tab=library", act: () => click(/^Air Prelude/).then(() => undefined) },
  { id: "desktop/music-pick", group: "Nhạc", title: "Kho nhạc · chế độ chọn cho một đoạn", route: "/music?pick=suong-mu-2&scene=1:1" },
  { id: "desktop/studio-projects", group: "Studio", title: "Danh sách dự án", route: "/studio" },
  { id: "desktop/studio-projects-empty", group: "Studio", title: "Chưa có dự án", route: "/studio", scenario: { projects: "empty", library: "empty" } },
  { id: "desktop/studio-projects-loading", group: "Studio", title: "Đang tải dự án", route: "/studio", scenario: { projects: "loading" } },
  { id: "desktop/studio-project", group: "Studio", title: "Dự án đang thu âm", route: "/studio/dong-ho-cat" },
  { id: "desktop/studio-project-battery", group: "Studio", title: "Dự án tạm dừng vì chạy pin", route: "/studio/vi-sao-lac" },
  { id: "desktop/studio-project-analysis", group: "Studio", title: "Dự án đang phân tích", route: "/studio/thu-mua-dong" },
  { id: "desktop/studio-project-done", group: "Studio", title: "Dự án đã xong", route: "/studio/suong-mu-2" },
  { id: "desktop/studio-cast", group: "Studio", title: "Nhân vật và giọng", route: "/studio/dong-ho-cat?tab=cast" },
  { id: "desktop/studio-voice-picker", group: "Studio", title: "Chọn giọng cho nhân vật", route: "/studio/dong-ho-cat?tab=cast", act: () => click(/^Đổi giọng|^Chọn giọng/).then(() => undefined) },
  { id: "desktop/studio-work", group: "Studio", title: "Việc cần duyệt", route: "/studio/dong-ho-cat?tab=work" },
  { id: "desktop/studio-work-role", group: "Studio", title: "Vai phụ trong chương · đặt tên", route: "/studio/dong-ho-cat?tab=work&kind=unnamed", act: () => click("Đặt tên").then(() => undefined) },
  { id: "desktop/studio-work-caller", group: "Studio", title: "Người gọi / ngoài khung", route: "/studio/dong-ho-cat?tab=work&kind=caller" },
  { id: "desktop/studio-review", group: "Studio", title: "Cần nghe lại", route: "/studio/dong-ho-cat?tab=review" },
  { id: "desktop/studio-precast", group: "Studio", title: "Duyệt trước khi thu", route: "/studio/dong-ho-cat?tab=precast" },
  { id: "desktop/studio-script", group: "Studio", title: "Kịch bản chương", route: "/studio/dong-ho-cat?tab=script" },
  { id: "desktop/studio-script-scope", group: "Studio", title: "Kịch bản · tách nhóm", route: "/studio/dong-ho-cat?tab=script", act: () => click("Tách nhóm").then(() => undefined) },
  { id: "desktop/studio-script-menu", group: "Studio", title: "Kịch bản · chọn chương", route: "/studio/dong-ho-cat?tab=script", act: () => click("Chương").then(() => undefined) },
  { id: "desktop/studio-music", group: "Studio", title: "Nhạc nền", route: "/studio/dong-ho-cat?tab=music" },
  { id: "desktop/studio-activity", group: "Studio", title: "Diễn biến", route: "/studio/dong-ho-cat?tab=activity" },
  { id: "desktop/studio-new", group: "Studio", title: "Tạo sách nói", route: "/studio/new" },
];


export const ENTRIES: Entry[] = [
  ...DESKTOP.map((item) => ({ ...item, platform: "desktop" as const })),
  ...(["desktop"] as const).flatMap(platform => [false, true].map(details => ({
    id: `${platform}/toast-error${details ? "-details" : ""}`, platform, group: "Thông báo", title: details ? "Chi tiết thông báo" : "Lỗi có hướng sửa", route: "/",
    act: async () => {
      const { toast } = await import("@/shared/toast");
      toast.error("Chưa tải được sách", { id: "gallery-toast-error", duration: Infinity, description: "Bạn hãy kiểm tra kết nối với máy tính rồi thử lại.",
        action: { label: "Thử lại", onClick: () => toast.success("Đã gửi yêu cầu") } });
      await waitFor(() => find("Chi tiết"), "thông báo lỗi");
      if (details) await click("Chi tiết");
    },
  }))),
  ...(["desktop"] as const).flatMap(platform => ([
    { id: `${platform}/book-music-menu`, platform, group: "Trang sách", title: "Menu con Nhạc nền", route: "/book/gac-xep", act: async () => {
      await clickFirst("Thêm tuỳ chọn"); await click(/^Nhạc nền/);
    } },
    { id: `${platform}/book-find-results`, platform, group: "Trang sách", title: "Tìm chữ trong sách", route: "/book/suong-mu-2", act: async () => {
      await click("Tìm chữ trong sách"); await type("Chữ cần tìm", "chiếc");
      await waitFor(() => document.querySelector('[data-list-edges="book-search"] button'), "kết quả tìm chữ");
    } },
    { id: `${platform}/book-edit`, platform, group: "Trang sách", title: "Sửa tên sách và tác giả", route: "/book/gac-xep", act: async () => {
      await clickFirst("Thêm tuỳ chọn"); await click("Sửa thông tin");
    } },
    { id: `${platform}/book-cover-search`, platform, group: "Trang sách", title: "Tìm ảnh bìa", route: "/book/gac-xep", scenario: { requests: { "/api/books/gac-xep/cover/search": "loading" as const } }, act: async () => {
      await clickFirst("Thêm tuỳ chọn"); await click("Sửa thông tin"); await click("Tìm bìa");
    } },
  ])),
  { id: "desktop/studio-new-paste", platform: "desktop", group: "Studio", title: "Dán đường dẫn truyện", route: "/studio/new", act: async () => {
    if (find("Dán đường dẫn")) await click("Dán đường dẫn");
    await type("Đường dẫn thư mục", "D:/Truyện/Tiệm sách trên gác xép.epub");
  } },
  ...(["desktop"] as const).flatMap(platform => (["skeleton", "empty", "error", "offline"] as const).map((showcase): Entry => ({
    id: `${platform}/state-${showcase}`, platform, group: "Trạng thái", title: ({ skeleton: "Khung chờ", empty: "Chưa có nội dung", error: "Lỗi tại chỗ", offline: "Mất mạng" })[showcase], route: "/", showcase,
  }))),
  { id: "desktop/sidebar-running", platform: "desktop", group: "Thanh bên", title: "Dự án chạy và chờ", route: "/studio", scenario: { queued: true } },
  { id: "desktop/offline-library", platform: "desktop", group: "Trạng thái", title: "Mất mạng, giữ thư viện", route: "/", act: async () => { window.dispatchEvent(new Event("offline")); } },
  ...(["loading", "error"] as const).flatMap(state => ([
    ["work", "Việc cần duyệt", "/studio/dong-ho-cat?tab=work", "/api/books/dong-ho-cat/work"],
    ["review", "Câu cần nghe", "/studio/dong-ho-cat?tab=review", "/api/books/dong-ho-cat/review"],
    ["precast", "Lượt duyệt", "/studio/dong-ho-cat?tab=precast", "/api/books/dong-ho-cat/precast"],
    ["script", "Kịch bản", "/studio/dong-ho-cat?tab=script", "/api/books/dong-ho-cat/casting"],
    ["music", "Nhạc nền", "/studio/dong-ho-cat?tab=music", "/api/books/dong-ho-cat/music"],
    ["devices", "Thiết bị", "/settings/devices", "/api/computers"],
    ["voice", "Giọng đọc", "/settings/voice", "/api/readaloud/voices"],
    ["app", "Mở ABook", "/", "/api/app"],
  ] as const).map(([id, title, route, path]): Entry => ({ id: `desktop/${id}-${state}`, platform: "desktop", group: "Trạng thái", title: `${title} · ${state === "loading" ? "đang tải" : "lỗi"}`, route, scenario: { requests: { [path]: state } } }))),
];

export function entry(id: string): Entry | undefined {
  return ENTRIES.find((item) => item.id === id);
}

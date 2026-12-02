import { S } from "../shared/strings.generated";
import type { Capabilities } from "@/shared/capabilities";
import type { EditsSyncState } from "@/shared/editsSync";
import type { CoverImage } from "@/shared/cover";
// Hợp đồng dữ liệu của phía NGHE - chung cho máy tính và Android.
// Máy tính: server cục bộ dựng từ project (abook/webui/listen_view.py).
// Android: đọc từ gói sách đã tải về (book.json cùng hình dạng).

export interface ListenChapter {
  volumeId?: number;
  id: number;
  index: number;
  title: string;
  subtitle: string;
  fullTitle: string;
  /** Original source label, before the listener's chapter rename. Older packages may omit it. */
  sourceTitle?: string;
  duration: number;
  available: boolean;
  /** Cả bộ trong một file .abook (phiên bản 3): số phần chứa chương này; sách một phần: không có. */
  part?: number | null;
  /** "text": chương chỉ có chữ - đọc được, chưa có âm thanh (phiên bản 5, docs/LISTEN_ANYTHING.md mục 1); chương nghe được: không có. */
  state?: "text" | null;
  /** Chương chỉ-có-chữ mà máy này có giọng đọc cho (source.tsx `withReadAloud`): nghe ngay được, dù chưa có audio. */
  speech?: boolean;
  /** Dòng người nghe đã bỏ khỏi phần đọc (lớp sửa `skip`, gợi ý dòng ghi công): màn đọc và đọc to bỏ qua - textScript.ts `withoutLines`. */
  skip?: string[];
  /** Phiên bản audio / mốc chữ do nguồn cung cấp, đổi thì hỏi lại kịch bản. */
  audioVersion?: string;
  wordsVersion?: string;
}

/** Bấm nghe được: chương có audio, hay chương chỉ-có-chữ mà máy có giọng đọc. */
export function canPlay(chapter: Pick<ListenChapter, "available" | "speech">): boolean {
  return chapter.available || chapter.speech === true;
}

/** Giai đoạn của cả cuốn: "text" = chỉ có chữ (chưa chương nào có audio, thư viện ghi "Chỉ có chữ"); không có = sách nghe được như mọi sách. */
export type BookStage = "text";

/** Một phần của sách mở từ file cả bộ (`parts` của book.json, webui/bookfile.pack_series). `chapters`: mã chương đầu và cuối. */
export interface BookPart {
  part: number;
  title: string;
  chapters: [number, number];
  duration: number;
  narrator: string;
}

export interface ChapterState {
  heard: number;
  done: boolean;
  duration?: number;
  at?: number;
}

export interface ListeningState {
  _clock?: number;
  _epoch?: string;
  _fieldRevs?: Record<string, NonNullable<import("./readingPosition").ReadingPosition["rev"]>>;
  last?: { chapterId: number; seconds: number; at: number; rev?: import("./readingPosition").ReadingPosition["rev"]; anchor?: import("./readingAnchor").ReadingAnchor };
  chapters: Record<string, ChapterState>;
  rate?: number;
  /** Giọng Nghe ngay riêng của cuốn và lúc chọn (giây Unix) - máy chọn sau thắng (readAloudVoice.ts adoptSyncedVoice). */
  voice?: string;
  voiceAt?: number;
  finished?: boolean;
  /** Lúc tự đánh dấu (chưa) nghe xong - nghe tiếp sau mốc này nghĩa là đang nghe lại. */
  finishedAt?: number;
  /** Người nghe thả tim cho cuốn (trạng thái người dùng, không ghi vào file sách) và lúc thả - lần thả mới hơn thắng khi đồng bộ. */
  favorite?: boolean;
  favoriteAt?: number;
  /** Chỗ đọc dở ở chế độ đọc (câu thứ `index` của chương). */
  reading?: import("./readingPosition").ReadingPosition;
  updatedAt?: number;
}

export interface BookProgress {
  heardSeconds: number;
  totalSeconds: number;
  fraction: number;
  chaptersDone: number;
  finished: boolean;
  /** Sách đang làm dở, đã nghe hết phần đã có - chưa phải "nghe xong". */
  caughtUp?: boolean;
  /** Đã nghe hết rồi quay lại nghe một đoạn: tiến độ theo chỗ đang nghe, không còn "nghe xong". */
  rewound?: boolean;
}

/** Một hồ sơ nghe gắn với cuốn: dữ liệu nghe độc lập với sách, app giữ liên kết - một cuốn nhiều hồ sơ
 *  (webui/listening.py, Android Store). `updatedAt`: lần nghe gần nhất của hồ sơ. */
export interface ListeningRecord {
  id: string;
  name: string;
  createdAt?: number | null;
  updatedAt?: number | null;
  active: boolean;
  /** Chỗ nghe cuối của hồ sơ (máy tính); điện thoại chưa gửi thì không có. */
  last?: { chapterId: number; seconds: number } | null;
}

export interface ListenBook {
  volumes?: ListenVolume[];
  id: string;
  title: string;
  /** Tác giả ghi trong file sách (EPUB / DOCX / PDF); trống khi không có. */
  author?: string;
  illustrator?: string;
  altTitles?: string[];
  genres?: string[];
  summary?: string;
  source?: { url: string; site: string };
  narrator: string;
  duration: number;
  chaptersTotal: number;
  chaptersAvailable: number;
  complete: boolean;
  /** Sách mở từ file: chương file sách có mà trên máy này mất file / file 0 byte - mở lại đúng file .abook ấy để chép bù. */
  missingFiles?: number;
  producing: boolean;
  /** Chưa làm xong và cũng không đang làm (Studio đã dừng). */
  paused?: boolean;
  /** Đang làm mà tạm dừng (người dùng bấm "Tạm dừng", hay máy tính chạy pin) - tiến trình vẫn sống. */
  pauseReason?: "battery" | "listener" | null;
  /** Máy tính: cuốn mở từ file `.abook` (webui/packages.py) - nghe được, không có dự án trong Studio. */
  imported?: boolean;
  /** Giai đoạn của cuốn; `null` / không có: sách nghe được như mọi sách. */
  stage?: BookStage | null;
  /** Máy tính, sách chỉ-chữ: mã dự án Studio đã làm từ cuốn này ("Làm sách nói từ cuốn này"), nếu còn trong thư viện. */
  studioProject?: string | null;
  updatedAt: number | null;
  /** Giây Unix lúc sách vào thư viện này ("Mới thêm" ở ô xếp); không biết thì thiếu - xếp theo `updatedAt`. */
  addedAt?: number | null;
  state: ListeningState;
  progress: BookProgress;
  lastChapterTitle?: string;
  /** Ảnh bìa thật (webui/covers.py); không có thì vẽ bìa từ tên. */
  cover?: CoverImage | null;
  /** Sách đang làm: ước lượng của giai đoạn hiện tại (máy tính). */
  eta?: { phase: string; seconds: number } | null;
  chapters?: ListenChapter[];
  /** File cả bộ nhiều phần: các phần theo thứ tự (danh sách chương gom theo phần); sách một phần: rỗng hay không có. */
  parts?: BookPart[];
  /** Điện thoại: cuốn này nằm trên máy tính, nghe thẳng qua mạng (chưa tải về). */
  /** Cuốn nằm ở máy khác, nghe thẳng qua mạng: điện thoại - `true` (trên máy tính đã ghép); máy tính - tên máy tính
   *  kia (webui/remote_books.py); `downloaded`: máy này đã có đủ để nghe cả khi máy kia tắt. `device` + `book`: mã máy ấy và mã cuốn ở máy
   *  ấy, `kind`: máy tính hay điện thoại - "Mở Studio" của máy tính ấy ngay tại cuốn này (webui/peer_studio.py). */
  remote?: boolean | { computer: string; device?: string; book?: string; kind?: "computer" | "phone" | ""; downloaded?: boolean };
  /** Điện thoại: cuốn là dự án Studio ở máy tính giữ nó (đã tải hay nghe thẳng) - "Mở Studio" của máy ấy ngay tại cuốn này. */
  studio?: boolean;
  /** Phần nối tiếp của "Làm tiếp cuốn này" (continues.json của máy tính): mã phần đầu + thứ tự phần; phần đầu và sách lẻ:
   *  null. Có ở sách của máy tính, sách nghe thẳng và sách đã tải về điện thoại (book.json). */
  series?: SeriesLink | null;
  /** Hồ sơ nghe gắn với cuốn này (chưa nghe lần nào thì rỗng). */
  records?: ListeningRecord[];
  /** Máy này làm được gì với cuốn này (shared/capabilities.ts): có xưởng không, nghe thẳng từ máy khác không, có Studio không. */
  capabilities?: Capabilities;
  /** Số thay đổi người nghe đã làm trên cuốn nhập từ file (lớp sửa, docs/EDITING.md); không có thì 0. */
  edits?: number;
  /** Trong số `edits`: phần chưa nằm trong file nào (sau lần nhập file / lần lưu gần nhất) - nút "Lưu (N thay đổi)". */
  unsaved?: number;
  /** Trong số `edits`: bao nhiêu là ý muốn chờ Studio (đổi giọng, giới, gộp người, cách đọc...) - chưa áp vào audio. */
  wishes?: number;
  /** Cuốn tải từ máy tính (điện thoại): phần sửa chưa gửi về máy tính và kết quả lần gửi gần nhất (EditsSync.kt). */
  editsSync?: EditsSyncState;
  /** Cuốn nhập từ file ở máy này: bản của máy này mà máy đã ghép vừa gửi bản khác thay (người nói, cách đọc - package_share.notices). */
  editsNotices?: EditsNotice[];
  /** Cuốn nhập từ file dự án `.abookproj` (docs/EDITING.md, P3); cuốn từ file `.abook`: null. `workshop` "present" - xưởng đi theo cuốn
   *  để lưu lại; "pending" - chỉ có phần nghe, chờ "Dựng xưởng" (`built` = mã dự án đã dựng). `views`: bản chụp chỉ đọc có trong file. */
  projectFile?: { workshop: "present" | "pending"; views: ("work" | "casting" | "names")[]; built?: string | null } | null;
}

export interface ListenVolume {
  id: number;
  number: number;
  title: string;
  cover?: CoverImage | null;
  chapters: ListenChapter[];
}

export interface SeriesPlace {
  /** Khoá gom nhóm: chuỗi "Làm tiếp cuốn này" của máy chủ ("chain:<phần đầu>") hay tên bộ ("title:<tên>") - hai kiểu không
   *  bao giờ trộn: dự án lạ tên "X · Phần 2" không vào nhóm các phần thật của X (soát UX 29-09, N10). */
  key: string;
  /** Tên hiện của bộ. */
  series: string;
  volume: number | null;
  /** Chữ gọi một tập của bộ, viết thường: "tập", "quyển" hay "phần". */
  unit: string;
}

/** Chỗ của một phần trong chuỗi "Làm tiếp cuốn này" (continues.json, máy chủ tính): mã phần đầu + thứ tự phần. */
export interface SeriesLink {
  root: string;
  part: number;
}

/** Bộ và số tập từ tên sách ("Throne of Magical Arcana · Tập 16" -> bộ "Throne of Magical Arcana", tập 16; "Truyện · Phần 2"
 * -> phần 2, tên phần sau mà "Làm tiếp cuốn này" đặt). */
export function seriesOf(title: string): SeriesPlace {
  const match = title.match(/^(.*?)\s*[·|:—–-]\s*(Tập|Quyển|Phần|Vol\.?|Book)\s*(\d+)\b/i);
  if (!match) return { key: `title:${title.trim()}`, series: title.trim(), volume: null, unit: S.s_tap_f6dd4977 };
  const word = match[2].toLowerCase();
  const series = match[1].trim();
  return { key: `title:${series}`, series, volume: Number(match[3]), unit: word === S.s_quyen_99cc1029 || word === S.s_phan_87a88dd0 ? word : S.s_tap_f6dd4977 };
}

/** Cuốn kế (`next`, useNextVolume) là PHẦN sau của cùng cuốn ("Làm tiếp cuốn này"): hết phần này là nghe nối sang nó - trả nó.
 *  Quyết định theo quan hệ THẬT: có liên kết chuỗi (`series`, continues.json) thì là phần nối tiếp dù đã đổi tên; chỉ khi không có liên
 *  kết (sách nhập từ file, máy chủ cũ) mới đoán từ hậu tố "Phần N" của tên. Tập khác của một bộ ("Tập 17") chỉ được mời, không tự nghe:
 *  null (soát a26 L1, a97 V3). */
export function continuingPart(next: ListenBook | null | undefined): ListenBook | null {
  return next && (next.series || seriesOf(next.title).unit === S.s_phan_87a88dd0) ? next : null;
}

/** Hết một phần (`atEnd` "finished") mà có phần sau để nghe nối (continuingPart): trả phần ấy. */
export function partToContinue(atEnd: string, next: ListenBook | null | undefined): ListenBook | null {
  return atEnd === "finished" ? continuingPart(next) : null;
}

/** Tốc độ khi nạp một cuốn: tốc độ riêng của nó; chưa có thì tốc độ mang sang (`carried` - nghe nối từ phần trước, soát a26 L3), cuối
 *  cùng là mặc định. `keep`: tốc độ mang sang thành tốc độ riêng của cuốn này - hôm khác mở lại phần sau vẫn đúng tốc độ ấy. */
export function startingRate(own: number | null | undefined, carried: number | undefined, fallback: number): { rate: number; keep: boolean } {
  if (own != null) return { rate: own, keep: false };
  if (carried !== undefined && carried !== fallback) return { rate: carried, keep: true };
  return { rate: fallback, keep: false };
}

/** Bộ và số tập của mọi cuốn trong thư viện. Phần của một cuốn làm nhiều đợt ("Làm tiếp cuốn này") đi theo chuỗi máy chủ
 * biết (`series`) - đổi tên một phần không làm mất nhóm; nhóm mang tên phần đầu. Còn lại theo tên (`seriesOf`), thêm một
 * luật: cuốn KHÔNG đánh số mà tên đúng bằng tên một bộ có tập đánh số là tập 1 của bộ ấy (sách nhập từ file .abook, máy chủ
 * cũ không gửi chuỗi) - nhưng chỉ khi có ĐÚNG MỘT cuốn như thế. Hai bản cùng tên không số (bản sách nói và bản chỉ-chữ của một
 * truyện, bản nhập hai lần) thì không biết bản nào là tập 1: để cả hai đứng lẻ, đừng gom thành "4 tập" không số (soát UX 05-10).
 * Có cả bản nghe được lẫn bản chỉ-chữ thì bản chỉ-chữ không tranh chỗ tập 1. */
export function seriesIndex(books: { id: string; title: string; series?: SeriesLink | null; stage?: string | null }[]): Map<string, SeriesPlace> {
  const titles = new Map(books.map((book) => [book.id, book.title]));
  const places = new Map<string, SeriesPlace>();
  for (const book of books) {
    if (!book.series) continue;
    const name = seriesOf(titles.get(book.series.root) ?? book.title).series;
    places.set(book.id, { key: `chain:${book.series.root}`, series: name, volume: book.series.part, unit: S.s_phan_87a88dd0 });
  }
  // Phần đầu không mang `series` (máy chủ chỉ gắn cho phần nối tiếp): nó là sách mà phần khác trỏ về.
  const roots = new Set(books.map((book) => book.series?.root));
  for (const book of books) {
    if (!places.has(book.id) && roots.has(book.id)) {
      places.set(book.id, { key: `chain:${book.id}`, series: seriesOf(book.title).series, volume: 1, unit: S.s_phan_87a88dd0 });
    }
  }
  const byTitle = new Map(books.filter((book) => !places.has(book.id)).map((book) => [book.id, seriesOf(book.title)]));
  const units = new Map<string, string>();
  for (const place of byTitle.values()) if (place.volume !== null && !units.has(place.key)) units.set(place.key, place.unit);
  // Ứng viên tập 1 của mỗi bộ: các cuốn không số mà bộ có tập đánh số; chọn trong số cuốn nghe được trước, chỉ-chữ sau.
  const stages = new Map(books.map((book) => [book.id, book.stage]));
  const candidates = new Map<string, string[]>();
  for (const [id, place] of byTitle) {
    if (place.volume === null && units.has(place.key)) candidates.set(place.key, [...(candidates.get(place.key) ?? []), id]);
  }
  const first = new Set<string>();
  for (const ids of candidates.values()) {
    const heard = ids.filter((id) => stages.get(id) !== "text");
    const pool = heard.length ? heard : ids;
    if (pool.length === 1) first.add(pool[0]);
  }
  for (const [id, place] of byTitle) {
    places.set(id, first.has(id) ? { ...place, volume: 1, unit: units.get(place.key)! } : place);
  }
  return places;
}

/** Nhãn tập cho cuốn trong bộ mà bìa không tự có: tên không mang số và không phải phần nối tiếp ("Tập 1" của cuốn không số - soát UX 05-10:
 *  Tập 2 có nhãn mà Tập 1 thì không). Tên có số / phần nối tiếp đã có nhãn riêng trên bìa. */
export function volumeBadge(book: { title: string; series?: SeriesLink | null }, volume: number | null, unit: string): string | null {
  if (volume === null || seriesOf(book.title).volume !== null || (book.series?.part ?? 0) > 1) return null;
  return `${unit.charAt(0).toUpperCase()}${unit.slice(1)} ${volume}`;
}

/** Một phiên nghe: bấm phát tới lúc dừng. */
export interface ListeningSession {
  id: string;
  device: string;
  startedAt: number;
  endedAt: number;
  listened: number;
  from: { chapterId: number; seconds: number };
  to: { chapterId: number; seconds: number };
}

// ---- Nhật ký đêm (hẹn giờ ngủ) ------------------------------------------------------------------------------
// Cùng hình dạng với nhật ký của lõi phát Android (Bedtime.kt); máy tính ghi bằng NightRecorder (night.ts).

export interface NightPosition {
  chapterId: number | null;
  chapterTitle: string;
  seconds: number;
}

export interface NightEvent {
  type: "timer" | "touch" | "shake" | "extend" | "still" | "moved" | "fading" | "stopped";
  at: number;
  action?: string;
  minutes?: number;
  position: NightPosition;
}

export interface NightSession {
  id?: string;
  device?: string;
  bookId?: string;
  bookTitle: string;
  startedAt: number;
  endedAt?: number | null;
  dismissed?: boolean;
  events: NightEvent[];
  timeline: (NightPosition & { at: number })[];
}

export interface ScriptSegment {
  avatar?: import("@/shared/avatar").AvatarRef;
  id: number;
  paragraph: number;
  text: string;
  kind: "narration" | "dialogue" | "thought" | "heading" | string;
  speaker: string;
  start: number | null;
  end: number | null;
  status: string;
  /** Mã ổn định + băm chữ của câu (sách đóng gói mang theo): ý muốn chờ Studio trỏ tới câu bằng cặp này. */
  stableId?: string;
  textSha256?: string;
  /** Cảm xúc / mức của câu (sách đời cũ không có) và chữ đem đọc đã áp thay chữ sách. */
  emotion?: string;
  intensity?: number;
  spoken?: string;
  /** Mốc từng chữ hiện: [bắt đầu_ms, kết thúc_ms] tính từ đầu MP3 chương, một cặp cho mỗi chữ (listen/words.ts); sách chưa căn thì không có. */
  words?: [number, number][];
  /** Chương chỉ-có-chữ: đoạn này là dòng ngăn cảnh ("***") - không đọc, người nghe nghe một quãng lặng (textScript.ts `sceneBreakGaps`). */
  sceneBreak?: boolean;
}

export interface Script {
  chapterId: number;
  title: string;
  timed: boolean;
  duration: number;
  segments: ScriptSegment[];
}

export interface CastMember {
  avatar?: import("@/shared/avatar").AvatarRef;
  name: string;
  displayName: string;
  /** Tên gốc khi người nghe đã "Đổi tên" (displayName là tên đã đổi) - chỉ có khi đã đổi. */
  originalName?: string;
  gender: string;
  /** Vì sao `gender` trống (store.cast_gender_note): "group" | "child" | "unknown". Hiện bằng `genderText`. */
  genderNote?: string;
  age: string;
  lines: number;
  seconds: number;
  /** `preset` là KHOÁ giọng (gửi lại máy chủ); `label` là tên người nghe thấy ("Bảo Trang") - hiện bằng `voiceName`. */
  voice: { key: string; preset: string; label?: string; tone: string } | null;
  sampleId: number | null;
  firstChapter: string;
  /** Sách cả bộ: những phần người này lên tiếng. */
  parts?: number[];
  /** Số câu đã có tiếng (store.cast) - "Đổi giới tính" nói trước bấy nhiêu câu có thể phải thu lại. */
  recorded?: number;
  /** Giọng/giới người nghe đã chọn mà dây chuyền chưa áp (store.pending_voices). */
  pendingVoice?: { preset: string; label?: string; gender: string } | null;
  /** Đã "Gộp vào…" người khác mà chưa áp (store.cast): tên người sẽ nhận các câu của người này. */
  mergedInto?: string | null;
  /** Mốc của lần “Gộp vào…” ấy (cùng mốc với các câu đã đổi người nói) - đủ để tìm lại và rút (“Bỏ gộp”). Chỉ ở dự án có xưởng. */
  mergedAt?: number | null;
}

export interface CastHistoryView {
  items: { operationId: string; source: string; target: string; lines: number; conflicts: number; aliasConflicts?: number; state: "applied" | "pending" | "undone" }[];
  manualOnly: boolean;
}

/** Một chương trong cast.json: mã chương và tên như tab Chương hiện. */
export interface CastChapter { id: number; title: string }

/** Giọng kể khác giọng chính ở vài chương (store._narrator_chapter_voices). */
export interface NarratorChapterVoice { voice: string; profile?: { preset: string; label?: string } | null; chapters: CastChapter[]; lines: number; seconds: number }

export interface CastNarrator {
  voice: string;
  lines: number;
  seconds: number;
  chapterVoices: NarratorChapterVoice[];
  /** Chương giọng chính không đọc câu nào ("Toàn sách trừ …"). */
  exceptChapters: CastChapter[];
  /** Số câu / giây của riêng giọng chính. */
  voiceLines: number;
  voiceSeconds: number;
  /** Giọng người kể người nghe đã chọn ở Studio mà dây chuyền chưa áp (store.cast). */
  pendingVoice?: { preset: string; label?: string; gender: string } | null;
  /** Câu kể chờ thu lại theo sửa của người nghe. */
  redo?: number;
}

/** Một hàng của danh sách "Người kể chuyện": giọng, phạm vi chương (chỉ khi có hơn một giọng), số câu, giây. */
export interface NarratorRowView { key: string; /** Tên giọng để hiện. */ voice: string; /** Khoá giọng (nghe thử). */ preset: string; main: boolean; scope: string; lines: number; seconds: number }

export interface Cast {
  castHistory?: CastHistoryView;
  narrator: CastNarrator;
  characters: CastMember[];
  extras: CastMember[];
  /** Studio, phần nối tiếp: giọng mang từ phần trước của những người chưa nói câu nào ở phần này. */
  carried?: CastMember[];
}

/** "Phần 2 · Tên": tên phần là tên cuốn không kèm hậu tố "· Phần N" mà `parts[].title` mang theo. */
export function partHeading(part: BookPart): string {
  const name = seriesOf(part.title).series;
  return name ? S.s_phan_0_1_8d53b7bd(part.part, name) : S.s_phan_0_7c77642d(part.part);
}

/** Danh sách chương gom theo phần: chỉ khi cuốn có nhiều hơn một phần (không thì một nhóm không tiêu đề). Chương thuộc phần
 *  theo `chapter.part`, thiếu thì theo khoảng mã chương của `parts`; chương liền nhau cùng phần vào một nhóm. */
export function chaptersByPart(chapters: ListenChapter[], parts: BookPart[] | undefined): { heading: string | null; chapters: ListenChapter[] }[] {
  if (!parts || parts.length < 2) return [{ heading: null, chapters }];
  const partOf = (chapter: ListenChapter) =>
    chapter.part ?? parts.find((part) => chapter.id >= part.chapters[0] && chapter.id <= part.chapters[1])?.part ?? null;
  const groups: { heading: string | null; chapters: ListenChapter[]; part: number | null }[] = [];
  for (const chapter of chapters) {
    const part = partOf(chapter);
    const last = groups[groups.length - 1];
    if (last && last.part === part) last.chapters.push(chapter);
    else {
      const found = parts.find((item) => item.part === part);
      groups.push({ heading: found ? partHeading(found) : null, chapters: [chapter], part });
    }
  }
  return groups.map(({ heading, chapters: items }) => ({ heading, chapters: items }));
}

/** Cuốn của thẻ "Đang nghe dở" ở Thư viện: cuốn đang nằm trong trình phát (chưa chắc thư viện đã tải đã biết chỗ nghe của nó - chỉ làm mới
 *  khi dừng), không thì cuốn chưa xong nghe gần nhất. Trước đây chỉ xét chỗ nghe đã lưu nên bấm phát cuốn khác mà thẻ vẫn đứng ở cuốn cũ. */
export function listeningBook(books: readonly ListenBook[], playingBookId: string | null | undefined): ListenBook | undefined {
  const playing = playingBookId ? books.find((book) => book.id === playingBookId && !book.progress.finished) : undefined;
  if (playing) return playing;
  return books
    .filter((book) => book.state.last && !book.progress.finished)
    .sort((a, b) => (b.state.last?.at ?? 0) - (a.state.last?.at ?? 0))[0];
}

/** Các cuốn mời nghe khi vừa hết một cuốn ("Nghe cuốn khác", tối đa `limit`): cuốn đang nghe dở trước (gần nhất trước), rồi cuốn chưa nghe
 *  (theo thứ tự thư viện). Bỏ cuốn vừa nghe, cuốn đã nghe xong / đã nghe hết phần có, cuốn chưa có chương nào nghe được, và sách chỉ có chữ khi
 *  máy chưa có giọng đọc (`speaks` false) - bấm vào đó không phát được. */
export function otherBooksToHear(books: readonly ListenBook[], currentId: string | undefined, speaks: boolean, limit = 3): ListenBook[] {
  const open = books.filter(
    (book) =>
      book.id !== currentId &&
      !book.progress.finished &&
      !book.progress.caughtUp &&
      // Sách chỉ có chữ chưa chương nào có audio (chaptersAvailable 0) nhưng giọng máy đọc được ngay.
      (book.stage === "text" ? speaks && book.chaptersTotal > 0 : book.chaptersAvailable > 0),
  );
  const started = (book: ListenBook) => Boolean(book.state.last);
  const listening = open.filter(started).sort((a, b) => (b.state.last?.at ?? 0) - (a.state.last?.at ?? 0));
  return [...listening, ...open.filter((book) => !started(book))].slice(0, limit);
}

/** Còn ít hơn chừng này giây là "nghe gần hết" một chương: nghe tiếp thì sang chương kế. */
const NEAR_END_SECONDS = 15;

/** Giây nghe tiếp trong một chương khi vào nó không qua chỗ nghe cuối: chỗ xa nhất đã nghe (`heard`) nếu chương chưa xong và chưa
 *  gần hết - chương đã nghe 111 giây mở lại không về 0:00 (soát a26 L10). */
export function chapterResumeAt(state: ListeningState, chapter: ListenChapter): number {
  const record = state.chapters[String(chapter.id)];
  if (!record || record.done || !(record.heard > 0)) return 0;
  const length = knownDuration(state, chapter);
  return length > 0 && length - record.heard < NEAR_END_SECONDS ? 0 : record.heard;
}

/** Chương nên phát khi bấm "Nghe": chỗ đang nghe dở nếu chương ấy còn nghe được (nghe gần hết thì sang chương
 *  kế, từ chỗ đã nghe tới trong chương ấy), không thì chương đầu tiên chưa nghe xong, cuối cùng là chương đầu. */
export function resumePoint(book: ListenBook, chapters: ListenChapter[]): { chapter: ListenChapter; at: number } | null {
  const playable = chapters.filter(canPlay);
  if (!playable.length) return null;
  const last = book.state.last;
  if (last) {
    const index = playable.findIndex((chapter) => chapter.id === last.chapterId);
    if (index >= 0) {
      const chapter = playable[index];
      const length = knownDuration(book.state, chapter);
      const nearEnd = length > 0 && length - last.seconds < NEAR_END_SECONDS;
      if (!nearEnd) return { chapter, at: last.seconds };
      if (playable[index + 1]) return { chapter: playable[index + 1], at: chapterResumeAt(book.state, playable[index + 1]) };
      // Nghe tới cuối chương cuối ĐÃ CÓ của một cuốn còn đang làm: đứng yên ở đó, đừng quay về chương đầu.
      if (!book.complete) return { chapter, at: last.seconds };
    }
  }
  const unheard = playable.find((chapter) => !book.state.chapters[String(chapter.id)]?.done);
  return unheard ? { chapter: unheard, at: chapterResumeAt(book.state, unheard) } : { chapter: playable[0], at: 0 };
}

/** Chỗ nghe tiếp mà MỌI thẻ và nút nói - và phát khi bấm (soát a26 L10): cuốn đang nằm trong trình phát thì đúng chỗ trình phát đang
 *  đứng (`here` - chỗ đã lưu có thể cũ, chỉ làm mới khi dừng), không thì `resumePoint`. */
export function resumeTarget(
  book: ListenBook,
  chapters: ListenChapter[],
  here: { chapterId: number; seconds: number } | null,
  stampMs = Infinity,
): { chapter: ListenChapter; at: number } | null {
  // Thiết bị khác đã nghe xa hơn SAU lần cuối máy này nạp/lưu (`stampMs`): mọi nút nói chỗ của máy kia - đúng chỗ bấm sẽ phát (soát a27 lỗi 2).
  if (here && newerElsewhere(book.state.last, stampMs, here)) here = null;
  const chapter = here ? chapters.find((item) => item.id === here.chapterId) : undefined;
  return chapter && here ? { chapter, at: here.seconds } : resumePoint(book, chapters);
}

/** Lệch (giây) từ đó chỗ nghe của thiết bị khác mới là "chỗ khác" - ít hơn là cùng chỗ (lưu chậm vài giây). */
export const ELSEWHERE_SECONDS = 30;

/** Chỗ nghe máy chủ đang giữ (`last`) được ghi SAU lần cuối máy này nạp hay lưu (`stampMs`, mili giây) - tức của thiết bị khác - và xa chỗ
 *  máy này đang đứng (`here`): nghe tiếp ở đây phải đi tới chỗ ấy (có nút quay lại) hay hỏi, đừng phát chỗ cũ rồi lưu đè chỗ mới hơn.
 *  Không thì null. */
export function newerElsewhere(
  last: { chapterId: number; seconds: number; at: number } | null | undefined,
  stampMs: number,
  here: { chapterId: number; seconds: number },
): { chapterId: number; seconds: number; at: number } | null {
  if (!last || !(last.at * 1000 > stampMs + 1000)) return null;
  if (last.chapterId === here.chapterId && Math.abs(last.seconds - here.seconds) < ELSEWHERE_SECONDS) return null;
  return last;
}

/** Độ dài chương: của gói sách, hay - chương đọc to chưa có audio - độ dài trình phát đã ghi lúc nghe (giây ảo của bộ máy đọc to). */
export function knownDuration(state: ListeningState, chapter: ListenChapter): number {
  return chapter.duration > 0 ? chapter.duration : (state.chapters[String(chapter.id)]?.duration ?? 0);
}

export function chapterHeard(state: ListeningState, chapter: ListenChapter): number {
  const record = state.chapters[String(chapter.id)];
  if (!record) return 0;
  if (record.done) return 1;
  const length = knownDuration(state, chapter);
  return length > 0 ? Math.min(1, record.heard / length) : 0;
}

/** Tìm không dấu: "tap 16" khớp "Tập 16", "duc tri" khớp "Đức Trí". */
export function foldVietnamese(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
}

/** Nhãn cho hai cuốn cùng tên: dự án làm ở máy này, hay bản nhập từ file sách. Cuốn khác (sách chỉ-chữ, sách từ máy khác): không nhãn. */
export function twinKind(book: Pick<ListenBook, "capabilities" | "imported">): string {
  return book.capabilities?.workshop ? S.s_du_an_4f139d43 : book.imported ? S.s_da_nhap_47b970fc : "";
}

/** Mã các cuốn mà thư viện còn một cuốn nữa CÙNG TÊN (hai bản của một truyện, hai lần thêm): lưới thêm một dòng phụ để phân biệt (soát UX a15). */
export function twinBookIds(books: readonly Pick<ListenBook, "id" | "title">[]): Set<string> {
  const count = new Map<string, number>();
  const key = (book: Pick<ListenBook, "title">) => foldVietnamese(book.title.trim().replace(/\s+/g, " "));
  for (const book of books) count.set(key(book), (count.get(key(book)) ?? 0) + 1);
  return new Set(books.filter((book) => (count.get(key(book)) ?? 0) > 1).map((book) => book.id));
}

/** Ô "Tìm sách": khớp tên, tác giả hoặc giọng kể, không phân biệt hoa thường và dấu ("nguyen" tìm ra "Nguyễn"). `folded` đã qua foldVietnamese. */
/** Chữ tìm (đã gấp dấu) của từng cuốn, nhớ theo đối tượng cuốn: gõ một phím trong thư viện 3000 cuốn không gấp dấu lại 3000 lần
 *  (docs/PERF_WEB.md). Cuốn đổi tên là một đối tượng mới (dữ liệu truy vấn không sửa tại chỗ). */
const searchKeys = new WeakMap<object, string>();

export function bookMatchesQuery(book: Pick<ListenBook, "title" | "author" | "narrator">, folded: string): boolean {
  // Mọi chuỗi khoảng trắng (hai dấu cách, dấu cách không ngắt của "Tập 2") so như một dấu cách.
  const query = folded.replace(/\s+/g, " ");
  if (!query.trim()) return true;
  let key = searchKeys.get(book);
  if (key === undefined) {
    key = foldVietnamese(`${book.title} ${book.author ?? ""} ${book.narrator}`).replace(/\s+/g, " ");
    searchKeys.set(book, key);
  }
  return key.includes(query);
}

/** Một lời báo "<máy> đã đổi … từ X sang Y" (webui/package_share.py `notices`). */
export interface EditsNotice {
  id: string;
  at: number;
  device: string;
  label: string;
}

/** Tên giọng để HIỆN cho người nghe: nhãn ("Bảo Trang") nếu máy chủ gửi, không thì khoá (VieNeu: khoá cũng là tên). Chỗ GỬI giọng về máy chủ dùng `preset`. */
export function voiceName(voice: { preset: string; label?: string } | null | undefined): string {
  return voice?.label || voice?.preset || "";
}

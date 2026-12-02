import { ScriptScope } from "./ScriptScope";
import { Presence } from "../shared/MotionPresence";
import { S } from "../shared/strings.generated";
import { MoreInfo } from "@/shared/SettingsNav";
import { FIRST_LINE_ICON, FIRST_LINE_ROW, OneLineFit } from "@/shared/OneLineFit";
import { MotionRegion } from "@/shared/MotionRegion";
import { MotionPresence, Reveal } from "@/shared/MotionPresence";
import { useListPresence, type PresentRow } from "@/shared/motion";
import { Fold } from "@/shared/Collapse";
import * as DropdownMenu from "@/shared/DropdownMenu";
import * as Popover from "@/shared/Popover";
import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { AlertTriangle, BookOpenText, Check, ChevronDown, SkipBack, SkipForward, Clock, Pause, Play, RefreshCw, Search, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import { toast } from "@/shared/toast";
import { hueOf } from "@/listen/BookScreen";
import { AvatarBook, PersonAvatar } from "@/shared/PersonAvatar";
import { useClip } from "@/listen/clip";
import { cn } from "@/shared/cn";
import { formatNumber } from "@/shared/format";
import { useMediaQuery } from "@/shared/media";
import { SelectionMark, Button, EmptyState, FilterRow, IconButton, Kbd, ChoiceRow, Sheet, Skeleton, ContentSkeleton, InlineError } from "@/shared/ui";
import { api, urls } from "./api";
import { NameInLine, useNamesInLine } from "./NameReadings";
import { UNDO_MS, optimistic, undoAction, undoSteps, usePendingNote } from "./decisions";
import { seenDelivery, seenFor, theirDelivery, verdictWord, warnElsewhere, type SeenDelivery } from "./elsewhere";
import { findRanges, splitByRanges, wrapIndex } from "./scriptFind";
import { useFadeScroller } from "@/shared/scrollFade";

// Tab "Kịch bản" (webui/casting_review.py, docs/STUDIO_REVIEW.md mục 3): đọc cả chương như kịch bản - câu nào của ai - và
// đổi người nói của bất kỳ câu thoại hay nội tâm nào. Hộp "Việc cần duyệt" chỉ đưa ra chỗ máy nghi; ở đây người nghe duyệt
// cả chương. Sửa đi đúng đường của thẻ "Ai nói câu này" (POST /speaker -> overrides.json -> dây chuyền áp ở ranh giới
// chương, câu đã thu thì thu lại), nên không có gì phải chờ; mỗi lần sửa hay xác nhận là một nhãn cho vòng học.

export interface Person {
  avatar?: import("@/shared/avatar").AvatarRef;
  value: string;
  label: string;
  lines: number;
  /** "Người mới…": người nghe tạo người nói chưa có trong sách - giới để dây chuyền chọn giọng như bước phân vai. */
  newGender?: "male" | "female" | "unknown";
}

interface Hint {
  kind: "turn" | "vocative" | "address" | "unsure";
  note: string;
  suggest?: string;
}

interface Wish {
  value: string;
  label: string;
  state: "pending" | "applied" | "refused";
  reason?: string;
}

export interface Line {
  scene?: number | null;
  sceneBreak?: boolean;
  segmentId: number;
  stableId: string;
  textSha256: string;
  seq: number;
  paragraph: number | null;
  text: string;
  kind: string;
  speaker: string;
  current: string;
  label: string;
  editable: boolean;
  hasAudio: boolean;
  hint: Hint | null;
  wish: Wish | null;
  /** Cảm xúc / mức của câu (sách đời cũ không có: null) và yêu cầu sửa cách đọc của người nghe. */
  emotion: string | null;
  intensity: number | null;
  lineWish: LineWish | null;
  /** Chữ người nghe sửa đang được đọc thay câu gốc (đã áp); null = đọc đúng chữ sách. */
  spoken: string | null;
  /** Người nghe đã xin thu lại câu này và dây chuyền chưa thu; null = không có yêu cầu nào đang chờ. */
  retake?: "pending" | null;
  /** Phán quyết "Nghe lại" của câu (reviews.json): "Thu lại" gửi nó làm `seen` - máy kia vừa quyết khác thì được hỏi. */
  verdict?: "ok" | "redo" | null;
}

interface LineWish {
  kind: string;
  emotion: string;
  intensity: number | null;
  /** Chữ đem đọc đang chờ áp ("" = trả về chữ sách). */
  spoken?: string;
  state: "pending" | "applied" | "refused";
  reason?: string;
}

export interface Delivery {
  kind?: string;
  emotion?: string;
  intensity?: number;
  speaker?: string;
  /** Người nói là người MỚI (chưa có trong sách) với giới này: đi đường "Người mới…" của POST /speaker sau khi câu thành lời thoại. */
  newGender?: "male" | "female" | "unknown";
  spoken?: string;
}

interface LineReply {
  elsewhere?: { delivery: SeenDelivery | null };
  requestedAt?: number;
  /** Mốc của yêu cầu người mới (chỉ khi `newGender`): Hoàn tác rút nó trước, rồi mới rút cách đọc câu. */
  speakerAt?: number;
}

/** Gửi cách đọc một câu (POST /line), dùng chung cho tab Kịch bản và trang đọc của cuốn mở từ file. Người nói MỚI cần hai bước - dây
 *  chuyền áp cách đọc câu (lời kể thành lời thoại) trước, người mới sau (store.speaker_request_problem xét yêu cầu câu đang chờ); bước sau hỏng
 *  (tên trùng...) thì rút luôn bước đầu, không để câu thành lời thoại mà chưa có người nói. */
export async function postLineFix(bookId: string, ref: { stableId: string; textSha256: string }, change: Delivery, wish: SeenDelivery | null | undefined): Promise<LineReply> {
  const { newGender, speaker, ...rest } = change;
  const url = `/api/books/${bookId}`;
  const seen = seenDelivery(wish);
  if (!newGender) return api<LineReply>(`${url}/line`, { method: "POST", body: { ...ref, ...rest, ...(speaker ? { speaker } : {}), seen } });
  const made = await api<LineReply>(`${url}/line`, { method: "POST", body: { ...ref, ...rest, seen } });
  try {
    const person = await api<{ requestedAt?: number }>(`${url}/speaker`, { method: "POST", body: { lines: [ref], speaker, newGender } });
    return { ...made, speakerAt: person.requestedAt };
  } catch (error) {
    if (made.requestedAt) await api(`${url}/line`, { method: "POST", body: { stableId: ref.stableId, withdraw: true, requestedAt: made.requestedAt } }).catch(() => undefined);
    throw error;
  }
}

/** "Hoàn tác" của một lần sửa cách đọc câu (thông báo sau POST /line): rút đúng lần bấm ấy; `answer` là lời đáp của `postLineFix`. */
export function undoLineFix(client: QueryClient, bookId: string, ref: { stableId: string; textSha256: string }, answer: LineReply) {
  const steps: { endpoint: string; decision: Record<string, unknown> }[] = [];
  if (answer.speakerAt) steps.push({ endpoint: "speaker", decision: { lines: [ref], requestedAt: answer.speakerAt } });
  steps.push({ endpoint: "line", decision: { stableId: ref.stableId, requestedAt: answer.requestedAt } });
  return undoSteps(client, bookId, steps, S.s_cau_nay_tro_lai_nhu_truoc_khi_sua_cach_doc_77690b99);
}

export interface ChapterScript {
  scopeRevision?: string;
  chapterId: number;
  index: number;
  title: string;
  previous: number | null;
  next: number | null;
  castReady: boolean;
  /** Người kể "tôi" của CHƯƠNG NÀY (null: chương kể ngôi ba) và chip của người ấy trong chương (null: chưa nói câu nào). */
  firstPerson: { value: string; label: string; chip?: string | null } | null;
  cast: Person[];
  others: Person[];
  lines: Line[];
}

interface ChapterEntry {
  chapterId: number;
  index: number;
  title: string;
  lines: number;
  speech: number;
  hints: number;
  decided: number;
}

interface Contents {
  castReady: boolean;
  chapters: ChapterEntry[];
}

export type Filter = "all" | "speech" | "doubt";
const FILTERS: Filter[] = ["all", "speech", "doubt"];

/** Ô tìm chữ: chữ đang gõ và chỗ khớp đang đứng (số thứ tự; chuyển vòng). */
interface FindState {
  text: string;
  at: number;
}

export const NARRATOR = "NARRATOR";
export const UNNAMED = "UNNAMED";
const FIXED: Person[] = [
  { value: NARRATOR, label: S.s_nguoi_ke_fd36cd15, lines: 0 },
  { value: UNNAMED, label: S.s_vai_phu_khong_ten_6395f0d2, lines: 0 },
];
// Gán nhanh bằng phím số: người nói nhiều nhất của chương đứng trước.
const HOTKEYS = 9;
// Nhịp hỏi nhẹ xem cửa sổ khác có sửa gì không (ms).
const STAMP_MS = 6000;
// Bộ cảm xúc của khâu phân tích (analysis.ALLOWED_EMOTIONS) và bốn mức cường độ.
export const EMOTIONS: [string, string][] = [
  ["neutral", S.s_binh_thuong_23c1bd43],
  ["happy", S.s_vui_2e2beffc],
  ["sad", S.s_buon_a1dc5853],
  ["angry", S.s_gian_19da03ba],
  ["afraid", S.s_so_485ed077],
  ["surprised", S.s_ngac_nhien_8b160295],
  ["tender", S.s_diu_dang_0d05b980],
  ["sarcastic", S.s_mia_mai_729f7055],
  ["excited", S.s_hao_hung_b8003bdb],
  ["tired", S.s_met_moi_304a36cf],
  ["whispering", S.s_thi_tham_ed2d29dd],
];
const EMOTION_LABEL = Object.fromEntries(EMOTIONS) as Record<string, string>;
const LEVELS = [S.s_nhe_52e76ce9, S.s_vua_8af1c03b, S.s_manh_52416a97, S.s_rat_manh_bef32ca9];
export const KINDS = [
  { value: "narration", label: S.s_loi_ke_eba0761e },
  { value: "dialogue", label: S.s_loi_thoai_4ed83728 },
  { value: "thought", label: S.s_noi_tam_885fce10 },
];

export function deliveryText(emotion: string, intensity: number | null): string {
  const label = EMOTION_LABEL[emotion] ?? emotion;
  return intensity ? `${label} · ${LEVELS[intensity]?.toLowerCase() ?? intensity}` : label;
}

/** Cách đọc một câu nói bằng lời ("loại câu: nội tâm, cảm xúc: buồn"); "" khi không đặt gì. */
export function deliveryWords({ kind, emotion, intensity, spoken }: SeenDelivery): string {
  return [
    kind ? S.s_loai_cau_0_ed69f21b(KINDS.find((item) => item.value === kind)?.label.toLowerCase() ?? kind) : "",
    emotion ? S.s_cam_xuc_0_8fc548ed(deliveryText(emotion, intensity).toLowerCase()) : "",
    spoken != null ? (spoken ? S.s_doc_la_0_328eec99(spoken) : S.s_tra_ve_chu_cua_sach_0451f8ec) : "",
  ]
    .filter(Boolean)
    .join(", ");
}

function hue(label: string): CSSProperties {
  return { ["--hue" as string]: hueOf(label) };
}

/** Bỏ dấu để gõ "tuan" tìm được "Tuấn". */
function fold(text: string): string {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
}

function isSpeech(line: Line): boolean {
  return line.kind === "dialogue" || line.kind === "thought";
}

/** Distinguish a chapter awaiting analysis from an empty filtered result. */
export function scriptEmptyTitle(total: number, who: string | null, label: string, filter: string): string {
  if (total === 0) return S.s_chua_co_kich_ban_0692980e;
  return who ? S.s_khong_co_cau_nao_cua_0_o_muc_nay_6a7fe340(label) : filter === "doubt" ? S.s_may_khong_nghi_cau_nao_trong_chuong_nay_89a0a346 : S.s_chuong_nay_chi_co_loi_ke_39589983;
}

/** Câu hiện ra theo bộ lọc; "Máy nghi" giữ câu nói liền trước mỗi chỗ nghi làm ngữ cảnh (mờ). Chip người nói (`who`) LỌC: chỉ câu nói của người
 *  ấy (đang chờ đổi người thì tính theo người mới), kể cả khi lọc "Máy nghi" (soát UX a23 B18). */
export function visibleLines(lines: Line[], filter: Filter, who: string | null): { line: Line; context: boolean }[] {
  const out: { line: Line; context: boolean }[] = [];
  if (who) {
    for (const line of lines) {
      if (!isSpeech(line) || (line.wish?.state === "pending" ? line.wish.value : line.current) !== who) continue;
      if (filter !== "doubt" || line.hint) out.push({ line, context: false });
    }
    return out;
  }
  if (filter !== "doubt") {
    for (const line of lines) if (filter === "all" || isSpeech(line)) out.push({ line, context: false });
    return out;
  }
  let previous: Line | null = null;
  for (const line of lines) {
    if (!isSpeech(line)) continue;
    if (line.hint) {
      if (previous && !out.some((entry) => entry.line.stableId === previous!.stableId)) out.push({ line: previous, context: true });
      out.push({ line, context: false });
    }
    previous = line;
  }
  return out;
}

// Chỉ ghi điều KHÁC giữa các chương: số câu nói gần như chương nào cũng có (chữ giống nhau trên mọi hàng thì không ghi trên hàng nào, soát 25-10),
// nên chỉ chương không có câu nói nào mới ghi "chỉ lời kể", rồi tới chỗ nghi và việc đã quyết.
function chapterExtras(chapter: ChapterEntry): string {
  return [
    chapter.speech ? "" : S.s_chi_loi_ke_6ec7b2cb,
    chapter.hints ? S.s_0_cho_nghi_cb433938(chapter.hints) : "",
    chapter.decided ? S.s_0_da_quyet_715a62cc(chapter.decided) : "",
  ]
    .filter(Boolean)
    .join(" · ");
}

function chapterLabel(chapter: ChapterEntry): string {
  return chapter.title || S.s_chuong_0_268b0521(chapter.index);
}

interface UndoStack {
  stack: { current: (() => boolean)[] };
  push: (undo: () => boolean) => void;
}

/** Ctrl+Z hoàn tác lần ghi gần nhất (soát UX a6 01-10): mọi lần ghi người nói của tab - từng câu hay cả chương - đẩy vào đây.
 *  Mỗi mục trả `false` khi lần ấy đã được hoàn tác (bằng nút trên thông báo). */
function useUndoStack(): UndoStack {
  const stack = useRef<(() => boolean)[]>([]);
  const push = useCallback((undo: () => boolean) => {
    stack.current = [...stack.current.slice(-19), undo];
  }, []);
  return { stack, push };
}

/** `nameOf`: tên hiện của một người nói từ mã của họ (để báo "trước đó đang là …"). */
function useAssign(bookId: string, chapterId: number, onUndoable: (undo: () => boolean) => void, nameOf: (value: string) => string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ lines, value, newGender }: { lines: Line[]; value: string; label: string; newGender?: Person["newGender"] }) =>
      api<{ lines: number; speaker: string; requestedAt: number; elsewhere?: Record<string, string> }>(`/api/books/${bookId}/speaker`, {
        method: "POST",
        body: {
          lines: lines.map((line) => ({ stableId: line.stableId, textSha256: line.textSha256 })),
          speaker: value,
          newGender: newGender ?? "",
          // Điều cửa sổ này đang thấy cho từng câu: máy chủ so với điều thật sự đang ghi, khác thì báo "vừa được sửa ở cửa sổ khác" (B19).
          seen: seenFor(lines, Object.fromEntries(lines.map((line) => [line.stableId, line.wish?.value ?? ""]))),
        },
      }),
    // Hiện ngay trên câu; bản thật về khi chương tải lại. Không ghi được thì câu trở lại như trước (onError).
    onMutate: ({ lines, value, label }) => {
      const ids = new Set(lines.map((line) => line.stableId));
      return optimistic<ChapterScript>(client, ["casting", bookId, chapterId], (data) => ({
        ...data,
        lines: data.lines.map((item) =>
          ids.has(item.stableId) ? { ...item, wish: { value, label, state: value === item.current ? "applied" : "pending" } } : item,
        ),
      }));
    },
    onSuccess: ({ lines: recorded, requestedAt, elsewhere }, { lines, value, label }) => {
      const line = lines[0];
      const replaced = Object.entries(elsewhere ?? {});
      const keep = lines.every((item) => value === item.current);
      // Như hộp việc: gán nhầm người thì "Hoàn tác" trả câu về đúng như trước lần bấm này (studio/decisions.ts). Nút trên
      // thông báo và Ctrl+Z dùng CHUNG một lần hoàn tác - bấm cả hai không hoàn tác hai lần.
      const action = undoAction(
        client,
        bookId,
        "speaker",
        [{ lines: lines.map((item) => ({ stableId: item.stableId, textSha256: item.textSha256 })), requestedAt, keep }],
        lines.length > 1
          ? S.s_0_cau_tro_lai_nhu_truoc_8b66dcb7(lines.length)
          : line.wish?.state === "pending"
            ? S.s_tro_lai_quyet_dinh_truoc_cau_nay_cua_0_d64092bb(line.wish.label)
            : S.s_cau_nay_lai_la_cua_0_82aa6bb3(line.label),
      );
      let used = false;
      const run = () => {
        if (used) return false;
        used = true;
        action.onClick();
        return true;
      };
      onUndoable(run);
      // Không chặn: lần ghi đã vào; nói để người nghe biết mình vừa thay một lựa chọn mới hơn những gì màn này thấy - "Lấy của máy kia"
      // là hoàn tác lần ghi này (yêu cầu nó thay trở lại).
      if (replaced.length) warnElsewhere(replaced.length, replaced[0][1] ? nameOf(replaced[0][1]) : "", run);
      const undo = { action: { label: action.label, onClick: run }, duration: UNDO_MS };
      if (keep) {
        toast.success(recorded > 1 ? S.s_da_xac_nhan_0_cau_cua_1_d26ebd5f(recorded, label) : S.s_da_xac_nhan_cau_nay_cua_0_6fa40cfd(line.label), {
          ...undo,
        });
        return;
      }
      toast.success(recorded > 1 ? S.s_da_ghi_0_cau_cua_1_c1ccd6a7(recorded, label) : S.s_da_ghi_cau_nay_cua_0_8b08302d(label), {
        // Chỉ câu đã thu mới phải thu lại - sách chưa thu thì không hứa điều ấy (soát UX a23).
        ...undo,
      });
    },
    onError: (error: Error, _variables, context) => {
      context?.restore();
      toast.error(S.s_chua_ghi_duoc_nguoi_noi_5ef0be83, { description: error.message });
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ["casting", bookId] });
      void client.invalidateQueries({ queryKey: ["work", bookId] });
    },
  });
}

// "Chương này đúng": người nghe đã đọc hết chương - ghi nhận người nói của mọi câu chưa ai quyết, trừ câu máy còn nghi.
// Mỗi xác nhận là một nhãn đúng cho vòng học (scripts/model_eval/listener_labels.py); dây chuyền áp thì không đổi gì.
function useConfirmChapter(bookId: string, onUndoable: (undo: () => boolean) => void, nameOf: (value: string) => string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (lines: Line[]) => {
      const groups = new Map<string, Line[]>();
      for (const line of lines) groups.set(line.current, [...(groups.get(line.current) ?? []), line]);
      // Mỗi nhóm một yêu cầu: giữ `requestedAt` của từng lần ghi để một nút Hoàn tác lùi được cả chương.
      const made: Record<string, unknown>[] = [];
      const elsewhere: Record<string, string> = {};
      let count = 0;
      for (const [speaker, group] of groups) {
        const refs = group.map((line) => ({ stableId: line.stableId, textSha256: line.textSha256 }));
        try {
          const answer = await api<{ lines: number; requestedAt: number; elsewhere?: Record<string, string> }>(`/api/books/${bookId}/speaker`, {
            method: "POST",
            body: { speaker, lines: refs, seen: Object.fromEntries(group.map((line) => [line.stableId, line.wish?.value ?? ""])) },
          });
          Object.assign(elsewhere, answer.elsewhere ?? {});
          count += answer.lines;
          made.push({ lines: refs, requestedAt: answer.requestedAt, keep: true });
        } catch (error) {
          // Các nhóm trước đã ghi thật (mỗi nhóm một yêu cầu): nói đúng số, không báo như chưa làm gì (soát a83 B11).
          if (count > 0) throw new Error(S.s_moi_xac_nhan_duoc_0_cau_con_lai_chua_ghi_1_6c8a052e(count, (error as Error).message));
          throw error;
        }
      }
      return { count, made, elsewhere };
    },
    onSuccess: ({ count, made, elsewhere }) => {
      // Nút trên thông báo và Ctrl+Z dùng CHUNG một lần hoàn tác (như sửa người nói từng câu).
      const action = undoAction(client, bookId, "speaker", made, S.s_0_cau_tro_lai_cho_duyet_a8cec9a6(count));
      let used = false;
      const run = () => {
        if (used) return false;
        used = true;
        action.onClick();
        return true;
      };
      onUndoable(run);
      const replaced = Object.values(elsewhere);
      if (replaced.length) warnElsewhere(replaced.length, replaced[0] ? nameOf(replaced[0]) : "", run);
      toast.success(S.s_da_xac_nhan_0_cau_la_dung_66ffefb7(count), {
        action: { label: action.label, onClick: run },
        duration: UNDO_MS,
      });
    },
    onError: (error: Error) => toast.error(S.s_chua_xac_nhan_duoc_0804addb, { description: error.message }),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ["casting", bookId] });
      void client.invalidateQueries({ queryKey: ["work", bookId] });
    },
  });
}

/** "Thu lại câu này" (một câu hay cả nhóm Shift-chọn): cùng đường với nút của trình phát và "Cần thu lại" ở Cần nghe lại (POST /review
 *  verdict redo -> overrides.json `retakes`), một lần bấm một mốc. Chỉ câu ĐÃ THU mới có gì để thu lại - câu chưa thu bị bỏ qua và nói rõ. */
function useRetake(bookId: string, chapterId: number, onUndoable: (undo: () => boolean) => void) {
  const client = useQueryClient();
  const body = (verdict: "redo" | null, lines: Line[]) => ({
    verdict,
    chapterId,
    lines: lines.map((line) => ({ stableId: line.stableId })),
    // Phán quyết màn này thấy cho từng câu: máy/cửa sổ khác vừa quyết khác thì hỏi giữ của mình hay lấy của máy kia (uxfix28 A).
    seen: Object.fromEntries(lines.map((line) => [line.stableId, line.verdict ?? ""])),
  });
  type Answer = { elsewhere?: Record<string, string> };
  // Lần ghi đã vào; máy kia vừa quyết khác thì hỏi - "Lấy của máy kia" ghi lại đúng phán quyết máy kia đã đặt cho từng câu.
  const warn = ({ elsewhere }: Answer) => {
    const replaced = Object.entries(elsewhere ?? {});
    if (!replaced.length) return;
    warnElsewhere(replaced.length, verdictWord(replaced[0][1]), () =>
      void Promise.all(
        replaced.map(([stableId, verdict]) => api(`/api/books/${bookId}/review`, { method: "POST", body: { verdict: verdict || null, stableId, chapterId } })),
      )
        .catch((error: Error) => toast.error(S.s_chua_lay_lai_duoc_2e01d8a8, { description: error.message }))
        .finally(refresh),
    );
  };
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["casting", bookId] });
    void client.invalidateQueries({ queryKey: ["work", bookId] });
    void client.invalidateQueries({ queryKey: ["book", bookId] });
  };
  const cancel = useMutation({
    mutationFn: (lines: Line[]) => api<Answer>(`/api/books/${bookId}/review`, { method: "POST", body: body(null, lines) }),
    onMutate: (lines) => {
      const ids = new Set(lines.map((line) => line.stableId));
      return optimistic<ChapterScript>(client, ["casting", bookId, chapterId], (data) => ({
        ...data,
        lines: data.lines.map((item) => (ids.has(item.stableId) ? { ...item, retake: null, verdict: null } : item)),
      }));
    },
    onSuccess: (answer) => {
      warn(answer);
      toast.success(S.s_da_bo_yeu_cau_thu_lai_c5881de5);
    },
    onError: (error: Error, _lines, context) => {
      context?.restore();
      toast.error(S.s_chua_bo_duoc_638141d7, { description: error.message });
    },
    onSettled: refresh,
  });
  const ask = useMutation({
    mutationFn: (lines: Line[]) => api<Answer>(`/api/books/${bookId}/review`, { method: "POST", body: body("redo", lines) }),
    onMutate: (lines) => {
      const ids = new Set(lines.map((line) => line.stableId));
      return optimistic<ChapterScript>(client, ["casting", bookId, chapterId], (data) => ({
        ...data,
        lines: data.lines.map((item) => (ids.has(item.stableId) ? { ...item, retake: "pending" as const, verdict: "redo" as const } : item)),
      }));
    },
    onSuccess: (answer, lines) => {
      warn(answer);
      let used = false;
      const run = () => {
        if (used) return false;
        used = true;
        void api(`/api/books/${bookId}/review`, { method: "POST", body: body(null, lines) })
          .then(() => toast.success(lines.length > 1 ? S.s_da_hoan_tac_0_cau_khong_phai_thu_lai_nua_afda5c27(lines.length) : S.s_da_hoan_tac_cau_nay_khong_phai_thu_lai_nua_5ba9e5c0))
          .catch((error: Error) => toast.error(S.s_chua_hoan_tac_duoc_164b754b, { description: error.message }))
          .finally(refresh);
        return true;
      };
      onUndoable(run);
      toast.success(lines.length > 1 ? S.s_da_ghi_thu_lai_0_cau_234ce9a0(lines.length) : S.s_da_ghi_thu_lai_cau_nay_9c9b1e4b, {
        action: { label: S.s_hoan_tac_e72ff675, onClick: run },
        duration: UNDO_MS,
      });
    },
    onError: (error: Error, _lines, context) => {
      context?.restore();
      toast.error(S.s_chua_ghi_duoc_9fa87a7d, { description: error.message });
    },
    onSettled: refresh,
  });
  return { ask, cancel };
}

function useLineFix(bookId: string, chapterId: number) {
  const client = useQueryClient();
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["casting", bookId] });
    void client.invalidateQueries({ queryKey: ["work", bookId] });
  };
  return useMutation({
    // `seen`: cách đọc màn này đang thấy cho câu - máy/cửa sổ khác vừa đổi khác thì được hỏi (uxfix28 A).
    mutationFn: ({ line, change }: { line: Line; change: Delivery }) => postLineFix(bookId, line, change, line.lineWish),
    onMutate: ({ line, change }) =>
      optimistic<ChapterScript>(client, ["casting", bookId, chapterId], (data) => ({
        ...data,
        lines: data.lines.map((item) =>
          item.stableId === line.stableId
            ? {
                ...item,
                lineWish: {
                  kind: change.kind ?? "",
                  emotion: change.emotion ?? "",
                  intensity: change.intensity ?? null,
                  ...(change.spoken !== undefined ? { spoken: change.spoken } : {}),
                  state: "pending",
                },
              }
            : item,
        ),
      })),
    onSuccess: (answer, { line }) => {
      const { elsewhere } = answer;
      if (elsewhere) {
        // "Lấy của máy kia": ghi lại những gì máy kia đã đặt (cách đọc câu không có Hoàn tác riêng); máy kia đã bỏ hết thì chỉ báo.
        const theirs = theirDelivery(elsewhere.delivery);
        const takeTheirs = () =>
          void api(`/api/books/${bookId}/line`, { method: "POST", body: { stableId: line.stableId, textSha256: line.textSha256, ...theirs } })
            .catch((error: Error) => toast.error(S.s_chua_lay_lai_duoc_2e01d8a8, { description: error.message }))
            .finally(refresh);
        warnElsewhere(1, elsewhere.delivery ? deliveryWords(elsewhere.delivery) : "", theirs ? takeTheirs : undefined);
      }
      // Hoàn tác như người nói / cách đọc tên / giọng: bấm nhầm một loại đoạn hay một chữ đem đọc thì rút được (soát a89 V7).
      toast.success(S.s_da_ghi_cach_doc_cau_nay_0db96b25, {
        action: answer.requestedAt ? undoLineFix(client, bookId, line, answer) : undefined,
        duration: UNDO_MS,
      });
    },
    onError: (error: Error, _variables, context) => {
      context?.restore();
      toast.error(S.s_chua_ghi_duoc_9fa87a7d, { description: error.message });
    },
    onSettled: refresh,
  });
}

// Bảng sửa cách đọc một câu: loại đoạn, cảm xúc, mức. Lời kể thành lời thoại / nội tâm thì phải chọn người nói (một câu
// thoại luôn có chủ). Mức do khâu phân tích hiệu chỉnh lại theo cảm xúc - thì thầm, dịu dàng tối đa "Vừa".
// `noWorkshop`: cuốn không có xưởng - tên riêng không có danh sách sẵn (cần sổ phân tích), nên không có mục "Tên trong câu" ở đây:
// trang đọc có hộp riêng chọn từ trong câu (listen/LineWishes.tsx).
export function DeliveryMenu({
  bookId,
  line,
  script,
  onSave,
  wide = false,
  noWorkshop = false,
  dirty,
}: {
  bookId: string;
  line: Line;
  script: ChapterScript;
  onSave: (change: Delivery) => void;
  wide?: boolean;
  noWorkshop?: boolean;
  /** Bảng còn lựa chọn chưa lưu không - chỗ mở bảng báo khi người nghe đóng (Esc, bấm ra ngoài) mà chưa lưu. */
  dirty?: { current: boolean };
}) {
  const waiting = line.lineWish?.state === "pending" ? line.lineWish : null;
  const [kind, setKind] = useState(waiting?.kind || line.kind);
  const [emotion, setEmotion] = useState(waiting?.emotion || line.emotion || "neutral");
  const [level, setLevel] = useState(waiting?.intensity ?? line.intensity ?? 0);
  // Lời kể thành lời thoại: chọn người nói bằng chính SpeakerMenu của "Ai nói câu này" (tìm, người của chương, người khác, “Người mới…”).
  const [picked, setPicked] = useState<Person | null>(null);
  const speaker = picked?.value ?? "";
  // Chữ đem đọc (STUDIO_REVIEW mục 7): sửa lỗi chữ / cách viết lạ của riêng câu này - sách giữ nguyên chữ của nó.
  const reading = line.spoken ?? line.text;
  const [words, setWords] = useState(waiting?.spoken || reading);
  const needsSpeaker = line.kind === "narration" && kind !== "narration";
  const names = useNamesInLine(bookId, line.text, !noWorkshop);
  const change: Delivery = {};
  if (kind !== line.kind) change.kind = kind;
  if (line.emotion !== null && emotion !== line.emotion) change.emotion = emotion;
  if (line.intensity !== null && level !== line.intensity) change.intensity = level;
  if (needsSpeaker && speaker) {
    change.speaker = speaker;
    if (picked?.newGender) change.newGender = picked.newGender;
  }
  const cleaned = words.replace(/\s+/g, " ").trim();
  if (cleaned !== reading.replace(/\s+/g, " ").trim()) {
    if (!cleaned) {
      if (line.spoken) change.spoken = ""; // ô trống: trả về chữ của sách
    } else change.spoken = cleaned === line.text.trim() ? "" : cleaned;
  }
  const ready = Object.keys(change).length > 0 && (!needsSpeaker || Boolean(speaker));
  // Khác lúc mở bảng (kể cả lựa chọn đang chờ áp đã điền sẵn) = còn thứ chưa lưu.
  const unsaved =
    kind !== (waiting?.kind || line.kind) ||
    emotion !== (waiting?.emotion || line.emotion || "neutral") ||
    level !== (waiting?.intensity ?? line.intensity ?? 0) ||
    Boolean(needsSpeaker && speaker) ||
    words !== (waiting?.spoken || reading);
  useEffect(() => {
    if (dirty) dirty.current = unsaved;
  }, [dirty, unsaved]);
  return (
    <MotionRegion as="div" className={cn("space-y-3 p-2", wide ? "w-full" : "w-[min(88vw,340px)]")} data-delivery-menu>
      {/* Mục tên nằm cuối bảng, dưới nếp cuộn - chỉ lối xuống đó ngay đầu bảng (soát UX 29-09). */}
      <div>
        <div className="mb-2 label-section text-fg-2">{S.s_loai_doan_4c243930}</div>
        <ChoiceRow label={S.s_loai_doan_4c243930} value={kind} onChange={setKind} options={KINDS} />
      </div>
      {needsSpeaker && (
        <div>
          <div className="mb-2 label-section text-fg-2">{S.s_ai_noi_ab25bbf5}</div>
          {picked ? (
            <div className={cn("flex items-center gap-2 py-2 text-sm text-accent-text", FIRST_LINE_ROW)}>
              <SelectionMark selected className={FIRST_LINE_ICON} />
              <OneLineFit className="flex-1 font-medium">{`${picked.label}${picked.newGender ? S.s_nguoi_moi_cc9a5f2d : ""}`}</OneLineFit>
              <button type="button" className="shrink-0 text-xs font-medium underline" onClick={() => setPicked(null)}>{S.s_doi_8f75900f}</button>
            </div>
          ) : (
            <div className="py-1">
              <SpeakerMenu line={line} script={script} onPick={setPicked} embedded />
            </div>
          )}
        </div>
      )}
      <Fold storageKey="delivery.emotion" title={S.s_cam_xuc_05c1aee0} summary={deliveryText(emotion, level)} bodyClassName="space-y-3 px-3 pb-3">
      {line.emotion !== null && (
        <div>
          <div className="mb-2 label-section text-fg-2">{S.s_cam_xuc_05c1aee0}</div>
          <ChoiceRow wrap label={S.s_cam_xuc_05c1aee0} value={emotion} onChange={setEmotion} options={EMOTIONS.map(([value, label]) => ({ value, label }))} />
        </div>
      )}
      {line.intensity !== null && (
        <div>
          <div className="mb-2 label-section text-fg-2">{S.s_muc_10267bc5}</div>
          <ChoiceRow
            label={S.s_muc_10267bc5}
            value={String(level)}
            onChange={(value) => setLevel(Number(value))}
            options={LEVELS.map((label, index) => ({ value: String(index), label }))}
          />
          <p className="mt-2 text-caption leading-snug text-fg-3">{S.s_may_giu_muc_trong_tam_giong_doc_duoc_thi_t_0b46ded3}</p>
        </div>
      )}
      </Fold>
      <label className="block">
        <span className="mb-2 block label-section text-fg-2">{S.s_chu_dem_doc_9772701b}</span>
        <textarea
          id={`spoken-${line.stableId}`}
          aria-label={S.s_chu_may_se_doc_thay_cho_cau_nay_a93194d6}
          placeholder={S.s_go_chu_muon_may_doc_de_trong_doc_dung_chu_e25320a7}
          value={words}
          onChange={(event) => setWords(event.target.value)}
          rows={Math.min(5, Math.max(2, Math.ceil(words.length / 42)))}
          className="w-full resize-y rounded-control border border-line bg-panel px-3 py-2 text-sm leading-relaxed outline-none focus:border-focus"
        />
        <span className="mt-1 block text-caption leading-snug text-fg-3">{S.s_chi_sua_chu_dem_doc_sach_giu_nguyen_bfa41b6d}{line.spoken ? S.s_xoa_het_de_dung_chu_goc_e7344ee8 : ""}
        </span>
      </label>
      {line.spoken && (
        <button type="button" className="text-xs font-medium text-accent-text" onClick={() => setWords(line.text)}>{S.s_dung_chu_goc_b0016031}</button>
      )}
      <Button size="sm" variant="primary" className="w-full" disabled={!ready} onClick={() => onSave(change)}>
        {needsSpeaker && !speaker ? S.s_chon_nguoi_noi_truoc_f3e512e0 : S.s_luu_cho_cau_nay_6402d7a6}
      </Button>
      {/* Tên riêng trong câu đọc sai là sai ở MỌI câu có tên ấy: sửa ngay tại đây, cho cả cuốn (mục "Cách đọc tên" ở tab
          Nhân vật) - tách khỏi nút "Lưu cách đọc" vốn chỉ cho riêng câu này. */}
      {names.length > 0 && (
        <Fold storageKey="delivery.names" title={S.s_ten_trong_cau_7a39c9f4} summary={S.s_0_ten_f2f08473(names.length)} bodyClassName="px-3 pb-3"><div data-names-section>
          <div className="mb-2 label-section text-fg-2">{S.s_ten_ca_cuon_050a79ad}</div>
          <div className="space-y-2">
            {names.map((item) => (
              <NameInLine key={item.surface} bookId={bookId} item={item} />
            ))}
          </div>
        </div></Fold>
      )}
    </MotionRegion>
  );
}

/** Cách đọc mặc định ("Bình thường · vừa", không có yêu cầu đang chờ): không phải thông tin, chỉ là lối vào sửa - nên hiện khi rê / chọn câu
 *  và đứng ở cột hành động bên phải câu (không chiếm một dòng dưới mọi câu thoại). */
function plainDelivery(line: Line): boolean {
  return line.lineWish?.state !== "pending" && line.emotion === "neutral" && (!line.intensity || line.intensity === 1);
}

function DeliveryChip({
  bookId,
  line,
  script,
  open,
  onOpenChange,
  onSave,
  quiet,
  active,
}: {
  bookId: string;
  line: Line;
  script: ChapterScript;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (change: Delivery) => void;
  quiet: boolean;
  /** Câu đang được chọn: chip "mặc định" chỉ hiện ở câu này (hay khi rê chuột). */
  active: boolean;
}) {
  const phone = useMediaQuery("(max-width: 639px)");
  const dirty = useRef(false);
  if (line.emotion === null) return null;
  // Esc / bấm ra ngoài khi còn lựa chọn chưa lưu: bảng đóng và lựa chọn mất - nói ra thay vì lặng lẽ (soát UX a23).
  const dismiss = (next: boolean) => {
    if (!next && dirty.current) {
      toast.warning(S.s_chua_luu_cach_doc_cua_cau_nay_bc80163a, { description: S.s_lua_chon_vua_roi_da_bo_mo_lai_va_bam_luu_c_d852e9da });
    }
    dirty.current = false;
    onOpenChange(next);
  };
  const waiting = line.lineWish?.state === "pending" ? line.lineWish : null;
  const text = waiting
    ? deliveryText(waiting.emotion || line.emotion, waiting.intensity ?? line.intensity)
    : deliveryText(line.emotion, line.intensity);
  // "Bình thường · vừa" là mặc định, không phải thông tin - lặp dưới mọi câu chỉ làm rối (soát UX a8, mục 20). Chỉ hiện khi khác
  // mặc định, hay khi chọn / rê vào câu (vẫn là lối vào sửa cách đọc).
  const hidden = plainDelivery(line) ? !active : quiet;
  const trigger = (
    <button
      type="button"
      onClick={(event) => event.stopPropagation()}
      aria-label={S.s_cach_doc_0_bam_de_sua_cbabcbd5(text)}
      className={cn(
        // Màn cảm ứng: nút chỉ 24 px - nới vùng chạm theo chiều dọc lên ~44 px (soát UX 29-09).
        "relative inline-flex h-6 items-center gap-1 rounded-control px-2 text-caption font-medium text-fg-3 hover:bg-panel hover:text-fg focus-visible:opacity-100 pointer-coarse:after:absolute pointer-coarse:after:inset-x-0 pointer-coarse:after:-inset-y-2.5 pointer-coarse:after:content-['']",
        // Màn chạm không có hover: nhãn hiện mờ thay vì ẩn hẳn (soát UX a13 #16).
        hidden && !open && "opacity-0 group-hover:opacity-100 pointer-coarse:opacity-60",
        waiting && "text-fg-2",
      )}
    >
      <Reveal when={waiting}><Clock className="size-3" /></Reveal>
      {text}
    </button>
  );
  // Esc trong ô sửa cách đọc tên chỉ đóng ô ấy (EditReading tự lo), không đóng cả bảng (soát UX 29-09).
  const keepOpenForNameEditor = (event: globalThis.KeyboardEvent) => {
    if ((event.target as HTMLElement | null)?.closest?.("[data-name-editor]")) event.preventDefault();
  };
  // Điện thoại: tấm trượt từ đáy, rộng hết màn - bảng nổi neo vào nút 24 px bị ép sát mép, cuộn trong khung thấp.
  if (phone) {
    return (
      <Sheet open={open} onOpenChange={dismiss} title={S.s_cach_doc_cau_nay_d8d0b9f1} trigger={trigger} onEscapeKeyDown={keepOpenForNameEditor}>
        <LineQuote line={line} />
        <DeliveryMenu bookId={bookId} line={line} script={script} onSave={onSave} wide dirty={dirty} />
      </Sheet>
    );
  }
  return (
    <Popover.Root open={open} onOpenChange={dismiss}>
      <Popover.Trigger asChild>{trigger}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="start"
          sideOffset={6}
          collisionPadding={12}
          onEscapeKeyDown={keepOpenForNameEditor}
          // Bảng cao hơn màn nhỏ (655 px trong khung 486 px: đỉnh ra ngoài màn, không với tới) - cuộn trong phần còn trống.
          className="z-50 max-h-[var(--radix-popover-content-available-height)] overflow-y-auto overscroll-contain rounded-cover border border-line bg-panel p-2 shadow-float"
        >
          <DeliveryMenu bookId={bookId} line={line} script={script} onSave={onSave} dirty={dirty} />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** Tấm trượt trên điện thoại che mất đúng câu vừa chạm (soát UX 30-09) - trích lại câu ấy ở đầu tấm. */
export function LineQuote({ line }: { line: Line }) {
  return <p className="mx-2 mt-2 break-words py-2 text-sm leading-snug text-fg-2">{line.text}</p>;
}

/** `phone`: trong tấm trượt - ô tìm không tự bật bàn phím (bàn phím che danh sách người của chương, lối chọn chính).
 *  `embedded`: nằm trong bảng khác (chọn người nói cho lời kể thành lời thoại ở bảng cách đọc câu): không giành con trỏ, danh sách thấp hơn, và không mời
 *  “Người kể” (một câu thoại phải có chủ). */
export function SpeakerMenu({
  line,
  script,
  onPick,
  phone = false,
  embedded = false,
}: {
  line: Line;
  script: ChapterScript;
  onPick: (person: Person) => void;
  phone?: boolean;
  embedded?: boolean;
}) {
  const scrollFade = useFadeScroller<HTMLDivElement>();
  const [query, setQuery] = useState("");
  const everyone = [...script.cast, ...script.others];
  const suggested = line.hint?.suggest ? everyone.find((person) => person.value === line.hint?.suggest) : undefined;
  const found = query.trim() ? everyone.filter((person) => fold(person.label).includes(fold(query.trim()))).slice(0, 8) : [];
  const item = (person: Person, _hotkey?: number) => {
    const current = person.value === line.current;
    return (
      <button
        key={person.value}
        type="button"
        onClick={() => onPick(person)}
        className={cn("flex min-h-9 w-full items-center gap-2 rounded-control px-2 py-1 text-left text-sm hover:bg-hover focus-visible:bg-hover focus-visible:outline-none pointer-coarse:min-h-11", FIRST_LINE_ROW)}
      >
        <PersonAvatar name={person.value} avatar={person.avatar} size={24} className={cn("[--icon-w:24px]", FIRST_LINE_ICON)} />
        <OneLineFit className="flex-1">{current ? S.s_dung_la_0_32e8685a(person.label) : person.label}</OneLineFit>
        {current ? <Check className="size-4 shrink-0 text-success" /> : <Reveal when={person.lines > 0}><span className="shrink-0 text-xs text-fg-3">{formatNumber(person.lines)}</span></Reveal>}
      </button>
    );
  };
  return (
    <MotionRegion as="div">
      <label className="flex h-9 items-center gap-2 rounded-control border border-line bg-panel-2 px-3 focus-within:border-focus">
        <Search className="size-4 shrink-0 text-fg-3" />
        <input
          autoFocus={!phone && !embedded}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && found[0]) onPick(found[0]);
          }}
          placeholder={S.s_tim_nguoi_khac_trong_truyen_35bd0d1a}
          aria-label={S.s_tim_nguoi_noi_70e3871e}
          spellCheck={false}
          autoComplete="off"
          className="min-w-0 flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-fg-3"
        />
      </label>
      <div ref={scrollFade.ref} style={scrollFade.style} className={cn("mt-2 overflow-y-auto", embedded ? "max-h-56" : phone ? "max-h-[60dvh]" : "max-h-[min(60vh,360px)]")}>
        {query.trim() ? (
          found.length ? (
            found.map((person) => item(person))
          ) : (
            // Người chưa từng được máy gán câu nào (linh thể nói trong 『』...): tạo người ấy - dây chuyền cấp giọng riêng
            // như bước phân vai, khác giọng người cùng chương.
            <div className="px-2 py-3">
              <p className="text-sm text-fg-2">{S.s_chua_co_ai_ten_nhu_the_trong_truyen_tao_ng_897641ec}{query.trim()}”:</p>
              <div className="mt-2 flex gap-2">
                {(
                  [
                    ["male", S.s_nam_22dd59c8],
                    ["female", S.s_nu_e15bc11c],
                    ["unknown", S.s_khong_ro_8af7da78],
                  ] as const
                ).map(([gender, label]) => (
                  <button
                    key={gender}
                    type="button"
                    onClick={() => onPick({ value: query.trim(), label: query.trim(), lines: 0, newGender: gender })}
                    className="min-h-10 flex-1 rounded-control text-xs font-medium text-accent-text hover:bg-hover"
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )
        ) : (
          <>
            {suggested && suggested.value !== line.current && (
              <>
                <div className="px-2 pb-1 pt-2 label-section text-warning">{S.s_may_goi_y_1e7f4cfa}</div>
                {item(suggested)}
              </>
            )}
            {script.cast.length > 0 && (
              <>
                <div className="px-2 pb-1 pt-2 label-section text-fg-2">{S.s_trong_chuong_nay_73a2b156}</div>
                {script.cast.map((person, index) => item(person, index < HOTKEYS ? index + 1 : undefined))}
              </>
            )}
            <div className="px-2 pb-1 pt-2 label-section text-fg-2">{S.s_khac_bda82bf0}</div>
            {FIXED.filter((person) => !embedded || person.value !== NARRATOR).map((person) => item(person))}
          </>
        )}
      </div>
    </MotionRegion>
  );
}

function SpeakerChip({
  line,
  script,
  open,
  onOpenChange,
  onPick,
}: {
  line: Line;
  script: ChapterScript;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onPick: (person: Person) => void;
}) {
  const phone = useMediaQuery("(max-width: 639px)");
  const waiting = line.wish?.state === "pending";
  const shown = waiting ? line.wish!.label : line.label;
  const Icon = waiting ? Clock : line.wish?.state === "applied" ? Check : ChevronDown;
  const trigger = (
    <button
      type="button"
      tabIndex={-1}
      disabled={!script.castReady || !line.editable}
      aria-label={S.s_0_1_bam_de_doi_80d58682(line.kind === "thought" ? S.s_nguoi_nghi_ce1afa0f : S.s_nguoi_noi_9620707b, shown)}
      className="avatar inline-flex min-h-7 max-w-full items-center gap-1 rounded-full px-3 text-body-small font-medium transition-[filter] hover:brightness-95 disabled:cursor-default disabled:hover:brightness-100"
      style={hue(shown)}
    >
      <PersonAvatar name={line.current || shown} avatar={[...script.cast, ...script.others].find((person) => person.value === line.current)?.avatar} size={22} />
      <OneLineFit className="text-left">{shown}</OneLineFit>
      <Icon className={cn("size-3.5 shrink-0", line.wish?.state === "applied" && "text-success")} strokeWidth={2.25} />
    </button>
  );
  // Điện thoại: tấm trượt như bảng cách đọc câu - bảng nổi 288 px neo vào chip bị ép sát mép.
  if (phone) {
    return (
      <Sheet open={open} onOpenChange={onOpenChange} title={line.kind === "thought" ? S.s_ai_nghi_cau_nay_1d5dd20c : S.s_ai_noi_cau_nay_39d97e95} trigger={trigger}>
        <LineQuote line={line} />
        <div className="px-2 pt-2">
          <SpeakerMenu line={line} script={script} onPick={onPick} phone />
        </div>
      </Sheet>
    );
  }
  return (
    <Popover.Root open={open} onOpenChange={onOpenChange}>
      <Popover.Trigger asChild>{trigger}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="start"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 w-72 rounded-cover border border-line bg-panel p-2 shadow-float"
        >
          <SpeakerMenu line={line} script={script} onPick={onPick} />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

function ScriptRow({
  bookId,
  line,
  script,
  active,
  selected,
  marks,
  markNow = false,
  context,
  menuOpen,
  onMenu,
  onActivate,
  onExtend,
  onPick,
  deliveryOpen,
  onDelivery,
  onSaveDelivery,
  pendingNote,
  onRetake,
  onCancelRetake,
  onScope,
  rowRef,
}: {
  bookId: string;
  line: Line;
  script: ChapterScript;
  active: boolean;
  /** Nằm trong nhóm câu đang chọn (Shift): phím số / chọn người áp cho cả nhóm. */
  selected: boolean;
  /** Chỗ ô tìm chữ khớp trong câu (vị trí theo chữ gốc) và câu này có phải chỗ khớp đang đứng không. */
  marks?: [number, number][];
  markNow?: boolean;
  context: boolean;
  menuOpen: boolean;
  onMenu: (open: boolean) => void;
  onActivate: () => void;
  /** Shift + bấm: chọn từ câu đang đứng tới câu này. */
  onExtend: () => void;
  onPick: (person: Person) => void;
  deliveryOpen: boolean;
  onDelivery: (open: boolean) => void;
  onSaveDelivery: (change: Delivery) => void;
  /** Vế "chờ áp dụng khi sách chạy tiếp" / "bấm “Áp dụng thay đổi”…" đúng với tình trạng sách (studio/decisions.ts). */
  pendingNote: string;
  /** "Thu lại câu này" (chỉ câu đã thu) và bỏ yêu cầu ấy khi còn chờ. */
  onRetake: () => void;
  onCancelRetake: () => void;
  onScope: () => void;
  rowRef: (element: HTMLElement | null) => void;
}) {
  const clip = useClip();
  const id = `script-${line.segmentId}`;
  const playing = clip.current === id;
  const speech = isSpeech(line);
  const suggested = line.hint?.suggest ? [...script.cast, ...script.others].find((person) => person.value === line.hint?.suggest) : undefined;
  return (
    <MotionRegion as="div"
      elementRef={rowRef}
      data-line={line.stableId}
      tabIndex={speech ? (active ? 0 : -1) : undefined}
      onFocus={speech ? onActivate : undefined}
      onMouseDown={(event) => {
        // Shift + bấm chọn cả đoạn - không để trình duyệt bôi đen chữ giữa hai lần bấm.
        if (speech && event.shiftKey) event.preventDefault();
      }}
      onClick={speech ? (event) => (event.shiftKey ? onExtend() : onActivate()) : undefined}
      className={cn(
        "group transition-[background-color,box-shadow,opacity] duration-motion-fast grid grid-cols-[calc(var(--spacing)*7)_minmax(0,1fr)] gap-x-2 gap-y-1 rounded-control px-2 py-2 outline-none lg:grid-cols-[10rem_calc(var(--spacing)*7)_minmax(0,1fr)]",
        active && !selected && "bg-hover",
        selected && "text-accent-text",
        speech && "focus-visible:ring-2 focus-visible:ring-focus",
        context && "opacity-45",
        marks?.length && !selected && (markNow ? "ring-2 ring-inset ring-warning/60" : "ring-1 ring-inset ring-warning/25"),
      )}
    >
      {/* Ô người nói: chip bấm được cho câu thoại; câu kể ghi nhãn "Người kể" mờ - cột không bỏ trống, bảng đọc như kịch bản. Chip / nhãn cao
          bằng dòng chữ đầu (24,5 px) nên tâm hai bên trùng nhau và hàng chỉ cao đúng nội dung. */}
      <div className={cn("col-span-2 min-w-0 lg:col-span-1", !speech && "hidden lg:block")}>
        {speech ? (
          <SpeakerChip line={line} script={script} open={menuOpen} onOpenChange={onMenu} onPick={onPick} />
        ) : (
          <span className="flex min-h-7 items-center text-xs text-fg-3"><OneLineFit>{line.label || S.s_nguoi_ke_fd36cd15}</OneLineFit></span>
        )}
      </div>
      {/* Nút nghe đứng ngay trước chữ (cột cố định, cao bằng dòng chữ đầu): luôn sát chữ dù câu ngắn hay dài, không trôi sang mép phải. */}
      <div className="flex justify-center">
        {line.hasAudio && (
          <button
            type="button"
            tabIndex={-1}
            onClick={(event) => {
              event.stopPropagation();
              clip.toggle(id, urls.sample(bookId, line.segmentId));
            }}
            aria-label={playing ? S.s_dung_11554138 : S.s_nghe_cau_0_4329fb13(line.text)}
            className="grid size-7 place-items-center rounded-full text-fg-3 hover:bg-panel hover:text-fg"
          >
            <MotionRegion as="span" className="grid size-3.5 place-items-center">{playing ? <Pause className="size-3.5" fill="currentColor" strokeWidth={0} /> : <Play className="size-3.5 translate-x-[1px]" fill="currentColor" strokeWidth={0} />}</MotionRegion>
          </button>
        )}
      </div>
      <div className="flex min-w-0 flex-wrap items-start gap-x-2 gap-y-1">
      <SelectionMark selected={selected} className="mt-1" />
      {/* Hàng là phần tử thường (chứa nút, chip), không phải option: trạng thái "đang chọn" đọc bằng chữ ẩn thay cho aria-selected. */}
      {selected && <span className="sr-only">{S.s_dang_chon_8580d1e5}</span>}
      <div className="min-w-0 max-w-[44rem] flex-1 basis-[min(100%,16rem)]">
        <p className={cn("text-body leading-relaxed", selected ? "text-accent-text" : speech ? "text-fg" : "text-fg-2", line.kind === "thought" && "italic")}>
          {line.kind === "thought" && <span className="mr-2 rounded-control bg-hover px-2 py-px align-[1px] text-caption font-medium not-italic text-fg-2">{S.s_nghi_821be246}</span>}
          {marks?.length ? (
            splitByRanges(line.text, marks).map(([part, hit], index) =>
              hit ? (
                <mark key={index} className="rounded-control bg-warning-soft px-1 text-fg">
                  {part}
                </mark>
              ) : (
                part
              ),
            )
          ) : (
            line.text
          )}
        </p>
        <Reveal when={line.editable && !context && script.castReady}><Button size="sm" variant="ghost" onClick={onScope}>{S.s_scope_title}</Button></Reveal>
        {line.spoken && (
          <p className="mt-1 text-xs text-fg-2">{S.s_doc_la_4f8195e0}<span className="text-fg">{line.spoken}</span>
          </p>
        )}
        {script.castReady && !plainDelivery(line) && (
          <DeliveryChip bookId={bookId} line={line} script={script} open={deliveryOpen} onOpenChange={onDelivery} onSave={onSaveDelivery} quiet={!speech && !active} active={active} />
        )}
        {line.lineWish?.state === "pending" && (
          <p className="mt-1 flex items-center gap-2 text-xs text-fg-2">
            <Clock className="size-3.5 shrink-0" />
            {line.lineWish.kind
              ? S.s_da_doi_loai_cau_0_0c42f4ee(KINDS.find((item) => item.value === line.lineWish?.kind)?.label.toLowerCase())
              : S.s_da_ghi_cach_doc_cau_ce5474e2}
            {line.lineWish.spoken !== undefined ? (line.lineWish.spoken ? S.s_doc_la_0_613387f1(line.lineWish.spoken) : S.s_tra_ve_chu_cua_sach_b10a6f5a) : ""} -{" "}
            {pendingNote}.
          </p>
        )}
        {line.lineWish?.state === "refused" && (
          <p className="mt-1 flex items-center gap-2 text-xs text-danger">
            <AlertTriangle className="size-3.5 shrink-0" />{S.s_cach_doc_moi_khong_ap_duoc_3b993682}{line.lineWish.reason}
          </p>
        )}
        {line.hint && !context && (!line.wish || line.wish.state === "refused") && (
          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-warning">
            <span className="inline-flex items-start gap-2">
              <AlertTriangle className="mt-px size-3.5 shrink-0" />
              {line.hint.note}
            </span>
            {suggested && script.castReady && suggested.value !== line.current && line.wish?.value !== suggested.value && (
              <button
                type="button"
                onClick={() => onPick(suggested)}
                className="rounded-control px-2 py-1 font-medium text-warning hover:bg-warning-soft"
              >{S.s_gan_cho_6fe48d05}{suggested.label}
              </button>
            )}
          </p>
        )}
        {line.retake === "pending" && (
          <p className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-fg-2">
            <Clock className="size-3.5 shrink-0" />{S.s_da_xin_thu_lai_cau_nay_7919d78c}{pendingNote}.
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                onCancelRetake();
              }}
              className="font-medium text-accent-text hover:underline"
            >{S.s_bo_e07d3f4d}</button>
          </p>
        )}
        {line.wish?.state === "pending" && (
          <p className="mt-1 flex items-center gap-2 text-xs text-fg-2">
            <Clock className="size-3.5 shrink-0" />{S.s_da_ghi_6b67a4c2}{line.wish.label}{S.s_may_gan_c2531001}{line.label}) - {pendingNote}.
          </p>
        )}
        {line.wish?.state === "refused" && (
          <p className="mt-1 flex items-center gap-2 text-xs text-danger">
            <AlertTriangle className="size-3.5 shrink-0" />{S.s_yeu_cau_6833dc12}{line.wish.label}{S.s_khong_ap_duoc_1fe639f0}{line.wish.reason}
          </p>
        )}
      </div>
      {/* Việc phụ chỉ hiện khi rê / chọn câu (thu lại, cách đọc mặc định): sau cột chữ, không chiếm chỗ dưới câu. */}
      <div className="flex shrink-0 items-center gap-1">
        {/* Chỉ câu đã thu mới có gì để thu lại; câu chưa thu không có nút (chương chưa thu thì banner đầu tab đã nói). */}
        {line.hasAudio && line.retake !== "pending" && (
          <button
            type="button"
            tabIndex={-1}
            onClick={(event) => {
              event.stopPropagation();
              onRetake();
            }}
            aria-label={S.s_thu_lai_cau_0_3b48be85(line.text)}
            title={S.s_thu_lai_cau_nay_r_04ccfef4}
            className={cn(
              "grid size-7 place-items-center rounded-full text-fg-3 hover:bg-panel hover:text-fg focus-visible:opacity-100",
              !active && "opacity-0 group-hover:opacity-100 pointer-coarse:opacity-60",
            )}
          >
            <RefreshCw className="size-3.5" />
          </button>
        )}
        {script.castReady && plainDelivery(line) && (
          <DeliveryChip bookId={bookId} line={line} script={script} open={deliveryOpen} onOpenChange={onDelivery} onSave={onSaveDelivery} quiet={!speech && !active} active={active} />
        )}
      </div>
      </div>
    </MotionRegion>
  );
}

function nameOf(script: ChapterScript, value: string): string {
  return [...script.cast, ...script.others, ...FIXED].find((person) => person.value === value)?.label ?? value;
}

function ChapterScriptView({
  bookId,
  script,
  filter,
  who,
  find,
  onFound,
  onActive,
  wantedLine = null,
  pickLine = true,
  people,
  onPicked,
  undo: { stack: undos, push: pushUndo },
}: {
  bookId: string;
  script: ChapterScript;
  /** Ngăn xếp Ctrl+Z của cả tab (chương này lẫn nút "Xác nhận cả chương đúng"). */
  undo: UndoStack;
  filter: Filter;
  /** Chỉ xem câu của người này (chip người nói; null = tất cả). */
  who: string | null;
  /** Ô tìm chữ: chữ đang gõ và chỗ khớp đang đứng (mũi tên / Enter qua các chỗ khớp); `onFound` báo số câu khớp để ô hiện "2/7". */
  find: FindState;
  onFound: (count: number) => void;
  /** Câu đang chọn đổi (null = bỏ chọn): tab ghi vào URL để F5 về đúng chỗ (soát UX a23 B20). */
  onActive: (stableId: string | null) => void;
  /** Người gán bằng phím số (theo số trên chú giải): người nói của chương + người vừa gán qua ô tìm. */
  people: Person[];
  /** Vừa gán một người - người ngoài chú giải được thêm vào đó với số kế tiếp (soát UX a6 01-10). */
  onPicked: (person: Person) => void;
  /** Mở từ thẻ "Việc cần duyệt" (Tìm trong truyện…): tới câu này và mở sẵn ô chọn người nói. */
  wantedLine?: string | null;
  /** false: chỉ tới câu ấy để ĐỌC (thẻ nhóm "Đọc cả N câu") - không mở ô chọn che chữ. */
  pickLine?: boolean;
}) {
  // Ctrl+Z: hoàn tác lần gán gần nhất (soát UX a6 01-10: gán nhầm một phím số chỉ hoàn tác được trong vài giây thông báo).
  const assign = useAssign(bookId, script.chapterId, pushUndo, (value) => nameOf(script, value));
  const scopeClient = useQueryClient();
  const fixLine = useLineFix(bookId, script.chapterId);
  const retake = useRetake(bookId, script.chapterId, pushUndo);
  const clip = useClip();
  // Một lần cho cả chương, không mỗi câu một truy vấn.
  const pendingNote = usePendingNote(bookId);
  const [active, setActive] = useState<string | null>(null);
  // Nhiều câu liền nhau của cùng một người (Shift + ↑ ↓ hay Shift + bấm): một phím số gán cả nhóm.
  const [selected, setSelected] = useState<string[]>([]);
  const anchor = useRef<string | null>(null);
  const [menu, setMenu] = useState<string | null>(null);
  const [delivery, setDelivery] = useState<string | null>(null);
  const rows = useRef(new Map<string, HTMLElement>());
  const [scope, setScope] = useState<Line | null>(null);

  // Câu hiện ra theo bộ lọc; "Máy nghi" giữ câu nói liền trước mỗi chỗ nghi làm ngữ cảnh (mờ).
  const shown = useMemo(() => visibleLines(script.lines, filter, who), [script.lines, filter, who]);
  // Chỗ ô tìm chữ khớp (trong câu đang hiện): theo thứ tự đọc, tô trên câu và nhảy tới bằng Enter.
  const matches = useMemo(() => {
    const out = new Map<string, [number, number][]>();
    if (!find.text.trim()) return out;
    for (const { line, context } of shown) {
      if (context) continue;
      const ranges = findRanges(line.text, find.text);
      if (ranges.length) out.set(line.stableId, ranges);
    }
    return out;
  }, [shown, find.text]);
  const matchIds = useMemo(() => [...matches.keys()], [matches]);
  const nowMatch = matchIds.length ? matchIds[wrapIndex(find.at, matchIds.length)] : null;
  useEffect(() => onFound(matchIds.length), [matchIds.length, onFound]);
  useEffect(() => {
    if (nowMatch) rows.current.get(nowMatch)?.scrollIntoView({ block: "center" });
    // Chỉ cuộn khi người nghe đổi chỗ khớp (gõ chữ mới, Enter), không mỗi lần câu được tải lại.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nowMatch, find.text, find.at]);
  const speechRows = shown.filter((entry) => isSpeech(entry.line)).map((entry) => entry.line);
  const activeLine = speechRows.find((line) => line.stableId === active) ?? null;
  useEffect(() => onActive(active), [active, onActive]);

  useEffect(() => {
    setActive(null);
    setMenu(null);
    setDelivery(null);
    setSelected([]);
    anchor.current = null;
  }, [script.chapterId]);

  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.shiftKey || event.key.toLowerCase() !== "z") return;
      // Đang gõ trong ô chữ thì Ctrl+Z là của ô ấy.
      if (event.target instanceof Element && event.target.closest("input, textarea, select, [contenteditable=true], [role=dialog]")) return;
      event.preventDefault();
      // Lần đã hoàn tác bằng nút trên thông báo thì bỏ qua, lấy lần trước nữa; hết thì nói ra thay vì im lặng (soát UX a23).
      let undone = false;
      while (!undone && undos.current.length) undone = undos.current.pop()!();
      if (!undone) toast(S.s_khong_con_gi_de_hoan_tac_6b0854e7);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const range = (from: string | null, to: Line): string[] => {
    const start = speechRows.findIndex((line) => line.stableId === from);
    const end = speechRows.indexOf(to);
    if (start < 0 || end < 0) return [to.stableId];
    const [low, high] = start <= end ? [start, end] : [end, start];
    return speechRows.slice(low, high + 1).map((line) => line.stableId);
  };
  const focusRow = (line: Line | undefined, extend = false) => {
    if (!line) return;
    if (extend) {
      anchor.current ??= active ?? line.stableId;
      setSelected(range(anchor.current, line));
    } else {
      anchor.current = null;
      setSelected([]);
    }
    setActive(line.stableId);
    const element = rows.current.get(line.stableId);
    element?.focus({ preventScroll: true });
    element?.scrollIntoView({ block: "nearest" });
  };
  // Câu được mở từ thẻ "Việc cần duyệt": tới đó một lần và mở ô chọn người nói (tìm được mọi người trong truyện).
  const openedLine = useRef<string | null>(null);
  useEffect(() => {
    if (!wantedLine || openedLine.current === wantedLine) return;
    const line = script.lines.find((entry) => entry.stableId === wantedLine);
    if (!line) return;
    openedLine.current = wantedLine;
    requestAnimationFrame(() => {
      focusRow(line);
      // Mở từ thẻ là để đọc ngữ cảnh: câu ra GIỮA màn (focusRow chỉ cuộn "vừa đủ thấy" - hợp với ↑ ↓, còn ở đây câu nằm sát
      // thanh phát, không thấy câu sau).
      rows.current.get(line.stableId)?.scrollIntoView({ block: "center" });
      if (pickLine && script.castReady && line.editable) setMenu(line.stableId);
    });
    // focusRow đổi mỗi lần vẽ; chỉ chạy lại khi câu được mở hay nội dung chương đổi.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantedLine, script.lines]);
  // Menu đóng (chọn xong hay Esc) thì tiêu điểm về lại câu, để ↑ ↓ và phím số làm tiếp từ đó.
  const backTo = (line: Line) => {
    setMenu(null);
    setDelivery(null);
    requestAnimationFrame(() => rows.current.get(line.stableId)?.focus({ preventScroll: true }));
  };
  // Câu đang đứng nằm trong nhóm đã chọn thì gán cả nhóm; không thì chỉ câu ấy.
  const targets = (line: Line): Line[] =>
    selected.length > 1 && selected.includes(line.stableId) ? speechRows.filter((item) => selected.includes(item.stableId)) : [line];
  const pick = (line: Line, person: Person, refocus = true) => {
    if (refocus) backTo(line);
    if (!script.castReady || !line.editable) return;
    const group = targets(line);
    const lines = group.filter((item) => item.editable && !(item.wish && item.wish.value === person.value));
    if (!lines.length) return;
    onPicked(person);
    assign.mutate({ lines, value: person.value, label: person.label, newGender: person.newGender });
    // Chọn trong danh sách (Enter, bấm tên) cũng sang câu kế như phím số - soát UX a6: gán qua ô tìm xong phải tự bấm sang.
    const after = speechRows[speechRows.indexOf(group[group.length - 1]) + 1];
    if (refocus && after) requestAnimationFrame(() => focusRow(after));
  };

  // Thu lại câu đang đứng (hay cả nhóm Shift-chọn): chỉ câu đã thu và chưa xin; không câu nào thì nói vì sao thay vì im lặng.
  const askRetake = (line: Line) => {
    const group = targets(line);
    const lines = group.filter((item) => item.hasAudio && item.retake !== "pending");
    if (!lines.length) {
      const recorded = group.some((item) => item.hasAudio);
      toast(recorded ? S.s_cau_nay_da_xin_thu_lai_may_thu_khi_ap_dung_f84d9f60 : S.s_chua_thu_cau_nay_nen_chua_co_gi_de_thu_lai_d2bc2550);
      return;
    }
    retake.ask.mutate(lines);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLOListElement>) => {
    if (menu || delivery || event.altKey || event.ctrlKey || event.metaKey) return;
    const index = activeLine ? speechRows.indexOf(activeLine) : -1;
    if (event.key === "ArrowDown" || event.key === "j" || event.key === "J") {
      event.preventDefault();
      focusRow(speechRows[Math.min(index + 1, speechRows.length - 1)], event.shiftKey);
    } else if (event.key === "ArrowUp" || event.key === "k" || event.key === "K") {
      event.preventDefault();
      focusRow(speechRows[Math.max(index - 1, 0)], event.shiftKey);
    } else if (event.key === "Escape" && selected.length) {
      event.preventDefault();
      anchor.current = null;
      setSelected([]);
    } else if (event.key === "p" && activeLine?.hasAudio) {
      event.preventDefault();
      clip.toggle(`script-${activeLine.segmentId}`, urls.sample(bookId, activeLine.segmentId));
    } else if ((event.key === "Enter" || event.key === " ") && activeLine) {
      event.preventDefault();
      if (script.castReady && activeLine.editable) setMenu(activeLine.stableId);
    } else if (event.key === "/") {
      event.preventDefault();
      document.getElementById("script-find")?.focus();
    } else if ((event.key === "r" || event.key === "R") && activeLine) {
      event.preventDefault();
      askRetake(activeLine);
    } else if (event.key === "e" && activeLine && script.castReady && activeLine.emotion !== null) {
      event.preventDefault();
      setDelivery(activeLine.stableId);
    } else if (/^[1-9]$/.test(event.key) && activeLine) {
      const person = people[Number(event.key) - 1];
      if (!person) return;
      event.preventDefault();
      const group = targets(activeLine);
      pick(activeLine, person, false);
      focusRow(speechRows[speechRows.indexOf(group[group.length - 1]) + 1] ?? activeLine);
    }
  };

  if (!shown.length) {
    const label = people.find((person) => person.value === who)?.label ?? (who === UNNAMED ? S.s_chua_ro_be464a5a : "");
    return (
      <MotionRegion><EmptyState
        icon={BookOpenText}
        title={scriptEmptyTitle(script.lines.length, who, label, filter)}
        className="py-10"
      >
        {!script.lines.length ? S.s_kich_ban_hien_ra_khi_may_da_phan_tich_xong_6fe414dd : who ? S.s_bam_lai_ten_o_tren_de_xem_moi_nguoi_noi_1edb333f : filter === "doubt" ? S.s_chon_ca_chuong_de_doc_lai_toan_bo_940e0db5 : S.s_khong_co_cau_noi_nao_de_gan_nguoi_48cf1ced}
      </EmptyState></MotionRegion>
    );
  }
  return (
    // motionKey: hàng vào / ra tự khép / mở tại chỗ (LineRows), vùng chỉ trượt khi đổi bộ lọc / người nói - không mờ cả danh sách mỗi lần gán.
    <MotionRegion slideIndex={FILTERS.indexOf(filter)} motionKey={[filter, who]}>
      <MotionPresence open={selected.length > 1}>
        <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-control px-3 py-2 text-body-small" role="status">
          <span className="font-medium">{S.s_dang_chon_b79eb4ba}{selected.length}{S.s_cau_b07e1008}</span>
          <span className="text-fg-2">{S.s_phim_so_hay_chon_nguoi_o_mot_cau_trong_nho_342b4e5a}{selected.length}{S.s_cau_esc_bo_chon_f55d704f}</span>
          {(() => {
            // Thu lại cả nhóm: chỉ những câu đã thu (câu chưa thu không có gì để thu lại).
            const group = speechRows.filter((item) => selected.includes(item.stableId));
            const recorded = group.filter((item) => item.hasAudio && item.retake !== "pending").length;
            return (
              <Button
                size="sm"
                variant="ghost"
                icon={RefreshCw}
                disabled={!recorded || retake.ask.isPending}
                onClick={() => askRetake(group[0])}
                title={recorded ? "" : S.s_cac_cau_dang_chon_chua_thu_hay_da_xin_thu_283d1f95}
              >
                {recorded ? S.s_thu_lai_0_cau_f6a47026(recorded) : S.s_chua_co_ban_thu_9897618d}
              </Button>
            );
          })()}
        </p>
      </MotionPresence>
      <Presence>{scope && <ScriptScope key={scope.stableId} script={script} line={scope} onClose={() => setScope(null)} onApply={async (lines, person, revision) => {
        const fresh = await api<ChapterScript>(`/api/books/${bookId}/casting/${script.chapterId}`);
        if (!revision || fresh.scopeRevision !== revision) {
          scopeClient.setQueryData(["casting", bookId, script.chapterId], fresh);
          throw new Error(S.s_scope_changed);
        }
        await assign.mutateAsync({ lines, value: person.value, label: person.label, newGender: person.newGender });
        onPicked(person);
      }} />}</Presence>
      <ol aria-label={S.s_kich_ban_0_214591c3(script.title)} onKeyDown={onKeyDown} className="-mx-2 mt-3">
      {/* Hàng rời / vào danh sách (gán câu sang người khác khi đang lọc theo người nói) khép / mở tại chỗ; đổi chương hay bộ lọc thì dựng
          lại từ đầu (key) - cả danh sách trượt theo vùng cha, không từng hàng. */}
      <LineRows key={`${script.chapterId}|${filter}|${who ?? ""}`} items={shown}>
      {({ key, item: { line, context }, state, ref }) => {
        const index = shown.findIndex((entry) => entry.line.stableId === key);
        const before = shown[index - 1]?.line;
        const gap = index > 0 && (filter === "doubt" ? !context && !shown[index - 1]?.context && before?.seq !== line.seq - 1 : line.paragraph !== before?.paragraph);
        return (
          <li key={key} ref={ref} className={cn("motion-row", gap && "mt-2")} data-state={state} inert={state === "exit"}>
          <ScriptRow
            bookId={bookId}
            line={line}
            script={script}
            active={line.stableId === active}
            selected={selected.length > 1 && selected.includes(line.stableId)}
            marks={matches.get(line.stableId)}
            markNow={line.stableId === nowMatch}
            context={context}
            menuOpen={menu === line.stableId}
            onMenu={(open) => {
              if (!open) return backTo(line);
              setMenu(line.stableId);
              setActive(line.stableId);
            }}
            onActivate={() => {
              if (line.stableId !== active) {
                anchor.current = null;
                setSelected([]);
              }
              setActive(line.stableId);
            }}
            onExtend={() => {
              anchor.current ??= active ?? line.stableId;
              setSelected(range(anchor.current, line));
              setActive(line.stableId);
            }}
            onPick={(person) => pick(line, person)}
            deliveryOpen={delivery === line.stableId}
            onDelivery={(open) => {
              if (!open) return backTo(line);
              setDelivery(line.stableId);
            }}
            onSaveDelivery={(change) => {
              backTo(line);
              fixLine.mutate({ line, change });
            }}
            pendingNote={pendingNote}
            onScope={() => setScope(line)}
            onRetake={() => askRetake(line)}
            onCancelRetake={() => retake.cancel.mutate([line])}
            rowRef={(element) => {
              if (element) rows.current.set(line.stableId, element);
              else rows.current.delete(line.stableId);
            }}
          />
          </li>
        );
      }}
      </LineRows>
      </ol>
    </MotionRegion>
  );
}

type ShownLine = ReturnType<typeof visibleLines>[number];

/** Hàng của danh sách câu qua useListPresence (hàng ra giữ dữ liệu cuối của nó, khép lại rồi mới gỡ). */
function LineRows({ items, children }: { items: ShownLine[]; children: (row: PresentRow<ShownLine> & { ref?: (element: HTMLElement | null) => void }) => ReactNode }) {
  const rows = useListPresence(items, (entry) => entry.line.stableId);
  return <>{rows.map(children)}</>;
}

export function ChapterFooter({ bookId, script, onNext, onUndoable }: { bookId: string; script: ChapterScript; onNext: () => void; onUndoable: (undo: () => boolean) => void }) {
  const confirm = useConfirmChapter(bookId, onUndoable, (value) => nameOf(script, value));
  const open = script.lines.filter((line) => line.editable && !line.wish && !line.hint);
  const doubtful = script.lines.filter((line) => line.editable && !line.wish && line.hint).length;
  // Vùng riêng: vùng chương bên ngoài có motionKey cố định, không thấy "Duyệt N câu" đổi thành dòng chữ (soát chuyển động 139, 1.3).
  return (
    <MotionRegion className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
      {script.castReady && open.length > 0 ? (
        <div className="min-w-0">
          <Button size="sm" variant="ghost" icon={Check} loading={confirm.isPending} onClick={() => confirm.mutate(open)}>{S.s_duyet_9a137351}{open.length}{S.s_cau_b07e1008}</Button>
          <p className="mt-1 text-xs text-fg-3">{S.s_coi_nguoi_noi_cua_cac_cau_chua_ai_quyet_la_08ff324b}{doubtful ? S.s_tru_0_cau_may_con_nghi_f1d01f25(doubtful) : ""}{S.s_may_thoi_hoi_ctrl_z_de_hoan_tac_a01ae5fa}</p>
        </div>
      ) : (
        <span className="text-xs text-fg-3">
          {!script.castReady
            ? ""
            : doubtful
              ? S.s_con_0_cau_may_nghi_chua_ai_quyet_xem_cac_c_11c34308(doubtful)
              : S.s_moi_cau_noi_trong_chuong_da_co_nguoi_quyet_fea38465}
        </span>
      )}
      {script.next !== null && (
        <button type="button" onClick={onNext} className="touch-row inline-flex items-center gap-1 text-sm font-medium text-fg-2 hover:text-fg">{S.s_chuong_sau_d6c434e4}<SkipForward className="ink-end size-4" />
        </button>
      )}
    </MotionRegion>
  );
}

/** Mục lục tab Kịch bản. `enabled: false`: chỉ đọc bản trong bộ nhớ đệm (vẫn mang queryFn thật - xem useCachedBook), để trang dự án
 *  biết mục lục đã về chưa mà hoãn những lượt hỏi nặng khác (số việc cần duyệt) cho tab mở trước. */
export function useCastingContents(bookId: string, enabled = true) {
  return useQuery({
    queryKey: ["casting", bookId],
    queryFn: () => api<Contents>(`/api/books/${bookId}/casting`),
    enabled,
  });
}

/** Mở menu chọn chương thì cuộn tới chương đang xem (giữa khung), không bắt đầu ở chương đầu của danh sách dài. */
function scrollToChecked(element: HTMLElement | null) {
  const checked = element?.querySelector<HTMLElement>("[data-state=checked]");
  if (element && checked) element.scrollTop = checked.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop - element.clientHeight / 2;
}

/** Chọn chương: menu của app (Radix) thay ô chọn gốc của trình duyệt - mở ra có đánh dấu chương đang xem, kèm số câu nói / chỗ nghi từng chương. */
function ChapterMenu({ chapters, chapterId, narrow, onPick }: { chapters: ChapterEntry[]; chapterId: number | undefined; narrow: boolean; onPick: (id: number) => void }) {
  const current = chapters.find((chapter) => chapter.chapterId === chapterId);
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button
          type="button"
          id="script-chapter"
          aria-label={S.s_chuong_2d157977}
          className={cn("-ml-3 inline-flex min-h-9 min-w-0 flex-1 items-center gap-2 rounded-control px-3 py-1 text-sm font-medium transition-colors duration-motion-fast hover:bg-hover data-[state=open]:bg-hover sm:max-w-[26rem] sm:flex-initial", FIRST_LINE_ROW)}
        >
          <OneLineFit className="text-left">{current ? chapterLabel(current) : ""}</OneLineFit>
          <ChevronDown className={cn("fold-chevron ink-end [--icon-w:14px] size-4 shrink-0 text-fg-3", FIRST_LINE_ICON)} aria-hidden />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="start"
          sideOffset={4}
          collisionPadding={12}
          className="z-50 max-h-[min(24rem,var(--radix-dropdown-menu-content-available-height))] w-[min(30rem,calc(100vw-1.5rem))] overflow-y-auto overscroll-contain rounded-cover border border-line bg-panel p-2 shadow-float"
          ref={scrollToChecked}
        >
          <DropdownMenu.RadioGroup value={String(chapterId ?? "")} onValueChange={(value) => { if (Number(value) !== chapterId) onPick(Number(value)); }}>
            {chapters.map((chapter) => (
              <DropdownMenu.RadioItem
                key={chapter.chapterId}
                value={String(chapter.chapterId)}
                className={cn("flex min-h-9 cursor-default items-center gap-2 rounded-control px-2 py-2 text-sm outline-none data-[highlighted]:bg-hover data-[state=checked]:text-accent-text", FIRST_LINE_ROW)}
              >
                {/* Dấu chọn chung: luôn giữ chỗ, mờ vào / ra (ItemIndicator gắn / gỡ cứng). */}
                <SelectionMark selected={chapter.chapterId === chapterId} className={FIRST_LINE_ICON} />
                <OneLineFit className="flex-1">{chapterLabel(chapter)}</OneLineFit>
                <Reveal when={!narrow}><span className="shrink-0 text-xs text-fg-2">{chapterExtras(chapter)}</span></Reveal>
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

export function ScriptTab({ bookId }: { bookId: string }) {
  const [params, setParams] = useSearchParams();
  const [filter, setFilter] = useState<Filter>("all");
  const [who, setWho] = useState<string | null>(null);
  // Ô tìm chữ trong chương đang xem (soát UX a23 B18): chữ gõ, chỗ khớp đang đứng, và số câu khớp (ChapterScriptView báo về).
  const [find, setFind] = useState<FindState>({ text: "", at: 0 });
  // F5 về đúng chỗ (B20): câu đang chọn nằm trong URL (`at`); chỉ đọc MỘT lần lúc mở - sau đó URL chạy theo con trỏ chứ không kéo nó.
  const restoreAt = useRef(params.get("at"));
  // `setParams` đổi danh tính mỗi lần URL đổi: giữ qua ref để `remember` đứng yên, không thì mỗi lần sang tab khác nó lại ghi `at` vào URL mới.
  const setParamsNow = useRef(setParams);
  setParamsNow.current = setParams;
  const remember = useCallback(
    (stableId: string | null) =>
      setParamsNow.current(
        (previous) => {
          if ((previous.get("at") ?? null) === stableId) return previous;
          const next = new URLSearchParams(previous);
          if (stableId) next.set("at", stableId);
          else next.delete("at");
          return next;
        },
        { replace: true },
      ),
    [],
  );
  const [found, setFound] = useState(0);
  // Người gán qua ô tìm (vai phụ, người của chương khác): thêm vào chú giải với số kế tiếp để câu sau gán bằng một phím.
  const [added, setAdded] = useState<Person[]>([]);
  const undo = useUndoStack();
  const narrow = useMediaQuery("(max-width: 639px)");
  const contents = useCastingContents(bookId);
  const chapters = contents.data?.chapters ?? [];
  // Hai cửa sổ cùng sửa một sách (B19): hỏi nhẹ lần ghi yêu cầu cuối mỗi vài giây khi tab đang hiện; đổi thì chương đang xem tải lại.
  const client = useQueryClient();
  const stamp = useQuery({
    queryKey: ["casting", bookId, "stamp"],
    queryFn: () => api<{ stamp: number }>(`/api/books/${bookId}/casting/stamp`),
    enabled: contents.isSuccess,
    refetchInterval: STAMP_MS,
  });
  const lastStamp = useRef<number | null>(null);
  useEffect(() => {
    const value = stamp.data?.stamp;
    if (value === undefined) return;
    if (lastStamp.current !== null && lastStamp.current !== value) {
      void client.invalidateQueries({ queryKey: ["casting", bookId] });
      void client.invalidateQueries({ queryKey: ["work", bookId] });
    }
    lastStamp.current = value;
  }, [stamp.data?.stamp, bookId, client]);
  const asked = Number(params.get("chapter")) || undefined;
  // Mở đầu ở chương đầu tiên có chỗ máy nghi - nơi người nghe sửa được nhiều nhất.
  const fallback = chapters.find((chapter) => chapter.hints > 0) ?? chapters.find((chapter) => chapter.speech > 0) ?? chapters[0];
  const chapterId = asked && chapters.some((chapter) => chapter.chapterId === asked) ? asked : fallback?.chapterId;
  const script = useQuery({
    queryKey: ["casting", bookId, chapterId],
    queryFn: () => api<ChapterScript>(`/api/books/${bookId}/casting/${chapterId}`),
    enabled: chapterId !== undefined,
  });
  const go = (id: number | null) => {
    if (id === null) return;
    setWho(null);
    restoreAt.current = null;
    setFind((previous) => ({ ...previous, at: 0 }));
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        next.set("chapter", String(id));
        return next;
      },
      { replace: true },
    );
  };

  if (contents.isError && !contents.data) return <MotionRegion fadeThrough><InlineError message={S.s_ban_hay_kiem_tra_ket_noi_roi_tai_lai_kich_9c98c8b3} onRetry={() => void contents.refetch()} /></MotionRegion>;
  if (contents.isLoading) return <MotionRegion fadeThrough><ContentSkeleton className="mt-6" label={S.s_dang_tai_kich_ban_0eea9c53} /></MotionRegion>;
  if (!chapters.length) {
    return (
      <MotionRegion><EmptyState icon={BookOpenText} title={S.s_chua_co_kich_ban_0692980e} className="py-10">{S.s_kich_ban_hien_ra_khi_may_da_phan_tich_xong_6fe414dd}</EmptyState></MotionRegion>
    );
  }
  if (script.isError && !script.data) return <MotionRegion fadeThrough><InlineError message={S.s_ban_hay_kiem_tra_ket_noi_roi_tai_lai_chuon_a61802ff} onRetry={() => void script.refetch()} /></MotionRegion>;
  const data = script.data?.chapterId === chapterId ? script.data : undefined;
  const entry = chapters.find((chapter) => chapter.chapterId === chapterId);
  const doubts = data?.lines.filter((line) => line.hint).length ?? entry?.hints ?? 0;
  const said = (person: Person) =>
    data?.lines.filter((line) => isSpeech(line) && (line.wish?.state === "pending" ? line.wish.value : line.current) === person.value).length ?? 0;
  // Câu "chưa rõ ai nói" (nhóm vô danh UNKNOWN/ANONYMOUS - gồm vai phụ không tên): không phải một người trong chú giải nên không có số phím.
  const unnamed =
    data?.lines.filter((line) => isSpeech(line) && (line.wish?.state === "pending" ? line.wish.value : line.current) === UNNAMED).length ?? 0;
  const people: Person[] = data
    ? [
        ...data.cast,
        ...added.filter((person) => !data.cast.some((item) => item.value === person.value)).map((person) => ({ ...person, lines: said(person) })),
      ]
    : [];
  return (
    <AvatarBook.Provider value={bookId}><MotionRegion as="div" className="mt-5" motionKey={[filter, who, chapterId, Boolean(data), data?.castReady]}>
      <p className="max-w-3xl text-sm text-fg-2">{S.s_bam_ten_de_doi_nguoi_noi_dau_vang_la_cau_c_bf16b47d}</p>
      <MotionPresence open={Boolean(data && data.lines.length > 0 && !data.lines.some((line) => line.hasAudio))}>
        <p className="mt-1 max-w-3xl text-sm text-fg-2">{S.s_thu_xong_chuong_se_nghe_lai_duoc_tung_cau_f8926561}</p>
      </MotionPresence>
      {/* Chương + chú giải người nói DÍNH khi cuộn (soát UX a6 01-10: cuộn xuống giữa chương là quên phím 4 là ai, muốn sang
          chương sau phải cuộn ngược lên đầu). */}
      <div className="sticky top-0 z-10 -mx-2 mt-2 flex flex-col gap-2 bg-bg px-2 pb-2 pt-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {/* Tên chương (menu của app, không ô chọn gốc) rồi chương trước · sau. Chữ tên chương đứng đúng mép nội dung (nút lùi lề bằng đệm của nó). */}
        <div className="flex w-full min-w-0 items-center sm:w-auto sm:max-w-full">
          <ChapterMenu chapters={chapters} chapterId={chapterId} narrow={narrow} onPick={go} />
          <IconButton label={S.s_chuong_truoc_4750f9e9} icon={SkipBack} disabled={!data?.previous} onClick={() => go(data?.previous ?? null)} />
          <IconButton label={S.s_chuong_sau_17d1bd20} icon={SkipForward} disabled={!data?.next} onClick={() => go(data?.next ?? null)} />
        </div>
        {narrow && entry && <MotionRegion as="p" className="w-full text-xs text-fg-3">{chapterExtras(entry)}</MotionRegion>}
        <div className="relative flex h-9 w-full items-center rounded-control border border-line bg-panel focus-within:border-focus sm:w-60">
          <Search className="pointer-events-none ml-3 size-4 shrink-0 text-fg-3" aria-hidden />
          <input
            id="script-find"
            type="search"
            value={find.text}
            onChange={(event) => setFind({ text: event.target.value, at: 0 })}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                setFind((previous) => ({ ...previous, at: previous.at + (event.shiftKey ? -1 : 1) }));
              } else if (event.key === "Escape" && find.text) {
                event.preventDefault();
                event.stopPropagation();
                setFind({ text: "", at: 0 });
              }
            }}
            placeholder={S.s_tim_chu_trong_chuong_3a69db97}
            aria-label={S.s_tim_chu_trong_chuong_nay_75ba2c08}
            autoComplete="off"
            spellCheck={false}
            className="h-full min-w-0 flex-1 bg-transparent px-2 text-sm text-fg outline-none placeholder:text-fg-3 [&::-webkit-search-cancel-button]:hidden"
          />
          {/* Ô đếm hiện / ẩn và "k/n" <-> "Không có" mờ qua tại chỗ; số đổi thì không mờ. */}
          <MotionRegion as="span" motionKey={!find.text.trim() ? "" : found ? "n" : "none"} className="mr-2 shrink-0 text-xs text-fg-2" role="status" aria-live="polite">
            {find.text.trim() ? (found ? `${wrapIndex(find.at, found) + 1}/${found}` : S.s_khong_co_af48b64f) : null}
          </MotionRegion>
        </div>
        <FilterRow<Filter>
          label={S.s_hien_cau_nao_959e6c6b}
          className="sm:ml-auto"
          value={filter}
          onChange={setFilter}
          options={[
            { value: "all", label: S.s_ca_chuong_46eb4e7a },
            { value: "speech", label: S.s_chi_loi_noi_a7c5728f },
            { value: "doubt", label: S.s_may_nghi_0_2ad345f9(doubts) },
          ]}
        />
      </div>
      {/* Chú giải người nói: cùng mép trái với thanh công cụ và hàng chữ (chip lùi 4 px để vòng chữ cái đầu chạm mép), cùng nhịp 8 px. */}
      {/* Chip thêm / bớt (gán câu cho người chưa có trong chú giải) mờ qua cả hàng, cao đổi dần nếu hàng xuống dòng. */}
      {data && (people.length > 0 || unnamed > 0) && (
        <MotionRegion motionKey={[...people.map((person) => person.value), unnamed > 0]} className="-ml-1 flex flex-wrap items-center gap-1" role="group" aria-label={S.s_nguoi_noi_trong_chuong_bam_de_chi_xem_cau_b5f0aad7}>
          {[...people.map((person, index) => ({ person, badge: index < HOTKEYS ? String(index + 1) : "" })), ...(unnamed > 0 ? [{ person: { value: UNNAMED, label: S.s_chua_ro_be464a5a, lines: unnamed }, badge: "?" }] : [])].map(
            ({ person, badge }) => (
              <button
                key={person.value}
                type="button"
                aria-pressed={who === person.value}
                title={person.value === UNNAMED ? S.s_cau_may_chua_biet_ai_noi_va_vai_phu_khong_2bf6e97f : undefined}
                onClick={() => setWho(who === person.value ? null : person.value)}
                className={cn(
                  "inline-flex h-7 items-center gap-2 rounded-full py-0 pl-1 pr-3 text-body-small font-medium text-accent-text transition-[opacity,background-color]",
                  who === person.value ? "bg-hover" : "hover:bg-hover",
                  who && who !== person.value && "opacity-50",
                )}
              >
                <PersonAvatar name={person.value} avatar={"avatar" in person ? person.avatar : undefined} size={24} mark={badge === "?" ? "?" : ""} />
                {person.label}
                <span className="text-fg-3">{formatNumber(person.lines)}</span>
              </button>
            ),
          )}
          <Reveal when={who}><button type="button" onClick={() => setWho(null)} className="inline-flex h-7 items-center gap-1 rounded-full px-2 text-xs font-medium text-accent-text hover:bg-hover">
              <X className="size-3" />{S.s_xem_tat_ca_866753d5}</button></Reveal>
        </MotionRegion>
      )}
      {<Presence>{data?.castReady && people.length > 0 && (
        <MoreInfo label={S.s_phim_tat_7baaed2f} className="hidden md:block">{S.s_ban_phim_829be77a}<Kbd>↑</Kbd> <Kbd>↓</Kbd>{S.s_chon_cau_34f48bfa}<Kbd>{S.s_shift_2e544a29}</Kbd>{S.s_chon_nhieu_e566ea07}<Kbd>1</Kbd>–<Kbd>{Math.min(HOTKEYS, people.length)}</Kbd>{S.s_gan_nguoi_theo_so_roi_sang_cau_ke_c48dc680}<Kbd>{S.s_enter_dc8659db}</Kbd>{S.s_danh_sach_fdc39a79}<Kbd>{S.s_p_5c62e091}</Kbd>{S.s_nghe_cau_86987114}<Kbd>{S.s_r_8c257489}</Kbd>{S.s_thu_lai_cau_4f35bcfb}<Kbd>/</Kbd>{S.s_tim_chu_9560d10a}<Kbd>{S.s_ctrl_e2ee2909}</Kbd>+<Kbd>{S.s_z_bbeebd87}</Kbd>{S.s_hoan_tac_53f9f6a9}</MoreInfo>
      )}</Presence>}
      </div>
      {!data ? (
        <div className="mt-4 space-y-2">
          {Array.from({ length: 8 }, (_, index) => (
            <Skeleton key={index} className="h-9 rounded-control" />
          ))}
        </div>
      ) : (
        <>
          {!data.castReady && (
            <p className="mt-4 flex items-start gap-2 py-3 text-sm text-fg">
              <Clock className="mt-line-icon size-4 shrink-0 text-info" />{S.s_sua_nguoi_noi_duoc_sau_buoc_phan_vai_ed1cbb3f}</p>
          )}
          {/* Chương kể ngôi thứ nhất: máy gán nhầm câu của người khác cho "tôi" nhiều nhất (8B-v5 trên bộ LN: 97/276 câu gán cho
              người kể là sai) - mời soát riêng câu của người kể trước. */}
          {<Presence>{data.castReady && data.firstPerson?.chip && who !== data.firstPerson.chip && (
            <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-body-small text-fg-2">
              <span className="text-pretty">{S.s_chuong_ke_ngoi_thu_nhat_may_hay_nham_cau_c_b15169be}</span>
              <Button size="sm" variant="ghost" onClick={() => setWho(data.firstPerson!.chip!)}>{S.s_soat_cau_cua_b1475472}{data.cast.find((person) => person.value === data.firstPerson!.chip)?.label ?? data.firstPerson.label}
              </Button>
            </p>
          )}</Presence>}
          <ChapterScriptView
            bookId={bookId}
            script={data}
            undo={undo}
            filter={filter}
            who={who}
            find={find}
            onFound={setFound}
            onActive={remember}
            wantedLine={params.get("line") ?? restoreAt.current}
            pickLine={params.get("line") ? params.get("pick") !== "0" : false}
            people={people}
            onPicked={(person) =>
              setAdded((current) =>
                person.value === UNNAMED || current.some((item) => item.value === person.value)
                  ? current
                  : [...current, person],
              )
            }
          />
          <ChapterFooter bookId={bookId} script={data} onNext={() => go(data.next)} onUndoable={undo.push} />
        </>
      )}
    </MotionRegion></AvatarBook.Provider>
  );
}

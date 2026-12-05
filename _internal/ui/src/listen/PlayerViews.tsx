import { useListenFrom } from "./useListenFrom";
import { DisclosureChevron } from "@/shared/DisclosureRow";
import { SheetMusic } from '@/shared/SheetMusic';
import { MarqueeLine } from "@/shared/MarqueeLine";
import { useDestructiveConfirm } from "../shared/DestructiveConfirm";
import { PendingIndicator } from "../shared/PendingIndicator";
import { Presence } from "../shared/MotionPresence";
import { S } from "../shared/strings.generated";
import { TickingValue } from "@/shared/TickingValue";
import { MotionRegion } from "@/shared/MotionRegion";
import { AudioFxPanel } from './AudioFxPanel';
import { createPortal } from "react-dom";
import { BackButton } from "@/shared/ScreenHeader";
import { SheetPageDepth, SheetPages, useSheetPage, useSheetPageStack } from './sheetPages';
import { SlidersHorizontal } from 'lucide-react';
import { SlidingIndicator } from "@/shared/SlidingIndicator";
import { MotionPresence, Reveal } from "@/shared/MotionPresence";
import { Collapse } from "@/shared/Collapse";
import * as Popover from "@/shared/Popover";
import { coverColor, coverStyle } from "@/shared/cover";
import * as Slider from "@radix-ui/react-slider";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AudioLines,
  BookOpen,
  Check,
  ChevronDown,
  Gauge,
  Keyboard,
  ListOrdered,
  Lightbulb,
  Loader2,
  Maximize2,
  Moon,
  MoreHorizontal,
  EighthNote,
  Pause,
  Play,
  Plus,
  SkipBack,
  SkipForward,
  Square,
  Text,
  TriangleAlert,
  Undo2,
  Volume1,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { createContext, memo, useContext, useDeferredValue, useId, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ButtonHTMLAttributes, type ComponentProps, type CSSProperties, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router";
import { NowPlayingMusic } from "@/music/NowPlayingMusic";
import { PlayingMusicArt } from "@/music/MusicArt";
import { toast } from "@/shared/toast";
import { BookCover } from "@/shared/BookCover";
import { Windowed } from "@/shared/Windowed";
import { reveal } from "@/shared/scrollMemory";
import { cn } from "@/shared/cn";
import { FIRST_LINE_ICON, FIRST_LINE_ROW, FIRST_LINE_TEXT, OneLineFit } from "@/shared/OneLineFit";
import { APP_TITLE } from "@/shared/title";
import { useMediaQuery } from "@/shared/media";
import { MUSIC_MODIFIED_NOTE, formatClock, licenseLabel, progressFill, musicCreditText, musicNeedsModifiedNote } from "@/shared/format";
import { ActionRow, Button, SelectionMark, announce, busyClick, heardBarProps, IconButton, menuArrowKeys, Sheet, Tooltip, useFocusFollows, Vu } from "@/shared/ui";
import { Switch } from "@/desktop/Switch";
import { MusicLevelSlider } from "@/shared/MusicLevelSlider";
import { LEVEL_TITLE } from "@/shared/musicLevels";
import { useClock, useClockReader, useDuration, usePlaybackSecond } from "./clock";
import { usePlayListenBook, useNextVolume } from "./LibraryScreen";
import { COARSE, EXTEND_GESTURE } from "./extendGesture";
import { openShortcuts } from "./Shortcuts";
import { useBookMusic } from "./EditBook";
import { canPlay, continuingPart, newerElsewhere, otherBooksToHear, partToContinue, seriesOf, type ListenChapter, type Script } from "./model";
import { SKIP_SECONDS, useNowPlaying, usePlayer, type PlayerValue } from "./player";
import { ValuePicker } from "@/shared/ValuePicker";
import { VALUE_SPECS, formatNumber } from "@/shared/valuePickerLogic";
import { LAST_SLEEP_DEFAULT, chaptersOf, lastSleepRequest, lastSleepRestartLabel, sleepButtonLabel, sleepExtendLabel, sleepExtendMinutes, sleepExtended, sleepLabel, sleepLeftMs, sleepPausedNote, sleepRestartOffered, sleepSpoken, sleepStoppedRecently, type LastSleep, type SleepMode, type SleepRequest } from "./sleep";
import { useVoiceSample } from "./VoiceSettings";
import { genderLabel, groupedVoices, groupLabel, voiceSections } from "./voiceGroups";
import { revealVoiceSettings } from "./voiceSettingsLink";
import { VieneuDownload } from "./VieneuDownload";
import { chooseVoice, chosenVoice, isNoOfflineVoice, isVoiceStuck, localVoiceFor, noOfflineMessage, onlineNotice, resolveVoice, unusableVoiceMessage, voiceCaption } from "./readAloudVoice";
import { bookHeardBase, bookProgressText, caughtUpDetail, nextChapterLabel, withShortcut, otherBookLine, PREPARING_VOICE, PREPARING_VOICE_AFTER_MS, chapterSubline, toggleLabel } from "./labels";
import { useAfter } from "@/shared/useAfter";
import { useBackLayer } from "@/shared/backStack";
import { usePresence, useListPresence } from "@/shared/motion";
import { morphPlayerMode } from "./playerModeMorph";
import { MORPH, morphNowPlaying, type Morph } from "./nowPlayingMorph";
import { useRetryWhenOnline } from "./onlineRetry";
import { askOnlineConsent, onlineConsentGiven, pickVoiceWithConsent, spokenVoiceName } from "./onlineConsent";
import { PlaylistOptionLabel, usePlaylistChoice } from "./PlaylistChoice";
import { ADD_MUSIC_LABEL, shortPlaylistLabel } from "./playlistBed";
import { openExternal } from "@/shared/openExternal";
import { FavoriteButton } from "./FavoriteButton";
import { ACTION_BUTTON, ACTION_GLYPH, ACTION_LABEL, ActionButton, actionTone } from "./ActionButton";
import { JumpToPlaying, ReadAlongText, useFollowVoice, usePlayingSentence } from "./ReadAlongText";
import { besideParentMenu, keepFocus, MENU_ROW, MenuSlot, type BesideParent } from "./menuSlot";
import { SuggestionsButton } from "./ReadingSuggestions";
import { useSentenceMenu, type SentenceEditing } from "./SentenceMenu";
import { sentenceIndexAt } from "./words";
import { cacheLabel, canPrepare, clearCacheQuestion, planLabel, PREPARE_STATUS_KEY, prepareIntro, prepareLabel, readyChapterIds, upcomingTextChapters, type PrepareStatus } from "./prepareAhead";
import { READINGS_CHANGED_EVENT, type ReadAloudVoice, type ReadingsChanged } from "./readAloud";
import { chapterScriptQuery, useWarmVoice, useChapterScript, useListenBook, useListenLibrary, useLastNight, useReadAloudVoices, useSource, useChosenVoice } from "./source";
import { crossedSeekMark, feedback, withFeedback } from "@/shared/feedback";
import { useFadeScroller } from "@/shared/scrollFade";
import { AvatarBook } from "@/shared/PersonAvatar";

export function speedLabel(rate: number): string {
  return `${formatNumber(VALUE_SPECS.speed, rate)}×`;
}

/** Tên nút Tốc độ / Giọng đọc kèm giá trị đang dùng: tên nút (aria-label) đè chữ thấy trên nút, nên phải tự mang giá trị - trước đây trình đọc màn
 *  hình chỉ nghe S.s_toc_do_doc_3657e59d, S.s_giong_doc_11f2548d (soát a67). */
export function speedButtonLabel(rate: number): string {
  return S.s_toc_do_doc_0_4a84900f(speedLabel(rate));
}
export function voiceButtonLabel(name: string | undefined): string {
  return name ? S.s_giong_doc_0_270101d9(spokenVoiceName(name)) : S.s_giong_doc_11f2548d;
}


function useTicker(active: boolean, every = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    setNow(Date.now());
    if (!active) return;
    const timer = window.setInterval(() => setNow(Date.now()), every);
    return () => window.clearInterval(timer);
  }, [active, every]);
  return now;
}

export function sentenceAt(script: Script | undefined, seconds: number): string | null {
  if (!script?.timed) return null;
  const starts = script.segments.map((segment) => segment.start ?? 0);
  const index = sentenceIndexAt(starts, seconds);
  return index >= 0 ? script.segments[index].text : null;
}

// ---- Thanh tua -------------------------------------------------------------------------------------------

// Thanh tua / âm lượng nhỏ chỉ cao 14 px: vùng bấm nới (::after của chính thanh - bấm vào đó là bấm vào thanh) thành 24 px, phần lớn
// dồn xuống dưới để không lấn nút phát ngay bên trên (soát a31, 2.5.8).
/** Màn S.s_dang_nghe_9310d8cf là lớp absolute inset-0: nó phủ cả phần padding biên an toàn của khung cha (android/App.tsx), nên tự chừa biên - nền màu
 *  bìa vẫn tràn dưới thanh trạng thái, còn nút thì không (soát máy ảo C1: nút "…" nằm dưới thanh trạng thái). Bảng trượt đang mở đã
 *  chừa biên dưới (Sheet), nên khi ấy khỏi chừa lần nữa. */
const SAFE_FRAME = "pt-[env(safe-area-inset-top)] pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)]";
const SAFE_BOTTOM = "pb-[env(safe-area-inset-bottom)]";

const SLIDER_REACH = "after:absolute after:inset-x-0 after:top-[-3px] after:bottom-[-7px] after:content-['']";

function SeekBar({ large = false }: { large?: boolean }) {
  const { seek, skip, track, rate } = usePlayer();
  const second = usePlaybackSecond();
  const duration = useDuration();
  const [dragging, setDragging] = useState<number | null>(null);
  const pointer = useRef(false);
  useEffect(() => setDragging(null), [track?.chapterId, track?.bookId]);
  const shown = dragging ?? second;
  const max = duration > 0 ? duration : 1;
  // Vị trí không bao giờ vượt độ dài (soát UX a9: "1:00" trên thanh dài "0:59" - giờ phát đã làm tròn lên trước khi độ dài kịp cập nhật).
  const clamped = duration > 0 ? Math.min(shown, duration) : shown;
  const onKeyDown = (event: ReactKeyboardEvent) => {
    // Bàn phím trên thanh tua đi theo đúng bước của trình phát (15 giây), không qua trạng thái S.s_copy_4c7d709b0e46.
    const steps: Record<string, () => void> = {
      ArrowLeft: () => skip(-SKIP_SECONDS),
      ArrowDown: () => skip(-SKIP_SECONDS),
      ArrowRight: () => skip(SKIP_SECONDS),
      ArrowUp: () => skip(SKIP_SECONDS),
      PageDown: () => skip(-60),
      PageUp: () => skip(60),
      Home: () => seek(0),
      End: () => seek(Math.max(0, duration - 2)),
    };
    const action = steps[event.key];
    if (!action) return;
    event.preventDefault();
    event.stopPropagation();
    action();
  };
  return (
    <div className={cn("w-full", large ? "space-y-2" : "flex items-center gap-3")}>
      <Reveal when={!large}><span className="w-12 shrink-0 text-right text-xs text-fg-2"><TickingValue>{formatClock(clamped)}</TickingValue></span></Reveal>
      <Slider.Root
        className={cn("group relative flex touch-none select-none items-center", large ? "h-5 w-full" : cn("h-4 flex-1", SLIDER_REACH))}
        min={0}
        max={max}
        step={1}
        value={[Math.min(shown, max)]}
        onPointerDown={() => (pointer.current = true)}
        onValueChange={([value]) => {
          if (!pointer.current) return;
          if (crossedSeekMark(dragging ?? second, value, duration, SKIP_SECONDS)) feedback("tick");
          setDragging(value);
        }}
        onValueCommit={([value]) => {
          pointer.current = false;
          seek(value);
          window.setTimeout(() => setDragging(null), 0);
        }}
        onKeyDown={onKeyDown}
        disabled={!duration}
      >
        <Slider.Track className={cn("relative grow overflow-hidden rounded-full bg-line-strong", large ? "h-1.5" : "h-1")}>
          <Slider.Range className={cn("absolute h-full rounded-full", large ? "bg-accent" : "bg-fg group-hover:bg-accent")} />
        </Slider.Track>
        <Slider.Thumb
          aria-label={S.s_vi_tri_trong_chuong_2f741c43}
          // Đọc đúng như chữ trên thanh: "12:30 / 45:00" (vị trí / độ dài chương).
          aria-valuetext={`${formatClock(clamped)} / ${formatClock(duration)}`}
          className={cn(
            "block rounded-full shadow transition-opacity focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus",
            large ? "size-4 bg-accent opacity-100" : "size-3 bg-fg opacity-0 group-hover:opacity-100 focus-visible:opacity-100",
          )}
        />
      </Slider.Root>
      {large ? (
        <div className="flex justify-between text-xs text-fg-2">
          <span><TickingValue>{formatClock(clamped)}</TickingValue></span>
          <TickingValue>-{formatClock(Math.max(0, duration - shown) / (rate || 1))}</TickingValue>
        </div>
      ) : (
        // Thời gian còn lại THẬT ở tốc độ đang nghe (như màn S.s_dang_nghe_9310d8cf ghi S.s_copy_3674d38cc1fc) - soát UX 29-09.
        <span className="w-12 shrink-0 text-xs text-fg-2"><TickingValue>-{formatClock(Math.max(0, duration - shown) / (rate || 1))}</TickingValue></span>
      )}
    </div>
  );
}

// ---- Nút điều khiển ------------------------------------------------------------------------------------

// Cung nông ở trên (đáy nét y <= 10), số 15 ở dưới (mực từ y ~11.6): chữ >= 12 px ở ô 20 px mà nét và số luôn cách nhau một khe đo được
// (chủ sách 24-10: số 15 đè lên vòng; bản cung cũ để góc số 5 cách mũi tên 0,6 px - đo bằng điểm ảnh, không ước bằng mắt).
function skipIcon(forward: boolean) {
  return function SkipGlyph({ className, strokeWidth = 1.9 }: { className?: string; strokeWidth?: number }) {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" aria-hidden className={cn("size-6 shrink-0", className)}>
        <g transform={forward ? undefined : "matrix(-1 0 0 1 24 0)"}>
          <path d="M4.05 9A8.5 8.5 0 0 1 19.95 9" />
          <path d="M20.94 6.17 19.95 9l-2.61-1.47" />
        </g>
        <text
          x="12"
          y="18.2"
          textAnchor="middle"
          dominantBaseline="central"
          fill="currentColor"
          stroke="none"
          fontSize="14.5"
          fontWeight="600"
          letterSpacing="-0.2"
          style={{ fontFamily: "inherit" }}
        >
          {SKIP_SECONDS}
        </text>
      </svg>
    );
  };
}
export const Back15 = skipIcon(false);
export const Forward15 = skipIcon(true);
// Thanh phát nhỏ: ô biểu tượng 18 px làm số "15" chỉ cao ~6 px, nhoè không đọc được (soát độc lập 24-10) - ở đây vẽ 24 px, gần kín nút 28 px.
const Back15Mini = ({ strokeWidth }: { className?: string; strokeWidth?: number }) => <Back15 className="size-6" strokeWidth={strokeWidth} />;
const Forward15Mini = ({ strokeWidth }: { className?: string; strokeWidth?: number }) => <Forward15 className="size-6" strokeWidth={strokeWidth} />;

/** Chương đang phát là chương chỉ có chữ (giọng máy đọc). */
function useSpeaking(): boolean {
  const { track, queue } = usePlayer();
  return queue.find((chapter) => chapter.id === track?.chapterId)?.state === "text";
}

/** `chapters`: kèm hai nút chương trước / sau (màn Đang nghe: 5 nút); thanh phát máy tính chỉ giữ lùi · phát · tới (docs/DESIGN.md mục 6). */
function Transport({ large = false, chapters = true }: { large?: boolean; chapters?: boolean }) {
  const { playing, buffering, toggle, skip, next, previous, queue, track } = usePlayer();
  const speaking = useSpeaking();
  const [hasNext, hasLater] = useMemo(() => {
    const index = queue.findIndex((chapter) => chapter.id === track?.chapterId);
    const later = queue.slice(index + 1);
    return [later.some(canPlay), later.length > 0];
  }, [queue, track?.chapterId]);
  const size = large ? "lg" : "sm";
  const waiting = buffering;
  const showWaiting = useAfter(waiting, 180);
  return (
    <MotionRegion as="div" data-player-transport className={cn(large ? "slot-row w-full max-w-sm [--slot:clamp(1.25rem,0.8333rlh,2.40625rem)]" : "flex items-center gap-1",
      // getBBox + nửa nét: ⏮ / ⏭ cách mép ô 2/24, nên bề rộng mực là 20/24 ô glyph-20.
      large && chapters && "[--slot-end:calc(var(--slot)*20/24)] [--slot-start:calc(var(--slot)*20/24)]")}>
      {chapters && <IconButton label={withShortcut(S.s_chuong_truoc_4750f9e9, "Shift+←")} icon={SkipBack} size={size} className="touch-box" onClick={previous} {...keepFocus} />}
      <IconButton label={withShortcut(S.s_lui_0_giay_718bdd89(SKIP_SECONDS), "←")} icon={large ? Back15 : Back15Mini} size={size} className="touch-box" onClick={() => skip(-SKIP_SECONDS)} {...keepFocus} />
      <button
        type="button"
        onClick={withFeedback("playPause", toggle)}
        {...keepFocus}
        // Đang chờ đoạn đầu: nói đang chờ gì, không nói S.s_tam_dung_67635815 khi chưa có tiếng nào (bấm vẫn là thôi chờ).
        aria-label={waiting ? S.s_buffering : toggleLabel(playing, buffering, speaking)}
        aria-busy={waiting || undefined}
        aria-keyshortcuts="Space"
        data-player-toggle
        data-np="play"
        className={cn(
          // Nhấn = thu 0,97 (docs/DESIGN.md 5.2), không nảy. Màn Đang nghe: nút tròn 72 px màu nhấn - nút chính duy nhất của màn.
          "grid shrink-0 place-items-center rounded-full shadow-card transition-[transform,background-color] press",
          large ? "size-[72px] bg-accent text-accent-ink hover:bg-accent-hover" : "size-10 bg-fg text-bg",
        )}
      >
        {/* Đổi glyph = mờ chéo tại chỗ (DESIGN 5.2), cả vòng chờ đệm; không nảy vào, không mất cứng. */}
        <MotionRegion as="span" className="inline-grid place-items-center" inPlace>{showWaiting ? (
          <Loader2 className={cn("animate-spin", large ? "size-8" : "size-5")} />
        ) : playing ? (
          <Pause className={large ? "size-8" : "size-5"} fill="currentColor" strokeWidth={0} />
        ) : (
          <Play className={cn(large ? "size-8" : "size-5", "translate-x-[1px]")} fill="currentColor" strokeWidth={0} />
        )}</MotionRegion>
      </button>
      <IconButton label={withShortcut(S.s_toi_0_giay_84234225(SKIP_SECONDS), "→")} icon={large ? Forward15 : Forward15Mini} size={size} className="touch-box" onClick={() => skip(SKIP_SECONDS)} {...keepFocus} />
      {/* Còn chương sau mà chưa có audio: nút vẫn bấm được và nói vì sao (player.step báo + đường đọc chữ); chỉ chương cuối mới mờ. */}
      {chapters && <IconButton
        label={nextChapterLabel(hasNext, hasLater)}
        icon={SkipForward}
        size={size}
        className="touch-box"
        onClick={next}
        disabled={!hasLater}
        {...keepFocus}
      />}
    </MotionRegion>
  );
}

/** Bảng đang mở dạng bảng trượt (điện thoại): tiêu đề bảng đã nói tên menu, dòng ghi chú khỏi lặp lại. */
const InPlayerSheet = createContext(false);
const InPlayerMenu = createContext(false);

/** Dòng ghi chú đầu menu: hộp nổi (máy tính) không có tiêu đề nên kèm tên menu; bảng trượt có tiêu đề rồi thì chỉ ghi chú. */
function MenuNote({ title, children, flush = false }: { title: string; children: string; flush?: boolean }) {
  const inSheet = useContext(InPlayerSheet);
  return <div className={cn("text-balance pb-1 pt-1 text-xs font-medium text-fg-2", !flush && "px-2")}>{inSheet ? children.charAt(0).toUpperCase() + children.slice(1) : `${title} · ${children}`}</div>;
}

export function MenuShell({
  trigger,
  triggerKey,
  label,
  tooltip,
  children,
  active,
  width = "w-56",
  focusSelector,
  dialogLabel,
  open,
  onOpenChange,
  look = "chip",
  caption,
  icon: RowIcon,
  side,
  footer,
  chevron = true,
}: {
  trigger: ReactNode;
  /** Kiểu nút mở: "chip" (thanh phát máy tính), "action" (nút phụ có nhãn của màn Đang nghe - `caption` là nhãn dưới), "row" (một dòng trong
   *  menu "…" - `caption` là tên dòng, `trigger` là giá trị đứng bên phải). */
  look?: "chip" | "action" | "row";
  caption?: ReactNode;
  /** Biểu tượng đầu dòng của kiểu "row". */
  icon?: typeof Gauge;
  side?: "top" | "bottom";
  footer?: ReactNode;
  chevron?: boolean;
  /** Nút đổi theo một lựa chọn chỉ có số ("1,5×"): số không vào dấu đổi nội dung của MotionRegion, nên đưa lựa chọn làm khoá chuyển cảnh. */
  triggerKey?: unknown;
  label: string;
  /** Chú thích khi rê chuột / tiêu điểm vào nút, nếu muốn nói nhiều hơn tên nút (mặc định = tên nút). */
  tooltip?: string;
  children: ReactNode;
  active?: boolean;
  width?: string;
  /** Khi mở, đưa tiêu điểm tới phần tử khớp (lựa chọn đang áp dụng) thay vì phần tử đầu tiên - viền tiêu điểm ở nút đầu trông như S.s_copy_d4a85bafdad9. */
  focusSelector?: string;
  /** Tên của hộp khi mở (trình đọc màn hình đọc khi tiêu điểm vào hộp); mặc định theo nút. Nút đổi chữ theo trạng thái (S.s_copy_bb0eec5b08ae) thì hộp giữ tên cố định. */
  dialogLabel?: string;
  /** Hộp do bên ngoài mở được (nút S.s_chon_giong_khac_d31cfe89 ở lời báo lỗi giọng); bỏ trống thì hộp tự quản. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const phone = useMediaQuery("(max-width: 640px)");
  const inline = useContext(InPlayerMenu);
  const inlineRef = useRef<HTMLDivElement>(null);
  const sheetId = useId();
  const [localOpen, setLocalOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const [popoverOffset, setPopoverOffset] = useState(8);
  const isOpen = open ?? localOpen;
  // Dòng trong menu "…" (máy tính): hộp con mở CẠNH menu cha, mép đáy/đỉnh thẳng mép menu cha - không chồng lên nó. Đo lúc mở (cả khi do bên ngoài mở).
  const [beside, setBeside] = useState<BesideParent | null>(null);
  useLayoutEffect(() => {
    if (isOpen && look === "row" && !phone) setBeside(besideParentMenu(triggerRef.current));
  }, [isOpen, look, phone]);
  const changeOpen = (next: boolean) => {
    if (next && !phone && look === "action") {
      const button = triggerRef.current;
      const play = button?.closest("aside")?.querySelector("[data-player-toggle]");
      if (button && play) setPopoverOffset(Math.max(8, button.getBoundingClientRect().top - play.getBoundingClientRect().top + 12));
    }
    (onOpenChange ?? setLocalOpen)(next);
  };
  // Bảng con trong “…” mở ngay trong luồng: một Sheet duy nhất, Back khép mục con trước. Trong tấm trượt (điện thoại) dòng mở thành TRANG
  // con: thân thay danh sách của tấm, tiêu đề thay tên tấm ("← Âm thanh") - sheetPages.tsx.
  const page = useSheetPage(inline && isOpen, dialogLabel ?? label, () => changeOpen(false), true);
  const pageRef = useRef<HTMLDivElement>(null);
  useBackLayer(inline && isOpen, () => changeOpen(false), page ? pageRef : inlineRef, triggerRef);
  const wasPage = useRef(false);
  useEffect(() => {
    // Khép trang: danh sách hiện lại sau lần vẽ của tấm, tiêu điểm về đúng dòng vừa mở.
    if (wasPage.current && !isOpen) requestAnimationFrame(() => triggerRef.current?.focus({ preventScroll: true }));
    wasPage.current = Boolean(page) && isOpen;
  }, [page, isOpen]);
  const pages = useSheetPageStack();
  const topTitle = pages.top?.title;
  const sheetRef = useRef<HTMLElement>(null);
  useEffect(() => {
    // Dòng vừa bấm đã ẩn cùng danh sách: tiêu điểm sang ← của đầu tấm (Android: tấm con nhận tiêu điểm).
    if (topTitle) requestAnimationFrame(() => sheetRef.current?.closest("[role=dialog]")?.querySelector<HTMLElement>(".back-button")?.focus({ preventScroll: true }));
  }, [topTitle]);
  const button = <button ref={triggerRef} type="button" aria-label={label} {...(inline ? { "aria-expanded": isOpen, "aria-controls": sheetId } : {})} onClick={inline ? () => changeOpen(!isOpen) : undefined} data-player-menu-row={look === "row" ? "" : undefined} {...keepFocus}
      className={cn(look === "action" ? ACTION_BUTTON : look === "row"
        ? MENU_ROW
        : "inline-flex h-9 min-w-9 shrink-0 items-center justify-center gap-1 whitespace-nowrap rounded-control px-2 text-body-small font-medium transition-colors hover:bg-hover max-sm:h-[48px] max-sm:min-w-[48px]", look !== "row" && actionTone(active))}>
      <Reveal when={look === "row"}><span className="flex min-w-0 flex-1 items-center gap-3">{<Presence>{RowIcon && <RowIcon className="size-4 shrink-0 text-fg-2" />}</Presence>}<span className="truncate">{caption}</span></span></Reveal>
      <MotionRegion as="span" motionKey={triggerKey} className={cn(look === "action" ? ACTION_GLYPH : "inline-flex items-center gap-1", look === "row" && cn("min-w-0 text-xs font-medium", actionTone(active)))}>{trigger}</MotionRegion>
      {look === "action" && <MotionRegion as="span" className={ACTION_LABEL} motionKey={typeof caption === "string" ? caption.replace(/\d+/g, "#") : undefined}>{caption}</MotionRegion>}
      {look === "row" ? <DisclosureChevron expanded={inline ? isOpen : undefined} aria-hidden className="ink-end size-4 shrink-0 text-fg-3" /> : look !== "action" && chevron ? <ChevronDown aria-hidden className="size-3.5 shrink-0 text-fg-3" /> : null}
    </button>;
  if (inline && page) return <Popover.Root open={isOpen} onOpenChange={changeOpen}>
    <div ref={inlineRef} data-player-inline>{button}</div>
    {isOpen && page.slot && createPortal(<SheetPageDepth.Provider value={page.depth}>
      <div ref={pageRef} id={sheetId} data-sheet-page data-player-menu-body hidden={page.contentDepth !== page.depth} className="pb-2">{children}{footer}</div>
    </SheetPageDepth.Provider>, page.slot)}
  </Popover.Root>;
  if (inline) return <Popover.Root open={isOpen} onOpenChange={changeOpen}>
    <div ref={inlineRef} data-player-inline>
      {button}
      <Collapse open={isOpen} id={sheetId} className="pb-2 [&_[data-audio-fx]]:px-2"><div data-player-menu-body>{children}{footer}</div></Collapse>
    </div>
  </Popover.Root>;
  if (phone) return <Popover.Root open={isOpen} onOpenChange={changeOpen}>
    <Sheet open={isOpen} onOpenChange={changeOpen} title={pages.top?.title ?? dialogLabel ?? label} trigger={button}
      leading={<Presence>{pages.top && <BackButton label={S.s_quay_lai_6d793582} onClick={pages.top.back} />}</Presence>}
      focusSelector={focusSelector} onKeyDown={menuArrowKeys} footer={footer} className="player-sheet">
      <SheetPages.Provider value={pages.api}>
        {/* Danh sách gốc ẩn (không tháo: dòng đang mở giữ thân của trang) khi một trang có thân riêng đang mở; trượt sang như tấm con Android. */}
        <MotionRegion elementRef={sheetRef} motionKey={pages.api.contentDepth} slideIndex={pages.api.contentDepth}>
          <div hidden={pages.api.contentDepth > 0}><InPlayerMenu.Provider value><InPlayerSheet.Provider value>{children}</InPlayerSheet.Provider></InPlayerMenu.Provider></div>
          <div ref={pages.setSlot} />
        </MotionRegion>
      </SheetPages.Provider>
    </Sheet>
  </Popover.Root>;
  return (
    <Popover.Root open={isOpen} onOpenChange={changeOpen}>
      <Tooltip label={tooltip ?? label}><Popover.Trigger asChild>{button}</Popover.Trigger></Tooltip>
      <Popover.Portal>
        <Popover.Content
          side={beside?.side ?? side ?? "top"}
          align={beside?.align ?? (look === "action" ? "start" : "end")}
          sideOffset={beside?.sideOffset ?? popoverOffset}
          alignOffset={beside?.alignOffset}
          collisionPadding={12}
          // Esc hay chọn xong: Radix tự trả tiêu điểm về nút mở (bấm ra ngoài thì không) - trước đây chặn nên rơi về BODY (soát a31 K1). Mở
          // bằng chuột thì nút không bật chú thích (Tooltip quietFocus).
          onOpenAutoFocus={(event) => {
            const current = focusSelector ? (event.currentTarget as HTMLElement).querySelector<HTMLElement>(focusSelector) : null;
            if (!current) return;
            event.preventDefault();
            current.focus();
          }}
          aria-label={dialogLabel ?? label}
          // Mũi tên đi giữa các nút trong bảng như menu S.s_copy_b29e3c6b335b (soát a67: chỉ Tab).
          onKeyDown={menuArrowKeys}
          // Không bao giờ cao hơn chỗ còn lại của màn (điện thoại 375x812: danh sách nhạc / giọng từng tràn đáy): phần dài cuộn trong hộp.
          className={cn(
            "z-50 flex max-h-[var(--radix-popover-content-available-height)] flex-col overflow-y-auto overscroll-contain rounded-sheet border border-line bg-panel p-2 shadow-float",
            width,
          )}
        >
          <InPlayerMenu.Provider value>{children}</InPlayerMenu.Provider>
          {/* Nút đặc của bảng đứng thẳng mép chữ (px-2) như các nút trong bảng; chỉ nền dòng mới tràn ra mép p-1.5. Cách dòng trên 10,5 px
              (pt-2 + pb-1 của dòng ấy) như khoảng giữa các khối khác của bảng. */}
          <Reveal when={footer}><div className="px-2 pt-2">{footer}</div></Reveal>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

type MenuLook = "chip" | "action" | "row";

export function SpeedMenu({ look = "chip" }: { look?: MenuLook }) {
  const { rate, setRate } = usePlayer();
  return (
    <MenuShell
      label={speedButtonLabel(rate)}
      dialogLabel={S.s_toc_do_doc_3657e59d}
      active={rate !== 1}
      // Five numeric chips need three 48px cells between the -/+ buttons (3 + 2 rows, no lone chip).
      width="w-72"
      triggerKey={rate}
      focusSelector="[data-value-ruler]"
      look={look}
      caption={S.s_toc_do_16ee0914}
      // Nút có nhãn của màn Đang nghe: chính con số là biểu tượng ("1,15×"), nhãn S.s_toc_do_16ee0914 ở dưới.
      trigger={look === "action" ? speedLabel(rate) : <><Gauge className="size-4" />{speedLabel(rate)}</>}
    >
      <MenuNote title={S.s_toc_do_doc_3657e59d}>{S.s_nho_rieng_cho_cuon_nay_cc7f277b}</MenuNote>
      {/* Bộ chọn giá trị (DESIGN mục 6): chip tiêu biểu một chạm + kéo / -,+ / gõ số ra mọi tốc độ 0,5-3× bước 0,05. Đổi là áp ngay, bảng không tự đóng. */}
      <ValuePicker
        className={cn("px-2 pb-1", MENU_LIST)}
        spec={VALUE_SPECS.speed}
        value={rate}
        label={S.s_toc_do_doc_3657e59d}
        format={speedLabel}
        onChange={(speed) => {
          setRate(speed);
          announce(S.s_da_chon_toc_do_doc_0_529f4319(speedLabel(speed)));
        }}
      />
      <Reveal when={!COARSE}><p className="px-2 pb-1 pt-2 text-xs text-fg-2">{S.s_phim_c24b0b03}<kbd className="font-medium">[</kbd>{S.s_va_79e3d3b1}<kbd className="font-medium">]</kbd>{S.s_de_giam_tang_f47777c5}</p></Reveal>
    </MenuShell>
  );
}

/** Nhạc nền ở trình phát. Chương chỉ-có-chữ ("Nghe ngay"): một danh sách phát cho cả cuốn, S.s_nhac_cua_toi_f65b7ac6 hay tắt - cùng lựa chọn với
 *  menu của sách (PlaylistChoice.tsx), lưu vào phần sửa của sách. Chương có audio của sách nói có nhạc người làm sách gắn: bật/tắt và mức
 *  (cùng lệnh với hộp S.s_sua_sach_79fb71d2); sách không gắn nhạc thì không hiện nút. */
export function MusicMenu({ look = "chip", audio = false }: { look?: MenuLook; audio?: boolean }) {
  const { track, queue } = usePlayer();
  const speaking = Boolean(track) && queue.find((chapter) => chapter.id === track?.chapterId)?.state === "text";
  // Một vỏ cho cả hai loại chương (và lúc chưa có gì): đổi component không dựng lại nút trần mà mờ chéo. Vùng con tự lo cùng một cuốn đổi
  // trạng thái, nên vỏ chỉ chuyển cảnh khi đổi cuốn / loại chương. Kiểu dòng: vỏ grid một cột minmax(0,1fr) (không flex ngang, không cột auto) để dòng đúng bề ngang menu - không co theo chữ, không bị danh sách con đẩy tràn -, giá trị bên
  // phải cùng mép với các dòng khác (luật menu-row-short).
  return (
    <MotionRegion as="span" motionKey={[track?.bookId ?? null, speaking]} className={look === "row" ? "grid grid-cols-[minmax(0,1fr)]" : "inline-flex"}>
      {track && (speaking ? <MusicMenuFor bookId={track.bookId} look={look} audio={audio} /> : <PackagedMusicMenu bookId={track.bookId} look={look} audio={audio} />)}
    </MotionRegion>
  );
}

/** S.s_muc_nhac_nen_a45588ff: thanh trượt chung (shared/MusicLevelSlider.tsx) dưới tên mục. Chung cho nhạc người làm sách gắn và nhạc nền của sách chữ;
 *  menu không đóng khi kéo, đang lưu vẫn kéo tiếp được. */
export function MusicLevelRow({ level, disabled, saving = false, onChange, flush = false }: { level: number; disabled: boolean; saving?: boolean; onChange: (levelDb: number) => void; flush?: boolean }) {
  return (
    <div className={cn("pb-1 pt-1", !flush && "px-2")}>
      <div className="pb-1 text-xs font-medium text-fg-2">{LEVEL_TITLE}</div>
      <MusicLevelSlider value={level} disabled={disabled} saving={saving} onChange={onChange} />
    </div>
  );
}

function PackagedMusicMenu({ bookId, look, audio = false }: { bookId: string; look: MenuLook; audio?: boolean }) {
  const { view, change } = useBookMusic(bookId);
  const { musicBroken: broken } = usePlayer();
  const music = view.data;
  const id = `player-music-${bookId}`;
  // Gốc luôn là một MotionRegion: nhạc tải xong / gỡ nhạc thì nút hiện / ẩn dần, không thay gốc MotionRegion <-> MenuShell.
  const menu = (
    <MotionRegion as="span" className={look === "row" ? "grid grid-cols-[minmax(0,1fr)]" : "inline-flex"}>{music?.hasMusic && <MenuShell
      label={audio ? S.s_chon_nhac_4e9b1d72 : S.s_nhac_nen_271fb292}
      active={music.enabled}
      width="w-64"

      look={look}
      caption={audio ? S.s_chon_nhac_4e9b1d72 : S.s_nhac_nen_271fb292}
      icon={audio ? undefined : EighthNote}
      triggerKey={look === "row" ? music.enabled : undefined}
      trigger={audio ? null : look === "row" ? (music.enabled ? S.s_bat_f26cbc4a : S.s_tat_3286064e) :
        // Tắt: gạch chéo trên nốt nhạc (lucide không có biểu tượng S.s_copy_50c73817bdd6).
        <span className="relative">
          <EighthNote className="size-4" />
          {!music.enabled && <span aria-hidden="true" className="absolute left-1/2 top-1/2 h-0.5 w-5 -translate-x-1/2 -translate-y-1/2 rotate-45 rounded-full bg-current" />}
        </span>
      }
    ><MotionRegion>
      <div className="flex items-center justify-between gap-3 px-2 py-2">
        <label htmlFor={id} className="text-sm font-medium">{S.s_nhac_nen_198fce26}<span className="font-medium">{music.enabled ? S.s_bat_f26cbc4a : S.s_tat_3286064e}</span>
        </label>
        <Switch id={id} label={S.s_nhac_nen_271fb292} checked={music.enabled} disabled={change.isPending} onCheckedChange={(enabled) => change.mutate({ enabled })} />
      </div>
      {music.enabled && broken && <p className="px-2 pb-1 text-xs text-warning">{S.s_bai_nhac_chuong_nay_khong_phat_duoc_e0bc4ba6}</p>}
      {music.error && <p className="px-2 pb-1 text-xs text-warning">{music.error}</p>}
      <div className={cn("transition-opacity", !music.enabled && "opacity-50")}>
        <MusicLevelRow level={music.levelDb} disabled={!music.enabled} saving={change.isPending} onChange={(levelDb) => change.mutate({ levelDb })} />
      </div>
      <p className="px-2 pb-1 pt-2 text-xs text-fg-2">{music.project ? S.s_doi_luon_trong_studio_20c762a6 : S.s_chi_doi_tren_may_nay_93811b69}</p>
    </MotionRegion></MenuShell>}</MotionRegion>
  );
  return audio ? <Reveal when={Boolean(music?.hasMusic)}><div><Presence>{music && <SheetMusic enabled={music.enabled} busy={change.isPending} level={music.levelDb} onToggle={enabled=>change.mutate({enabled})} onLevel={levelDb=>change.mutate({levelDb})}>{menu}</SheetMusic>}</Presence></div></Reveal> : menu;
}

function MusicMenuFor({ bookId, look, audio = false }: { bookId: string; look: MenuLook; audio?: boolean }) {
  const scrollFade = useFadeScroller<HTMLDivElement>();
  const { options, chosen, label, playing, known, scene, error, loading, choose, busy, levelDb, setLevel, levelBusy, canImport, addMusic } = usePlaylistChoice(bookId);
  const { musicOffline, musicBroken, musicLoading } = usePlayer();
  const waiting = busy || musicLoading;
  const menu = (
    <MenuShell
      label={audio ? S.s_chon_nhac_4e9b1d72 : S.s_nhac_nen_271fb292}
      tooltip={waiting ? S.s_dang_chuan_bi_nhac_nen_2e3197d1 : playing ? S.s_nhac_nen_0_bam_de_chon_nhac_khac_2c0ebda2(shortPlaylistLabel(label)) : S.s_nhac_nen_bam_de_chon_nhac_538c2c84}
      active={playing || waiting}
      look={look}
      caption={audio ? S.s_chon_nhac_4e9b1d72 : S.s_nhac_nen_271fb292}
      icon={audio ? undefined : EighthNote}
      triggerKey={look === "row" ? [waiting, playing, label, known] : undefined}
      trigger={audio ? null : look === "row"
        ? (waiting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <span className="block max-w-32 break-words">{playing ? shortPlaylistLabel(label) : known ? S.s_tat_3286064e : ""}</span>)
        : <>{waiting ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <EighthNote className="size-4" />}<span className="max-w-40 truncate max-sm:hidden @max-[83rem]:hidden" title={playing ? label : undefined}>{playing ? shortPlaylistLabel(label) : ""}</span></>}
      width="w-72"
    ><MotionRegion>
      <MenuNote title={S.s_nhac_nen_271fb292} flush={audio}>{S.s_nho_rieng_cho_cuon_nay_cc7f277b}</MenuNote>
      <div ref={scrollFade.ref} style={scrollFade.style} role="group" aria-label={S.s_danh_sach_nhac_nen_61c9c58b} className={cn("flex min-h-0 flex-col gap-1 overflow-y-auto", MENU_LIST)}>
        {options.map((option) => (
          <Popover.Close asChild key={JSON.stringify(option.id)}>
            <button
              type="button"
              disabled={option.disabled}
              aria-pressed={option.id === chosen}
              data-sheet-choice
              data-flush-choice={audio || undefined}
              onClick={() => choose(option.id)}
              className={cn(
                CHOICE_ROW, "disabled:opacity-50",
                option.id === chosen ? "font-medium text-accent-text" : "text-fg",
              )}
            >
              <PlaylistOptionLabel option={option} chosen={option.id === chosen} />
            </button>
          </Popover.Close>
        ))}
        {canImport && (
          <Popover.Close asChild>
            <button type="button" data-sheet-choice data-flush-choice={audio || undefined} onClick={() => addMusic()} className={cn(CHOICE_ROW, "text-fg")}>
              <Plus className="size-4 shrink-0" />
              {ADD_MUSIC_LABEL}
            </button>
          </Popover.Close>
        )}
        {loading && <p className="px-2 py-2 text-xs text-fg-2">{S.s_dang_tai_cac_danh_sach_nhac_b9297500}</p>}
      </div>
      {/* Chỉ khi cuốn đang có nhạc: tắt nhạc thì chỉnh mức chẳng nghe thấy gì. */}
      {playing && <MusicLevelRow level={levelDb} disabled={false} saving={levelBusy} onChange={setLevel} flush={audio} />}
      {playing && scene && musicBroken && <p className="px-2 pb-1 text-xs text-warning">{S.s_co_bai_nhac_chua_phat_duoc_may_se_thu_lai_27ed64dd}</p>}
      {(error || musicOffline) && <p className="px-2 pb-1 pt-2 text-xs text-fg-2">{error || musicOffline}</p>}
    </MotionRegion></MenuShell>
  );
  return audio ? <SheetMusic enabled={playing} busy={busy} level={levelDb} onToggle={on=>choose(on ? null : "off")} onLevel={setLevel}>{menu}</SheetMusic> : menu;
}

/** Giọng đọc của "Nghe ngay" (chương chỉ-có-chữ đang nghe): chọn nhớ riêng cho cuốn này và làm giọng chung cho cuốn khác; đổi giữa chừng
 *  có hiệu lực từ đoạn kế. Không hiện khi đang nghe chương có audio. */
/** Mở Cài đặt › Giọng đọc (nơi tải thêm giọng): đóng màn S.s_dang_nghe_9310d8cf nếu đang mở, rồi cuộn tới mục giọng khi trang đã dựng xong. `anchor`: mã của chỗ cần cuộn
 *  tới (mặc định đầu mục Giọng đọc; "vieneu-module" = thẻ tải giọng VieNeu). */
function useOpenVoiceSettings() {
  const navigate = useNavigate();
  const { setExpanded } = useNowPlaying();
  return useCallback((anchor = "voices") => {
    setExpanded(false);
    navigate("/settings/voice");
    revealVoiceSettings(anchor);
  }, [navigate, setExpanded]);
}

/** Vùng cuộn có dấu hiệu S.s_copy_6bdbb2e6d51e: bóng mờ ở đáy kèm dòng nhắc khi phần dưới chưa cuộn tới - danh sách giọng dài hơn khung của menu mà không
 *  có dấu hiệu nào thì người nghe tưởng chỉ có bấy nhiêu giọng (soát điện thoại 03-10). */
function ScrollHint({ className, children }: { className: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement | null>(null);
  const [more, setMore] = useState(false);
  const [above, setAbove] = useState(false);
  const measure = useCallback(() => {
    const element = box.current;
    if (!element) return;
    setMore(element.scrollHeight - element.scrollTop - element.clientHeight > 8);
    setAbove(element.scrollTop > 2);
  }, []);
  useEffect(() => {
    measure();
    const element = box.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const watcher = new ResizeObserver(measure);
    watcher.observe(element);
    return () => watcher.disconnect();
  }, [measure]);
  return (
    <div className="relative flex min-h-0 flex-col">
      <div ref={box} onScroll={measure} className={className}>
        {children}
      </div>
      {/* Mép trên mờ dần khi đã cuộn xuống (như mép dưới có dòng nhắc): dòng giọng không bị cắt ngang ở mép khung. */}
      <div aria-hidden="true" className={cn("pointer-events-none absolute inset-x-0 top-0 h-6 bg-gradient-to-b from-panel to-transparent transition-opacity duration-motion-fast", above ? "opacity-100" : "opacity-0")} />
      {/* Luôn dựng, chỉ đổi độ mờ: cuộn tới đáy thì dòng nhắc mờ đi, không bật tắt cứng. */}
      <div aria-hidden="true" className={cn("pointer-events-none absolute inset-x-0 bottom-0 flex h-12 items-end justify-center bg-gradient-to-t from-panel via-panel/80 to-transparent pb-1 transition-opacity duration-motion-fast", more ? "opacity-100" : "opacity-0")}>
        <span className="rounded-full bg-panel px-3 py-1 text-caption font-medium text-fg-2 ring-1 ring-line">{S.s_keo_xuong_con_giong_khac_d4bb507b}</span>
      </div>
    </div>
  );
}

/** Nút S.s_chon_giong_khac_d31cfe89 ở lời báo lỗi giọng mở menu Giọng đọc của cùng chỗ: `scope` = thanh phát hay màn S.s_dang_nghe_9310d8cf (cả hai cùng nằm trong cây khi màn mở). */
const OPEN_VOICE_MENU_EVENT = "abook:open-voice-menu";
type VoiceMenuScope = "bar" | "screen";
/** Thanh gọn không có menu giọng: bấm nút ở đó mở màn S.s_dang_nghe_9310d8cf rồi menu của màn ấy mở ngay khi dựng xong. */
let voiceMenuWaiting: VoiceMenuScope | null = null;

export function VoiceMenu({ scope = "bar", look = "chip" }: { scope?: VoiceMenuScope; look?: MenuLook }) {
  const [menuOpen, setMenuOpen] = useState(false);
  // Mở từ lời báo lỗi giọng (S.s_chon_giong_khac_d31cfe89): chọn xong là đọc tiếp bằng giọng mới, như nút S.s_copy_6ae181e1a9d5 (soát a67: lời báo mất mà không phát gì).
  const fromAlert = useRef(false);
  useEffect(() => {
    if (voiceMenuWaiting === scope) {
      voiceMenuWaiting = null;
      fromAlert.current = true;
      setMenuOpen(true);
    }
    const open = (event: Event) => {
      if ((event as CustomEvent<VoiceMenuScope>).detail !== scope) return;
      fromAlert.current = true;
      setMenuOpen(true);
    };
    window.addEventListener(OPEN_VOICE_MENU_EVENT, open);
    return () => window.removeEventListener(OPEN_VOICE_MENU_EVENT, open);
  }, [scope]);
  const { track, queue, resume } = usePlayer();
  const source = useSource();
  const { data: voices } = useReadAloudVoices();
  const chosen = useChosenVoice(track?.bookId); // thanh phát và màn S.s_dang_nghe_9310d8cf đều có menu này: đổi ở một nơi, nơi kia cũng đổi nhãn ngay
  const speaking = queue.find((chapter) => chapter.id === track?.chapterId)?.state === "text";
  const sample = useVoiceSample((voiceId, text) => source.readAloudSample!(voiceId, text));
  const openVoiceSettings = useOpenVoiceSettings();
  // Gốc luôn là một MotionRegion (sang chương có audio / hết giọng thì nút mờ đi), không đổi gốc MotionRegion <-> MenuShell.
  const menu = () => {
  if (!track || !speaking || !voices?.length) return null;
  const current = resolveVoice(voices, chosen);
  return (
    <MenuShell
      label={voiceButtonLabel(current?.name)}
      dialogLabel={S.s_giong_doc_11f2548d}
      // Mở ở giọng đang đọc, không ở giọng đầu danh sách (soát a67).
      focusSelector="[data-current-choice]"
      open={menuOpen}
      onOpenChange={(open) => {
        if (!open) fromAlert.current = false;
        setMenuOpen(open);
      }}
      look={look}
      caption={S.s_giong_doc_11f2548d}
      icon={AudioLines}
      triggerKey={look === "row" ? current?.id : undefined}
      // Tên giọng hiện cả trên điện thoại: người nghe thấy ngay giọng nào đang đọc, không chỉ một biểu tượng.
      trigger={look === "row"
        ? <span className="block max-w-32 break-words">{current ? spokenVoiceName(current.name) : ""}</span>
        : <><AudioLines className="size-4" /><span className="max-w-24 truncate @max-[75rem]:hidden">{current ? spokenVoiceName(current.name) : ""}</span></>}
      width="w-80 max-w-[calc(100vw-1.5rem)]"
    ><MotionRegion>
      <MenuNote title={S.s_giong_doc_11f2548d}>{S.s_nho_rieng_cho_cuon_nay_cc7f277b}</MenuNote>
      {/* Cùng nhóm, cùng tên giọng với Cài đặt › Giọng đọc; S.s_nghe_thu_fa024065 dùng cùng cách nghe thử. */}
      <ScrollHint className={cn("min-h-0 flex-1 overflow-y-auto", MENU_LIST)}>
        {groupedVoices(voices).map((group) => (
          <div key={group.provider} role="group" aria-label={groupLabel(group)} className="mb-2">
            {/* Nhãn HOA chỉ tên nhóm (≤ 3 chữ, DESIGN 5.5); phần mô tả cùng hàng, chữ thường 12 px. */}
            <div className="flex flex-wrap items-baseline justify-between gap-x-2 px-2 pb-1 pt-1">
              <span className="label-section text-fg-3">{group.title}</span>
              <Reveal when={group.detail}><span className="text-xs text-fg-3">{group.detail}</span></Reveal>
            </div>
            {voiceSections(group.voices).map((section) => (
              <div key={section.label ?? ""}>
                <Reveal when={section.label}><div className="px-2 pb-1 pt-1 text-xs font-medium text-fg-2">{section.label}</div></Reveal>
                {section.voices.map(({ voice, shown }) => {
                  const selected = voice.id === current?.id;
                  const playing = sample.playing === voice.id;
                  return (
                    <div key={voice.id} data-sheet-choice data-sheet-current={selected ? "" : undefined} className="flex items-center gap-3">
                      <Popover.Close asChild>
                        <button
                          type="button"
                          aria-pressed={selected}
                          data-current-choice={selected ? "" : undefined}
                          onClick={() => {
                            // Giọng trực tuyến chưa đồng ý: hỏi trước khi đổi - đổi giọng làm đoạn kế gửi đi ngay (không có lệnh phát nào chen vào để hỏi).
                            const resumeAfter = fromAlert.current;
                            void pickVoiceWithConsent(voice, voices).then((id) => {
                              if (!id) return;
                              chooseVoice(track.bookId, id, track.recordId);
                              announce(S.s_da_chon_giong_0_acf4481e(spokenVoiceName(voices.find((item) => item.id === id)?.name ?? voice.name)));
                              // Lõi điện thoại nhận giọng mới qua một lệnh riêng: cho nó kịp tới trước lệnh phát (như S.s_copy_6ae181e1a9d5).
                              if (resumeAfter) window.setTimeout(resume, 300);
                            });
                          }}
                          className={cn(
                            "flex min-h-9 min-w-0 flex-1 items-center gap-2 rounded-control px-2 py-1 text-left text-sm transition-colors duration-motion-fast hover:bg-hover max-sm:min-h-[48px]",
                            FIRST_LINE_ROW,
                            selected ? "font-medium text-accent-text" : "text-fg",
                          )}
                        >
                          <SelectionMark selected={selected} circled className={FIRST_LINE_ICON} />
                          <OneLineFit>{shown}</OneLineFit>
                          <Reveal when={genderLabel(voice.gender)}><span className={cn("shrink-0 text-xs font-normal text-fg-2", FIRST_LINE_TEXT)}>{genderLabel(voice.gender)}</span></Reveal>
                        </button>
                      </Popover.Close>
                      <Reveal when={source.readAloudSample}><button
                          type="button"
                          data-arrow-side
                          data-voice-try
                          onClick={() => (playing ? sample.stop() : void sample.play(voice.id))}
                          aria-label={S.s_0_giong_1_85dee2ac(playing ? S.s_dung_11554138 : S.s_nghe_thu_fa024065, voice.name)}
                          className="touch-box inline-flex h-9 shrink-0 items-center gap-1 rounded-control px-2 text-xs font-medium text-fg-2 hover:bg-hover hover:text-fg max-sm:h-[48px]"
                        >
                          {/* Vùng riêng cho nhãn: nghe thử chỉ mờ qua nút này, không mờ lại cả menu giọng. */}
                          <MotionRegion as="span" className="inline-flex items-center gap-1">
                            {sample.loading === voice.id ? <Loader2 className="size-3.5 animate-spin" /> : playing ? <Square className="size-3.5" /> : <Play className="size-3.5" />}
                            {playing ? S.s_dung_11554138 : S.s_nghe_thu_fa024065}
                          </MotionRegion>
                        </button></Reveal>
                    </div>
                  );
                })}
              </div>
            ))}
          </div>
        ))}
        {sample.failed && <p className="px-2 pb-1 text-xs text-danger text-pretty">{sample.failed.message}</p>}
      </ScrollHint>
      <ActionRow
        type="button"
        onClick={() => openVoiceSettings()}
        data-sheet-choice
      >{S.s_them_giong_15d3a618}</ActionRow>
      {current?.online && <p className="px-2 pb-1 pt-2 text-xs text-fg-2">{onlineNotice(current)}</p>}
      {current && canPrepare(current, Boolean(source.readAloudPrepareOnline)) && (
        <PrepareAhead voice={current} bookId={track.bookId} chapterId={track.chapterId} />
      )}
      {source.readAloudCache && <ReadAloudCache bookId={track.bookId} />}
    </MotionRegion></MenuShell>
  );
  };
  return <MotionRegion as="span" className={look === "row" ? "grid grid-cols-[minmax(0,1fr)]" : "inline-flex"}>{menu()}</MotionRegion>;
}

/** Trạng thái S.s_copy_7d00f642cba3 (một việc cho cả máy): hỏi lại thường xuyên khi đang làm. Điện thoại còn đẩy tiến độ vào cùng khoá (android/readAloud.ts). */
function usePrepareStatus(enabled = true) {
  const source = useSource();
  return useQuery({
    queryKey: PREPARE_STATUS_KEY,
    queryFn: () => source.readAloudPrepareStatus!(),
    enabled: enabled && Boolean(source.readAloudPrepareStatus),
    refetchInterval: (query) => (query.state.data?.state === "running" ? 2000 : 15000),
  });
}

/** Các chương của cuốn này đã làm sẵn bằng giọng của cuốn (dấu S.s_da_lam_san_18d7d0da ở danh sách chương). */
export function usePreparedChapters(bookId: string, enabled: boolean): Set<number> {
  // Chỉ nguồn báo từng chương (điện thoại, có S.s_chi_khi_dang_sac_a636fa3a); máy tính làm theo đoạn, không có dấu - khỏi hỏi máy chủ.
  const source = useSource();
  const { data } = usePrepareStatus(enabled && Boolean(source.readAloudPrepareOptions));
  const voice = useChosenVoice(bookId); // đổi giọng thì dấu S.s_da_lam_san_18d7d0da theo giọng mới, không giữ dấu của giọng cũ
  return useMemo(() => readyChapterIds(data, bookId, voice), [data, bookId, voice]);
}

/** S.s_copy_7d00f642cba3: máy đọc sẵn các chương tới ở nền - giọng chậm hơn tốc độ nghe (VieNeu) vẫn nghe liền mạch; trên điện thoại cả giọng trực tuyến,
 *  để nghe khi không có mạng. Nói rõ còn bao lâu; người nghe bấm mới làm, bấm S.s_dung_11554138 là thôi. */
function PrepareAhead({ voice, bookId, chapterId }: { voice: ReadAloudVoice; bookId: string; chapterId: number }) {
  const source = useSource();
  const client = useQueryClient();
  const { queue } = usePlayer();
  const { data: status } = usePrepareStatus();
  const { data: voices } = useReadAloudVoices();
  const [busy, setBusy] = useState(false);
  const upcoming = upcomingTextChapters(queue, chapterId);
  const request = {
    voice: voice.id,
    bookId,
    chapters: upcoming.map(({ id, title, skip }) => ({ id, title, skip })),
    label: upcoming.length === 1 ? upcoming[0].title : S.s_0_chuong_toi_8b81be6f(upcoming.length),
  };
  const mine = Boolean(status && status.voice === voice.id && (!status.bookId || status.bookId === bookId));
  const running = status?.state === "running";
  const { data: plan } = useQuery({
    queryKey: ["readaloud", "prepare-plan", request.voice, request.bookId, request.chapters.map((chapter) => chapter.id)],
    queryFn: () => source.readAloudPreparePlan!(request),
    enabled: Boolean(source.readAloudPreparePlan) && request.chapters.length > 0 && !(mine && running),
  });
  // S.s_copy_7d00f642cba3 <-> S.s_dung_lam_truoc_632af923 thay chỗ nhau: tiêu điểm theo sang nút mới (soát a67).
  const follow = useFocusFollows(mine && running);
  if (!source.readAloudPrepare) return <MotionRegion />;
  const chargingOnly = status?.chargingOnly ?? true;
  const settle = (next: PrepareStatus) => client.setQueryData(PREPARE_STATUS_KEY, next);
  const start = async () => {
    setBusy(true);
    try {
      // Giọng trực tuyến chưa đồng ý: S.s_copy_7d00f642cba3 gửi chữ cả loạt chương đi ở nền - hỏi trước như lúc bấm phát (soát a79 lỗi 6). Chọn giọng khác trong hộp thì đổi giọng, chưa làm trước.
      if (voice.online && !onlineConsentGiven(voice.provider)) {
        const picked = await askOnlineConsent(voice, voices ?? [voice]);
        if (!picked) return;
        if (picked.voice !== voice.id) {
          chooseVoice(bookId, picked.voice);
          return;
        }
      }
      settle(await source.readAloudPrepare!({ ...request, chargingOnly }));
    } catch (error) {
      toast.error(S.s_chua_lam_truoc_duoc_54f36d9c, { description: (error as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const label = mine && status ? prepareLabel(status) : running ? S.s_dang_lam_truoc_cho_mot_cuon_hay_giong_khac_31f0b03e : "";
  // Chương cuối: không còn chương nào để làm trước thì không mời (câu mời không có nút nào theo sau chỉ làm người nghe tìm nút).
  if (!label && upcoming.length === 0) return <MotionRegion />;
  return (
    <MotionRegion as="div" {...follow} elementRef={follow.ref} ref={undefined} className="border-t border-line px-2 pb-1 pt-2 text-xs text-fg-2">
      <p className="text-pretty">{label || prepareIntro(voice)}</p>
      {!(mine && running) && plan && <p className="mt-1 text-pretty">{planLabel(plan)}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {mine && running ? (
          <button type="button" data-focus-next className="touch-hit -ml-2 rounded-control px-2 py-1 font-medium text-fg hover:bg-hover" onClick={() => void source.readAloudPrepareCancel?.().then(settle)}>{S.s_dung_lam_truoc_632af923}</button>
        ) : (
          upcoming.length > 0 && (
            <button type="button" data-focus-next aria-disabled={busy || undefined} aria-busy={busy || undefined} className="touch-hit -ml-2 rounded-control px-2 py-1 font-medium text-accent-text hover:bg-hover aria-disabled:opacity-45" onClick={busyClick(busy, () => void start())}>
              {upcoming.length === 1 ? S.s_lam_truoc_chuong_sau_38defcbd : S.s_lam_truoc_0_chuong_08803833(upcoming.length)}
            </button>
          )
        )}
        {source.readAloudPrepareOptions && (
          <label className="flex min-h-8 cursor-pointer items-center gap-2 px-1">
            <input
              type="checkbox"
              className="size-4 accent-[var(--accent)]"
              checked={chargingOnly}
              onChange={(event) => void source.readAloudPrepareOptions!({ chargingOnly: event.target.checked }).then(settle)}
            />{S.s_chi_khi_dang_sac_a636fa3a}</label>
        )}
      </div>
    </MotionRegion>
  );
}

/** Bản đọc đã làm (máy tính): các đoạn đã đọc xong nằm trong bộ đệm của máy - nói rõ chiếm bao nhiêu (cuốn này / cả máy) và cho xoá phần của cuốn,
 *  hỏi lại ngay tại chỗ (không hộp thoại). Xoá xong, các đoạn đã nạp sẵn trong lúc nghe cũng bỏ để lần phát sau đọc lại. */
function ReadAloudCache({ bookId }: { bookId: string }) {
  const source = useSource();
  const client = useQueryClient();
  const deletion = useDestructiveConfirm();
  const key = ["readaloud", "cache", bookId];
  const { data: usage } = useQuery({ queryKey: key, queryFn: () => source.readAloudCache!(bookId), refetchInterval: 15000 });
  if (!usage) return <MotionRegion />;
  const clear = async () => {
    client.setQueryData(key, await source.readAloudCacheClear!(bookId));
    void client.invalidateQueries({ queryKey: PREPARE_STATUS_KEY });
    window.dispatchEvent(new CustomEvent<ReadingsChanged>(READINGS_CHANGED_EVENT, { detail: { bookId, surfaces: [], all: true } }));
  };
  return <MotionRegion as="div" className="border-t border-line px-2 pb-1 pt-2 text-xs text-fg-2">
    <p className="text-pretty">{cacheLabel(usage)}</p>
    <Reveal when={usage.book > 0}><Button size="sm" variant="ghost" onClick={() => deletion.confirm({
      title: S.s_xoa_ban_doc_1eb88b99, description: clearCacheQuestion(usage), failureMessage: S.s_chua_xoa_duoc_ban_doc_b429734e, run: clear,
    })}>{S.s_xoa_ban_doc_1eb88b99}</Button></Reveal>
    {deletion.dialog}
  </MotionRegion>;
}

export function SleepMenu({ look = "chip" }: { look?: MenuLook }) {
  const { sleep, setSleep, extendSleep, options, sleepStoppedAt, lastSleep, track } = usePlayer();
  // Thẻ S.s_toi_qua_920edeaa chỉ đáng nhắc khi người nghe đã từng có đêm nào được ghi lại (chưa có thì nhắc là nhắc một thứ họ chưa thấy bao giờ).
  const hadNight = Boolean(useLastNight().data);
  const now = useTicker(sleep.kind === "minutes" && sleep.since !== null);
  // Dòng giờ tắt tiếng hiện cả khi lựa chọn còn giữ sau lần tự dừng; nút "Bật lại" chỉ khi đã tắt hẳn - như máy tính và điện thoại (soát 0.4.173 B8).
  const stopped = sleepStoppedRecently(sleepStoppedAt, now);
  return (
    <MotionRegion as={look === "chip" ? "div" : "span"} className={look === "row" ? "grid grid-cols-[minmax(0,1fr)]" : look === "action" ? "inline-flex" : undefined}><SleepPicker
      look={look}
      sleep={sleep}
      now={now}
      disabled={!track}
      extendMinutes={options.extendMinutes}
      last={lastSleep}
      onExtend={() => extendSleep()}
      onSet={setSleep}
      stopped={
        stopped ? (
          <div className="text-sm" data-testid="sleep-stopped">{S.s_hen_gio_da_tat_tieng_luc_ac7c0df9}{" "}
            <span className="font-medium">{new Date(sleepStoppedAt!).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}</span>.
          </div>
        ) : null
      }
      idle={
        sleepRestartOffered(sleep, sleepStoppedAt, now) ? (
          <div className="px-2 pb-2">
            <Popover.Close asChild>
              <button
                type="button"
                data-sleep-restart
                onClick={withFeedback("toggle", () => setSleep(lastSleepRequest(lastSleep)))}
                className="mt-2 h-9 w-full rounded-control text-sm font-medium text-accent-text"
              >{lastSleepRestartLabel(lastSleep)}</button>
            </Popover.Close>
          </div>
        ) : null
      }
      note={
        <>{S.s_tieng_nho_dan_39149d9b}{options.fadeSeconds}{S.s_giay_truoc_khi_dung_luc_do_bd65541f}{EXTEND_GESTURE}{S.s_de_hen_lai_tu_dau_78b355e2}{hadNight && S.s_sang_hom_sau_the_toi_qua_giup_tim_lai_doan_9c2d2ff0}
        </>
      }
    /></MotionRegion>
  );
}

/**
 * Hẹn giờ ngủ cho loa / TV đang phát (thanh S.s_copy_55d4ca388c1e của máy tính và điện thoại): cùng nút, cùng lựa chọn với hẹn
 * giờ của trình phát ở đây, nhưng máy giữ phiên phát mới là bên đếm - nút chỉ đọc lại và gửi lệnh.
 */
export function RemoteSleepMenu({ sleep, name, onSet }: { sleep: SleepMode; name: string; onSet: (request: SleepRequest) => void }) {
  const { options, lastSleep } = usePlayer();
  const now = useTicker(sleep.kind === "minutes" && sleep.since !== null);
  return (
    <SleepPicker
      sleep={sleep}
      now={now}
      name={name}
      last={lastSleep}
      extendMinutes={options.extendMinutes}
      onExtend={() => {
        feedback("sleepExtend");
        // Loa / TV giữ số phút đã hẹn: hẹn lại là gửi lại đúng số ấy (không gửi phần còn lại), và chỉ khi nó dài hơn phần còn lại.
        const longer = sleepExtended(sleep, options.extendMinutes, sleep.kind === "minutes" && sleep.since !== null, now);
        if (longer.kind === "minutes" && (sleepLeftMs(longer, now) ?? 0) > (sleepLeftMs(sleep, now) ?? 0)) onSet({ kind: "minutes", minutes: longer.minutes });
      }}
      onSet={onSet}
      chapterCounts={false}
      note={S.s_het_gio_thi_0_tam_dung_cho_dang_nghe_duoc_7bbd133a(name)}
    />
  );
}

/** Nút hẹn giờ và bảng chọn giờ: dùng chung cho trình phát ở đây (SleepMenu) và loa / TV (RemoteSleepMenu). */
function SleepPicker({
  sleep,
  now,
  name,
  disabled = false,
  extendMinutes,
  idle = null,
  stopped = null,
  note,
  look = "chip",
  last = LAST_SLEEP_DEFAULT,
  chapterCounts = true,
  ...handlers
}: {
  look?: MenuLook;
  sleep: SleepMode;
  now: number;
  /** Thiết bị đang phát (loa / TV): tên đi vào nhãn đọc màn hình. */
  name?: string;
  disabled?: boolean;
  extendMinutes: number;
  onExtend: () => void;
  onSet: (request: SleepRequest) => void;
  /** Hiện thay phần S.s_copy_90638c7194c5 khi chưa hẹn gì. */
  idle?: ReactNode;
  /** Dòng "Hẹn giờ đã tắt tiếng lúc …" (đang hẹn hay đã tắt đều hiện). */
  stopped?: ReactNode;
  note: ReactNode;
  /** Lần hẹn giờ cuối người nghe tự đặt: số phút / số chương bộ chọn đứng sẵn khi chưa hẹn loại ấy (chưa từng đặt: 30 phút). */
  last?: LastSleep;
  /** "Hết N chương" (N > 1): chỉ trình phát ở đây; loa / TV chỉ biết "Hết chương này". */
  chapterCounts?: boolean;
}) {
  const [draftMinutes, setDraftMinutes] = useState(last.minutes);
  // Tuỳ chọn tải xong sau khi nút đã vẽ / lần hẹn mới vừa lưu: bộ chọn đứng ở mốc mới.
  useEffect(() => setDraftMinutes(last.minutes), [last.minutes]);
  // Chọn mức / thêm giờ là việc người nghe vừa làm: tiếng chạm + rung (DESIGN 5.3/5.4). Hẹn giờ tự tắt thì không đi qua đây.
  const onExtend = handlers.onExtend; // Playback owns the single sleepExtend sound/haptic, including keyboard gestures.
  const onSet = withFeedback("toggle", handlers.onSet);
  const active = sleep.kind !== "off";
  const left = sleepLeftMs(sleep, now);
  const spoken = active ? sleepSpoken(sleep, now) : S.s_hen_gio_ngu_21073488;
  return (
    <MenuShell
      label={name ? S.s_0_tren_1_c3bdf3d1(spoken, name) : spoken}
      dialogLabel={name ? S.s_hen_gio_ngu_tren_0_2cac5015(name) : S.s_hen_gio_ngu_21073488}
      active={active}
      width="w-[300px]"
      focusSelector="[data-value-ruler]"
      look={look}
      icon={Moon}
      // Countdown changes in place; choosing a sleep mode still changes the trigger.
      caption={look === "row" ? S.s_hen_gio_ngu_21073488 : <TickingValue>{active ? sleepButtonLabel(sleep, now) : S.s_hen_gio_39d9ca26}</TickingValue>}
      triggerKey={sleep.kind === "minutes" ? [sleep.kind, sleep.minutes] : sleep.kind}
      trigger={look === "row" ? <TickingValue>{active ? sleepButtonLabel(sleep, now) : S.s_tat_3286064e}</TickingValue> :
        <>
          <SleepRing fraction={sleep.kind === "minutes" && sleep.minutes > 0 && left !== null ? left / (sleep.minutes * 60_000) : null}>
            <Moon className={look === "action" ? "size-5" : "size-4"} />
          </SleepRing>
          {<Presence>{active && look === "chip" && <TickingValue>{sleepButtonLabel(sleep, now)}</TickingValue>}</Presence>}
        </>
      }
    ><MotionRegion>
      {active ? (
        <div className="px-2 pb-2 pt-2">
          <div className="text-xs font-medium text-fg-2">{sleep.kind === "chapter" ? S.s_dung_khi_f05a4cb5 : S.s_tat_sau_8d10e047}</div>
          <div className="mt-1 text-2xl font-medium tracking-tight">
            <TickingValue>{sleep.kind === "chapter" ? (sleep.chapters > 1 ? S.s_het_0_chuong_79433c77(sleep.chapters) : S.s_het_chuong_nay_8ccc288f) : sleepLabel(sleep, now)}</TickingValue>
          </div>
          {sleep.kind === "minutes" && sleep.since === null && left !== null && (
            <div className="mt-1 text-xs text-fg-2">{sleepPausedNote()}</div>
          )}
          {stopped && <div className="mt-2">{stopped}</div>}
          <div className="mt-3 flex gap-2">
            <Popover.Close asChild>
              <button
                type="button"
                onClick={onExtend}
                className="h-9 flex-1 rounded-control text-sm font-medium text-accent-text hover:brightness-95"
              >
                {sleepExtendLabel(sleepExtendMinutes(sleep, extendMinutes))}
              </button>
            </Popover.Close>
            <Popover.Close asChild>
              <button type="button" onClick={() => onSet({ kind: "off" })} className="h-9 flex-1 rounded-control text-sm font-medium text-danger hover:bg-hover">{S.s_tat_hen_gio_fc8af231}</button>
            </Popover.Close>
          </div>
        </div>
      ) : (
        <>
          {stopped && <div className="px-2 pt-2">{stopped}</div>}
          {idle && <div className="pt-2">{idle}</div>}
        </>
      )}
      <div className="px-2 pb-1 pt-1 text-xs font-medium text-fg-2">{active ? S.s_dat_lai_51a46825 : S.s_dung_phat_sau_41477737}</div>
      {/* Bộ chọn giá trị (DESIGN mục 6, chủ sách 09-11): chip tiêu biểu một chạm + kéo / -,+ / gõ số ra mọi số phút 1-240; hàng riêng dưới cùng
          là "Hết chương này" / "Hết N chương". Chọn là đặt ngay, bảng không tự đóng (kéo thước cần bảng đứng yên). */}
      <ValuePicker
        className={cn("px-2 pb-1", MENU_LIST)}
        spec={VALUE_SPECS.sleepMinutes}
        value={sleep.kind === "minutes" ? sleep.minutes : draftMinutes}
        current={sleep.kind === "minutes"}
        disabled={disabled}
        label={S.s_hen_gio_ngu_21073488}
        format={(minutes) => S.s_0_phut_2596d212(minutes)}
        chipLabel={(minutes) => String(minutes)}
        onChange={(minutes) => {
          setDraftMinutes(minutes);
          onSet({ kind: "minutes", minutes });
        }}
        onAdjust={minutes => {
          setDraftMinutes(minutes);
          if (sleep.kind === "minutes") onSet({ kind: "minutes", minutes });
        }}
      >
        {sleep.kind !== "minutes" && <Popover.Close asChild><button type="button" disabled={disabled} data-sleep-confirm
          className="h-12 w-full rounded-control text-right text-sm font-medium text-accent-text"
          onClick={() => onSet({kind: "minutes", minutes: draftMinutes})}>{S.s_xong_a6f4543a}</button></Popover.Close>}
        <SleepChapterChoice sleep={sleep} disabled={disabled} counts={chapterCounts} lastChapters={chapterCounts ? last.chapters : 1} onSet={onSet} />
      </ValuePicker>
      <p className="px-2 pb-1 pt-2 text-xs leading-snug text-fg-2">{note}</p>
    </MotionRegion></MenuShell>
  );
}

/** Counts use the shared value field and label rhythm, including remote players with one chapter only. */
function SleepChapterChoice({ sleep, disabled, counts, lastChapters, onSet }: { sleep: SleepMode; disabled: boolean; counts: boolean; lastChapters: number; onSet: (request: SleepRequest) => void }) {
  const [chapters, setChapters] = useState(() => sleep.kind === "chapter" ? Math.max(1, chaptersOf(sleep)) : lastChapters);
  useEffect(() => { if (sleep.kind !== "chapter") setChapters(lastChapters); }, [lastChapters, sleep.kind]);
  const active = sleep.kind === "chapter" && chaptersOf(sleep) === chapters;
  return <div data-sleep-chapters><ValuePicker spec={VALUE_SPECS.sleepChapters} value={chapters} current={active} disabled={disabled}
    stepperOnly stepButtons={counts} label={S.s_so_chuong_6e52dccd} format={String}
    onChange={next => { setChapters(next); onSet({kind: "chapter", chapters: next}); }}
    onAdjust={next => { setChapters(next); if (sleep.kind === "chapter") onSet({kind: "chapter", chapters: next}); }} /></div>;
}

function VolumeControl({ look = "chip" }: { look?: "chip" | "row" }) {
  const { volume, setVolume } = usePlayer();
  const Icon = volume === 0 ? VolumeX : volume < 0.5 ? Volume1 : Volume2;
  const remembered = useRef(volume || 0.9);
  // Dưới 1280px thanh phát không còn chỗ cho thanh trượt: bấm loa mở ô chỉnh âm lượng thay vì chỉ có tắt/bật tiếng (soát UX
  // 29-09). Phím M vẫn tắt/bật tiếng ở mọi cỡ.
  const wide = useMediaQuery("(min-width: 1280px)");
  const toggleMute = () => {
    if (volume === 0) setVolume(remembered.current);
    else {
      remembered.current = volume;
      setVolume(0);
    }
  };
  const slider = (className: string) => (
    <Slider.Root
      className={cn("group relative h-4 touch-none select-none items-center", SLIDER_REACH, className)}
      min={0}
      max={1}
      step={0.05}
      value={[volume]}
      onValueChange={([value]) => setVolume(value)}
      onKeyDown={(event) => event.stopPropagation()}
    >
      <Slider.Track className="relative h-1 grow overflow-hidden rounded-full bg-line-strong">
        <Slider.Range className="absolute h-full rounded-full bg-fg-2 group-hover:bg-accent" />
      </Slider.Track>
      <Slider.Thumb
        aria-label={S.s_am_luong_5dafca26}
        aria-valuetext={S.s_am_luong_0_0a64b489(Math.round(volume * 100))}
        className="block size-3 rounded-full bg-fg opacity-0 shadow group-hover:opacity-100 focus-visible:opacity-100 focus-visible:outline-2 focus-visible:outline-focus"
      />
    </Slider.Root>
  );
  // Một dòng trong menu "…" của màn Đang nghe: tên + nút tắt tiếng + thanh trượt, không thêm bảng nổi nào.
  if (look === "row") {
    return (
      <div data-volume-row className="flex min-h-10 items-center gap-1 max-sm:min-h-[48px]">
        {/* Một biểu tượng cho cả dòng: loa đổi theo mức, bấm tên để tắt / bật tiếng; thanh trượt bên phải chỉnh mức (trước đây loa đầu dòng + loa ở nút tắt tiếng). */}
        <button type="button" data-player-menu-row aria-label={withShortcut(volume === 0 ? S.s_bat_tieng_2eac184c : S.s_tat_tieng_0bb2a472, "M")} className={cn(MENU_ROW, "min-w-0 flex-1")} {...keepFocus} onClick={toggleMute}>
          <Icon className="size-4 shrink-0 text-fg-2" />
          <span className="min-w-0 flex-1 truncate">{S.s_am_luong_5dafca26}</span>
        </button>
        <span className="flex shrink-0 px-2">{slider("flex w-28")}</span>
      </div>
    );
  }
  // Qua mốc 1280 px (kéo cửa sổ): hai bố cục mờ qua trong một vùng khoá theo bố cục, không thay cứng.
  return <MotionRegion as="span" motionKey={wide} className="inline-flex">{!wide ? (
      <Popover.Root><MotionRegion>
        <Popover.Trigger asChild>
          <button
            type="button"
            aria-label={S.s_am_luong_0_0a64b489(Math.round(volume * 100))}
            className="grid size-8 place-items-center rounded-control text-fg-2 hover:bg-hover hover:text-fg data-[state=open]:bg-hover max-sm:size-[48px]"
          >
            <Icon className="glyph" />
          </button>
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content side="top" sideOffset={8} className="z-50 flex items-center gap-2 rounded-cover border border-line bg-panel p-2 shadow-float">
            <IconButton label={withShortcut(volume === 0 ? S.s_bat_tieng_2eac184c : S.s_tat_tieng_0bb2a472, "M")} icon={Icon} size="sm" onClick={toggleMute} />
            {slider("flex w-32")}
            <span className="w-9 text-right text-xs text-fg-2">{Math.round(volume * 100)}%</span>
          </Popover.Content>
        </Popover.Portal>
      </MotionRegion></Popover.Root>
    ) : (
    <MotionRegion as="div" className="flex items-center gap-1">
      <IconButton label={withShortcut(volume === 0 ? S.s_bat_tieng_2eac184c : S.s_tat_tieng_0bb2a472, "M")} icon={Icon} size="sm" {...keepFocus} onClick={toggleMute} />
      {slider("flex w-20")}
    </MotionRegion>
  )}</MotionRegion>;
}

/** Vòng đếm ngược quanh biểu tượng hẹn giờ: phần còn lại của khoảng đã đặt, liếc là biết sắp tắt chưa. */
function SleepRing({ fraction, children }: { fraction: number | null; children: ReactNode }) {
  if (fraction === null) return <>{children}</>;
  const radius = 10;
  const length = 2 * Math.PI * radius;
  const shown = Math.max(0, Math.min(1, fraction));
  return (
    <span className="relative grid size-6 place-items-center">
      <svg className="absolute inset-0 -rotate-90" viewBox="0 0 24 24" aria-hidden>
        <circle cx="12" cy="12" r={radius} fill="none" stroke="currentColor" strokeOpacity={0.22} strokeWidth="2" />
        <circle
          cx="12"
          cy="12"
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - shown)}
          className="transition-[stroke-dashoffset] duration-500 ease-linear"
        />
      </svg>
      <span className="scale-[0.8]">{children}</span>
    </span>
  );
}

/** Đang nhỏ dần trước khi tắt: nói rõ và cho hẹn lại bằng một chạm. */
function FadingNotice({ className }: { className?: string }) {
  const { fading, extendSleep, options, sleep } = usePlayer();
  const again = sleepExtendMinutes(sleep, options.extendMinutes);
  const content = () => {
  if (!fading) return null;
  return (
    <div data-toast-avoid className={cn("motion-appear flex items-center gap-3 rounded-cover px-3 py-2 text-sm text-fg-2", className)} role="status">
      <Moon className="size-4 shrink-0" />
      <span className="min-w-0 flex-1">{S.s_sap_tat_e76c49b1}{EXTEND_GESTURE}{S.s_de_hen_lai_f1a3acdc}{again}{S.s_phut_cf728a6a}</span>
      <button type="button" onClick={() => extendSleep()} className="shrink-0 rounded-control bg-accent px-3 py-1 text-xs font-medium text-accent-ink">
        {sleepExtendLabel(again)}
      </button>
    </div>
  );
  };
  return <MotionPresence open={Boolean(fading)}><MotionRegion>{content()}</MotionRegion></MotionPresence>;
}

/** Ghi công nhạc nền đang nghe (CC BY đòi nêu tác giả ở nơi nhạc phát): một dòng nhỏ, mờ, chỉ hiện khi đang phát; không
 *  có bài thì không hiện gì. Chạm (hay Enter) vào dòng để xem đủ ghi công: tên bài, tác giả, giấy phép (có liên kết) -
 *  màn cảm ứng không có chỗ S.s_copy_75e3f713a7d5 để xem chú thích. */
function MusicCreditLine() {
  const { musicCredit, playing, track } = usePlayer();
  const [open, setOpen] = useState(false);
  const [sheet, setSheet] = useState<string | null>(null);
  const label = [musicCredit?.title, musicCredit?.creator].filter(Boolean).join(" · ");
  // Bài của danh mục mở "Bài đang phát" (cảm xúc, Lưu, Xem trong kho, Đổi bài); bài tự nhập (local:) mở dần lời ghi công như trước
  const catalogLink = musicCredit?.link && !musicCredit.link.startsWith("local:") ? musicCredit.link : null;
  useEffect(() => setOpen(false), [musicCredit]);
  const content = () => {
  if (!playing || !musicCredit || !label) return null;
  return (
    <div className="motion-appear mt-1 text-xs text-fg-2">
      <button
        type="button"
        aria-expanded={catalogLink ? undefined : open}
        aria-haspopup={catalogLink ? "dialog" : undefined}
        onClick={() => (catalogLink ? setSheet(catalogLink) : setOpen((value) => !value))}
        title={musicCreditText(musicCredit) || label}
        className="inline-flex max-w-full items-center gap-2 rounded-control outline-none focus-visible:ring-2 focus-visible:ring-focus"
      ><Presence>{catalogLink && <PlayingMusicArt link={catalogLink} />}</Presence><span className="line-clamp-2 break-words text-left">{S.s_nhac_nen_198fce26}{label}</span>
      </button>
      <Collapse open={open} className="mx-auto mt-1 max-w-sm break-words text-left">
          <p>{musicCreditText(musicCredit)}</p>
          <Reveal when={musicCredit.license}><p>{S.s_giay_phep_de087bac}{" "}
              {musicCredit.licenseUrl ? (
                <a href={musicCredit.licenseUrl} target="_blank" rel="noreferrer" onClick={(event) => openExternal(musicCredit.licenseUrl!, event)} className="underline">
                  {licenseLabel(musicCredit.license, musicCredit.licenseUrl)}
                </a>
              ) : (
                licenseLabel(musicCredit.license)
              )}
            </p></Reveal>
          <Reveal when={musicNeedsModifiedNote(musicCredit.license)}><p>{MUSIC_MODIFIED_NOTE}</p></Reveal>
          <Reveal when={musicCredit.landing}><p>
              <a href={musicCredit.landing} target="_blank" rel="noreferrer" onClick={(event) => openExternal(musicCredit.landing!, event)} className="underline">{S.s_trang_cua_bai_nhac_50968bde}</a>
            </p></Reveal>
        </Collapse>
    </div>
  );
  };
  return (
    <>
      <MotionPresence open={Boolean(playing && musicCredit && label)}><MotionRegion>{content()}</MotionRegion></MotionPresence>
      <NowPlayingMusic link={sheet} bookId={track?.bookId ?? null} scene={musicCredit?.scene ?? null} onClose={() => setSheet(null)} />
    </>
  );
}

/** Tới trang của cuốn đang nghe: thu màn Đang nghe nếu đang mở; đang đứng ở chính trang ấy thì không đẩy trùng, Back vẫn về đúng chỗ cũ (DESIGN.md L3c). */
function useOpenTrackBook(bookId: string | undefined) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { setExpanded } = useNowPlaying();
  return useCallback(() => {
    setExpanded(false);
    if (bookId && pathname !== `/book/${bookId}`) navigate(`/book/${bookId}`);
  }, [bookId, navigate, pathname, setExpanded]);
}

/** Dòng dưới tên chương: tên sách - hay đang chờ giọng máy đọc đoạn đầu. Lỗi KHÔNG nằm ở đây (PlayerAlert).
 *  Tên sách là nút tới trang sách; dòng đang nói việc khác thì chỉ là chữ. `look`: "bar" ở thanh phát, "screen" ở màn Đang nghe (có dấu ›), "reading" cạnh bìa nhỏ.
 *  Mọi look là MỘT dòng cố định (MarqueeLine - DESIGN.md §5.5 "Tên một dòng"): thu cỡ rồi chạy chữ, không "…", không xuống dòng làm dời bìa / nút phát. */
function TrackSubtitle({ look }: { look: "bar" | "screen" | "reading" }) {
  const { track, purpose, atEnd, playing, buffering } = usePlayer();
  const speaking = useSpeaking();
  const openBook = useOpenTrackBook(track?.bookId);
  // Đệm một nhịp giữa câu (~1 giây) không được làm dòng này nháy S.s_dang_chuan_bi_giong_doc_69f1b51a rồi mất: chỉ nói khi chờ thật sự lâu (soát UX a9).
  const preparing = useAfter(speaking && playing && buffering, PREPARING_VOICE_AFTER_MS);
  if (!track) return <MotionRegion />;
  return (
    <MotionRegion>
      {purpose === "review" && (
        <span className="mr-2 inline-block rounded-control bg-info-soft px-2 text-xs font-medium text-info">{S.s_nghe_kiem_f9c474bb}</span>
      )}
      {preparing ? <MarqueeLine>{PREPARING_VOICE}</MarqueeLine> : atEnd === "caughtUp" ? <MarqueeLine>{S.s_da_nghe_het_phan_da_co_1aa0a8e0}</MarqueeLine> : (
        <button
          type="button"
          data-track-book
          onClick={openBook}
          aria-label={S.s_mo_trang_sach_3f7bd955}
          title={track.bookTitle}
          className="touch-hit pointer-events-auto relative z-[1] block max-w-full rounded-control text-left underline-offset-2 hover:text-fg hover:underline"
        >
          <span className="flex min-w-0 items-center"><MarqueeLine className="min-w-0">{track.bookTitle}</MarqueeLine>{look === "screen" && <span aria-hidden className="shrink-0">{"\u00a0›"}</span>}</span>
        </button>
      )}
    </MotionRegion>
  );
}

/** Không phát được (mất mạng, giọng đọc không phản hồi, file hỏng): một khối riêng đọc màn hình đọc ngay (role="alert") kèm S.s_thu_lai_c58d068c - không
 *  thay tên sách bằng chữ đỏ. Lời nhắn đã rơi sang giọng của máy (vẫn đang đọc) là một dòng trạng thái, tự ẩn.
 *  Mất mạng mà máy không có giọng đọc không cần mạng: một câu ngắn nói tên giọng, nút chính theo tình huống - đã có giọng chạy trên máy (VieNeu…) thì
 *  S.s_copy_6ae181e1a9d5 (đổi giọng cuốn này rồi phát tiếp), chưa thì S.s_tai_giong_vieneu_94c86884 (tới thẻ tải giọng trong Cài đặt). Mạng về thì tự S.s_thu_lai_c58d068c (onlineRetry.ts).
 *  Hiện ở MỌI màn, kể cả Cài đặt (soát a67: đổi sang giọng cần mạng ở Cài đặt khi mất mạng - trình phát dừng im lặng, bấm Phát không lời nào). Bấm phát
 *  khi lời báo đang hiện: khối dựng lại (`errorRepeat`) để trình đọc màn hình đọc lại.
 *  `overlay`: trong màn S.s_dang_nghe_9310d8cf. */
function PlayerAlert({ className, overlay = false, compact = false }: { className?: string; overlay?: boolean; compact?: boolean }) {
  const { error, errorRepeat, notice, resume, retry, dismissError, wantsPlay, track } = usePlayer();
  const { setExpanded } = useNowPlaying();
  const openVoiceSettings = useOpenVoiceSettings();
  const voices = useReadAloudVoices().data;
  const offline = Boolean(error) && isNoOfflineVoice(error);
  // Mất mạng, hay giọng có mạng mà hỏng (dịch vụ từ chối, lỗi, không phản hồi) và máy không có giọng nào khác: cùng một câu ngắn + cùng đường ra.
  const stuck = Boolean(error) && isVoiceStuck(error);
  useRetryWhenOnline(offline, retry, dismissError, wantsPlay);
  const content = () => {
  if (error) {
    const current = voices && track ? resolveVoice(voices, chosenVoice(track.bookId, track.recordId)) : undefined;
    const local = stuck && voices ? localVoiceFor(voices, current) : undefined;
    const button = "min-h-[40px] shrink-0 rounded-control px-3 text-sm font-medium text-accent-text hover:bg-hover max-sm:min-h-[48px]";
    return (
      <div key={errorRepeat} role="alert" data-toast-avoid className={cn("motion-appear flex items-start gap-3 py-2 text-sm text-fg", className)}>
        <TriangleAlert className="mt-line-icon size-4 shrink-0 text-danger" />
        {/* Lời báo + cụm nút xuống hàng khi hẹp; nút ✕ đứng riêng ở góc trên phải nên không thêm hàng nào và không bao giờ trôi xuống dưới cụm nút. */}
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-2">
          <span className="min-w-0 flex-1 basis-[14rem]">{stuck && current ? (offline ? noOfflineMessage : unusableVoiceMessage)(spokenVoiceName(current.name)) : error}</span>
          {<Presence>{stuck && local && track && (
            <button
              type="button"
              onClick={() => {
                chooseVoice(track.bookId, local.id, track.recordId);
                dismissError();
                // Lõi điện thoại nhận giọng mới qua một lệnh riêng: cho nó kịp tới trước lệnh phát.
                window.setTimeout(resume, 300);
              }}
              {...keepFocus}
              className={button}
            >{S.s_doc_bang_f7f5f3b1}{voiceCaption(local)}
            </button>
          )}</Presence>}
          <button type="button" onClick={retry} {...keepFocus} className={button}>{S.s_thu_lai_c58d068c}</button>
          <Reveal when={stuck && Boolean(voices?.length)}><button
              type="button"
              onClick={() => {
                if (compact) {
                  voiceMenuWaiting = "screen";
                  setExpanded(true);
                } else {
                  window.dispatchEvent(new CustomEvent<VoiceMenuScope>(OPEN_VOICE_MENU_EVENT, { detail: overlay ? "screen" : "bar" }));
                }
              }}
              {...keepFocus}
              className={button}
            >{S.s_chon_giong_khac_d31cfe89}</button></Reveal>
          {<Presence>{stuck && !local && <VieneuDownload button={S.s_tai_giong_vieneu_94c86884} onOpenSettings={() => openVoiceSettings("vieneu-module")} />}</Presence>}
        </div>
        {/* Gạt đi tới lần lỗi mới: khối này nằm trên mọi màn, người đang làm việc khác (Cài đặt, Thư viện) không bị nó đè mãi. */}
        <button
          type="button"
          aria-label={S.s_dong_loi_bao_d13d19ff}
          onClick={dismissError}
          {...keepFocus}
          className="-my-1 -mr-1 grid size-9 shrink-0 place-items-center rounded-control text-fg-2 hover:bg-hover hover:text-fg max-sm:size-[48px]"
        >
          <X className="size-4" />
        </button>
      </div>
    );
  }
  if (!notice) return null;
  return (
    <div role="status" className={cn("flex items-center gap-3 py-2 text-sm text-fg-2", className)}>
      <AudioLines className="size-4 shrink-0" />
      <span className="min-w-0 flex-1">{notice}</span>
    </div>
  );
  };
  // Lỗi <-> lời nhắn, hay đổi lời báo khi khối đang hiện: mờ chéo bên trong (MotionPresence chỉ lo hiện / ẩn cả khối).
  return <MotionPresence open={Boolean(error || notice)}><MotionRegion>{content()}</MotionRegion></MotionPresence>;
}

function CompactProgress() {
  const fraction = useClock((time, duration) => (duration > 0 ? Math.min(1, Math.round((time / duration) * 400) / 400) : 0));
  return (
    <div {...heardBarProps(fraction)} aria-label={S.s_da_nghe_chuong_nay_4e1ecf11} aria-valuetext={S.s_da_nghe_0_chuong_474d875d(Math.round(fraction * 100))} className="absolute inset-x-0 top-0 h-[2px] bg-line">
      <div className="motion-progress h-full bg-accent" style={{ transform: `scaleX(${progressFill(fraction)})` }} />
    </div>
  );
}

/** Thiết bị khác (điện thoại) đã nghe xa hơn chỗ đang nạp ở đây: hỏi, đừng lặng lẽ nhảy - và đừng để lần lưu kế tiếp
 *  của máy này ghi đè vị trí mới hơn ấy (Audible hỏi S.s_copy_017fdc2c7b87; Audiobookshelf bị chê vì không hỏi). */
function FurtherElsewhere() {
  const { track, playing, queue, positionStamp, jumpTo, purpose } = usePlayer();
  const { data: book } = useListenBook(track?.bookId);
  const readClock = useClockReader();
  const asked = useRef("");
  const last = book?.state.last;
  const active = book?.records?.find((record) => record.active)?.id;
  useEffect(() => {
    // Cả khi ĐANG PHÁT (soát a27 lỗi 2): máy này đã bấm nghe trước khi chỗ của máy kia về tới - lần lưu kế của nó sẽ đè, nên vẫn phải hỏi.
    if (!track || !last || purpose !== "listen") return;
    // chỗ nghe trên máy chủ là của hồ sơ khác (máy khác vừa đổi hồ sơ): FollowRecord lo, đây không phải S.s_copy_fb1cac73cb2b
    if (track.recordId && active && track.recordId !== active) return;
    const key = `${track.bookId}:${last.at}`;
    if (asked.current === key || !newerElsewhere(last, positionStamp(), { chapterId: track.chapterId, seconds: readClock().time })) return;
    asked.current = key;
    const chapter = queue.find((item) => item.id === last.chapterId);
    if (!chapter || !canPlay(chapter)) return;
    toast(S.s_may_khac_da_nghe_toi_0_1_8d162758(chapter.title, formatClock(last.seconds)), {
      id: "further-elsewhere",
      duration: 20_000,
      action: { label: S.s_nghe_tiep_tu_do_996183f7, onClick: () => jumpTo(last.chapterId, last.seconds) },
    });
  }, [active, jumpTo, last, playing, positionStamp, purpose, queue, readClock, track]);
  return null;
}

/** Máy khác (điện thoại) đổi hồ sơ nghe của cuốn đang nạp ở đây: đang dừng thì theo sang - nạp lại đúng chỗ của hồ sơ
 *  mới. Đang phát thì phát tiếp hồ sơ cũ (mọi lần lưu vẫn vào hồ sơ ấy), dừng rồi mới theo. */
function FollowRecord() {
  const source = useSource();
  const { track, playing, purpose, switchRecord } = usePlayer();
  const { data: book } = useListenBook(track?.bookId);
  const active = book?.records?.find((record) => record.active)?.id;
  const following = useRef("");
  useEffect(() => {
    if (!track?.recordId || !active || track.recordId === active || playing || purpose !== "listen") return;
    const key = `${track.bookId}:${track.recordId}>${active}`;
    if (following.current === key) return;
    following.current = key;
    const { bookId, recordId: held } = track;
    // hỏi lại máy chủ: bộ nhớ đệm có thể còn là lúc trước khi chính máy này vừa đổi hồ sơ
    void source
      .book(bookId)
      .then((fresh) => {
        const chosen = fresh.records?.find((record) => record.active);
        if (!chosen || chosen.id === held) return;
        return switchRecord(bookId, async () => undefined).then(() =>
          toast(S.s_dang_dung_ho_so_nghe_0_vua_chon_o_may_khac_cbd9c751(chosen.name)),
        );
      })
      .catch(() => undefined);
  }, [active, playing, purpose, source, switchRecord, track]);
  return null;
}

// ---- Menu "…" của trình phát -----------------------------------------------------------------------------

/** Khung danh sách trong menu nổi: tràn hết lề p-2 của bảng để nền chọn của dòng đứng cùng chỗ với nút cấp bảng (S.s_them_giong_15d3a618) và chữ dòng
 *  (px-2) thẳng chữ ghi chú của bảng; còn 5,25 px cho khung tiêu điểm. Bảng trượt điện thoại đặt lại lề theo lớp p-1 (styles.css). */
const MENU_LIST = "p-1 -mx-2 px-2";
/** Dòng lựa chọn có dấu ✓ / + đầu dòng (danh sách nhạc, mức nhạc): MỘT cấu trúc, kèm `data-sheet-choice` - bảng trượt điện thoại chuẩn hoá icon 20 px,
 *  khoảng 12 px, nền chọn tràn lề (styles.css); dòng tự chế thiếu thuộc tính này thì cột chữ lệch khỏi các dòng còn lại. */
const CHOICE_ROW = "flex min-h-9 shrink-0 items-center gap-2 rounded-control px-2 py-1 text-left text-sm transition-colors duration-motion-fast hover:bg-hover";

/** Một việc trong menu "…": chọn là làm và đóng menu. */
function MenuRow({ icon: Icon, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { icon: typeof Gauge }) {
  return (
    <Popover.Close asChild>
      <button type="button" data-player-menu-row className={MENU_ROW} {...keepFocus} {...rest}>
        <Icon className="size-4 shrink-0 text-fg-2" />
        <span className="min-w-0 flex-1 truncate">{children}</span>
      </button>
    </Popover.Close>
  );
}

/** "…" của trình phát: mọi việc ít dùng (nhạc nền, giọng, âm lượng, gợi ý, phát trên máy khác...) nằm trong một bảng, hàng chính chỉ giữ việc
 *  hay dùng (docs/DESIGN.md mục 4.3). Menu Giọng đọc nằm trong bảng này: S.s_chon_giong_khac_d31cfe89 ở lời báo lỗi giọng mở bảng trước, menu giọng mở ngay
 *  khi dựng (voiceMenuWaiting). */
const ToneExitGuard = createContext<React.MutableRefObject<((leave:()=>void)=>void)|null>|null>(null);
function AudioFxMenu() {
  const {setVolume}=usePlayer();
  const [open,setOpen]=useState(false);
  const localGuard=useRef<((leave:()=>void)=>void)|null>(null);
  const toneGuard=useContext(ToneExitGuard)??localGuard;
  const change=(next:boolean)=>{if(!next&&toneGuard.current)toneGuard.current(()=>setOpen(false));else setOpen(next);};
  // Nhạc nền ngay dưới Giọng đọc (không còn dòng riêng trong "…"): to nhỏ của lời và nhạc ở cùng một chỗ.
  return <MenuShell open={open} onOpenChange={change} label={S.s_copy_c1303271503d} caption={S.s_copy_c1303271503d} icon={SlidersHorizontal} trigger={S.s_copy_cc27613e0895} look="row" width="w-[22.5rem] max-w-[calc(100vw-1.5rem)]"><AudioFxPanel leaveGuard={toneGuard} setVolume={setVolume} music={<MusicMenu look="row" audio />}/></MenuShell>;
}
function MoreMenu({ scope, children }: { scope: VoiceMenuScope; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const toneGuard=useRef<((leave:()=>void)=>void)|null>(null);
  const openRef = useRef(open);
  openRef.current = open;
  useEffect(() => {
    if (voiceMenuWaiting === scope) setOpen(true);
    const onOpen = (event: Event) => {
      // Bảng đang mở thì menu giọng trong đó tự nghe sự kiện này.
      if ((event as CustomEvent<VoiceMenuScope>).detail !== scope || openRef.current) return;
      voiceMenuWaiting = scope;
      setOpen(true);
    };
    window.addEventListener(OPEN_VOICE_MENU_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_VOICE_MENU_EVENT, onOpen);
  }, [scope]);
  return (
    <MenuShell
      label={S.s_them_tuy_chon_a0b4bb6e}
      trigger={<MoreHorizontal className="glyph" />}
      chevron={false}
      // 20rem (280 px máy tính): 252 px làm tên lựa chọn gãy dòng (S.s_nhac_cua_toi_f65b7ac6, "An (Windows)") và ghi chú đầu mục gãy đôi.
      width="w-80 max-w-[calc(100vw-1.5rem)]"
      // Mở ra: tiêu điểm vào chính bảng, không vào nút đầu tiên - nút đầu bật chú thích và trông như S.s_copy_d4a85bafdad9.
      focusSelector="[data-player-more]"
      open={open}
      onOpenChange={(value) => {
        if(!value&&toneGuard.current){toneGuard.current(()=>setOpen(false));return;}
        if (!value && voiceMenuWaiting === scope) voiceMenuWaiting = null;
        setOpen(value);
      }}
    >
      <ToneExitGuard.Provider value={toneGuard}><div data-player-more tabIndex={-1} className="flex flex-col gap-1 outline-none">{children}</div></ToneExitGuard.Provider>
    </MenuShell>
  );
}

// ---- Thanh phát nhỏ ------------------------------------------------------------------------------------

/** `extra`: nút riêng của từng nền, đặt trước nhóm nút phải (máy tính: S.s_copy_3c36d421d6d3). */
export function PlayerBar({
  compact = false,
  notices = false,
  extra,
}: {
  compact?: boolean;
  /** Thanh gọn trên máy tính (cửa sổ hẹp): vẫn cần các báo S.s_copy_ae5a0668de64 và hồ sơ - app Android có đường riêng. */
  notices?: boolean;
  extra?: ReactNode;
}) {
  const { track, close, playing, buffering, toggle, next, previous } = usePlayer();
  const { setExpanded } = useNowPlaying();
  const speaking = useSpeaking();
  useContinueIntoNextPart();
  useWarmVoice(track?.bookId); // trình phát mở lại với cuốn đang dở: nạp sẵn model giọng trên máy
  const content = () => {
  if (!track) return null;
  if (compact) {
    return (
      <section aria-label={S.s_trinh_phat_9270993d} data-np-source className="relative z-20 shrink-0 border-t border-line bg-panel">
        <CompactProgress />
        {notices && (
          <>
            <FurtherElsewhere />
            <FollowRecord />
          </>
        )}
        <FadingNotice className="mx-3 mt-2" />
        <PlayerAlert className="mx-3 mt-2" compact />
        <div className="flex h-16 items-center gap-3 px-3">
          {/* Hàng cao cố định một dòng: tên chương / sách thu cỡ rồi chạy chữ (MarqueeLine, DESIGN "Ô tên CAO CỐ ĐỊNH"), không cắt; title giữ cho rê chuột.
              Nút mở Đang nghe phủ cả vùng (nút không chứa được nút); tên sách là nút riêng nằm trên nó, tới trang sách. */}
          <div className="relative flex min-w-0 flex-1 items-center gap-3 text-left">
            <button
              type="button"
              onClick={() => setExpanded(true)}
              className="touch-row absolute inset-0"
              aria-label={S.s_mo_man_hinh_dang_nghe_2426b4ad}
              title={`${track.chapterTitle} · ${track.bookTitle}`}
            />
            <div className="pointer-events-none flex min-w-0 flex-1 items-center gap-3">
              <BookCover title={track.bookTitle} image={track.bookCover} size="sm" label={false} morph="cover" className="size-11" />
              <div className="min-w-0 flex-1">
                <MotionRegion motionKey={[track.bookId, track.chapterId, track.chapterTitle]} data-np="chapter" className="text-sm font-medium"><MarqueeLine>{track.chapterTitle}</MarqueeLine></MotionRegion>
                <div data-np="book" className="text-xs text-fg-2">
                  <TrackSubtitle look="bar" />
                </div>
              </div>
            </div>
          </div>
          {extra}
          <button
            type="button"
            onClick={withFeedback("playPause", toggle)}
            aria-label={buffering ? S.s_buffering : toggleLabel(playing, buffering, speaking)}
            aria-busy={buffering || undefined}
            data-np="play"
            className="touch-hit press grid size-11 shrink-0 place-items-center rounded-full bg-fg text-bg transition-transform"
          >
            <PendingIndicator pending={buffering}><MotionRegion as="span" inPlace className="inline-grid size-5 place-items-center">{playing && !buffering ? (
              <Pause className="size-5" fill="currentColor" strokeWidth={0} />
            ) : (
              <Play className="size-5 translate-x-[1px]" fill="currentColor" strokeWidth={0} />
            )}</MotionRegion></PendingIndicator>
          </button>
        </div>
      </section>
    );
  }
  return (
    <section aria-label={S.s_trinh_phat_9270993d} data-np-source className="@container relative z-20 shrink-0 border-t border-line bg-panel">
      <FurtherElsewhere />
      <FollowRecord />
      <FadingNotice className="mx-4 mt-2" />
      <PlayerAlert className="mx-4 mt-2" />
      {/* Cột giữa theo bề rộng CỦA THANH (min(36%, 480px)), không theo cửa sổ (40vw): thanh không gồm thanh bên, 40vw từng
          chiếm 512/1044 px ở cửa sổ 1280 - tên chương bị cắt, cụm nút phải (266 px) bị ép vào 238 px (soát UX 29-09). Cột tên sách có tối thiểu 10rem (soát UX a16: còn ~30 px khi đủ chip nhạc / giọng / hẹn giờ); cột giữa co trước, rồi nhãn chữ của chip ẩn theo bề rộng thanh.
          Thanh hẹp (cửa sổ 1024): cột giữa đứng ở mức tối thiểu 14rem, phần còn lại cho tên chương; cụm nút không bao giờ xuống dòng -
          thiếu chỗ thì tên co trước các nút (soát a26 L11: S.s_copy_8275f9f0e95e cạnh thanh tua 260 px, chip S.s_het_chuong_f1d590bb rớt dòng).
          Mốc bề rộng tính bằng rem, không px: người đặt cỡ chữ trình duyệt 150 % / 200 % thì thanh đổi bố cục sớm hơn theo chữ. Thanh dưới 48rem (cỡ chữ to,
          hay cửa sổ hẹp): hai hàng - tên + cụm nút (cụm nút được xuống dòng) ở trên, nút phát + thanh tua cả hàng dưới - không nút nào chồng nút nào (soát a67:
          150 % chồng 9 cặp, 200 % chồng 12 cặp). Cao theo nội dung, tối thiểu 76 px như cũ. */}
      <div className="grid min-h-[4.75rem] grid-cols-[minmax(10rem,1fr)_minmax(14rem,min(36%,480px))_auto] items-center gap-4 px-4 @max-[56.25rem]:grid-cols-[minmax(8rem,1fr)_14rem_auto] @max-[48rem]:grid-cols-[minmax(min(12rem,45%),1fr)_auto] @max-[48rem]:gap-y-1 @max-[48rem]:py-2">
        {/* Nút mở Đang nghe phủ cả vùng (nút không chứa được nút); tên sách là nút riêng nằm trên nó, tới trang sách. */}
        <div className="relative flex min-w-0 items-center gap-3 rounded-control p-1 text-left hover:bg-hover">
          <button
            type="button"
            onClick={() => setExpanded(true)}
            className="absolute inset-0 rounded-control"
            aria-label={S.s_mo_man_hinh_dang_nghe_2426b4ad}
            title={`${track.chapterTitle} · ${track.bookTitle}`}
          />
          <div className="pointer-events-none flex min-w-0 items-center gap-3">
            <BookCover title={track.bookTitle} image={track.bookCover} size="sm" label={false} morph="cover" className="size-12" />
            <div className="min-w-0 flex-1">
              <MotionRegion motionKey={[track.bookId, track.chapterId, track.chapterTitle]} data-np="chapter" className="text-sm font-medium"><MarqueeLine>{track.chapterTitle}</MarqueeLine></MotionRegion>
              <div data-np="book" className="text-xs text-fg-2">
                <TrackSubtitle look="bar" />
              </div>
            </div>
          </div>
        </div>
        <div className="flex w-full flex-col items-center gap-1 @max-[48rem]:col-span-2 @max-[48rem]:row-start-2">
          <div className="flex items-center gap-2">{extra}<Transport chapters={false} /></div>
          <SeekBar />
        </div>
        {/* Tối đa 6 điều khiển (docs/DESIGN.md mục 6): lùi · phát · tới ở giữa; tốc độ · âm lượng · "…" bên phải - còn lại vào "…". */}
        <div className="flex min-w-0 items-center justify-end gap-1 whitespace-nowrap @max-[48rem]:col-start-2 @max-[48rem]:row-start-1">
          <SpeedMenu />
          <VolumeControl />
          <MoreMenu scope="bar">
            <AudioFxMenu/>
            <SleepMenu look="row" />
            <MenuRow icon={SkipBack} aria-keyshortcuts="Shift+ArrowLeft" onClick={previous}>{S.s_chuong_truoc_4750f9e9}</MenuRow>
            <MenuRow icon={SkipForward} aria-keyshortcuts="Shift+ArrowRight" onClick={next}>{S.s_chuong_sau_17d1bd20}</MenuRow>
            <VoiceMenu look="row" />
            <MenuRow icon={Maximize2} onClick={() => setExpanded(true)}>{S.s_mo_man_hinh_dang_nghe_2426b4ad}</MenuRow>
            <MenuRow icon={X} onClick={close}>{S.s_dong_trinh_phat_8a833838}</MenuRow>
            <MenuSlot label={S.s_phat_tren_681e16e1}>{extra}</MenuSlot>
          </MoreMenu>
        </div>
      </div>
    </section>
  );
  };
  return <MotionPresence open={Boolean(track)} className="shrink-0">{content()}</MotionPresence>;
}

// ---- Bảng bên của màn hình đang nghe ---------------------------------------------------------------------

/** Tab S.s_doc_theo_df342819 của trình phát: cùng văn bản với màn đọc (ReadAlongText) - câu và chữ đang đọc sáng lên, bấm một chữ là nghe từ chữ ấy, tự cuộn
 *  theo giọng; thêm nhãn người nói và câu đã nghe nhạt đi. Cùng thanh việc với màn đọc (SentenceMenu): bấm câu thì câu được chọn, giữ / bấm chuột
 *  phải một chữ thì sửa chữ ấy - sửa câu đang phát không phải rời màn này (soát a70). */
function ReadAlong({ edit }: { edit?: SentenceEditing }) {
  const { track, playing, queue, rate } = usePlayer();
  const source = useSource();
  const client = useQueryClient();
  const current = queue.find((chapter) => chapter.id === track?.chapterId);
  const { data: book } = useListenBook(track?.bookId);
  const { data: script, isLoading, error } = useChapterScript(track?.bookId, current);
  const container = useRef<HTMLDivElement | null>(null);
  const active = usePlayingSentence(script, true);
  const follow = useFollowVoice(container, active, { resetKey: `${track?.bookId}:${track?.chapterId}`, smooth: playing });
  const { canListen, listenFrom } = useListenFrom(track?.bookId ?? "", book, current, script);
  const listen = (index: number, word = -1) => {
    if (listenFrom(index, word)) follow.follow();
  };
  const menu = useSentenceMenu({ ...edit, bookId: track?.bookId ?? "", book, chapter: current, script, canListen, onListen: (index) => {
    listen(index);
    menu.select(null);
  } });
  const nearEnd = useClock((time, duration) => duration > 0 && duration - time < 30);

  // Sắp hết chương: nạp sẵn văn bản chương kế để sang chương không bị chớp S.s_copy_6235f0aa09fa.
  useEffect(() => {
    if (!nearEnd || !track) return;
    const index = queue.findIndex((chapter) => chapter.id === track.chapterId);
    const upcoming = queue.slice(index + 1).find(canPlay);
    if (upcoming) void client.prefetchQuery(chapterScriptQuery(source, track.bookId, upcoming));
  }, [client, nearEnd, queue, source, track]);

  if (isLoading) return <MotionRegion as="div" className="animate-[fade-in_0.2s_0.3s_both] p-10 text-fg-2">{S.s_dang_tai_chu_d97dd379}</MotionRegion>;
  // Cùng lời với điện thoại native (RepoNowPlayingModel): không tải được chữ khác với chương không có chữ.
  if (!script) {
    return <MotionRegion as="p" className="p-10 text-center text-sm text-fg-2">{error ? S.s_chua_tai_duoc_chu_ban_thu_lai_02f8a145 : S.s_chuong_chua_co_chu_ban_thu_lai_sau_c5852a5c}</MotionRegion>;
  }
  return (
    <MotionRegion as="div" className="relative flex h-full flex-col">
      <div ref={container} onScroll={follow.onScroll} {...follow.input} className="reading-surface min-h-0 flex-1 overflow-y-auto px-[20px] pb-2 pt-8 sm:px-[32px]">
        <div className="measure mx-auto text-reading leading-[1.7]">
          {/* Chương giọng máy đọc chưa có mốc chỉ trong lúc chờ đoạn đầu - không phải S.s_copy_815d3b923a95. */}
          {!script.timed && current?.state !== "text" && (
            <p className="mb-5 py-3 text-sm text-fg-2">{S.s_chuong_nay_chua_co_audio_hoan_chinh_dang_h_15f33c5e}</p>
          )}
          <AvatarBook.Provider value={track?.bookId ?? ""}><ReadAlongText
            script={script}
            rate={rate}
            playingIndex={active}
            onTap={(index, word) => {
              if (canListen) listen(index, word);
              // Sửa được thì câu vừa bấm còn được chọn (thanh việc), như ở màn đọc; không nghe được thì bấm là chọn / bỏ chọn.
              if (canListen ? menu.editable : true) menu.select(!canListen && menu.selected === index ? null : index, word);
            }}
            onWordMenu={menu.wordMenu}
            focusIndex={Math.max(0, active)}
            selected={menu.selected}
            after={menu.waitingMark}
            speakers
            dimHeard
            headingClassName="pb-2 text-2xl font-bold leading-snug tracking-tight"
            className="space-y-5"
          /></AvatarBook.Provider>
        </div>
      </div>
      {/* Thanh việc của câu / nút S.s_toi_cau_dang_nghe_4526cf38 hiện / ẩn dần (MotionPresence). Vùng con có khoá cố định: chúng không làm vùng của cả bài
          thấy S.s_copy_6f47156dbf52 mà mờ chéo cả văn bản mỗi lần chọn câu hay cuộn khỏi câu đang nghe (W2). */}
      {/* Mép trên mờ dần (cao bằng lề py-8): chữ cuộn lên không bị cắt ngang để lại chân chữ dưới thanh tab. */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 h-8 bg-gradient-to-b from-[var(--read-bg)] from-40% to-transparent" />
      {/* Mép dưới mờ dần cùng cỡ (lề py-8 phía dưới chữ cuối nên hết chương thì không thấy): chữ không bị cắt ngang sát đáy khung. */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 h-6 bg-gradient-to-t from-[var(--read-bg)] from-40% to-transparent" />
      <MotionRegion motionKey="floating" data-reading-dock className="pointer-events-none absolute inset-x-0 bottom-2 z-10 flex flex-col items-center justify-center">
        <MotionPresence open={Boolean(menu.bar)} className="pointer-events-auto w-full px-3">{menu.bar}</MotionPresence>
        <MotionPresence open={!menu.bar && follow.showJump}><JumpToPlaying onClick={follow.jump} /></MotionPresence>
      </MotionRegion>
      {menu.dialogs}
    </MotionRegion>
  );
}


export function ChapterPanel() {
  const { track, queue, jumpTo, playing } = usePlayer();
  const { data: book } = useListenBook(track?.bookId);
  const container = useRef<HTMLDivElement | null>(null);
  const scrollFade = useFadeScroller<HTMLDivElement>(container);
  useEffect(() => {
    const scroller = container.current;
    const current = scroller?.querySelector<HTMLElement>("[data-current=true]");
    if (scroller && current) reveal(scroller, current);
  }, []);
  // Hàng nhận một hàm cố định (gọi tới jumpTo mới nhất): hàng nhớ không vẽ lại chỉ vì hàm mới.
  const jump = useStable(jumpTo);
  // Chương mới thu xong / gỡ khỏi hàng nghe: hàng mở ra hay khép lại tại chỗ (useListPresence), không nhảy cả danh sách.
  const rows = useListPresence(queue, (chapter) => String(chapter.id));
  return (
    <div data-list-edges="player-chapters" ref={scrollFade.ref} style={scrollFade.style} className="h-full overflow-y-auto px-3 py-4 sm:px-6">
      <Windowed items={rows} estimate={60} keep={rows.findIndex((row) => row.item.id === track?.chapterId)} row={({ key, item: chapter, state, ref }) => {
        const current = chapter.id === track?.chapterId;
        return (
          <div key={key} ref={ref} className="motion-row" data-state={state} inert={state === "exit"}>
            <PanelChapterRow chapter={chapter} current={current} playing={current && playing} done={Boolean(book?.state.chapters[String(chapter.id)]?.done)}
              producing={Boolean(book?.producing)} onJump={jump} />
          </div>
        );
      }} />
    </div>
  );
}

/** Một hàng của bảng Chương. Nhớ (memo): phát / dừng, sang chương, cuốn được hỏi lại chỉ vẽ lại hàng có giá trị đổi - không cả danh sách
 *  (docs/PERF_WEB.md). */
const PanelChapterRow = memo(function PanelChapterRow({ chapter, current, playing, done, producing, onJump }: {
  chapter: ListenChapter; current: boolean; playing: boolean; done: boolean; producing: boolean; onJump: (chapterId: number) => void;
}) {
  return (
    <button
      type="button"
      data-current={current}
      disabled={!canPlay(chapter)}
      aria-current={current ? "true" : undefined}
      onClick={() => onJump(chapter.id)}
      // Hàng đang phát: chữ màu nhấn, không tô nền cả hàng (docs/DESIGN.md mục 6).
      className={cn(
        "flex w-full items-center gap-3 rounded-control px-3 py-3 text-left transition-colors duration-motion-fast",
        canPlay(chapter) && "hover:bg-hover",
      )}
    >
      {/* Cột dấu kéo ra 3,5 px: mực ✓ (3/24 trong ô 14 px, giữa cột 17,5 px) đứng đúng mép chữ của bảng. */}
      <MotionRegion as="span" className="-ml-[4px] inline-grid h-4 w-5 shrink-0 place-items-center">
        {playing ? (
          <Vu className="h-3 text-accent" />
        ) : done ? (
          <Check className="size-4 text-success" aria-label={S.s_da_nghe_1e0f8d88} />
        ) : <Play className="size-4 text-fg-3" aria-hidden />}
      </MotionRegion>
      <span className="min-w-0 flex-1">
        <span className={cn("block break-words text-sm font-medium transition-colors duration-motion-fast", current && "text-accent-text", !canPlay(chapter) && "text-fg-2")}>
          {chapter.subtitle || chapter.title}
        </span>
        {/* Dòng phụ đổi khi chương thu xong (S.s_copy_7e63dd84fb6c -> độ dài) hay đổi giọng: mờ chéo, không thay chữ cứng. */}
        {/* Dòng phụ mang tên chương khi chương có phụ đề (chapterSubline): chữ sách, xuống dòng chứ không cắt (leftfix). */}
        <MotionRegion as="span" className="block break-words text-xs text-fg-2">
          {chapterSubline(chapter, producing)}
        </MotionRegion>
      </span>
    </button>
  );
});

type Panel = "text" | "chapters";
/** `ink`: mực icon bắt đầu bao nhiêu phần 24 trong ô icon - tab kéo icon ra chừng ấy để mực đứng đúng mép chữ của bảng bên dưới. */
const PANELS: { value: Panel; label: string; icon: typeof Text; ink: number }[] = [
  { value: "text", label: S.s_doc_theo_df342819, icon: Text, ink: 2 },
  { value: "chapters", label: S.s_chuong_2d157977, icon: ListOrdered, ink: 3 },
];
const PANEL_KEY = "abook-now-playing-panel";

function initialPanel(): Panel {
  try {
    const stored = localStorage.getItem(PANEL_KEY);
    if (stored === "text" || stored === "chapters") return stored;
  } catch {
    /* không có bộ nhớ trình duyệt */
  }
  return "text";
}

/** Tiến độ cả cuốn (phần đã có audio): S.s_copy_c21ecde32b7f. */
function BookProgressLine({ className }: { className?: string }) {
  const { queue, track, rate, atEnd } = usePlayer();
  const tens = useClock((time) => Math.floor(time / 10));
  const { before, total, inside } = useMemo(() => bookHeardBase(queue, track?.chapterId), [queue, track?.chapterId]);
  const shown = Boolean(track) && total > 0;
  const heard = Math.min(total, before + (inside ? tens * 10 : 0));
  // Sách chưa thu xong: S.s_copy_3f03b566d1f4 đọc như sắp hết truyện (soát UX 29-09) - đó là phần đã có.
  const whole = queue.every((chapter) => chapter.available);
  const finished = atEnd === "finished";
  const text = shown ? bookProgressText({ whole, heard, total, rate, speed: speedLabel(rate), finished }) : "";
  // Clock and unit changes stay in place; visibility, scope, completion and user speed changes retain motion.
  return (
    <MotionRegion as="p" motionKey={[rate, shown, whole, finished]} className={cn("text-xs text-fg-2", className)}>
      <TickingValue>{text}</TickingValue>
    </MotionRegion>
  );
}

/** S.s_copy_39388d5bbda7, S.s_copy_e978c94ddc2d - hay cả tên khi cuốn kế không đánh số. */
function nextLabel(title: string): string {
  const { volume, unit } = seriesOf(title);
  return volume === null ? title : `${unit.charAt(0).toUpperCase()}${unit.slice(1)} ${volume}`;
}

/** Các phần của CÙNG một cuốn (S.s_lam_tiep_cuon_nay_18bbf3cc: S.s_ten_c8b17259, S.s_copy_027c931582e1...) nối liền như một cuốn - hết phần này tự nghe
 *  phần sau, từ chỗ nghe tiếp của nó. Tập khác của một bộ (S.s_copy_39388d5bbda7) thì chỉ mời (CaughtUpNotice): sang tập mới là việc người
 *  nghe chọn. Hẹn giờ S.s_het_chuong_13b507b4 dừng trước khi tới đây (atEnd không thành "finished"). Gọi ở PlayerBar - có mặt ở mọi
 *  màn của máy tính lẫn điện thoại. */
function useContinueIntoNextPart() {
  const { atEnd, track, rate, setContinues } = usePlayer();
  const next = useNextVolume(track?.bookId, track?.bookTitle);
  const playBook = usePlayListenBook();
  const continued = useRef("");
  // Báo trước cho trình phát: hết cuốn này không phải hết sách - nó khỏi nói S.s_copy_c5d9c65b4e91 (soát a26 L1).
  const continues = continuingPart(next) && track ? track.bookId : null;
  useEffect(() => setContinues(continues), [continues, setContinues]);
  useEffect(() => {
    const part = partToContinue(atEnd, next);
    if (!part || !track) return;
    if (continued.current === track.bookId) return;
    continued.current = track.bookId;
    // Phần sau chưa đặt tốc độ riêng thì nghe tiếp đúng tốc độ phần trước (soát a26 L3).
    toast(S.s_nghe_tiep_0_248b1487(nextLabel(part.title)));
    void playBook(part, undefined, undefined, { rate });
  }, [atEnd, track, next, playBook, rate]);
}

/** Cuối màn S.s_da_nghe_het_sach_2fefde33: mời nghe cuốn khác (tối đa 3, mỗi cuốn một nút nghe tiếp từ chỗ đã dừng) và đường về thư viện.
 *  `skipId`: tập kế đã có nút S.s_nghe_tiep_403b90a5 riêng ngay trên - không mời lần nữa. */
function AfterTheEnd({ skipId }: { skipId?: string }) {
  const { track } = usePlayer();
  const { data: books } = useListenLibrary(false);
  const speaks = (useReadAloudVoices().data?.length ?? 0) > 0;
  const playBook = usePlayListenBook();
  const navigate = useNavigate();
  const { setExpanded } = useNowPlaying();
  const others = useMemo(
    () => otherBooksToHear((books ?? []).filter((book) => book.id !== skipId), track?.bookId, speaks),
    [books, track?.bookId, speaks, skipId],
  );
  return (
    <div className="mt-3 border-t border-accent/20 pt-3 text-left">
      {/* Thư viện về muộn (truy vấn của riêng khối này - vùng cha không thấy): cụm S.s_nghe_cuon_khac_cc5cf8a7 mở ra, không bật cứng. */}
      <MotionPresence open={others.length > 0}>
          <div className="px-1 pb-1 text-xs font-medium text-fg-2">{S.s_nghe_cuon_khac_cc5cf8a7}</div>
          <ul className="space-y-1">
            {others.map((book) => (
              <li key={book.id}>
                <button
                  type="button"
                  onClick={() => playBook(book)}
                  aria-label={S.s_nghe_0_42d1e966(book.title)}
                  className="flex min-h-[48px] w-full items-center gap-3 rounded-control px-1 py-1 text-left hover:bg-hover"
                >
                  <BookCover title={book.title} part={book.series?.part} size="xs" image={book.cover} className="size-10" />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words text-sm font-medium text-fg">{book.title}</span>
                    <span className="block truncate text-xs text-fg-2">{otherBookLine(book)}</span>
                  </span>
                  <Play className="size-4 shrink-0 text-accent-text" fill="currentColor" strokeWidth={0} />
                </button>
              </li>
            ))}
          </ul>
      </MotionPresence>
      <button
        type="button"
        onClick={() => {
          setExpanded(false);
          navigate("/");
        }}
        className="mt-1 min-h-[48px] w-full text-center font-medium text-accent-text underline underline-offset-2"
      >{S.s_ve_thu_vien_7bb3f8c2}</button>
    </div>
  );
}

function CaughtUpNotice() {
  const { atEnd, track, restart } = usePlayer();
  const next = useNextVolume(track?.bookId, track?.bookTitle);
  const playBook = usePlayListenBook();
  const content = () => {
  if (atEnd === "finished" && next) {
    return (
      <div data-toast-avoid className="motion-appear mt-3 rounded-cover px-3 py-3 text-center text-sm">
        <div className="text-fg">{S.s_da_nghe_het_cuon_nay_05edcdd9}</div>
        <button type="button" onClick={() => playBook(next)} className="mt-2 font-medium text-accent-text underline underline-offset-2">{S.s_nghe_tiep_062d402e}{nextLabel(next.title)}
        </button>
        <AfterTheEnd skipId={next.id} />
      </div>
    );
  }
  if (atEnd === "finished") {
    return (
      <div data-toast-avoid className="motion-appear mt-3 rounded-cover px-3 py-3 text-center text-sm">
        <div className="text-fg">{S.s_da_nghe_het_sach_4a2d3bf1}</div>
        <button type="button" onClick={restart} className="mt-2 min-h-[48px] font-medium text-accent-text underline underline-offset-2">{S.s_nghe_lai_tu_dau_e251d632}</button>
        <AfterTheEnd />
      </div>
    );
  }
  if (atEnd !== "caughtUp") return null;
  return (
    <p className="mt-3 py-2 text-center text-sm text-fg-2">{S.s_da_nghe_het_phan_da_co_a328f168}{caughtUpDetail()}
    </p>
  );
  };
  // Vùng bên trong: đổi chữ / nút lúc khối vẫn mở (caughtUp -> finished, useNextVolume về muộn) mờ qua tại chỗ như FadingNotice.
  return <MotionPresence open={atEnd === "finished" || atEnd === "caughtUp"}><MotionRegion>{content()}</MotionRegion></MotionPresence>;
}

// ---- Màn hình đang nghe ------------------------------------------------------------------------------------

/** `actions`: nút riêng của từng nền ở hàng nút dưới thanh tua (điện thoại: S.s_copy_b8156bf6401a). */
/** `edit`: sửa được gì ở tab S.s_doc_theo_df342819 (như màn đọc của cùng thiết bị - SentenceMenu.SentenceEditing). */
/** Bìa to của màn S.s_dang_nghe_9310d8cf là nút phát / dừng. Component riêng: nhãn đổi theo mỗi lần phát / dừng không làm cả màn (một MotionRegion)
 *  thấy S.s_copy_6f47156dbf52 và mờ chéo theo (W1). */
function CoverToggle({ title, image }: { title: string; image: ComponentProps<typeof BookCover>["image"] }) {
  const { playing, buffering, toggle } = usePlayer();
  const speaking = useSpeaking();
  return (
    <button
      type="button"
      onClick={withFeedback("playPause", toggle)}
      aria-label={S.s_0_cham_bia_0f645d0d(toggleLabel(playing, buffering, speaking))}
      className="size-[min(480px,100cqw,100cqh)] shrink-0 rounded-cover transition-transform press"
    >
      <BookCover title={title} image={image} size="xl" morph="cover" className="w-full rounded-cover shadow-float" />
    </button>
  );
}

/** Công tắc hai chế độ của màn S.s_dang_nghe_9310d8cf ở khổ điện thoại: "Nghe" / S.s_doc_theo_df342819. Đọc theo là một chế độ của chính màn này (thanh điều khiển và
 *  Back ở lại trong nó), nên công tắc nằm ở thanh trên của màn - như Android (PlayerModeSwitch) và Qt (PageSwitch). Hai ô bằng nhau, viên chỉ
 *  báo trượt từ ô này sang ô kia. */
function PlayerModeSwitch({ reading, onSelect }: { reading: boolean; onSelect: (reading: boolean) => void }) {
  return (
    <div role="tablist" aria-label={S.s_dang_nghe_9310d8cf} data-player-mode className="relative inline-grid h-9 grid-cols-2 rounded-full bg-sunken p-[4px]">
      <span aria-hidden className="absolute inset-y-[3px] left-[3px] w-[calc((100%-6px)/2)] rounded-full bg-panel shadow-sm transition-transform duration-motion-medium"
        style={{ transform: reading ? "translateX(100%)" : "translateX(0)" }} />
      {([[S.s_nghe_a43aafef, false], [S.s_doc_theo_df342819, true]] as const).map(([label, value]) => (
        <button
          key={label}
          type="button"
          role="tab"
          data-mode={value ? "read" : "listen"}
          aria-selected={reading === value}
          onClick={() => onSelect(value)}
          {...keepFocus}
          className={cn("touch-hit relative px-4 text-sm font-medium transition-colors duration-motion-medium", reading === value ? "text-fg" : "text-fg-3")}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

/** Cột trái của màn S.s_dang_nghe_9310d8cf (bìa, tên chương, thanh tua, nút). Tách + memo để mở / đóng màn (đổi `expanded`) không dựng lại cả cột ở khung chạm:
 *  chỉ trạng thái trình phát (usePlayer) và bảng đang chọn mới làm nó vẽ lại. `selected`: bảng đang hiện (null = đang hiện bìa). */
const NowPlayingColumn = memo(function NowPlayingColumn({
  player,
  mobile,
  plain,
  actions,
  selected,
  onCollapse,
  onToggle,
  reading,
  onReading,
  edit,
}: {
  /** Giá trị trình phát do NowPlaying đọc: đổi khi trạng thái phát đổi, KHÔNG đổi khi chỉ mở / đóng màn - nên memo giữ được. */
  player: PlayerValue;
  mobile: boolean;
  plain: boolean;
  actions?: ReactNode;
  selected: Panel | null;
  onCollapse: () => void;
  onToggle: (value: Panel) => void;
  /** Điện thoại: màn đang ở chế độ S.s_doc_theo_df342819 (chữ thay bìa; thanh điều khiển đứng nguyên chỗ). */
  reading: boolean;
  onReading: (reading: boolean) => void;
  edit?: SentenceEditing;
}) {
  const scrollFade = useFadeScroller<HTMLElement>();
  const navigate = useNavigate();
  const location = useLocation();
  const { track, sleep, fading, canGoBack, goBack } = player;
  if (!track) return null;
  // Trang sách của cuốn đang nghe: thu màn Đang nghe; đang ở đúng trang ấy thì không mở chồng thêm một lần.
  const bookPage = `/book/${encodeURIComponent(track.bookId)}`;
  const notes = (
    <>
      {/* Đang nhỏ dần thì S.s_copy_920dc24f8105 đã nói thay - hai dòng cùng lúc ở chương rất ngắn đọc như mâu thuẫn. */}
      <MotionPresence open={sleep.kind === "chapter" && !fading}><p className="py-2 text-center text-xs text-fg-2">{S.s_se_dung_khi_het_chuong_nay_9c1f8c30}</p></MotionPresence>
      <FadingNotice />
      <PlayerAlert overlay />
      <CaughtUpNotice />
    </>
  );
  return (
    // Chỉ cột điện thoại cuộn (máy tính: cột cố định có viền phải - mặt nạ sẽ xoá cả viền).
    <aside data-player-column ref={mobile ? scrollFade.ref : undefined} style={mobile ? scrollFade.style : undefined}
      className={cn(
        "flex shrink-0 flex-col",
        plain && "motion-reveal",
        // Điện thoại xoay ngang chỉ cao ~360px: cả cột không vừa - cho cả cột cuộn dọc (soát UX a9). Màn dọc đủ chỗ nên không có gì để cuộn.
        // Cửa sổ vừa (~900px): cột trái co về 320px dưới lg (soát UX 29-09).
        mobile ? "player-controls-scroll min-h-0 flex-1 overflow-y-auto overscroll-contain px-[20px] pb-6 pt-2" : "min-h-0 w-[320px] overflow-y-auto overscroll-contain border-r border-line px-6 pb-8 pt-5 lg:w-[400px] lg:px-8",
      )}
    >
      {/* Thanh đầu: thu nhỏ · ĐANG NGHE · "…" - không gì khác. Mực hai đầu đứng đúng mép cột (bìa, thanh tua): mực ⌄ bắt đầu 5/24 trong ô
          icon (glyph), mực "…" dừng 3/24 trước mép phải - mỗi đầu lùi ít hơn chừng ấy. */}
      <div data-toast-avoid className="slot-row [--g:clamp(1.125rem,0.75rlh,1.96875rem)] [--slot-end:calc(var(--g)*18/24)] [--slot-start:calc(var(--g)*14/24)]">
        <IconButton label={withShortcut(S.s_thu_nho_d7896922, S.s_esc_52f878ed)} icon={ChevronDown} className="touch-box" onClick={onCollapse} />
        {mobile ? <PlayerModeSwitch reading={reading} onSelect={onReading} /> : <span className="label-section text-fg-2">{S.s_dang_nghe_9310d8cf}</span>}
        <div>
          <MoreMenu scope="screen">
            <AudioFxMenu/>
            <BookProgressLine className="mb-1 border-b border-line px-2 pb-2 pt-1" />
            <VoiceMenu scope="screen" look="row" />
            <MenuRow icon={BookOpen} onClick={() => { onCollapse(); if (location.pathname !== bookPage) navigate(bookPage); }}>{S.s_trang_sach_2b6c8e51}</MenuRow>
            {<Presence>{canGoBack && <MenuRow icon={Undo2} onClick={goBack}>{S.s_ve_cho_vua_nghe_8da3c710}</MenuRow>}</Presence>}
            {/* Máy có bàn phím: gợi ý phím tắt (cùng hộp với phím ?). Màn cảm ứng không có phím để gõ. */}
            {<Presence>{!COARSE && <MenuRow icon={Keyboard} aria-keyshortcuts="?" onClick={openShortcuts}>{S.s_phim_tat_7baaed2f}</MenuRow>}</Presence>}
            <MenuSlot label={S.s_goi_y_doc_346ac8be} icon={Lightbulb}><SuggestionsButton bookId={track.bookId} className="max-sm:size-[48px]" /></MenuSlot>
            <MenuSlot label={S.s_phat_tren_681e16e1}>{actions}</MenuSlot>
          </MoreMenu>
        </div>
      </div>
      {/* Giữa thanh đầu và thanh tua: chế độ Nghe = bìa to + tên; chế độ Đọc theo (điện thoại) = bìa thu về ô 48 px cạnh tên, chữ mở ra bên dưới.
          Cùng một vùng co giãn trong cả hai chế độ nên thanh tua và hàng nút đứng đúng một chỗ (Android: readingModeKeepsTransportAtExactlyTheSameCoordinates). */}
      {/* min-h-min: bìa co (tới 4rem) nhưng khối không co dưới tên + dòng sách - chữ lớn (2x, 412 px / ngang 892) tên gãy 3 dòng thì
          tràn xuống đè thanh tua; cột vốn cuộn được nên đẩy thanh tua xuống. */}
      <div data-np-stage data-reading={reading || undefined} className={cn("flex min-h-min min-w-0 flex-1 flex-col", reading && "min-h-[16rem]")}>
        <div className={cn("flex min-w-0", reading ? "mt-4 shrink-0 items-start gap-3" : "min-h-0 flex-1 flex-col")}>
          {/* Bìa vuông, to nhất 480px (điện thoại: cả bề ngang) nhưng co theo chỗ còn lại của khung (cả chiều cao): cqw/cqh là cỡ của chính khung này (container-type:size) -
              nút bìa không co theo chiều cao thì đè lên S.s_dang_nghe_8bb22da4 khi cửa sổ thấp (soát UX 05-10). */}
          {reading ? (
            <button type="button" aria-label={S.s_ve_che_do_nghe_a0052a89} onClick={() => onReading(false)} {...keepFocus} className="touch-hit motion-reveal size-12 shrink-0 rounded-control transition-transform press">
              <BookCover title={track.bookTitle} image={track.bookCover} size="xs" morph="cover" className="size-12 rounded-control" />
            </button>
          ) : (
            <div key="cover" data-motion-content className="motion-reveal relative mt-4 flex min-h-16 min-w-0 flex-1 items-center justify-center [container-type:size]">
              {/* Chạm bìa để phát/dừng (SABP): mục tiêu lớn nhất màn hình, dễ trúng khi đang nằm và mắt nhắm mắt mở. */}
              <CoverToggle title={track.bookTitle} image={track.bookCover} />
              {/* Lời nhắn (hẹn giờ, sắp tắt, lỗi phát, đã nghe hết) NỔI trên phần dưới bìa, ngay trên tên: không chiếm chỗ trong cột nên bìa, tên, thanh tua
                  và nút phát không bao giờ dời khi lời nhắn hiện / ẩn (máy dò R7; cùng chỗ với điện thoại NowPlayingScreen). Không có lời nhắn thì khối biến mất. */}
              <div data-np-notes className="absolute inset-x-0 bottom-0 z-[1] rounded-cover bg-panel px-3 empty:hidden">{notes}</div>
            </div>
          )}
          <div className={cn("min-w-0", reading ? "flex-1" : "mt-6 w-full")}>
            {/* Ô tên chương cao tối thiểu hai dòng (DESIGN 5.5): tên một hay hai dòng thì bìa (flex-1 phía trên) và nút phát không dời; dài hơn thì ô cao thêm. */}
            <h2 data-np="chapter" className={cn("break-words font-bold leading-snug", reading ? "text-base" : "min-h-[2lh] text-xl")}>
              <MotionRegion as="span" motionKey={[track.bookId, track.chapterId, track.chapterTitle]} className="block">{track.chapterTitle}</MotionRegion>
            </h2>
            <div data-np="book" data-toast-avoid className={cn("mt-1 break-words text-fg-2", reading ? "text-xs" : "text-sm")}>
              <TrackSubtitle look={reading ? "reading" : "screen"} />
            </div>
            {<Presence>{!reading && <MusicCreditLine />}</Presence>}
          </div>
        </div>
        {/* Chữ đọc theo: chỉ có ở điện thoại (máy tính: bảng bên phải), mở ra bằng mờ dần dưới tên. */}
        {<Presence>{mobile && reading && (
          <div data-read-along className="motion-reveal mt-3 min-h-0 flex-1 overflow-hidden rounded-cover"><ReadAlong edit={edit} /></div>
        )}</Presence>}
      </div>
      {/* data-toast-avoid: thông báo đáy (điện thoại) nằm đúng chỗ các hàng nút này - không được che nút (DESIGN 6 Toast, gate 23 tap-audit Tốc độ). */}
      <div data-toast-avoid className="mt-5 w-full">
        <SeekBar large />
      </div>
      {/* Một hàng 5 nút: chương trước · lùi 15 · phát · tới 15 · chương sau. */}
      <div data-toast-avoid className="mt-3 flex justify-center">
        <Transport large />
      </div>
      {/* Một hàng nút phụ có nhãn (Tốc độ · Yêu thích · Hẹn giờ · Chương); mọi việc khác ở "…" trên thanh đầu. Tim nằm giữa hàng: không đè bìa, không đổi hai đầu mút. Hai đầu = bề rộng nhãn đầu mút (S.s_toc_do_16ee0914 41,8 px, S.s_chuong_2d157977 46,2 px,
          S.s_hen_gio_39d9ca26 44,6 px ở rlh 24 px) để chữ chạm đúng mép cột. Máy tính: S.s_chuong_2d157977 và S.s_doc_theo_df342819 đã là hai tab của bảng bên phải - không lặp ở cột này. */}
      <div role="group" aria-label={S.s_dieu_khien_phu_bf325663} data-player-secondary data-toast-avoid className={cn("slot-row mt-5 items-start [--slot-start:1.742rlh] [--slot:1.9rlh]", mobile ? "[--slot-end:1.925rlh]" : "[--slot-end:1.859rlh]")}>
        <SpeedMenu look="action" />
        <PlayerFavorite bookId={track.bookId} />
        <SleepMenu look="action" />
        {<Presence>{mobile && <ActionButton icon={ListOrdered} label={S.s_chuong_2d157977} aria-pressed={selected === "chapters"} active={selected === "chapters"} {...keepFocus} onClick={() => onToggle("chapters")} />}</Presence>}
      </div>
      {/* Chế độ Đọc theo: bìa đã thu về ô nhỏ, lời nhắn ở cuối cột (không nổi lên chữ đang đọc). */}
      {reading && notes}
    </aside>
  );
});

/** Tim của cuốn đang nghe: đọc trạng thái từ bộ đệm cuốn (không hỏi lại theo chu kỳ - trang sách / thư viện làm mới bộ đệm này). */
function PlayerFavorite({ bookId }: { bookId: string }) {
  const { data: book } = useListenBook(bookId, false);
  return <FavoriteButton bookId={bookId} on={Boolean(book?.state.favorite)} />;
}

let warmedUp = false;
/** Lần mở đầu tiên của màn Đang nghe trả giá S.s_copy_4affb6449897 (biên dịch JS của ~120 thành phần, bộ nhớ đệm chữ / bố cục): đo 150-180 ms ở 6x chậm, còn
 *  từ lần hai chỉ ~45 ms. Dựng thử ruột một lần lúc máy rảnh (ẩn hẳn: .now-playing[data-state="warm"]) rồi gỡ, để lần chạm đầu cũng nhẹ như các lần sau. */
function useWarmUp(wanted: boolean): boolean {
  const [warming, setWarming] = useState(false);
  useEffect(() => {
    if (!wanted || warmedUp) return;
    const idle = (window as { requestIdleCallback?: (run: () => void, options?: { timeout: number }) => number }).requestIdleCallback;
    const cancelIdle = (window as { cancelIdleCallback?: (id: number) => void }).cancelIdleCallback;
    const run = () => {
      warmedUp = true;
      setWarming(true);
    };
    const handle = idle ? idle.call(window, run, { timeout: 4000 }) : window.setTimeout(run, 1500);
    return () => (idle ? cancelIdle?.call(window, handle) : window.clearTimeout(handle));
  }, [wanted]);
  useEffect(() => {
    if (!warming) return;
    const timer = window.setTimeout(() => setWarming(false), 160);
    return () => window.clearTimeout(timer);
  }, [warming]);
  return warming;
}

/** Hàm có danh tính cố định nhưng luôn gọi bản mới nhất - để memo của cột không bị closure mới mỗi lần NowPlaying render phá. */
function useStable<A extends unknown[], R>(fn: (...args: A) => R): (...args: A) => R {
  const latest = useRef(fn);
  latest.current = fn;
  return useCallback((...args: A) => latest.current(...args), []);
}

export function NowPlaying({ mobile = false, stacked = mobile, actions, edit }: { mobile?: boolean; stacked?: boolean; actions?: ReactNode; edit?: SentenceEditing }) {
  const player = usePlayer();
  const { track } = player;
  const { expanded, setExpanded, plain } = useNowPlaying();
  const [panel, setPanelState] = useState<Panel>(initialPanel);
  const [showPanel, setShowPanelNow] = useState(!stacked);
  // The shell measures content after the sidebar before paint. A class change moves
  // the existing panel between the side column and the chapter sheet.
  useEffect(() => setShowPanelNow(!stacked), [stacked]);
  // Điện thoại: S.s_doc_theo_df342819 là một CHẾ ĐỘ của chính màn này (như Android NowPlayingWindow.reading, Qt NowPlaying.page), không phải màn riêng: thanh điều khiển
  // và Back ở lại trong cửa sổ. Bìa và tên morph tại stage. Máy tính: bảng S.s_doc_theo_df342819 bên phải (panel).
  const [reading, setReadingNow] = useState(false);
  const setReading = (value: boolean) => morphPlayerMode(section.current, () => setReadingNow(value));
  // Sheets and the panel's own MotionRegion own their motion; the window stays still.
  const setShowPanel = setShowPanelNow;
  const section = useRef<HTMLElement | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const readingNow = useRef(false);
  readingNow.current = reading;
  const open = expanded && Boolean(track);
  const morph = useRef<Morph | null>(null);
  const morphCompletion = useRef<Promise<void> | null>(null);
  const presence = usePresence(open, MORPH.close, morphCompletion);
  // Điện thoại (plain): mở = vỏ màn (nền + trượt/mờ chạy trên GPU) lên trước ở khung chạm, phần ruột (~120 thành phần, đo 100+ ms ở 6x chậm) dựng ở lượt render
  // hoãn ngay sau, chia nhỏ theo khung - màn đang trượt thì luồng chính không bị một khối dựng cả màn chặn. Đóng: ruột ở lại tới khi trượt xuống xong.
  const deferredOpen = useDeferredValue(open);
  const [filled, setFilled] = useState(false);
  const warming = useWarmUp(Boolean(plain && track));
  const fill = !plain || warming || (open ? deferredOpen : filled && presence.mounted);
  if (fill !== filled) setFilled(fill);
  // Mở: cả màn nở ra từ thanh phát nhỏ, bìa / tên chương / tên sách / nút phát bay từ thanh sang chỗ mới; đóng: thu về đúng thanh ấy
  // (nowPlayingMorph.ts). Đo trước khi trình duyệt vẽ khung đầu; không có thanh để nở từ đó thì hoạt ảnh CSS .now-playing lo.
  const shownOpen = useRef(false);
  useLayoutEffect(() => {
    const screen = section.current;
    if (!screen || open === shownOpen.current) return;
    shownOpen.current = open;
    morph.current?.cancel();
    screen.dataset.morph = ""; // tắt hoạt ảnh CSS dự phòng trước khi đo - nó dịch màn khỏi chỗ thật
    morph.current = morphNowPlaying(screen, open ? "open" : "close");
    morphCompletion.current = morph.current?.finished ?? null;
    if (!morph.current) delete screen.dataset.morph;
  }, [open]);
  // Ruột màn điện thoại dựng hoãn một nhịp: phần chung của nó vào bay cùng nhịp đang chạy.
  useLayoutEffect(() => {
    if (fill) morph.current?.parts();
  }, [fill]);
  useLayoutEffect(() => {
    if (presence.mounted) return;
    morph.current?.cancel();
    morph.current = null;
    morphCompletion.current = null;
    if (section.current) delete section.current.dataset.morph;
  }, [presence.mounted]);
  // Register the overlay on desktop too, above any open state layer in the underlying page.
  useBackLayer(open, () => setExpanded(false), section);
  // Back từ S.s_doc_theo_df342819 về "Nghe" trước khi thu nhỏ màn (lớp đăng ký sau nên đứng trên lớp đóng màn).
  useBackLayer(stacked && open && reading, () => setReading(false));
  // Màn đã thu xuống hẳn: lần mở sau bắt đầu ở "Nghe", như Android.
  useEffect(() => {
    if (!presence.mounted) setReadingNow(false);
  }, [presence.mounted]);

  const setPanel = (value: Panel) => {
    setPanelState(value);
    try {
      localStorage.setItem(PANEL_KEY, value);
    } catch {
      /* không lưu được thì thôi */
    }
  };

  // Tên cửa sổ / thẻ trình duyệt theo chương đang nghe (S.s_copy_12bc212690c3); đóng màn này thì trả lại tên của trang bên dưới.
  const titleChapter = track?.chapterTitle;
  const titleBook = track?.bookTitle;
  useEffect(() => {
    if (!open || !titleChapter) return;
    const before = document.title;
    document.title = [titleChapter, titleBook, APP_TITLE].filter(Boolean).join(" · ");
    return () => {
      document.title = before;
    };
  }, [open, titleChapter, titleBook]);

  // Mở: đưa focus vào nút Phát; đóng: trả focus về chỗ đã mở. Mở ra kèm một menu (nút S.s_chon_giong_khac_d31cfe89 ở thanh gọn mở luôn menu Giọng đọc):
  // focus đã vào menu ấy thì để yên - kéo focus đi là menu tự đóng (soát a66: phải bấm lần hai).
  useEffect(() => {
    if (!open) return;
    opener.current = document.activeElement as HTMLElement | null;
    const timer = window.setTimeout(() => {
      if (document.activeElement?.closest("[data-radix-popper-content-wrapper], [role='dialog']")) return;
      section.current?.querySelector<HTMLElement>("[data-player-toggle]")?.focus({ preventScroll: true });
    }, 30);
    return () => {
      window.clearTimeout(timer);
      opener.current?.focus?.({ preventScroll: true });
    };
  }, [open]);

  // Esc đóng màn này ở MỌI chỗ đang có tiêu điểm (soát UX 29-09: bấm vào chỗ trống, tiêu điểm về trang, Esc không ăn - mà
  // Cài đặt ghi S.s_copy_08209c062f9c). Một lần Esc đóng một lớp: menu, popover hay hộp thoại đang mở thì chỉ đóng nó.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (document.querySelector("[role='dialog'], [role='menu'], [role='listbox']")) return;
      event.preventDefault();
      if (stacked && readingNow.current) setReading(false);
      else setExpanded(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, setExpanded, stacked]);

  // Tab theo mẫu WAI-ARIA: Tab vào đúng MỘT tab (tab đang chọn), ←/→ (Home/End) đổi sang tab bên cạnh; mỗi tab trỏ tới tabpanel của nó.
  const selectPanel = (value: Panel) => {
    if (value === panel && showPanel) return;
    setPanel(value);
    setShowPanelNow(true);
  };
  const onTabKeys = (event: ReactKeyboardEvent<HTMLElement>) => {
    const index = PANELS.findIndex((item) => item.value === panel);
    const step = ({ ArrowRight: 1, ArrowLeft: -1 } as Record<string, number>)[event.key];
    const next = step ? (index + step + PANELS.length) % PANELS.length : event.key === "Home" ? 0 : event.key === "End" ? PANELS.length - 1 : -1;
    if (next < 0) return;
    event.preventDefault();
    selectPanel(PANELS[next].value);
    event.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')[next]?.focus();
  };
  const panelTabs = (
    <div role="tablist" aria-label={S.s_bang_8f805066} onKeyDown={onTabKeys} className="relative flex min-w-0 gap-4">
      <SlidingIndicator variant="line" />
      {PANELS.map((item) => {
        const selected = panel === item.value && showPanel;
        return (
          <button
            key={item.value}
            type="button"
            role="tab"
            id={`now-tab-${item.value}`}
            title={item.label}
            aria-selected={selected}
            aria-controls={selected ? `now-panel-${item.value}` : undefined}
            tabIndex={panel === item.value ? 0 : -1}
            onClick={() => {
              if (stacked && selected) setShowPanel(false);
              else selectPanel(item.value);
            }}
            className={cn(
              "touch-row relative inline-flex h-9 shrink-0 items-center gap-2 whitespace-nowrap px-3 text-sm font-medium transition-colors duration-motion-medium",
              selected ? "text-fg" : "text-fg-2 hover:text-fg",
            )}
          >
            <item.icon className="size-4" style={{ marginLeft: `${(-item.ink * 14) / 24}px` }} />
            {/* Cột phải hẹp (cửa sổ ~768 px: hai cột + thanh bên chỉ chừa ~210 px) thì chỉ còn biểu tượng, chữ giữ cho trình đọc màn hình. */}
            <span data-indicator-target className="@max-[20rem]:sr-only">{item.label}</span>
          </button>
        );
      })}
    </div>
  );

  const panelBody = (
    // Đổi bảng: bảng cũ trượt ra, bảng mới trượt vào từ phía tab vừa chọn (cùng nhịp với ô sáng của hàng tab).
    <MotionRegion motionKey={panel} slideIndex={PANELS.findIndex((item) => item.value === panel)} className="h-full">
      <div role="tabpanel" id={`now-panel-${panel}`} aria-labelledby={`now-tab-${panel}`} key={panel} data-motion-content className="h-full">
        {panel === "text" ? <ReadAlong edit={edit} /> : <ChapterPanel />}
      </div>
    </MotionRegion>
  );

  // Điện thoại: bảng Chương thay chỗ bìa; bấm lại nút ấy (hay Back) là về bìa.
  const togglePanel = (value: Panel) => {
    if (stacked && showPanel && panel === value) setShowPanel(false);
    else selectPanel(value);
  };
  const collapse = useStable(() => setExpanded(false));
  const toggleStable = useStable(togglePanel);
  const readingStable = useStable(setReading);

  if ((!open && !presence.mounted && !warming) || !track) return <MotionRegion />;
  // Mỗi cuốn một không khí: màu chủ đạo của bìa (máy chủ tính sẵn, đã lọc), không có thì màu của bìa vẽ từ tên - pha 6 % / 12 % vào nền
  // (styles.css .now-playing-tint, docs/DESIGN.md 5.1); đổi cuốn thì nền mờ chéo sang màu mới.
  const tint = { "--cover-tint": coverColor(track.bookCover?.color) || coverStyle(track.bookTitle).from } as CSSProperties;
  return (
    // Khoá riêng: màn là một cây MỚI, không phải bản cập nhật của vùng rỗng phía trên (cùng chỗ, cùng kiểu MotionRegion) - cập nhật thì vùng ấy
    // tự kéo cao từ 0 lên cả màn và hiện dần, đè lên cú nở từ thanh phát.
    <MotionRegion as="section"
      key="now-playing"
      elementRef={section}
      data-state={!open && !presence.mounted ? "warm" : presence.state}
      data-plain={plain ? "" : undefined}
      inert={!open}
      aria-hidden={!open || undefined}
      onAnimationEnd={presence.onAnimationEnd}
      // Ruột dựng sau vỏ (điện thoại) và cột có thể đổi theo trạng thái phát: S.s_copy_e17f4bb77700 của cả màn không được chụp mờ chéo - mỗi vùng con (tên chương,
      // tiến độ, lời báo...) có MotionRegion riêng. Chỉ đổi cuốn thì cả màn mờ chéo sang cuốn mới.
      motionKey={track.bookId}
      // Màn điện thoại thuộc viewport: gutter cuộn không được làm document rộng ra rồi khiến Radix bù scrollbar giả.
      className={cn("now-playing now-playing-tint inset-0 z-30 flex", SAFE_FRAME, SAFE_BOTTOM, mobile ? "fixed" : "absolute", stacked && "flex-col")}
      // Bảng trượt (tốc độ, hẹn giờ, thêm tuỳ chọn...) phủ LÊN màn này; màn bên dưới đứng yên, không co bìa để chừa chỗ (chủ sách 26-10).
      style={tint}
      // Mở ra thì đây là nội dung chính: <main> của trang nằm dưới đã khoá (inert) và ra khỏi cây trợ năng - phím S.s_copy_15c713b96535 của
      // trình đọc màn hình phải tới đây (soát a31 A3). role thay vì thẻ <main>{S.s_copy_a62aee8f61a8}<main>.
      role="main"
      aria-label={S.s_dang_nghe_9310d8cf}
    >
      {<Presence>{fill && <NowPlayingColumn player={player} mobile={stacked} plain={Boolean(plain)} actions={actions} selected={showPanel ? panel : null} onCollapse={collapse} onToggle={toggleStable} reading={reading} onReading={readingStable} edit={edit} />}</Presence>}
      {<Presence>{fill && stacked && <Sheet open={open && showPanel} onOpenChange={setShowPanel} title={S.s_chuong_2d157977} className={panel === "chapters" ? "chapter-sheet" : undefined}>
        <div className="h-[55dvh] min-h-0">{panelBody}</div>
      </Sheet>}</Presence>}
      <Reveal when={fill && !stacked}><div data-player-panel className="flex min-w-0 flex-1 flex-col">
          <div className="@container flex h-14 shrink-0 items-center overflow-hidden border-b border-line px-3 sm:px-6">{panelTabs}</div>
          <div className="min-h-0 flex-1">{panelBody}</div>
        </div></Reveal>
    </MotionRegion>
  );
}

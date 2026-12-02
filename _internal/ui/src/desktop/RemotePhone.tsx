import { S } from "../shared/strings.generated";
import { TickingValue } from "@/shared/TickingValue";
import { MotionRegion } from "@/shared/MotionRegion";
import { MotionPresence, Reveal } from "@/shared/MotionPresence";
import * as DropdownMenu from "@/shared/DropdownMenu";
import * as Slider from "@radix-ui/react-slider";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cast, Laptop, Loader2, MonitorSmartphone, MonitorSpeaker, Pause, Play, RefreshCw, Smartphone, Speaker, Tv, X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { toast, toastOffset } from "@/shared/toast";
import { noteCastHasNoMusic } from "@/listen/castMusic";
import { useClockReader } from "@/listen/clock";
import { usePlayer } from "@/listen/player";
import { Back15, Forward15, RemoteSleepMenu } from "@/listen/PlayerViews";
import { besideParentMenu, SlotFace, useMenuSlot, type BesideParent } from "@/listen/menuSlot";
import { remoteSleepAfter, remoteSleepCommand, remoteSleepMode, type RemoteSleep, type RemoteSleepCommand } from "@/listen/sleep";
import { useListenBook, useSource } from "@/listen/source";
import { BookCover } from "@/shared/BookCover";
import { cn } from "@/shared/cn";
import type { CoverImage } from "@/shared/cover";
import { formatClock } from "@/shared/format";
import { ShortName } from "@/shared/ShortName";
import { DotJoin } from "@/shared/DotJoin";
import { FIRST_LINE_ICON, FIRST_LINE_ROW, FIRST_LINE_TEXT, OneLineFit } from "@/shared/OneLineFit";
import { announce, Dialog, IconButton, Tooltip } from "@/shared/ui";
import { api } from "@/studio/api";

// Điều khiển điện thoại đang phát từ máy tính (PLAYER_RESEARCH #12, kiểu Spotify Connect trong mạng nhà).
// Hợp đồng với server: webui/server.py (remote_view, remote_send) và webui/sync.py (Remote). Điện thoại báo trạng thái
// mỗi khi đổi và ít nhất 25 giây một lần; giữa hai lần báo, vị trí được nội suy theo đồng hồ và tốc độ phát.
// Loa / TV trong mạng nhà (DLNA, webui/cast.py - 01-10) là "máy" cùng danh sách: máy tính này phục vụ audio và hỏi
// thiết bị mỗi giây, nên chúng đi cùng thanh "Đang phát trên…" và nút "Phát trên…".

export interface RemotePhone {
  device: string;
  name: string;
  /** Máy gì - chỉ để chọn biểu tượng. */
  kind: "phone" | "computer" | "speaker" | "tv" | "media";
  /** Điện thoại báo lên máy tính này, máy đã ghép ở "Máy tính khác" (máy tính / điện thoại chia sẻ thư viện), hay loa /
   *  TV trong mạng nhà (phát mọi cuốn của máy này). */
  via: "remote" | "peer" | "cast";
  /** Loa / TV (`via` cast): "dlna" (UPnP) hay "gcast" (Chromecast, Google TV, loa Nest - webui/gcast.py). Cast chỉ phát 1x. */
  protocol?: "dlna" | "gcast";
  /** Cuốn ấy ở máy này (sách của chính máy này, hoặc cuốn ảo "Trên <máy kia>") - "Nghe trên máy này" mở đúng nó. */
  localBookId: string | null;
  bookId: string;
  bookTitle: string;
  chapterId: number | null;
  chapterTitle: string;
  position: number;
  duration: number;
  playing: boolean;
  buffering: boolean;
  rate: number;
  /** Sách đã tải xong về điện thoại (nghe được cả khi mất mạng). */
  books: string[];
  /** Điện thoại nghe thẳng được mọi cuốn của máy tính (stream play) - bản app cũ thì chỉ cuốn đã tải. */
  stream: boolean;
  acks: { id: string; ok: boolean; message: string }[];
  /** Số giây kể từ lần điện thoại báo cuối. */
  age: number;
  /** Máy tính có cuốn này trong thư viện. */
  known: boolean;
  cover: CoverImage | null;
  /** Hẹn giờ tắt của loa / TV (`via` cast) - máy này đếm theo phiên phát (webui/cast.py). */
  sleep?: RemoteSleep | null;
  /** Confirmed device Master volume; absent when remote control is unavailable. */
  volume?: number | null;
  capabilities?: CastCapabilities;
}

/** Same DTO as webui.cast_capabilities and Android CastCapabilities. */
export interface CastCapabilities { rates: number[]; volume: boolean; sleep: boolean }

interface RemoteView {
  phones: RemotePhone[];
  receivedAt: number;
}

type RemoteCommand =
  | { action: "play" | "pause" | "toggle" | "next" | "previous" | "stop" }
  | { action: "skip" | "seek"; seconds: number }
  | { action: "jump"; chapterId: number; seconds: number }
  | { action: "rate"; rate: number }
  | { action: "volume"; level: number }
  | { action: "load"; bookId: string; chapterId: number; seconds: number; record?: string }
  | RemoteSleepCommand;

type Ack = { id: string; ok: boolean; message: string };

const DEVICE_ICONS = { phone: Smartphone, computer: Laptop, speaker: Speaker, tv: Tv, media: MonitorSpeaker } as const;

export function DeviceIcon({ kind, className }: { kind: RemotePhone["kind"]; className?: string }) {
  const Icon = DEVICE_ICONS[kind] ?? Smartphone;
  return <Icon className={className} />;
}

const SKIP_SECONDS = 15;

export function useRemotePhones() {
  return useQuery({
    queryKey: ["remote"],
    queryFn: async (): Promise<RemoteView> => ({ ...(await api<{ phones: RemotePhone[] }>("/api/remote")), receivedAt: Date.now() }),
    // Loa / TV rảnh không đáng hỏi dồn: chỉ máy đang có sách (hay điện thoại, máy đã ghép đang nối) mới cần 1,5 giây.
    refetchInterval: (query) => (query.state.data?.phones.some((phone) => phone.via !== "cast" || phone.bookId) ? 1500 : 5000),
  });
}

/** Vị trí điện thoại lúc này: lần báo cuối cộng thời gian đã trôi (nếu đang phát). */
export function phonePosition(phone: RemotePhone, receivedAt: number, now = Date.now()): number {
  const elapsed = phone.playing && !phone.buffering ? phone.age + Math.max(0, now - receivedAt) / 1000 : 0;
  const at = Math.max(0, phone.position + elapsed * phone.rate);
  // Kẹp cả khi đang dừng (soát a68 lỗi 17: "0:08 / 0:07") - vị trí điện thoại báo có thể nhỉnh hơn độ dài ghi trong gói sách.
  return phone.duration > 0 ? Math.min(at, phone.duration) : at;
}

export function useRemoteCommand() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ device, command }: { device: string; command: RemoteCommand }) =>
      api<{ id: string }>(`/api/remote/${device}`, { method: "POST", body: command }),
    onMutate: ({ device, command }) => {
      // Nút phải đổi ngay dưới tay người bấm; trạng thái thật về sau một lượt mạng (điện thoại báo lại sau ~0,3 giây).
      client.setQueryData<RemoteView>(["remote"], (view) => {
        if (!view) return view;
        const now = Date.now();
        return {
          receivedAt: now,
          phones: view.phones.map((phone) => {
            if (phone.device !== device) return phone;
            const here = phonePosition(phone, view.receivedAt, now);
            const base = { ...phone, age: 0, position: here };
            if (command.action === "toggle") return { ...base, playing: !phone.playing };
            if (command.action === "pause") return { ...base, playing: false };
            if (command.action === "play") return { ...base, playing: true };
            if (command.action === "skip") {
              const target = Math.max(0, here + command.seconds);
              return { ...base, position: phone.duration > 0 ? Math.min(target, phone.duration) : target };
            }
            if (command.action === "sleep") return { ...base, sleep: remoteSleepAfter(command, phone.playing) };
            return base;
          }),
        };
      });
    },
    onSuccess: () => {
      window.setTimeout(() => void client.invalidateQueries({ queryKey: ["remote"] }), 700);
    },
    onError: (error: Error) => {
      toast.error(error.message);
      void client.invalidateQueries({ queryKey: ["remote"] });
    },
  });
}

/**
 * Lỗi điện thoại báo về cho một lệnh (chưa tải chương, chưa nghe cuốn nào...) - mỗi lỗi hiện một lần. Điện thoại gửi
 * lại kết quả lệnh trong 20 giây, nên những gì đã có ở lần tải đầu là của trang trước: không báo lại.
 */
function useFailedCommands(view: RemoteView | undefined) {
  const seen = useRef<Set<string> | null>(null);
  useEffect(() => {
    if (!view) return;
    const primed = seen.current !== null;
    seen.current ??= new Set();
    for (const phone of view.phones) {
      for (const ack of phone.acks) {
        if (!ack.id || seen.current.has(ack.id)) continue;
        seen.current.add(ack.id);
        if (primed && !ack.ok) toast.error(`${phone.name}: ${ack.message || S.s_khong_lam_duoc_lenh_nay_9dea7638}`);
      }
    }
  }, [view]);
}

/** Thông báo nổi (góc dưới phải) đứng trên thanh phát; có thanh điện thoại thì phải đứng cao thêm từng ấy. */
function useToastsAbove(bars: number, strip: RefObject<HTMLButtonElement | null>) {
  useLayoutEffect(() => {
    if (!bars) return;
    const offset = toastOffset("bottom");
    const measure = () => offset.set(`${96 + (strip.current?.getBoundingClientRect().height || 36)}px`);
    measure();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    if (strip.current) observer?.observe(strip.current);
    return () => { observer?.disconnect(); offset.dispose(); };
  }, [bars, strip]);
}

function useTicking(active: boolean) {
  const [, setTick] = useState(0);
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setTick((value) => value + 1), 500);
    return () => window.clearInterval(timer);
  }, [active]);
}

/** Tên giao thức cạnh tên thiết bị: chỉ Google Cast cần nói (DLNA là loa, TV thông thường). */
export function protocolLabel(phone: Pick<RemotePhone, "protocol">): string | null {
  return phone.protocol === "gcast" ? S.s_google_cast_981c76f4 : null;
}

function RemoteBar({ phone, receivedAt, onDismiss }: { phone: RemotePhone; receivedAt: number; onDismiss: () => void }) {
  const command = useRemoteCommand();
  const player = usePlayer();
  const source = useSource();
  const [moving, setMoving] = useState(false);
  useTicking(phone.playing);
  const at = phonePosition(phone, receivedAt);
  const share = phone.duration > 0 ? Math.min(100, (at / phone.duration) * 100) : 0;
  const send = (next: RemoteCommand) => command.mutate({ device: phone.device, command: next });

  // Chuyển sang nghe trên máy tính: dừng điện thoại, mở đúng chương, đúng giây ở đây.
  const listenHere = async () => {
    if (phone.chapterId === null) return;
    setMoving(true);
    try {
      // Google Cast: dừng hẳn để màn hình TV / loa về như cũ; DLNA và điện thoại chỉ cần tạm dừng. Đợi máy kia dừng xong mới phát
      // ở đây - không thì hai nơi cùng ra tiếng; không dừng được (lỗi đã hiện từ useRemoteCommand) thì giữ nguyên nơi đang phát.
      try {
        await command.mutateAsync({ device: phone.device, command: { action: phone.protocol === "gcast" ? "stop" : "pause" } });
      } catch {
        return;
      }
      const here = phonePosition(phone, receivedAt); // máy kia còn chạy trong lúc đợi lệnh dừng: lấy chỗ sau cùng
      const book = await source.book(phone.localBookId ?? phone.bookId);
      player.play(book, book.chapters ?? [], phone.chapterId, here);
      onDismiss();
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setMoving(false);
    }
  };

  return (
    <MotionRegion as="section" aria-label={S.s_dang_phat_tren_0_62a989a1(phone.name)} className="relative z-20 shrink-0 border-t border-line bg-panel">
      <div
        className="absolute inset-x-0 top-0 h-[2px] bg-accent motion-progress"
        style={{ transform: `scaleX(${share / 100})` }}
        aria-hidden
      />
      {/* Cao tối thiểu 48 / 56 px; tên chương · tên sách dài xuống dòng thì hàng cao thêm, không đè lên chữ (gallery desktop/remote-cast). */}
      <div className="flex min-h-14 items-center gap-3 px-4 py-1 max-md:min-h-12 max-md:gap-2 max-md:px-3">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <BookCover title={phone.bookTitle} image={phone.cover} size="xs" className="size-9 shrink-0 rounded-control" />
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-xs font-medium text-accent-text">
              <DeviceIcon kind={phone.kind} className="size-3.5 shrink-0" />
              {/* Hàng điều khiển cố định cao 48 / 56 px: chỉ tên máy dùng ShortName, tên đầy đủ ở tooltip; cách phát chỉ hiện khi rộng. */}
              <span className="shrink-0 whitespace-nowrap">{phone.playing ? S.s_dang_phat_tren_1088c6da : S.s_dang_dung_tren_2fa8df8a}</span>
              <ShortName name={phone.name} short={13} className="shrink" />
              {protocolLabel(phone) && <span className="hidden shrink-0 font-normal text-fg-3 lg:inline"> · {protocolLabel(phone)}</span>}
            </div>
            {/* Tên chương · tên sách: chữ sách, xuống dòng chứ không cắt (luật chủ sách; Qt / Android cũng xuống dòng). */}
            {/* DotJoin: dấu "·" không bao giờ treo cuối dòng hay đứng đầu dòng (DESIGN, luật LINE BREAK). */}
            <DotJoin className="block min-w-0 break-words text-sm" parts={[<span className="font-medium">{phone.chapterTitle}</span>, <span className="text-fg-2">{phone.bookTitle}</span>]} />
          </div>
        </div>
        <div className="flex items-center gap-1">
          <IconButton label={S.s_lui_0_giay_tren_1_6411e9f1(SKIP_SECONDS, phone.name)} icon={Back15} size="sm" onClick={() => send({ action: "skip", seconds: -SKIP_SECONDS })} />
          <button
            type="button"
            onClick={() => send({ action: "toggle" })}
            aria-label={phone.playing ? S.s_tam_dung_tren_0_55c295eb(phone.name) : S.s_phat_tiep_tren_0_de5ffa35(phone.name)}
            className="grid size-9 place-items-center rounded-full bg-fg text-bg shadow-card transition-transform hover:scale-105 press"
          >
            {phone.buffering && phone.playing ? (
              <Loader2 className="size-4 animate-spin" />
            ) : phone.playing ? (
              <Pause className="size-4" fill="currentColor" strokeWidth={0} />
            ) : (
              <Play className="size-4 translate-x-[1px]" fill="currentColor" strokeWidth={0} />
            )}
          </button>
          <IconButton label={S.s_toi_0_giay_tren_1_d0423a29(SKIP_SECONDS, phone.name)} icon={Forward15} size="sm" onClick={() => send({ action: "skip", seconds: SKIP_SECONDS })} />
          {/* Hẹn giờ tắt chỉ cho loa / TV: điện thoại, máy tính khác tự có hẹn giờ của chúng. */}
          {phone.via === "cast" && (
            <RemoteSleepMenu sleep={remoteSleepMode(phone.sleep, receivedAt)} name={phone.name} onSet={(request) => send(remoteSleepCommand(request))} />
          )}
          {phone.via === "cast" && phone.volume != null && (
            <RemoteVolume value={phone.volume} disabled={command.isPending} onCommit={(level) => send({ action: "volume", level })} />
          )}
        </div>
        <div className="hidden w-28 text-right text-xs text-fg-2 md:block">
          <TickingValue>{formatClock(at)} / {formatClock(phone.duration)}</TickingValue>
        </div>
        <div className="flex shrink-0 items-center justify-end gap-1 md:flex-1">
          {phone.known && (
            <Tooltip label={S.s_dung_0_nghe_tiep_o_may_nay_dung_cho_ay_578d8cb4(phone.name)}>
              <button
                type="button"
                onClick={() => listenHere()}
                disabled={moving}
                aria-label={S.s_nghe_o_day_f7f1d741}
                className="inline-flex h-8 shrink-0 items-center gap-2 whitespace-nowrap rounded-control px-2 text-xs font-medium text-fg hover:bg-hover disabled:opacity-50"
              >
                <MotionRegion as="span" className="inline-grid shrink-0 place-items-center">{moving ? <Loader2 className="size-4 animate-spin" /> : <Laptop className="size-4" />}</MotionRegion>
                <span className="hidden lg:inline">{S.s_nghe_o_day_f7f1d741}</span>
              </button>
            </Tooltip>
          )}
          <IconButton label={S.s_an_9c7a6c2d} icon={X} size="sm" onClick={onDismiss} />
        </div>
      </div>
    </MotionRegion>
  );
}

export function RemoteVolume({ value, disabled, onCommit }: { value: number; disabled: boolean; onCommit: (level: number) => void }) {
  const [draft, setDraft] = useState<number | null>(null);
  useEffect(() => { if (!disabled) setDraft(null); }, [value, disabled]);
  return <Slider.Root min={0} max={100} step={1} value={[draft ?? value]} disabled={disabled}
    className="relative flex h-10 w-24 touch-none items-center"
    onKeyDown={(event) => event.stopPropagation()}
    onValueChange={([level]) => setDraft(level)} onValueCommit={([level]) => onCommit(level)}>
    <Slider.Track className="relative h-1 grow rounded-full bg-line-strong"><Slider.Range className="absolute h-full rounded-full bg-accent" /></Slider.Track>
    <Slider.Thumb aria-label={S.s_am_luong_5dafca26} aria-valuetext={S.s_am_luong_0_0a64b489(draft ?? value)}
      className="block size-4 rounded-full bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus" />
  </Slider.Root>;
}

/**
 * Thanh "Đang phát trên <điện thoại>" nằm trên thanh phát. Ẩn một thanh thì nó quay lại khi điện thoại sang cuốn khác,
 * hoặc phát lại sau một lần dừng (một buổi nghe mới) - còn dừng rồi để yên trên bàn thì không đáng chiếm chỗ. "Nghe trên
 * máy tính" cũng ẩn thanh và dừng điện thoại, nên chuyển ngược về điện thoại là thanh hiện lại.
 */
export function RemoteBars() {
  const [open, setOpen] = useState(false);
  const { data } = useRemotePhones();
  const client = useQueryClient();
  const [dismissed, setDismissed] = useState<Record<string, { bookId: string; playing: boolean }>>({});
  useFailedCommands(data);
  // Loa / TV không giữ chỗ nghe - máy này lưu thay (webui/cast.py): đổi chương, phát / dừng thì thẻ "Đang nghe dở" và
  // trang sách đọc lại ngay, không đợi nhịp 30 giây của thư viện.
  const casting = (data?.phones ?? [])
    .filter((phone) => phone.via === "cast" && phone.bookId)
    .map((phone) => `${phone.device}|${phone.bookId}|${phone.chapterId}|${phone.playing}`)
    .join(",");
  useEffect(() => {
    if (!casting) return;
    const timer = window.setTimeout(() => {
      void client.invalidateQueries({ queryKey: ["listen", "library"] });
      void client.invalidateQueries({ queryKey: ["listen", "book"] });
    }, 600);
    return () => window.clearTimeout(timer);
  }, [casting, client]);
  useEffect(() => {
    const paused = (data?.phones ?? []).filter((phone) => !phone.playing && dismissed[phone.device]?.playing);
    if (!paused.length) return;
    setDismissed((current) => {
      const next = { ...current };
      for (const phone of paused) next[phone.device] = { ...next[phone.device], playing: false };
      return next;
    });
  }, [data, dismissed]);
  const hidden = (phone: RemotePhone) => {
    const mark = dismissed[phone.device];
    return !!mark && mark.bookId === phone.bookId && (mark.playing || !phone.playing);
  };
  const visible = (data?.phones ?? []).filter((phone) => phone.playing && phone.bookId && phone.chapterId !== null && !hidden(phone));
  const names = useRef("");
  const strip = useRef<HTMLButtonElement>(null);
  if (visible.length) names.current = visible.map(phone => phone.name).join(", ");
  useToastsAbove(visible.length ? 1 : 0, strip);
  return (
    <>
    <MotionPresence open={visible.length > 0}>
      <button ref={strip} type="button" data-remote-strip onClick={(event) => {
        // Some browsers do not focus buttons on pointer activation. Remember the
        // actual opener before the dialog moves focus into its content.
        event.currentTarget.focus({ preventScroll: true });
        setOpen(true);
      }}
        className={cn("flex min-h-9 w-full items-center gap-2 border-t border-line bg-panel px-4 py-2 text-left text-xs text-fg-2", FIRST_LINE_ROW)}>
        <Cast className={cn("size-4 shrink-0", FIRST_LINE_ICON)} />
        <OneLineFit className="flex-1">{S.s_dang_phat_tren_0_62a989a1(names.current)}</OneLineFit>
        <span aria-hidden className={FIRST_LINE_TEXT}>›</span>
      </button>
    </MotionPresence>
    <Dialog open={open} onOpenChange={setOpen} title={S.s_phat_tren_681e16e1}>
      {(data?.phones ?? []).filter(phone => phone.bookId && phone.chapterId !== null).map((phone) => (
        <RemoteBar
          key={phone.device}
          phone={phone}
          receivedAt={data?.receivedAt ?? Date.now()}
          onDismiss={() => setDismissed((current) => ({ ...current, [phone.device]: { bookId: phone.bookId, playing: phone.playing } }))}
        />
      ))}
    </Dialog>
    </>
  );
}

const MENU_ITEM = cn("flex min-h-9 cursor-default items-center gap-2 rounded-control px-2 py-2 text-sm outline-none data-[highlighted]:bg-hover", FIRST_LINE_ROW);

/**
 * "Phát trên…" ở thanh phát máy tính: máy nào nghe được cuốn đang phát - điện thoại đang kết nối (nghe thẳng, hoặc đã
 * tải), máy đã ghép (chỉ sách của chính nó), loa / TV trong mạng nhà (mọi cuốn của máy này). Một máy: một nút; nhiều máy:
 * một danh sách, mở ra thì tìm lại loa / TV ngay (thiết bị vừa bật không phải đợi nhịp tìm 30 giây).
 */
export function HandOffButton({ className }: { className?: string }) {
  const { data } = useRemotePhones();
  const command = useRemoteCommand();
  const player = usePlayer();
  const readPosition = useClockReader();
  const client = useQueryClient();
  const [searching, setSearching] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  // Trong dòng "Phát trên" của menu "…": nút là cả dòng (một biểu tượng, giá trị chữ bên phải), danh sách mở cạnh menu cha (PlayerViews SlotFace / besideParentMenu).
  const slot = useMenuSlot();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [beside, setBeside] = useState<BesideParent | null>(null);
  useLayoutEffect(() => {
    if (menuOpen && slot) setBeside(besideParentMenu(triggerRef.current));
  }, [menuOpen, slot]);
  const track = player.track;
  const book = useListenBook(track?.bookId);
  // Máy đã ghép chỉ phát được sách của CHÍNH nó - cuốn ảo "Trên <máy ấy>" - host đổi mã cuốn sang mã của máy kia.
  const owner = typeof book.data?.remote === "object" && book.data?.remote ? book.data.remote.device : undefined;
  const targets = track
    ? (data?.phones ?? []).filter((candidate) =>
        candidate.via === "cast" ||
        (candidate.via === "peer" ? candidate.device === owner : candidate.stream || candidate.books.includes(track.bookId)))
    : [];
  // Lời "Đang tìm / Chưa thấy thiết bị" trong menu đổi khi đang mở: nói qua vùng aria-live chung - menu chỉ được chứa mục, không chứa vùng trạng thái.
  const nothing = Boolean(track && data) && !targets.length;
  useEffect(() => {
    if (menuOpen && nothing) announce(searching ? S.s_dang_tim_thiet_bi_b72cae79 : S.s_chua_thay_thiet_bi_192c6e9e);
  }, [menuOpen, nothing, searching]);
  if (!track) return <MotionRegion as="span" />;
  // Tìm lại loa / TV ngay, không đợi nhịp 30 giây của máy chủ (cast.scan); hỏi lại danh sách sau khi lượt tìm (~2 giây) xong.
  const rescan = () => {
    setSearching(true);
    void api("/api/cast/scan", { method: "POST" }).catch(() => undefined);
    window.setTimeout(() => {
      setSearching(false);
      void client.invalidateQueries({ queryKey: ["remote"] });
    }, 2500);
  };
  // Không cần thông báo "đã chuyển": thanh "Đang phát trên <máy>" hiện ra sau một lượt mạng chính là lời xác nhận. Loa /
  // TV mất vài giây (tải chương, đợi chạy rồi mới tua tới đúng chỗ) nên có dòng "Đang mở…" tới lúc ấy.
  const handOff = (target: RemotePhone) => {
    const seconds = readPosition().time;
    const wasPlaying = player.playing;
    player.pause();
    const waiting = target.via === "cast" ? toast.loading(S.s_dang_mo_tren_0_6d32dc4a(target.name)) : undefined;
    if (target.via === "cast") void noteCastHasNoMusic(client, track.bookId);
    command.mutate(
      // `record`: loa / TV ghi chỗ nghe vào đúng hồ sơ đang nghe ở đây, dù sau đó ai đổi hồ sơ của cuốn.
      { device: target.device, command: { action: "load", bookId: track.bookId, chapterId: track.chapterId, seconds, record: target.via === "cast" ? track.recordId : undefined } },
      {
        // Máy kia đã nhận thì đóng hẳn trình phát ở đây (nó lưu chỗ trước khi đóng). Chỉ dừng thì lúc rời trang nó lưu lại
        // chỗ cũ đè lên chỗ máy kia đã nghe tới - gặp 01-10 với loa giả lập: loa dừng ở 0:56, tải lại trang thành 0:19.
        onSuccess: () => player.close(),
        // Loa / TV từ chối (tắt nguồn, bị chiếm...): lời báo lỗi hiện từ useRemoteCommand; nghe tiếp ở máy này thay vì để im lặng.
        onError: () => {
          if (wasPlaying) player.resume();
        },
        onSettled: () => waiting !== undefined && toast.dismiss(waiting),
      },
    );
  };
  if (slot && targets.length === 1 && !menuOpen) {
    const [only] = targets;
    const label = S.s_phat_tren_0_1_757da6a7(only.name, protocolLabel(only) ? ` (${protocolLabel(only)})` : "");
    if (slot) return <MotionRegion as="span" className="block"><SlotFace aria-label={label} value={<OneLineFit>{only.name}</OneLineFit>} onClick={() => handOff(only)} /></MotionRegion>;
    return (
      <MotionRegion as="span"><IconButton
        label={label}
        icon={only.via === "cast" ? Cast : MonitorSmartphone}
        size="sm"
        className={cn(className)}
        onClick={() => handOff(only)}
      /></MotionRegion>
    );
  }
  return (
    <MotionRegion as="span" className={slot ? "block" : undefined}>
    <DropdownMenu.Root
      open={menuOpen}
      onOpenChange={(open) => {
        setMenuOpen(open);
        if (open && !searching) rescan();
      }}
    >
      {slot ? (
        <DropdownMenu.Trigger asChild><SlotFace ref={triggerRef} aria-label={S.s_phat_tren_thiet_bi_khac_79a47b35} value={S.s_chon_1171ca97} /></DropdownMenu.Trigger>
      ) : (
      <Tooltip label={S.s_phat_tren_thiet_bi_khac_79a47b35}>
        <DropdownMenu.Trigger
          aria-label={S.s_phat_tren_thiet_bi_khac_79a47b35}
          className={cn(
            "inline-flex size-8 shrink-0 items-center justify-center rounded-control text-fg-2 transition-colors hover:bg-hover hover:text-fg data-[state=open]:bg-hover data-[state=open]:text-fg",
            className,
          )}
        >
          <Cast className="glyph" strokeWidth={2} />
        </DropdownMenu.Trigger>
      </Tooltip>
      )}
      <DropdownMenu.Portal>
        <DropdownMenu.Content side={beside?.side ?? "top"} align={beside?.align ?? "end"} sideOffset={beside?.sideOffset ?? 8} alignOffset={beside?.alignOffset} collisionPadding={12} className="z-50 max-h-[var(--radix-dropdown-menu-content-available-height)] overflow-y-auto overscroll-contain min-w-56 max-w-80 rounded-cover border border-line bg-panel p-2 shadow-float"><MotionRegion>
          <DropdownMenu.Label className="px-2 pb-1 pt-1 text-xs font-medium text-fg-3">{S.s_phat_tren_681e16e1}</DropdownMenu.Label>
          {/* Không có máy nào: nói rõ thay vì để nút biến mất (TV tắt, khác mạng - người dùng không biết đang tìm hay đã hết). */}
          {!targets.length && (
            <>
              {/* Trong menu chỉ được có mục / nhóm / vạch: lời báo là khối trơn (không role="status", không <p>); trình đọc màn hình nghe qua announce ở trên. */}
              <div className="px-2 py-2 text-sm text-fg-2">
                {searching ? S.s_dang_tim_thiet_bi_b72cae79 : S.s_chua_thay_thiet_bi_192c6e9e}
              </div>
              <div className="px-2 pb-1 text-xs text-fg-3">{S.s_bat_may_kia_va_noi_cung_wi_fi_de_phat_e3991e2f}</div>
              <DropdownMenu.Item
                disabled={searching}
                onSelect={(event) => {
                  event.preventDefault();
                  rescan();
                }}
                className={cn(MENU_ITEM, "text-accent-text data-[disabled]:text-fg-3")}
              >
                <MotionRegion as="span" className="inline-grid shrink-0 place-items-center">{searching ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />}</MotionRegion>{S.s_tim_lai_635fcbe8}</DropdownMenu.Item>
            </>
          )}
          {targets.map((target) => (
            <DropdownMenu.Item key={target.device} onSelect={() => handOff(target)} className={MENU_ITEM}>
              <DeviceIcon kind={target.kind} className={cn("size-4 shrink-0 text-fg-2", FIRST_LINE_ICON)} />
              <OneLineFit className="flex-1">{target.name}</OneLineFit>
              <Reveal when={protocolLabel(target)}><span className={cn("shrink-0 text-xs text-fg-3", FIRST_LINE_TEXT)}>{protocolLabel(target)}</span></Reveal>
              <Reveal when={target.bookId && target.playing}><span className={cn("shrink-0 text-xs text-fg-3", FIRST_LINE_TEXT)}>{S.s_dang_phat_e3baf7da}</span></Reveal>
            </DropdownMenu.Item>
          ))}
        </MotionRegion></DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
    </MotionRegion>
  );
}

/** Làm các lệnh host giao, mỗi mã một lần (`handled`: mã -> lúc nhận, quên sau 60 giây); trả true khi có lệnh mới.
 *  Lần hỏi dài và lần báo ngay có thể cùng mang một lô lệnh về: đánh dấu cả lô TRƯỚC khi làm lệnh đầu ("load" chờ máy chủ) và làm từng lô
 *  nối đuôi nhau - không thì "phát / dừng" của lô sau chạy hai lần và chạy trước lệnh mở sách. */
export function commandRunner<C extends { id: string }>(
  handled: Map<string, number>,
  apply: (command: C) => Promise<string | null>,
  ack: (ack: Ack) => void,
) {
  let queue: Promise<unknown> = Promise.resolve();
  return (commands: C[]): Promise<boolean> => {
    const now = Date.now();
    for (const [id, at] of handled) if (now - at > 60_000) handled.delete(id);
    const fresh = commands.filter((command) => !handled.has(command.id));
    for (const command of fresh) handled.set(command.id, now);
    const done = queue.then(async () => {
      for (const command of fresh) {
        // Lệnh văng lỗi vẫn có kết quả gửi về (máy kia không chờ mãi), lệnh sau vẫn chạy.
        const problem = await apply(command).catch(() => S.s_chua_lam_duoc_8b442a06);
        ack({ id: command.id, ok: problem === null, message: problem ?? "" });
      }
      return fresh.length > 0;
    });
    queue = done;
    return done;
  };
}

/**
 * Trình phát của CHÍNH máy tính này cho máy đã ghép (mạng trạm bước 4): báo trạng thái lên host - host giữ cho
 * GET /sync/v1/player - và nhận lệnh bằng "hỏi dài" 25 giây, đúng cách điện thoại báo máy tính (Remote.kt). Kết quả lệnh
 * gửi lại 20 giây trong `acks`. Đổi bài / phát / dừng / tốc độ thì báo ngay (gộp 300 ms); tua xa (lệch quá 3 giây so với
 * đồng hồ bên kia nội suy) cũng báo. Đồng bộ tắt: host trả `idle`, hỏi lại sau 20 giây.
 */
export function ThisPlayerReporter() {
  const player = usePlayer();
  const readClock = useClockReader();
  const source = useSource();
  const latest = useRef({ player, readClock, source });
  latest.current = { player, readClock, source };
  const acks = useRef<{ at: number; ack: Ack }[]>([]);
  const reported = useRef({ at: 0, position: 0, playing: false, rate: 1 });
  const reportRef = useRef<(wait: number) => Promise<unknown>>(async () => undefined);
  // Mã lệnh đã làm (host giao lại lệnh chưa thấy kết quả - mỗi mã chỉ làm một lần).
  const handled = useRef(new Map<string, number>());

  useEffect(() => {
    let alive = true;
    const snapshot = () => {
      const { player: now, readClock: clock } = latest.current;
      const track = now.track;
      const { time, duration } = clock();
      reported.current = { at: Date.now(), position: time, playing: now.playing, rate: now.rate };
      if (!track) return {};
      return {
        bookId: track.bookId, bookTitle: track.bookTitle, chapterId: track.chapterId, chapterTitle: track.chapterTitle,
        position: time, duration, playing: now.playing, buffering: now.buffering, rate: now.rate,
      };
    };
    const post = (wait: number) => {
      const now = Date.now();
      acks.current = acks.current.filter((entry) => now - entry.at < 20_000);
      return api<{ commands: (RemoteCommand & { id: string })[]; idle?: boolean }>("/api/player/report", {
        method: "POST",
        body: { state: snapshot(), acks: acks.current.map((entry) => entry.ack), wait },
      });
    };
    // MỌI lần báo đều có thể mang lệnh về (host giao lệnh cho lần báo nào tới trước) - lần báo ngay (wait 0) cũng phải
    // làm lệnh nó nhận, không thì lệnh ấy mất.
    const report = async (wait: number) => {
      const reply = await post(wait);
      await handle(reply.commands ?? []);
      return reply;
    };
    reportRef.current = report;
    const apply = async (command: RemoteCommand): Promise<string | null> => {
      const { player: now, source: books } = latest.current;
      const loaded = !!now.track;
      switch (command.action) {
        case "play":
        case "toggle":
          if (!loaded) return S.s_may_tinh_chua_mo_cuon_nao_chon_sach_tren_m_f1765468;
          if (command.action === "toggle") now.toggle();
          else now.resume();
          return null;
        case "pause":
          now.pause();
          return null;
        case "skip":
          if (loaded) now.skip(command.seconds);
          return null;
        case "seek":
          if (loaded) now.seek(command.seconds);
          return null;
        case "next":
          if (loaded) now.next();
          return null;
        case "previous":
          if (loaded) now.previous();
          return null;
        case "jump":
          if (loaded) now.jumpTo(command.chapterId, command.seconds);
          return null;
        case "rate":
          now.setRate(command.rate);
          return null;
        case "load":
          try {
            const book = await books.book(command.bookId);
            now.play(book, book.chapters ?? [], command.chapterId, command.seconds);
            return null;
          } catch {
            return S.s_may_tinh_khong_co_cuon_nay_02c73cb2;
          }
        default:
          return S.s_may_tinh_chua_hieu_lenh_nay_cap_nhat_abook_07a8f356;
      }
    };
    const run = commandRunner<RemoteCommand & { id: string }>(handled.current, apply, (ack) => acks.current.push({ at: Date.now(), ack }));
    const handle = async (commands: (RemoteCommand & { id: string })[]) => {
      if (await run(commands)) window.setTimeout(() => void report(0).catch(() => undefined), 400);
    };
    const pause = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));
    void (async () => {
      let backoff = 3000;
      while (alive) {
        try {
          const reply = await report(25);
          backoff = 3000;
          if (reply.idle) {
            await pause(20_000);
            continue;
          }
        } catch {
          // Host đóng lại (cập nhật, thoát): thử lại thưa dần.
          await pause(backoff);
          backoff = Math.min(backoff * 2, 60_000);
        }
      }
    })();
    const drift = window.setInterval(() => {
      const last = reported.current;
      const { player: now, readClock: clock } = latest.current;
      if (!now.track) return;
      const expected = last.position + (last.playing ? ((Date.now() - last.at) / 1000) * last.rate : 0);
      if (Math.abs(clock().time - expected) > 3) void report(0).catch(() => undefined);
    }, 2000);
    return () => {
      alive = false;
      window.clearInterval(drift);
    };
  }, []);

  const key = `${player.track?.bookId}|${player.track?.chapterId}|${player.playing}|${player.rate}`;
  useEffect(() => {
    const timer = window.setTimeout(() => void reportRef.current(0).catch(() => undefined), 300);
    return () => window.clearTimeout(timer);
  }, [key]);
  return null;
}

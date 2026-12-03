import { Presence } from "../shared/MotionPresence";
import { MusicArt } from "./MusicArt";
import * as DropdownMenu from "@/shared/DropdownMenu";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, CircleAlert, Download, Loader2, Music2, Play, Search, Square, X } from "lucide-react";
import { useDeferredValue, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { toast } from "../shared/toast";
import { useBookMusic } from "../listen/EditBook";
import { MyMusicSection } from "../listen/MyMusic";
import { cn } from "../shared/cn";
import { DotJoin } from "../shared/DotJoin";
import { formatClock, formatSize } from "../shared/format";
import { MotionPresence, Reveal } from "../shared/MotionPresence";
import { ScreenHeader } from "../shared/ScreenHeader";
import { S } from "../shared/strings.generated";
import { Button, ContentSkeleton, EmptyState, IconButton, InlineError, SelectionMark, Tabs, TabsContent, TabsList, TabsPanels, TabsTrigger } from "../shared/ui";
import { Windowed } from "../shared/Windowed";
import { api } from "../studio/api";
import {
  filtering, LENGTH_OPTIONS, loadOf, NO_FILTERS, savedSummary, TEMPO_OPTIONS, useDownloads, useLibrary, useLibraryMeta, useSaveTracks,
  type DownloadState, type LibraryFilters, type LibraryTrack,
} from "./library";
import { useLibraryPreview, type LibraryPreview } from "./preview";
import { TrackSheet } from "./TrackSheet";
import { DownloadControl } from "./DownloadControl";
import { TickingValue } from "../shared/TickingValue";
import { ListeningProgress } from "./ListeningProgress";
import { Pause } from "lucide-react";
import { isPage, scrollParent } from "../shared/scrollMemory";
import { useFadeScroller } from "../shared/scrollFade";

/** Reserve a footer outside the list; the scroll gutter leaves room for the four-pixel focus outline. */
export function MusicViewport({ children, footer }: { children: ReactNode; footer: ReactNode }) {
  const fade = useFadeScroller<HTMLDivElement>();
  const root = useRef<HTMLDivElement>(null);
  const [height, setHeight] = useState<number>();
  useLayoutEffect(() => {
    const node = root.current;
    if (!node) return;
    const scroller = scrollParent(node);
    const measure = () => {
      const top = node.getBoundingClientRect().top;
      const page = isPage(scroller);
      const origin = page ? 0 : scroller.getBoundingClientRect().top;
      const viewport = page ? window.innerHeight : scroller.clientHeight;
      const offset = top - origin + (page ? window.scrollY : scroller.scrollTop);
      setHeight(Math.max(1, viewport - offset));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(scroller);
    window.addEventListener("resize", measure);
    return () => { observer.disconnect(); window.removeEventListener("resize", measure); };
  }, []);
  return <div ref={root} data-music-viewport className="page-x mx-auto flex min-h-0 max-w-[1180px] flex-col py-1" style={{ height }}>
    <div ref={fade.ref} style={fade.style} data-music-scroll className="-mx-2 min-h-0 flex-1 overflow-y-auto px-2 pb-16">{children}</div>
    <div data-music-footer className="shrink-0">{footer}</div>
  </div>;
}

/** Màn "Nhạc" (đích cấp cao nhất, docs/DESIGN.md mục Nhạc): "Đã lưu" (bài đã lưu + Nhạc của tôi) | "Kho nhạc" (cả danh mục: tìm, lọc,
 *  nghe thử, tải về). `?pick=<mã sách>&scene=<khoá đoạn>`: CHẾ ĐỘ CHỌN mở từ "Đổi bài" của một đoạn - mỗi bài có nút "Dùng", chọn xong
 *  ghim bài cho đoạn ấy (cùng đường lưu với "Đổi bài": PUT /api/books/<mã>/music {pins}) rồi quay lại. */
export function MusicScreen() {
  const [params] = useSearchParams();
  const pickBook = params.get("pick");
  const pickScene = params.get("scene");
  const picking = pickBook && pickScene ? { book: pickBook, scene: pickScene } : null;
  const [tab, setTab] = useState<"saved" | "library">(picking || params.get("tab") === "library" ? "library" : "saved");
  const preview = useLibraryPreview();
  const navigate = useNavigate();
  // Bài đang mở chi tiết: một chỗ cho cả dòng bài lẫn thanh "Đang nghe thử" (bấm thân thanh mở đúng bài đang nghe thử, như bấm dòng của nó).
  const [open, setOpen] = useState<string | null>(null);
  return (
    <MusicViewport footer={<PreviewBar preview={preview} onOpen={setOpen} docked />}>
      {/* Offset the viewport's top focus gutter so the shared title baseline stays in place. */}
      <ScreenHeader
        className="pt-2 sm:-mt-1 sm:pt-8"
        title={picking ? S.s_chon_bai_cho_doan_840afc40 : S.s_nhac_0e4413e9}
        back={picking ? { label: S.s_quay_lai_6d793582, onClick: () => navigate(-1) } : undefined}
      />
      {picking ? (
        <div className="mt-6"><PickerLibrary preview={preview} picking={picking} open={open} onOpen={setOpen} /></div>
      ) : (
        <Tabs value={tab} onValueChange={(value) => { setOpen(null); setTab(value as "saved" | "library"); }} className="mt-6">
          <TabsList label={S.s_nhac_0e4413e9}>
            <TabsTrigger value="saved">{S.s_da_luu_6379aeba}</TabsTrigger>
            <TabsTrigger value="library">{S.s_kho_nhac_94affa81}</TabsTrigger>
          </TabsList>
          <TabsPanels value={tab} className="mt-6">
            <TabsContent value="saved"><Saved preview={preview} onBrowse={() => { setOpen(null); setTab("library"); }} open={tab === "saved" ? open : null} onOpen={setOpen} /></TabsContent>
            <TabsContent value="library"><Library preview={preview} open={tab === "library" ? open : null} onOpen={setOpen} /></TabsContent>
          </TabsPanels>
        </Tabs>
      )}
    </MusicViewport>
  );
}

/** Thanh nhỏ "Đang nghe thử · tên · ■" ở đáy màn trong lúc nghe thử. Bấm thân thanh mở chi tiết của chính bài đang nghe thử - cùng `onOpen` mà dòng bài
 *  gọi; nút ■ chỉ dừng nghe thử. Thanh có chân trang riêng: không lớp nào của nó được `pointer-events-none` (luật L12, scripts/ui_parity_rules.py),
 *  nên cú bấm vào chỗ trống / phần đệm của thanh không lọt xuống dòng bài nằm dưới. Tên đọc của nút thân thanh là chính dòng chữ (trạng thái Đang đệm /
 *  Đã tạm dừng / Đang nghe thử · tên bài), gợi ý "Mở" nằm ở mô tả - như Qt (Accessible.description) và Android (onClickLabel). Tên bài dài xuống dòng,
 *  không cắt. */
export function PreviewBar({ preview, onOpen, docked = false }: { preview: LibraryPreview; onOpen: (link: string) => void; docked?: boolean }) {
  const playing = preview.playing;
  return (
    <>
    {preview.error ? <InlineError message={preview.error} onRetry={preview.retry} /> : null}
    <MotionPresence open={playing !== null} className={docked ? "z-10 pb-3 pt-4" : "sticky bottom-3 z-10 mt-4"}>
      <div role="status" data-preview-bar className="mx-auto flex max-w-[560px] items-center gap-1 rounded-cover border border-line bg-panel py-1 pl-1 pr-2 shadow-float">
        <button type="button" data-preview-open onClick={() => { if (playing) onOpen(playing.link); }}
          aria-description={S.s_mo_741bd2c2}
          className="press flex min-h-10 min-w-0 flex-1 items-center gap-3 rounded-control px-3 py-1 text-left outline-none transition-colors duration-motion-fast hover:bg-hover focus-visible:ring-2 focus-visible:ring-focus">
          <Music2 aria-hidden className="size-4 shrink-0 text-accent-text" />
          <span className="min-w-0 flex-1 break-words text-sm">
            <span className="text-fg-2">{preview.loading ? S.s_buffering : preview.paused ? S.s_music_paused : S.s_dang_nghe_thu_f1fb4cba}</span>
            {playing?.title ? <span className="font-medium"> · {playing.title}</span> : null}
          </span>
        </button>
        <IconButton size="sm" label={S.s_dung_nghe_thu_41a2925b} icon={Square} onClick={preview.stop} />
      </div>
    </MotionPresence>
    </>
  );
}

function useOnline(): boolean {
  const [online, setOnline] = useState(() => typeof navigator === "undefined" || navigator.onLine !== false);
  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => { window.removeEventListener("online", up); window.removeEventListener("offline", down); };
  }, []);
  return online;
}

function Saved({ preview, onBrowse, open, onOpen }: { preview: LibraryPreview; onBrowse: () => void; open: string | null; onOpen: (link: string | null) => void }) {
  const { data, isLoading, error, refetch } = useLibrary(NO_FILTERS, true);
  const online = useOnline();
  const { data: downloads } = useDownloads();
  const { data: meta } = useLibraryMeta();
  return (
    <div className="space-y-10">
      <section aria-label={S.s_da_luu_6379aeba} className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          {<Presence>{savedSummary(data?.saved) && <p className="text-sm text-fg-2">{savedSummary(data?.saved)}</p>}</Presence>}
        </div>
        {isLoading ? (
          <ContentSkeleton />
        ) : error && !data ? (
          <InlineError message={S.s_chua_tai_duoc_kho_nhac_9577b7c7} onRetry={() => void refetch()} />
        ) : data?.tracks.length ? (
          <ul aria-label={S.s_da_luu_6379aeba}>
            {data.tracks.map((track) => (
              <TrackRow key={track.link} track={track} preview={preview} downloads={downloads} online={online} styles={meta?.styles} onOpen={onOpen} />
            ))}
          </ul>
        ) : (
          <EmptyState icon={Music2} title={S.s_chua_luu_bai_nao_6e7558df} className="py-6"
            action={<Button variant="primary" onClick={onBrowse}>{S.s_kho_nhac_94affa81}</Button>}>{S.s_bai_da_tai_nghe_duoc_khi_khong_co_mang_ca12f3db}</EmptyState>
        )}
      </section>
      {/* "Nhạc của tôi" (nhạc tự nhập) là một phần của "Đã lưu": cùng thành phần trước đây nằm ở Cài đặt (gộp làm một, không bản sao). */}
      <MyMusicSection />
      <TrackSheet link={open} onClose={() => onOpen(null)} preview={preview} />
    </div>
  );
}

/** Kho nhạc ở chế độ chọn cho một đoạn: "Dùng" ghim bài cho đoạn qua đúng đường của "Đổi bài" (useBookMusic), "Không tự chọn bài này" =
 *  bỏ bài cho cuốn này (cơ chế "Bài đã bỏ" sẵn có của tab Nhạc). */
function PickerLibrary({ preview, picking, open, onOpen }: {
  preview: LibraryPreview; picking: { book: string; scene: string }; open: string | null; onOpen: (link: string | null) => void;
}) {
  const navigate = useNavigate();
  const client = useQueryClient();
  const [closeSheet, setCloseSheet] = useState(0);
  const { change } = useBookMusic(picking.book, () => {
    toast.success(S.s_da_chon_bai_cho_doan_nay_774deab2);
    onOpen(null);
    setCloseSheet((value) => value + 1);
    navigate(-1);
  });
  const ban = (link: string) => {
    void api(`/api/books/${picking.book}/music`, { method: "PUT", body: { ban: [link] } })
      .then(() => {
        void client.invalidateQueries({ queryKey: ["music-alternatives", picking.book] });
        toast(S.s_khong_tu_chon_02ae1742);
      })
      .catch((problem: Error) => toast.error(problem.message));
  };
  return <Library key={closeSheet} preview={preview} open={open} onOpen={onOpen} use={(link) => change.mutate({ pins: { [picking.scene]: link } })} ban={ban} busy={change.isPending} />;
}

function Library({ preview, open, onOpen, use, ban, busy }: {
  preview: LibraryPreview; open: string | null; onOpen: (link: string | null) => void; use?: (link: string) => void; ban?: (link: string) => void; busy?: boolean;
}) {
  const [params] = useSearchParams();
  const [filters, setFilters] = useState<LibraryFilters>(NO_FILTERS);
  const [text, setText] = useState(() => params.get("q") ?? ""); // "Xem trong kho" từ bài đang phát: tìm sẵn tên bài
  const query = useDeferredValue(text);
  const effective = useMemo(() => ({ ...filters, q: query }), [filters, query]);
  const { data, isLoading, error, refetch, isFetching } = useLibrary(effective);
  const { data: meta } = useLibraryMeta();
  const { data: downloads } = useDownloads();
  const { save } = useSaveTracks();
  const online = useOnline();
  const set = (patch: Partial<LibraryFilters>) => setFilters((old) => ({ ...old, ...patch }));
  const playlist = meta?.playlists.find((item) => item.id === filters.playlist);
  const tracks = data?.tracks ?? [];
  return (
    <div className="space-y-4">
      <Reveal when={!online}><p role="status" className="flex items-center gap-2 text-sm text-fg-2"><CircleAlert aria-hidden className="size-4" />{S.s_mat_mang_chi_nghe_thu_duoc_bai_da_tai_cab0d6f8}</p></Reveal>
      <label className="relative block">
        <span className="sr-only">{S.s_tim_trong_kho_nhac_b9972ac9}</span>
        <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-fg-2" />
        <input
          type="search" value={text} onChange={(event) => setText(event.target.value)} placeholder={S.s_tim_ten_bai_nguoi_sang_tac_fdee04f4}
          aria-label={S.s_tim_trong_kho_nhac_b9972ac9}
          className="h-[44px] w-full rounded-control bg-sunken pl-10 pr-12 text-sm outline-none placeholder:text-fg-2 focus:ring-2 focus:ring-focus [&::-webkit-search-cancel-button]:hidden"
        />
        {<Presence>{text && <IconButton size="sm" label={S.s_bo_loc_74de0064} icon={X} onClick={() => setText("")} className="absolute right-1.5 top-1/2 -translate-y-1/2" />}</Presence>}
      </label>
      <div role="group" aria-label={S.s_loc_kho_nhac_6c590fb5} className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none]">
        <ChipMenu label={S.s_danh_sach_phat_26862e10} value={filters.playlist} onChange={(value) => set({ playlist: value })}
          options={(meta?.playlists ?? []).map((item) => ({ value: item.id, label: item.name }))} />
        <ChipMenu label={S.s_phong_cach_d80ae8d9} value={filters.style} onChange={(value) => set({ style: value })}
          options={(meta?.styles ?? []).map((item) => ({ value: item.id, label: item.label }))} />
        <ChipMenu label={S.s_cam_xuc_05c1aee0} value={filters.emotion} onChange={(value) => set({ emotion: value })}
          options={(meta?.emotions ?? []).map((item) => ({ value: item.id, label: item.label }))} />
        <ChipMenu label={S.s_nhip_8a75919d} value={filters.tempo} onChange={(value) => set({ tempo: value as LibraryFilters["tempo"] })} options={TEMPO_OPTIONS} />
        <ChipMenu label={S.s_do_dai_5e055f59} value={filters.length} onChange={(value) => set({ length: value as LibraryFilters["length"] })} options={LENGTH_OPTIONS} />
        <button type="button" aria-pressed={filters.downloaded} onClick={() => set({ downloaded: !filters.downloaded })} className={chipClass(filters.downloaded)}>
          {S.s_da_tai_b7362bbf}
        </button>
      </div>
      <div className="flex min-h-10 flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p className="flex items-center gap-2 text-sm text-fg-2" aria-live="polite">
          {S.s_0_bai_1e392237(data?.count ?? 0)}
          {<Presence>{savedSummary(data?.saved) && <span>· {savedSummary(data?.saved)}</span>}</Presence>}
          <Reveal when={isFetching}><Loader2 aria-hidden className="size-3.5 animate-spin" /></Reveal>
        </p>
        <div className="flex items-center gap-2">
          <Reveal when={filtering(filters)}><Button size="sm" onClick={() => setFilters(NO_FILTERS)}>{S.s_bo_loc_74de0064}</Button></Reveal>
          {<Presence>{playlist && data && data.missingBytes > 0 && (
            <Button size="sm" variant="primary" icon={Download} loading={save.isPending} disabled={!online}
              onClick={() => save.mutate(tracks.filter((track) => !track.downloaded).map((track) => track.link))}>
              {S.s_tai_ca_danh_sach_0_63e52378(formatSize(data.missingBytes))}
            </Button>
          )}</Presence>}
        </div>
      </div>
      {isLoading ? (
        <ContentSkeleton count={6} />
      ) : (error && !data) || data?.error ? (
        <InlineError message={data?.error || S.s_chua_tai_duoc_kho_nhac_9577b7c7} onRetry={() => void refetch()} />
      ) : tracks.length ? (
        <div role="list" aria-label={S.s_kho_nhac_94affa81}>
          <Windowed
            memory="music-library"
            items={tracks}
            estimate={64}
            row={(track) => (
              <TrackRow key={track.link} track={track} preview={preview} downloads={downloads} online={online} styles={meta?.styles} onOpen={onOpen}
                onUse={use} as="div" />
            )}
          />
        </div>
      ) : (
        <EmptyState icon={Music2} title={S.s_khong_co_bai_nao_hop_5b5b11b5}
          action={filtering(filters) || text ? <Button onClick={() => { setFilters(NO_FILTERS); setText(""); }}>{S.s_bo_loc_74de0064}</Button> : undefined} />
      )}
      <TrackSheet link={open} onClose={() => onOpen(null)} preview={preview} onUse={use} onBan={ban} busy={busy} />
    </div>
  );
}

function chipClass(active: boolean): string {
  return cn(
    "press inline-flex h-10 shrink-0 items-center gap-1 whitespace-nowrap rounded-control px-4 text-sm font-medium transition-colors duration-motion-fast touch-reach",
    active ? "bg-accent text-accent-ink" : "bg-hover text-fg-2 hover:text-fg",
  );
}

/** Một chip lọc: chạm mở danh sách chọn ("Tất cả" + các mục); đang lọc thì chip mang tên mục đã chọn và đổi màu. */
function ChipMenu({ label, value, onChange, options }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly { value: string; label: string }[];
}) {
  const chosen = options.find((option) => option.value === value);
  return (
    <DropdownMenu.Root modal={false}>
      <DropdownMenu.Trigger asChild>
        <button type="button" aria-label={chosen ? `${label}: ${chosen.label}` : label} className={chipClass(Boolean(chosen))}>
          {chosen ? chosen.label : label}
          <ChevronDown aria-hidden className="ink-end [--icon-w:16px] size-4" />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="start" sideOffset={4} collisionPadding={12} className="z-50 max-h-[min(420px,var(--radix-dropdown-menu-content-available-height))] min-w-48 overflow-y-auto overscroll-contain rounded-cover border border-line bg-panel p-2 shadow-float">
          <DropdownMenu.Label className="px-3 py-2 text-xs font-medium text-fg-2">{label}</DropdownMenu.Label>
          <DropdownMenu.RadioGroup value={value} onValueChange={onChange}>
            {[{ value: "", label: S.s_tat_ca_49c73a31 }, ...options].map((option) => (
              <DropdownMenu.RadioItem key={option.value || "all"} value={option.value}
                className="flex min-h-[44px] cursor-default items-center gap-3 rounded-control px-3 text-sm outline-none data-[highlighted]:bg-hover data-[state=checked]:text-accent-text">
                <SelectionMark selected={value === option.value} />{option.label}
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

/** Một dòng bài: nút nghe thử · tên · người sáng tác · thời lượng · chip phong cách · trạng thái tải (nút tải / vòng % / đã tải). Chạm
 *  dòng mở chi tiết. Chế độ chọn: thêm nút "Dùng". Mất mạng: bài chưa tải mờ nút nghe thử. */
export function TrackRow({
  track,
  preview,
  downloads,
  online,
  onOpen,
  onUse,
  as: Item = "li",
  nested = false,
}: {
  track: LibraryTrack;
  preview: LibraryPreview;
  downloads: DownloadState | undefined;
  online: boolean;
  styles?: { id: string; label: string }[];
  onOpen: (link: string) => void;
  onUse?: (link: string) => void;
  as?: "li" | "div";
  /** Hàng nằm trong một `<li>` của danh sách khác (Nhạc trong sách) - khi ấy chính nó không phải mục danh sách. */
  nested?: boolean;
}) {
  const { save, cancel } = useSaveTracks();
  const load = loadOf(track, downloads);
  const previewing = preview.playing?.link === track.link;
  const playable = online || track.downloaded;
  const title = track.title || S.s_bai_nay_d9683a01;
  return (
    <Item role={Item === "div" && !nested ? "listitem" : undefined} className="flex min-h-16 flex-wrap items-center gap-2 border-b border-line py-2 last:border-b-0">
      <MusicArt track={track} />
      <IconButton
        label={previewing && preview.loading ? S.s_buffering : previewing && !preview.paused ? S.s_tam_dung_67635815 : S.s_nghe_thu_fa024065}
        icon={previewing && !preview.paused ? Pause : Play}
        pending={previewing && preview.loading}
        aria-pressed={previewing}
        disabled={!playable}
        onClick={() => preview.toggle(track)}
        className={cn("music-row-preview", previewing && "text-accent-text")}
      />
      <button type="button" onClick={() => onOpen(track.link)} className="relative min-w-0 flex-1 rounded-control py-2 pr-5 text-left outline-none focus-visible:ring-2 focus-visible:ring-focus">
        <ChevronRight aria-hidden className="ink-end absolute right-0 top-2.5 size-4 text-fg-3" />
        <span className="line-clamp-2 text-sm font-medium">{title}</span>
        <DotJoin singleLine className="mt-1 text-xs text-fg-2" parts={[track.creator, load.kind === "failed" ? <span className="text-danger">{S.s_chua_tai_xong_b257419d}</span> : load.kind === "loading" && load.percent !== null ? <TickingValue>{S.s_dang_tai_0_e9a97892(load.percent)}</TickingValue> : typeof track.duration === "number" ? <TickingValue>{formatClock(track.duration)}</TickingValue> : null]} />
      </button>
      {<Presence>{onUse && <Button size="sm" variant="ghost" onClick={() => onUse(track.link)}>{S.s_dung_7927ca4e}</Button>}</Presence>}
      <DownloadControl load={load} online={online} busy={save.isPending || cancel.isPending}
        onSave={() => save.mutate([track.link])} onStop={() => cancel.mutate([track.link])} />
      {/* Thanh nghe bắt đầu dưới nút nghe thử (ảnh 40 + khe 8), như Qt và điện thoại. */}
      <Reveal when={previewing}><div className="basis-full pl-12"><ListeningProgress preview={preview} /></div></Reveal>
    </Item>
  );
}

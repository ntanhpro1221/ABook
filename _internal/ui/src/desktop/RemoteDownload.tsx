import { S } from "../shared/strings.generated";
import { MotionRegion } from "@/shared/MotionRegion";
import * as DropdownMenu from "@/shared/DropdownMenu";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, CircleCheck, Download, Square } from "lucide-react";
import { useEffect, useRef } from "react";
import { toast } from "@/shared/toast";
import type { ListenBook } from "@/listen/model";
import { cn } from "@/shared/cn";
import { endSentence } from "@/shared/format";
import { spokenProgress } from "@/shared/progressSpeech";
import { Button, LiveText, Progress } from "@/shared/ui";
import { api } from "@/studio/api";
import { downloadFraction, downloadMenuLabel, downloadNote, type RemoteDownload } from "./remoteDownloadState";

// "Tải về máy" cho sách "Trên máy khác" trên máy tính - như mục "Tải về máy" của điện thoại (android/App.tsx DownloadMenuItem):
// tải nền cả cuốn, xem tiến độ ngay dưới tên sách, dừng / tải tiếp được; xong thì nghe được cả khi máy kia tắt.

const MENU_ITEM = "flex h-auto cursor-default items-start gap-2 rounded-control px-2 py-2 text-sm outline-none data-[disabled]:opacity-60 data-[highlighted]:bg-hover";

function computerOf(book: ListenBook): string {
  return book.remote && typeof book.remote === "object" ? book.remote.computer : "";
}

function useRemoteDownload(book: ListenBook) {
  const client = useQueryClient();
  const key = ["listen", "download", book.id];
  const query = useQuery({
    queryKey: key,
    queryFn: () => api<RemoteDownload>(`/api/listen/books/${book.id}/download`),
    // Đang tải: xem tiến độ mỗi giây. Đứt vì mất kết nối: hỏi mỗi vài giây - máy chủ tự tải tiếp khi máy kia trả lời lại.
    refetchInterval: (current) => (current.state.data?.state === "running" ? 1000 : current.state.data?.state === "failed" && current.state.data.retry ? 8000 : false),
  });
  const start = useMutation({
    mutationFn: () => api<RemoteDownload>(`/api/listen/books/${book.id}/download`, { method: "POST" }),
    onSuccess: (status) => {
      client.setQueryData(key, status);
      toast(S.s_dang_tai_ve_may_abb61c38);
    },
    onError: (error: Error) => toast.error(S.s_chua_tai_duoc_33a159b7, { description: error.message }),
  });
  const cancel = useMutation({
    mutationFn: () => api<RemoteDownload>(`/api/listen/books/${book.id}/download`, { method: "DELETE" }),
    onSuccess: (status) => client.setQueryData(key, status),
  });
  // Tải xong (hay hỏng) khi người dùng đang ở trang sách: báo một lần. Dòng tình trạng và mục menu đang mở cùng theo một lần tải (mỗi chỗ một hook):
  // chung một mã thông báo nên lần báo thứ hai thay đúng thông báo ấy, không chồng hai cái giống hệt.
  const previous = useRef(query.data?.state);
  useEffect(() => {
    const now = query.data?.state;
    const id = `remote-download-${book.id}`;
    if (previous.current === "running" && now === "done") {
      toast.success(S.s_da_tai_0_ve_may_b9892c92(book.title), { id });
    } else if (previous.current === "running" && now === "failed") {
      const kept = (query.data?.bytesDone ?? 0) > 0 ? S.s_phan_da_tai_van_giu_tren_may_nay_79d4dcb7 : "";
      toast.error(S.s_chua_tai_xong_ve_may_c8e88833, { id, description: `${endSentence(query.data?.error || S.s_0_khong_tra_loi_412cfadc(computerOf(book) || S.s_may_kia_642728b8))}${kept}` });
    }
    previous.current = now;
  }, [query.data?.state, query.data?.error, book]);
  return { status: query.data, start: () => start.mutate(), cancel: () => cancel.mutate(), busy: start.isPending || cancel.isPending };
}

/** Mục trong menu của sách "Trên máy khác": tải về / dừng tải / đã tải (mờ đi). */
export function RemoteDownloadButton({ book }: { book: ListenBook }) {
  const { status, start, cancel, busy } = useRemoteDownload(book);
  const { label, disabled } = downloadMenuLabel(status, computerOf(book));
  return <Button size="sm" disabled={disabled || busy} loading={busy}
    onClick={status?.state === "running" ? cancel : start}>{label}</Button>;
}

export function RemoteDownloadMenuItem({ book }: { book: ListenBook }) {
  const { status, start, cancel, busy } = useRemoteDownload(book);
  const { label, hint, disabled } = downloadMenuLabel(status, computerOf(book));
  const Icon = status?.state === "running" ? Square : status?.state === "done" ? CircleCheck : Download;
  return (
    <DropdownMenu.Item disabled={disabled || busy} onSelect={status?.state === "running" ? cancel : start} className={MENU_ITEM}>
      <MotionRegion as="span"><Icon className="mt-line-icon size-4 shrink-0" /></MotionRegion>
      <MotionRegion as="span" className="min-w-0" motionKey={[label, hint]}>
        <span className="block">{label}</span>
        <span className="block text-xs text-fg-3">{hint}</span>
      </MotionRegion>
    </DropdownMenu.Item>
  );
}

/** Dòng tình trạng dưới tên sách: đang tải bao nhiêu (kèm nút dừng), đã xong, hay đã dừng / hỏng (kèm nút tải tiếp). */
export function RemoteDownloadStatus({ book }: { book: ListenBook }) {
  const { status, start, cancel, busy } = useRemoteDownload(book);
  const note = downloadNote(status, computerOf(book));
  if (!status || !note) return <MotionRegion />;
  const Icon = note.tone === "error" ? CircleAlert : note.tone === "done" ? CircleCheck : Download;
  return (
    <MotionRegion as="div"
      role="status"
      className={cn(
        "mt-2 max-w-md rounded-cover px-3 py-2 text-xs max-sm:mx-auto max-sm:text-left",
        note.tone === "error" ? "bg-danger-soft text-danger" : "bg-info-soft text-info",
      )}
    >
      <p className="inline-flex items-center gap-2 font-medium">
        <Icon className="size-3.5 shrink-0" />{" "}
        {note.tone === "running" ? <LiveText shown={note.title} spoken={spokenProgress(S.s_dang_tai_ve_may_abb61c38, downloadFraction(status))} /> : note.title}
      </p>
      {note.detail && <p className="mt-1 text-pretty">{note.detail}</p>}
      {note.tone === "running" && <Progress value={downloadFraction(status)} indeterminate={status.bytes <= 0 && status.files <= 0} size="xs" className="mt-2" label={S.s_dang_tai_ve_may_abb61c38} />}
      {note.action && (
        <Button
          size="sm"
          variant="ghost"
          className="mt-2"
          icon={note.action === "cancel" ? Square : Download}
          loading={busy}
          onClick={note.action === "cancel" ? cancel : start}
        >
          {note.action === "cancel" ? S.s_huy_tai_1a9ff73d : S.s_tai_tiep_1efbd854}
        </Button>
      )}
    </MotionRegion>
  );
}

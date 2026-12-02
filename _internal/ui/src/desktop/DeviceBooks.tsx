import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import type { ListenBook } from "@/listen/model";
import { S } from "@/shared/strings.generated";
import { api } from "@/studio/api";
import { RemoteDownloadButton, RemoteDownloadStatus } from "./RemoteDownload";
import { InlineError } from "@/shared/ui";

/** Existing virtual books and download jobs, grouped by the paired device identity. */
export function DeviceBooks({ device }: { device: string }) {
  const { data, error, refetch } = useQuery({ queryKey: ["devices", "library"], queryFn: async () => {
    const books = await api<ListenBook[]>("/api/listen/library");
    if (!Array.isArray(books)) throw new Error(S.s_chua_mo_duoc_danh_sach_92a6ce82);
    return books;
  }, refetchInterval: 5000 });
  const books = (Array.isArray(data) ? data : []).filter(book => typeof book.remote === "object" && book.remote?.device === device);
  if (error && !books.length) return <InlineError message={(error as Error).message} onRetry={() => void refetch()} />;
  if (!books.length) return null;
  return <div className="w-full space-y-2" aria-label={S.s_thu_vien_58145555}>
    <h4 className="text-sm font-medium">{S.s_thu_vien_58145555}</h4>
    <ul className="space-y-3">{books.map(book => <li key={book.id} className="space-y-1">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link to={`/book/${book.id}`} className="min-w-0 break-words text-sm text-accent-text hover:underline">{book.title}</Link>
        <RemoteDownloadButton book={book} />
      </div>
      <RemoteDownloadStatus book={book} />
    </li>)}</ul>
  </div>;
}

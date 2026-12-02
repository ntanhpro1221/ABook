import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { Button, Dialog, DialogActions } from "@/shared/ui";
import { S } from "@/shared/strings.generated";
import { toast } from "@/shared/toast";

interface RecordingChoice {
  title: string;
  keep: () => void;
  replace: () => Promise<void>;
}
const RecordingReview = createContext<(choice: RecordingChoice) => void>(() => {
  throw new Error("PackageRecordingReviewProvider is missing");
});
export const usePackageRecordingReview = () => useContext(RecordingReview);

/** Queue file-open events so every conflicting recording gets its own decision. */
export function PackageRecordingReviewProvider({ children }: { children: ReactNode }) {
  const [queue, setQueue] = useState<RecordingChoice[]>([]);
  const [busy, setBusy] = useState(false);
  const ask = useCallback((choice: RecordingChoice) => setQueue(current => [...current, choice]), []);
  const choice = queue[0];
  const close = () => setQueue(current => current.slice(1));
  const replace = async () => {
    if (!choice || busy) return;
    setBusy(true);
    try {
      await choice.replace();
      close();
    } catch (error) {
      toast.error(S.s_chua_thay_duoc_sach_8eebed8f, { description: (error as Error).message });
    } finally {
      setBusy(false);
    }
  };
  return <RecordingReview.Provider value={ask}>
    {children}
    <Dialog open={Boolean(choice)} onOpenChange={open => { if (!open && !busy) close(); }}
      title={choice?.title ?? ""} width="max-w-md"
      footer={<DialogActions>
        <Button variant="ghost" disabled={busy} onClick={() => { choice?.keep(); close(); }}>{S.s_giu_nguyen_1b550a12}</Button>
        <Button variant="danger" loading={busy} onClick={() => void replace()}>{S.s_thay_bang_file_nay_3140e07e}</Button>
      </DialogActions>}>
      <p>{S.s_chinh_sua_va_cho_nghe_cua_ban_van_duoc_giu_287783a6}</p>
    </Dialog>
  </RecordingReview.Provider>;
}

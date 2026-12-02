import type { ButtonHTMLAttributes, ComponentType, ReactNode, Ref } from "react";
import { cn } from "@/shared/cn";
import { MotionRegion } from "@/shared/MotionRegion";
import { PendingIndicator } from "@/shared/PendingIndicator";
import { busyClick } from "@/shared/ui";
import { usePendingAction } from "@/shared/usePendingAction";

// Nút phụ có nhãn (docs/DESIGN.md mục 6b): biểu tượng trơn ở trên, nhãn nhỏ ở dưới - MỘT kiểu cho hàng phụ của trang sách (Đọc · Tìm · Từ đầu ·
// Thêm) và của trình phát (Tốc độ · Hẹn giờ · Chương). Không viền, không nền: chỉ nền nhạt khi rê / chạm, thu 0,97 khi nhấn.

type IconType = ComponentType<{ className?: string; strokeWidth?: number }>;

// [.slot-row_&]:w-max: nút đầu/cuối của hàng nằm trong span display:contents (Presence/MotionRegion) nên `.slot-row > *` (width:max-content)
// không tới được nút - nút co về min-content trong rãnh 0 và nhãn đầu mút gãy dòng ("Tốc / độ") ở chữ lớn.
export const ACTION_BUTTON =
  "inline-flex min-h-[3.5rem] min-w-[min(4rem,var(--slot-cap,4rem))] [.slot-row_&]:w-max shrink-0 select-none flex-col items-center justify-center gap-1 rounded-control px-2 py-2 transition-[transform,color,background-color,opacity] duration-motion-fast hover:bg-hover hover:text-fg active:scale-[0.97] disabled:pointer-events-none disabled:opacity-40";
/** Ô biểu tượng: cao cố định để chữ thay biểu tượng ("1,15×") không làm nhãn dưới nhảy. */
export const ACTION_GLYPH = "inline-grid h-6 min-w-6 place-items-center text-body font-medium leading-none";
/** Nhãn: trong hàng slot-row, nút giữa nhận --label-cap (styles.css) để gãy dòng ở chữ lớn; min-w-min để một từ dài ("Chương") không bao giờ
 *  tràn lệch về một phía mà nới hộp ra - nút canh giữa trên tâm của nó nên mực vẫn đứng giữa. */
export const ACTION_LABEL = "min-w-min max-w-[var(--label-cap,none)] text-center text-xs font-medium leading-none";

export function actionTone(active?: boolean): string {
  return active ? "text-accent-text" : "text-fg-2";
}

export function ActionButton({
  icon: Icon,
  label,
  glyph,
  glyphKey,
  active,
  className,
  onClick,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  ref?: Ref<HTMLButtonElement>;
  icon?: IconType;
  /** Nhãn thấy dưới biểu tượng (1-2 chữ). Tên đọc màn hình đặt bằng aria-label nếu cần nói thêm (phải chứa nhãn này). */
  label: ReactNode;
  /** Thay biểu tượng (vd "1,15×"). */
  glyph?: ReactNode;
  /** Chữ thay biểu tượng chỉ có số ("1,15×"): số không vào dấu đổi nội dung của MotionRegion - đưa giá trị làm khoá mờ chéo. */
  glyphKey?: unknown;
  active?: boolean;
}) {
  // Như Button: hành động trả promise (vd "Từ đầu" chờ trình phát nạp) giữ nút ở trạng thái chờ tới khi xong.
  const action = usePendingAction(onClick);
  return (
    <button type="button" className={cn(ACTION_BUTTON, actionTone(active), className)} aria-busy={action.pending || undefined}
      aria-disabled={action.pending || undefined} onClick={busyClick(action.pending, action.invoke)} {...rest}>
      <MotionRegion as="span" aria-hidden className={ACTION_GLYPH} motionKey={glyphKey}>
        <PendingIndicator pending={action.pending}>{glyph ?? (Icon ? <Icon className="size-5" strokeWidth={2} /> : null)}</PendingIndicator>
      </MotionRegion>
      <MotionRegion as="span" className={ACTION_LABEL} motionKey={typeof label === "string" ? label : undefined}>{label}</MotionRegion>
    </button>
  );
}

import { expect, it } from "vitest";
import { runInNewContext } from "node:vm";
import qtScript from "../../../desktop_qt/qml/ScriptLogic.js?raw";
import qtStrings from "../../../desktop_qt/qml/UiStrings.js?raw";
import { scriptEmptyTitle } from "./ScriptTab";
import { S } from "@/shared/strings.generated";

const strings = runInNewContext(qtStrings.replace(/^\.pragma.*$/gm, "") + "\nthis");
const qt = runInNewContext(qtScript.replace(/^\.(?:import|pragma).*$/gm, "") + "\n({emptyTitle, emptyText})", { S: strings }) as {
  emptyTitle: (who: string | null, label: string, filter: string, empty: boolean) => string;
  emptyText: (who: string | null, filter: string, empty: boolean) => string;
};

it.each([null, "GUEST"])("does not call an unanalyzed chapter narration or a clean review: %s", who => {
  for (const filter of ["all", "doubt"]) {
    expect(scriptEmptyTitle(0, who, "Guest", filter)).toBe(S.s_chua_co_kich_ban_0692980e);
    expect(qt.emptyTitle(who, "Guest", filter, true)).toBe(S.s_chua_co_kich_ban_0692980e);
    expect(qt.emptyText(who, filter, true)).toBe(S.s_kich_ban_hien_ra_khi_may_da_phan_tich_xong_6fe414dd);
  }
});
it("keeps the distinct empty filter states for an analyzed chapter", () => {
  expect(scriptEmptyTitle(3, null, "", "all")).toBe(S.s_chuong_nay_chi_co_loi_ke_39589983);
  expect(scriptEmptyTitle(3, null, "", "doubt")).toBe(S.s_may_khong_nghi_cau_nao_trong_chuong_nay_89a0a346);
  expect(scriptEmptyTitle(3, "GUEST", "Guest", "all")).toContain("Guest");
  expect(qt.emptyTitle(null, "", "all", false)).toBe(scriptEmptyTitle(3, null, "", "all"));
});

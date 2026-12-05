import { renderToString } from "react-dom/server";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { Script } from "./model";

// Rendering chapter text must not initialize library navigation or playback.
// These throwing factories also reject transitive imports of either runtime.
vi.mock("./LibraryScreen", () => { throw new Error("Text rendering imported library navigation"); });
vi.mock("./player", () => { throw new Error("Text rendering imported the playback runtime"); });

// Soát a31 A5: mỗi câu của trình đọc chương là <span role="button"> - chương 22.000 câu thành 22.000 "nút", trình đọc màn hình đọc "nút"
// trước từng câu. Giờ: đoạn là <p>, câu là chữ thường; một câu nhận Tab (mũi tên đi tiếp) và mang lời chỉ cách dùng phím.

beforeAll(() => {
  const globals = globalThis as unknown as Record<string, unknown>;
  globals.window ??= Object.assign(new EventTarget(), {
    location: { search: "", hash: "", pathname: "/", origin: "http://127.0.0.1" },
    matchMedia: () => ({ matches: false, addEventListener: () => undefined, removeEventListener: () => undefined }),
  });
});

const segment = (id: number, paragraph: number, text: string, kind = "narration") =>
  ({ id, paragraph, text, kind, speaker: "", start: id, end: id + 1, status: "verified" });
const script: Script = {
  chapterId: 1,
  title: "Chương 1",
  timed: true,
  duration: 6,
  segments: [segment(0, 0, "Chương 1", "heading"), segment(1, 1, "Câu một."), segment(2, 1, "Câu hai."), segment(3, 2, "Câu ba.")],
};

describe("trình đọc chương", () => {
  it("chỉ nhắc người nói ở đầu lượt, kể cả lượt qua ranh giới đoạn và nhóm 50 đoạn", async () => {
    const { ReadAlongText } = await import("./ReadAlongText");
    const speech = Array.from({ length: 52 }, (_, i) => ({ ...segment(i + 1, i + 1, "Lời thoại.", "dialogue"), speaker: "An" }));
    const run = { ...script, segments: [script.segments[0], ...speech,
      segment(53, 53, "Một câu dẫn."),
      { ...segment(54, 54, "Lời tiếp.", "dialogue"), speaker: "An" },
      { ...segment(55, 54, "Trả lời.", "dialogue"), speaker: "Bình" }] };
    const html = renderToString(<ReadAlongText script={run} playingIndex={52} focusIndex={52} speakers dimHeard headingClassName="" />);
    expect(html.match(/>An<\/span>/g)).toHaveLength(2);
    expect(html.match(/>Bình<\/span>/g)).toHaveLength(1);
    expect(html.match(/<h2[^>]*>/)?.[0]).not.toContain("text-fg-2");
  });
  it("câu không là nút; đoạn là <p>; chỉ câu đang chọn nhận Tab và có lời chỉ phím", async () => {
    const { ReadAlongText } = await import("./ReadAlongText");
    const html = renderToString(<ReadAlongText script={script} playingIndex={-1} focusIndex={2} onTap={() => undefined} headingClassName="" />);
    expect(html).not.toContain('role="button"');
    expect(html.match(/<p class="[^"]*text-pretty[^"]*">/g)).toHaveLength(2);
    expect(html.match(/tabindex="0"/g)).toHaveLength(1);
    const stop = html.match(/<span[^>]*tabindex="0"[^>]*>/)?.[0] ?? "";
    expect(stop).toContain('data-index="2"');
    const hint = stop.match(/aria-describedby="([^"]+)"/)?.[1];
    expect(hint).toBeTruthy();
    expect(html).toContain(`id="${hint}" class="sr-only">Mũi tên lên, xuống`);
  });

  it("không bấm được (không có onTap) thì không có lời chỉ phím", async () => {
    const { ReadAlongText } = await import("./ReadAlongText");
    const html = renderToString(<ReadAlongText script={script} playingIndex={-1} focusIndex={1} headingClassName="" />);
    expect(html).not.toContain("aria-describedby");
    expect(html).not.toContain("sr-only");
  });
});

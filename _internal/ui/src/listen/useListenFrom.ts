import { useCallback } from "react";
import { S } from "../shared/strings.generated";
import { excerpt } from "@/shared/format";
import { usePlayListenBook } from "./LibraryScreen";
import type { ListenBook, ListenChapter, Script } from "./model";
import { usePlayer } from "./player";
import { estimatedStarts } from "./readAloud";
import { splitPieces, usableWords } from "./words";

/** Nghe từ một câu, hay từ đúng một chữ của câu (`word` >= 0). Sách nói đã căn chữ thì tới mốc của chữ, chưa căn thì đầu câu; chương đọc to báo cho
 *  bộ máy chữ nào (nó tự vào mốc chữ trong clip, hay đọc đoạn ấy trước rồi vào). Cuốn đang ở trình phát thì nhảy trong trình phát, không thì nạp. */
export function useListenFrom(bookId: string, book: ListenBook | undefined, chapter: ListenChapter | undefined, script: Script | undefined) {
  const player = usePlayer();
  const playBook = usePlayListenBook();
  // Chương chỉ có chữ mà máy có giọng đọc: giọng máy đọc (listen/readAloud.ts).
  const canSpeak = chapter?.state === "text" && chapter.speech === true;
  const canListen = Boolean(script && (script.timed || canSpeak));
  // Giây bắt đầu để hiện mốc; chương chữ gửi thêm segment/word để giữ đúng câu khi giọng hoặc độ dài clip thay đổi.
  const startOf = useCallback(
    (sentence: number): number | null => {
      const start = script?.segments[sentence]?.start;
      if (start !== null && start !== undefined) return start;
      return canSpeak && script?.segments[sentence] ? estimatedStarts(script.segments)[sentence] : null;
    },
    [canSpeak, script],
  );
  const listenFrom = (sentence: number, word = -1): boolean => {
    const segment = script?.segments[sentence];
    const start = startOf(sentence);
    if (!chapter || !segment || start === null || !canListen) return false;
    const spans = word >= 0 ? usableWords(segment.text, segment.words) : null;
    const at = spans ? spans[word][0] / 1000 : start;
    const target = canSpeak ? { segment: sentence, word: Math.max(0, word) } : undefined;
    let offset = 0;
    if (word >= 0) for (const piece of splitPieces(segment.text)) { if (piece.word === word) break; offset += piece.text.length; }
    const note = S.s_nghe_tu_0_f0b6b997(excerpt(segment.text.slice(offset)));
    if (player.track?.bookId === bookId) player.jumpTo(chapter.id, at, note, target);
    else if (book) void playBook(book, chapter.id, at, { word: target });
    else return false;
    return true;
  };
  return { canSpeak, canListen, listenFrom };
}


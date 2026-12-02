from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from . import book_paths, narrator_sections
from .analysis import (
    LOCAL_SPEAKER_REQUEST_PREFIX,
    _canonical_speaker,
    _explicit_speaker_attribution,
    is_local_speaker,
    is_vietnamese_syllable,
    local_speaker_display,
    local_speaker_label,
    normalize_local_label,
    opens_a_new_turn,
    strip_japanese_honorific,
)
from .first_person import addressed_names, introduced_names, is_name_answer, lead_in_speaker
from .database import (
    ProjectDB,
)
from .io_utils import slugify, stable_int
from .voice_catalog import (
    GENDER_FEMALE,
    GENDER_MALE,
    VIENEU_PRESETS,
    auto_rank,
    casting_preset_priority,
    casting_presets,
    preset_by_name,
    ENGINE_VIENEU,
    ENGINE_VOICES,
    engine_voice,
)


LOCAL_SPEAKER_CONTINUITY_MAX_SEGMENT_GAP = 12
LOCAL_CHILD_LABEL_PREFIXES = (
    "cậu bé",
    "cô bé",
    "đứa bé",
    "đứa trẻ",
    "trẻ em",
    "trẻ nhỏ",
)
LOCAL_LABEL_STOPWORDS = {"mac", "nguoi"}
CROWD_DIALOGUE_BLOCK_MAX_SEGMENTS = 8
CROWD_ATTRIBUTION_PATTERN = re.compile(
    r"(?:người dân|dân nghèo|dân chúng|đám đông|mọi người).{0,180}"
    r"(?:gào|hét|hô|la|thét|kêu)",
    flags=re.IGNORECASE,
)
LEGACY_PERSONALITY_PREFIX_PATTERN = re.compile(
    r"^personality=([^;=\r\n]{1,160})(?:;|$)"
)


# Một đại từ không phải một nhân vật: `build_registry_and_cast` đẩy mọi dòng có tên là đại từ
# vào nhóm vô danh thay vì cast như một người. Nó làm việc ấy đúng - `Tôi` ở alpha55 **không**
# có dòng `characters` nào, 33 câu của nó đọc bằng giọng nhóm vô danh.
#
# `me` thêm vào 2026-09-15 vì đúng cái lỗ ấy: cuốn 1 kể ở ngôi thứ nhất và mô hình khai người
# nói là `ME` (tiếng Anh) cho **94 câu** thoại của chính nhân vật chính. "me" không nằm ở đây
# nên `ME` thành một nhân vật đầy đủ - `characters` có dòng riêng, `importance='main'`, 54 lần
# nhắc - và ở lô 8 nó còn **chia giọng với JAKE**. Đo trên cả hai cuốn: thêm những mục dưới đây
# chặn đúng **một** cái tên, `ME`; `tao`, `tui`, `tớ`, `chúng tôi`, `chúng mình` không khớp gì
# hôm nay và ở đây để lần sau khỏi phải sửa lại.
#
# `me` là tiếng Anh, nhưng một nhãn **toàn bộ** là "me" thì không bao giờ là tên người trong một
# cuốn tiếng Việt, và phép so này chỉ so với toàn bộ nhãn (`normalize_name`).
#
# Tiếng xưng hô ngôi thứ ba tiếng Việt (`bà`, `ông`, `cha`, `mẹ`) **không** ở đây: chúng là một
# NGƯỜI THẬT chưa được gọi tên - đọc ca thật, `BÀ` ở chương 21 cuốn 1 là người đàn bà giả làm
# mẹ và 3 câu ấy đúng là lời của bà - nên chỗ của chúng là `GENERIC_SPEAKER_TRAITS` +
# `NPC_LOCAL:`, sau một phép đo còn thiếu (xem docs/OPTIMISATION_QUEUE.md).
PRONOUNS = {
    "hắn", "nàng", "cô ấy", "anh ấy", "ông ấy", "bà ấy", "người đó", "kẻ đó",
    "ta", "tôi", "mình", "chúng ta", "bọn họ",
    "me", "tao", "tui", "tớ", "chúng tôi", "chúng mình",
}
# Đại từ ngôi thứ nhất SỐ ÍT, tập con của `PRONOUNS`. Một cuốn kể ngôi thứ nhất có thể nói cho
# dự án biết "tôi" là ai (`voices.first_person_identity`), và khi ấy những nhãn này là lời của
# CHÍNH người ấy - xem `resolve_first_person_labels`.
#
# Số nhiều không ở đây: một câu mang nhãn `chúng ta` / `chúng tôi` / `bọn họ` không phải lời của
# một người, nên viết lại nó về một danh tính là sai. Ngôi thứ ba (`hắn`, `nàng`, `cô ấy`) càng
# không: đó là người khác, và chỗ của chúng vẫn là nhóm vô danh.
FIRST_PERSON_PRONOUNS = {"tôi", "ta", "mình", "tớ", "tao", "tui", "me"}
RESERVED_SPEAKERS = {"narrator": "NARRATOR", "unknown": "UNKNOWN"}
# Chức danh đứng TRƯỚC tên: "GIÁO SƯ GLAST" là Glast. Bộ đo LN 28-09 (Hướng dẫn sinh tồn 062): qwen3:8b ghi 10 câu của Glast
# là "GIÁO SƯ GLAST", các câu khác "Glast" - hai giọng, vì danh sách cũ chỉ có xưng hô gia đình và tước quý tộc. LN (và
# truyện Hàn, Trung) đầy chức danh học đường, hoàng tộc, quân đội, sư môn. Tên đứng sau vẫn phải là tên riêng viết La-tinh
# (`ASCII_PROPER_NAME_PATTERN`) VÀ đã là một nhãn khác (`_canonicalize...` chỉ gom về đại diện có sẵn) - hai chốt cũ giữ nguyên.
# Chức danh dài đứng trước chức danh ngắn cùng tiền tố ("cô giáo" trước "cô").
# Chức danh tiếng Anh (01-10): sách viết "giáo sư Glast" mà LoRA v8 gán nhãn "Professor Glast" (34 câu, Hướng dẫn sinh tồn
# 062) - model dịch chức danh khi viết nhãn; không gộp thì cùng một người hai giọng giữa các chương.
# 08-10: thêm "bác sĩ", "tướng quân", "thái tử", "trưởng lão" (Corpus: "Tướng quân Niên Phi", "Thái tử Jeremy", "Bác sĩ Tô
# Cách" - "bác sĩ" phải đứng trước "bác"). Tên có dấu sau chức danh: xem `_honorific_target`.
HONORIFIC_PREFIX_PATTERN = re.compile(
    r"^(?:assistant professor|associate professor|professor|headmaster|headmistress|principal|young master|young lady"
    r"|master|lady|lord|sir|dame|miss|mister|mrs\.?|mr\.?|ms\.?|dr\.?|doctor|captain|commander|general|colonel"
    r"|lieutenant|sergeant|prince|princess|king|queen|emperor|empress|duke|duchess|countess|count|baroness|baron"
    r"|marquess|marquis|earl|saint|father|sister|brother|elder|vice president|president|knight"
    r"|trợ lý giáo sư|phó giáo sư|giáo sư|hiệu trưởng|hiệu phó|giáo viên|cô giáo|thầy giáo|bác sĩ|tướng quân|thái tử"
    r"|trưởng lão|thầy|sư phụ|sư huynh|sư tỷ"
    r"|sư muội|sư đệ|tiền bối|học trưởng|học tỷ|tiểu thư|thiếu gia|công chúa|hoàng tử|hoàng đế|nữ hoàng|hoàng hậu"
    r"|quận chúa|điện hạ|bệ hạ|đội trưởng|thuyền trưởng|chỉ huy|thánh nữ|anh|chị|cô|dì|chú|bác|ông|bà|ngài|quý cô"
    r"|quý ông|bá tước|công tước|nam tước|tử tước|hầu tước|đức ngài)\s+(.+)$",
    flags=re.IGNORECASE,
)
ASCII_PROPER_NAME_PATTERN = re.compile(
    r"[A-Z][A-Za-z]*(?:[\s'-][A-Z][A-Za-z]*)*"
)

def normalize_name(name: str) -> str:
    return " ".join(name.strip().casefold().split())


def canonical_key(name: str) -> str:
    return normalize_name(name).upper()


def identity_key(name: str) -> str:
    """Key để hỏi "hai cách viết này có phải một người không": gạch dưới là khoảng trắng.

    Đo 2026-09-11: `NGUOI_TRA_LOI` xuất hiện 45 câu trong bốn project, tất cả tạo sau khi danh
    sách "đã biết" bắt đầu đưa `NGƯỜI TRẢ LỜI` đủ dấu vào prompt - Ollama thỉnh thoảng trả về
    bản ASCII nối bằng gạch dưới. `normalize_name` gộp khoảng trắng chứ không gộp gạch dưới, nên
    nó thành một người thứ hai với một giọng mới, ngay trong chương đúc lại để xoá đúng lỗi ấy.

    Cố ý KHÔNG đổi `normalize_name`: `NPC_LOCAL::...` và `ANONYMOUS_MALE` mang gạch dưới theo
    thiết kế, và `is_local_speaker` kiểm tiền tố `NPC_LOCAL::`. Chỉ hai chỗ gom danh tính dùng
    key này.
    """
    return normalize_name(name.replace("_", " "))


def _stripped_and_marks(name: str) -> tuple[str, tuple[tuple[int, str], ...]]:
    """Tên bỏ hết dấu, và danh sách (vị trí, dấu) đã bỏ - để so hai cách viết với nhau.

    Chỉ so được hai tên khi phần chữ cái trần của chúng giống nhau; khi ấy các dấu là thứ duy
    nhất khác, và câu hỏi thành: dấu của tên này có phải **tập con** dấu của tên kia không.
    """
    decomposed = unicodedata.normalize("NFD", identity_key(name))
    letters: list[str] = []
    marks: list[tuple[int, str]] = []
    for char in decomposed:
        if unicodedata.combining(char):
            marks.append((len(letters) - 1, char))
        else:
            letters.append(char)
    return "".join(letters), tuple(marks)


def dropped_marks_variant_of(loser: str, winner: str) -> bool:
    """`loser` có phải `winner` bị rơi bớt dấu không - và chỉ rơi, không đổi.

    Tiếng Việt phân biệt từ bằng dấu, nên gộp hai tên chỉ vì bỏ dấu ra giống nhau là sai:
    "MÁ" và "MÀ" là hai từ. Luật hẹp hơn: `loser` được coi là biến thể rơi dấu của `winner` khi
    chữ cái trần giống hệt **và** mọi dấu `loser` còn giữ đều nằm đúng vị trí trong `winner`
    **và** `winner` có nhiều dấu hơn. "THU LÃNH" so với "THỦ LÃNH": chữ trần giống, dấu ngã
    trên Ã có ở cả hai, `winner` thêm dấu hỏi - đúng là rơi. "MÁ" so với "MÀ": chữ trần giống,
    nhưng dấu sắc của "MÁ" không có trong "MÀ" - không phải rơi, là khác từ.

    Đo trên lô 2 và lô 3 (2026-09-10): hai cặp như thế, THỦ LÃNH / THU LÃNH và NGƯỜI TRẢ LỜI /
    NGUOI TRA LOI, và nguồn văn bản không chứa chuỗi nào trong số ấy - là nhãn Ollama tự đặt và
    rơi dấu ngẫu nhiên. Ở lô 3 bản rơi dấu đã thành bản trội (66 so với 32, 160 so với 46), vì
    `_known_summary` đưa bản nhiều lần hơn vào prompt kế tiếp và cái sai tự củng cố.
    """
    stripped_loser, marks_loser = _stripped_and_marks(loser)
    stripped_winner, marks_winner = _stripped_and_marks(winner)
    if stripped_loser != stripped_winner:
        return False
    if len(marks_winner) <= len(marks_loser):
        return False
    return set(marks_loser) <= set(marks_winner)


def merge_dropped_mark_variants(
    representatives: dict[str, str],
    counts: "Counter[str]",
) -> dict[str, str]:
    """Trỏ mọi cách viết rơi dấu về cách viết đủ dấu. Trả về {key thua: đại diện thắng}.

    Người thắng là bản **nhiều dấu nhất**, không phải bản nhiều lần nhất - vì số lần đã bị vòng
    phản hồi làm nhiễm: ở lô 3 NGUOI TRA LOI (rơi hết dấu) có 160 lần còn NGƯỜI TRẢ LỜI chỉ 46,
    và nếu chọn theo số lần thì bản sai sẽ thắng, rồi lô 4 lại thấy nó trong danh sách "đã
    biết" với số lớn hơn nữa. Số lần chỉ dùng để phá hoà giữa hai bản cùng số dấu.
    """
    by_stripped: dict[str, list[str]] = defaultdict(list)
    for key, representative in representatives.items():
        by_stripped[_stripped_and_marks(representative)[0]].append(key)
    redirected: dict[str, str] = {}
    for keys in by_stripped.values():
        if len(keys) < 2:
            continue
        names = [representatives[key] for key in keys]
        for key, name in zip(keys, names):
            better = [
                other
                for other in names
                if other != name and dropped_marks_variant_of(name, other)
            ]
            if not better:
                continue
            winner = max(
                better,
                key=lambda candidate: (
                    len(_stripped_and_marks(candidate)[1]),
                    counts.get(candidate, 0),
                    candidate,
                ),
            )
            redirected[key] = winner
    return redirected


def _looks_like_proper_name(value: str) -> bool:
    return ASCII_PROPER_NAME_PATTERN.fullmatch(value.strip()) is not None


def _honorific_target(value: str, folded_source: str = "") -> str | None:
    """Tên đứng sau chức danh ("GIÁO SƯ GLAST" -> "GLAST"), hoặc None.

    Tên viết La-tinh trơn: như cũ. Tên CÓ DẤU ("Tướng quân Niên Phi", "Tiểu thư Bạch Dạ" - Corpus đầy những tên ấy) thì
    chặt hơn, vì văn Việt / Hán Việt gọi người qua người khác: (1) chức danh không phải xưng hô gia đình (`NAME_PREFIX_TITLES`
    - "chị Dậu" là vợ anh Dậu); (2) tên không phải MỘT âm tiết Việt - "thầy Vương" có thể chỉ là họ, nhãn "VƯƠNG" là ai cũng
    được; (3) mọi chữ của tên viết hoa đầu; (4) SÁCH viết đúng "chức danh + tên" ít nhất một lần. Không có nguồn thì tắt.
    """
    match = HONORIFIC_PREFIX_PATTERN.fullmatch(" ".join(value.split()))
    if match is None:
        return None
    candidate = match.group(1).strip()
    title = match.group(0)[: match.start(1)].strip()
    if normalize_name(title) in NAME_PREFIX_TITLES:
        return None
    if _looks_like_proper_name(candidate):
        return candidate
    words = candidate.split()
    if (
        not folded_source
        or normalize_name(title) in NAME_PREFIX_TITLES
        or (len(words) == 1 and _vietnamese_order_name(candidate))
        or not all(word[:1].isupper() for word in words)
        or not source_occurrences(f"{title} {candidate}", folded_source)
    ):
        return None
    return candidate


# Một nhãn dài là "tên ngắn + họ bịa" khi nó có tối đa ngần này câu...
STRAY_SURNAME_MAX_LINES = 3
# ...và tên ngắn có ít nhất ngần này lần số câu của nó. Hai ngưỡng cùng lúc, vì mỗi cái riêng lẻ
# đều gộp nhầm được: chỉ "dài ≤ 3" thì gộp một nhân vật phụ thật vào một nhân vật chính tình cờ
# trùng tên; chỉ "ngắn ≥ 10×" thì gộp JAKE SMITH (30 câu) vào JAKE (300 câu) - hai người thật.
# Đo trên ba lô: bốn cặp nhãn lạc đều lọt cả hai ngưỡng; một cặp cha-con thật có cả hai bên nói
# thì không lọt ngưỡng đầu.
STRAY_SURNAME_MIN_RATIO = 10


def merge_stray_surnames(
    representatives: dict[str, str],
    counts: "Counter[str]",
) -> dict[str, str]:
    """Trỏ "ALICE VIC. DRAKEN" (1 câu) về "ALICE" (25 câu). Trả về {key thua: đại diện thắng}.

    Khác lớp rơi dấu ở hướng gộp: ở đây bản **ngắn** thắng, vì bản dài là nhãn lạc - model kể
    chuyện về ALICE suốt rồi bỗng gọi cô là "ALICE VIC. DRAKEN" đúng một câu, với một cái họ nó
    tự bịa (lô 2 gọi là DRACEN, lô 3 gọi là DRAKEN). Giữ nhãn ấy làm nhân vật riêng là cấp cho
    một câu thoại một giọng riêng, chiếm một chỗ trong kho, và ở lô 3 chỗ ấy va chạm với THALIA.

    Không có gender ở tầng này (gender được phân giải sau, trong vòng đúc giọng), nên hai ngưỡng
    số câu là toàn bộ chốt chặn - và chúng được đặt để một cặp cha-con thật (hai người đều nói)
    không bao giờ lọt.
    """
    names = list(representatives.values())
    redirected: dict[str, str] = {}
    for key, name in representatives.items():
        words = normalize_name(name).split()
        if len(words) < 2:
            continue
        long_lines = int(counts.get(name, 0))
        if long_lines > STRAY_SURNAME_MAX_LINES:
            continue
        shorter = [
            other
            for other in names
            if other != name
            and len(normalize_name(other).split()) < len(words)
            and words[: len(normalize_name(other).split())] == normalize_name(other).split()
            and int(counts.get(other, 0)) >= max(1, long_lines) * STRAY_SURNAME_MIN_RATIO
        ]
        if not shorter:
            continue
        # Nhiều tên ngắn cùng là tiền tố (hiếm): lấy tên NGẮN NHẤT nhiều câu nhất - đó là nhân
        # vật, những cái ở giữa cũng có thể là nhãn lạc và sẽ tự gộp về đúng chỗ ở lượt của nó.
        winner = min(
            shorter,
            key=lambda other: (len(normalize_name(other).split()), -int(counts.get(other, 0)), other),
        )
        redirected[key] = winner
    return redirected


def _representative_lines(representatives: dict[str, str], counts: "Counter[str]") -> "Counter[str]":
    """{đại diện: tổng số câu của mọi khoá đang trỏ về nó}."""
    by_key: Counter[str] = Counter()
    for name, count in counts.items():
        by_key[identity_key(name)] += int(count)
    lines: Counter[str] = Counter()
    for key, name in representatives.items():
        lines[name] += by_key.get(key, 0)
    return lines


def merge_reordered_names(representatives: dict[str, str], counts: "Counter[str]") -> dict[str, str]:
    """Trỏ "HAJIKANO AYA" về "Aya Hajikano": cùng các chữ, khác thứ tự. Trả về {key thua: đại diện thắng}.

    Đo 15-11 (castfix, "Nơi mà hai ta đã gọi điện"): chị gái Yui lúc là "HAJIKANO AYA" (103 câu, giọng nữ), lúc "Aya
    Hajikano" (40 câu, giới chưa rõ -> giọng nam), xen kẽ trong cùng một cuộc nói chuyện. Tên Nhật, Hàn, Trung đi qua bản dịch
    lúc họ trước lúc tên trước; `merge_into_book_full_names` chỉ nối khi SÁCH viết tên đủ hai lần, còn ở đây sách gọi "Aya",
    "chị gái Hajikano" - không lần nào tên đủ. Hai nhãn có đúng cùng một bộ chữ (từ hai chữ, không kể hoa/thường) là một
    người: không ai tên "Aya Hajikano" lại khác người "Hajikano Aya". Đích: nhãn nhiều câu hơn (hoà: chữ cái)."""
    lines = _representative_lines(representatives, counts)
    groups: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for name in set(representatives.values()):
        words = normalize_name(name).split()
        if len(words) >= 2 and not is_local_speaker(name):
            groups[tuple(sorted(words))].add(name)
    redirected: dict[str, str] = {}
    for names in groups.values():
        if len({identity_key(name) for name in names}) < 2:
            continue
        winner = min(names, key=lambda name: (-lines.get(name, 0), name.casefold(), name))
        for key, name in representatives.items():
            if name in names and name != winner:
                redirected[key] = winner
    return redirected


# Nhãn MÔ TẢ một người ("Người Phụ Nữ Bí Ẩn Qua Điện Thoại", "... Trên Điện Thoại", "Người Phụ Nữ Gọi Điện Thoại"): so phần
# nội dung, bỏ chữ chỉ người (đã kiểm riêng bằng giới trong nhãn), giới từ và động từ nối. Cụm cùng nghĩa viết về một dạng.
DESCRIPTIVE_SAME_PHRASES = (("bên kia đầu dây", "điện thoại"), ("đầu dây bên kia", "điện thoại"))
DESCRIPTIVE_FILLER_WORDS = frozenset({"qua", "trên", "bên", "ở", "tại", "trong", "từ", "gọi", "của", "với", "đang", "kia", "đó",
                                      "này", "ấy"})
DESCRIPTIVE_PERSON_WORDS = frozenset({"người", "phụ", "nữ", "đàn", "ông", "bà", "cô", "gái", "chàng", "trai", "cậu", "bé", "lão",
                                      "thanh", "niên", "thiếu", "một"})
# Phần nội dung phải đủ riêng (từ hai chữ: "điện thoại", "bán hàng") mới so - "Người Phụ Nữ" trơn khớp mọi người phụ nữ.
DESCRIPTIVE_MINIMUM_CONTENT = 2


def _descriptive_content(name: str) -> frozenset[str] | None:
    """Phần nội dung của một nhãn mô tả tiếng Việt mở bằng chữ chỉ người/vai; None với tên riêng, nhãn cục bộ, nhãn ngắn."""
    from .name_snap import ROLE_PREFIX

    text = normalize_name(name)
    words = text.split()
    if (len(words) < 3 or is_local_speaker(name) or not ROLE_PREFIX.match(text)
            or not all(is_vietnamese_syllable(word) for word in words)):
        return None
    for phrase, same in DESCRIPTIVE_SAME_PHRASES:
        text = text.replace(phrase, same)
    content = frozenset(word for word in text.split()
                        if word not in DESCRIPTIVE_FILLER_WORDS and word not in DESCRIPTIVE_PERSON_WORDS)
    return content if len(content) >= DESCRIPTIVE_MINIMUM_CONTENT else None


def merge_descriptive_variants(representatives: dict[str, str], counts: "Counter[str]") -> dict[str, str]:
    """Các nhãn mô tả gần nhau của MỘT vai -> một người. Trả về {key thua: đại diện thắng}.

    Đo 15-11 (castfix, "Nơi mà hai ta đã gọi điện"): người phụ nữ gọi cho nhân vật chính mang bốn nhãn - "... Bí Ẩn Qua
    Điện Thoại" (7 câu), "... Bí Ẩn Trên Điện Thoại" (1), "Người Phụ Nữ Gọi Điện Thoại" (2) - giới chưa rõ, ba giọng, hai giọng
    nam. Hai nhãn cùng giới trong nhãn (`gender_from_name`) và cùng phần nội dung là một người (đích: nhiều câu hơn); phần
    nội dung của một nhãn nằm trọn trong ĐÚNG MỘT nhãn khác cùng giới -> nhãn ấy (hai nhãn rộng hơn khớp: mơ hồ, không gộp)."""
    lines = _representative_lines(representatives, counts)
    info = {}
    for name in set(representatives.values()):
        content = _descriptive_content(name)
        if content is not None:
            info[name] = (content, gender_from_name([name]))
    winner_of: dict[str, str] = {}
    same: dict[tuple[frozenset[str], str | None], list[str]] = defaultdict(list)
    for name, signature in info.items():
        same[signature].append(name)
    for names in same.values():
        winner = min(names, key=lambda name: (-lines.get(name, 0), name.casefold(), name))
        for name in names:
            winner_of[name] = winner
    heads = {winner_of[name] for name in info}
    for name in sorted(heads):
        content, gender = info[name]
        wider = [other for other in heads if other != name and info[other][1] == gender and content < info[other][0]]
        if len(wider) == 1:
            for loser, current in winner_of.items():
                if current == name:
                    winner_of[loser] = wider[0]
    # Một lượt nối: đích của đích (A ⊂ B, B có đích C do trùng nội dung đã xử ở trên; B ⊂ C chỉ khi C duy nhất rộng hơn B).
    for loser in list(winner_of):
        seen = {loser}
        while winner_of.get(winner_of[loser], winner_of[loser]) != winner_of[loser] and winner_of[loser] not in seen:
            seen.add(winner_of[loser])
            winner_of[loser] = winner_of[winner_of[loser]]
    return {key: winner_of[name] for key, name in representatives.items()
            if name in winner_of and winner_of[name] != name}


def merge_lone_romaji_names(representatives: dict[str, str]) -> dict[str, str]:
    """Nhãn MỘT chữ romaji là chữ của ĐÚNG MỘT nhãn tên Nhật đủ trong sổ -> tên đủ ấy ("AYA" -> "AYA HAJIKANO"). Trả về {key
    thua: đại diện thắng}. Như `merge_into_book_full_names` nhưng tên đủ lấy từ chính các nhãn (sau `merge_reordered_names`,
    hai thứ tự đã là một người). Họ cả nhà dùng chung ("HAJIKANO": Yui, Aya, Yoshie) khớp nhiều tên đủ -> không đoán."""
    owners: dict[str, set[str]] = defaultdict(set)
    for name in set(representatives.values()):
        words = normalize_name(name).split()
        if len(words) >= 2 and _japanese_order_name(name) and not is_local_speaker(name):
            for word in words:
                owners[word].add(name)
    redirected: dict[str, str] = {}
    for key, name in representatives.items():
        words = normalize_name(name).split()
        if len(words) != 1 or not _japanese_order_name(name) or len(words[0]) < NICKNAME_MINIMUM_LENGTH:
            continue
        found = owners.get(words[0], set())
        if len(found) == 1:
            redirected[key] = next(iter(found))
    return redirected


def _folded_source_text(db: ProjectDB) -> str:
    """`_source_text` bỏ dấu và hạ chữ, để đếm một cái tên trong đó."""
    return fold_for_source_search(_source_text(db))


def _source_text(db: ProjectDB) -> str:
    """Văn bản nguồn của chính project, nguyên chữ.

    Đọc **mọi** file .txt cùng thư mục với các chương của project, không chỉ những chương
    project ấy chạy: một project vá một chương chỉ trỏ tới một file, và hỏi "cái tên này có
    trong sách không" bằng một chương thì gần như luôn trả lời "không" - tức luật sẽ gộp bừa
    đúng lúc nó có ít bằng chứng nhất.

    Không đọc được gì thì trả về "" và luật tự tắt. Nó phải tắt được: một cái tên bị gộp sai là
    hai nhân vật nhập làm một, tệ hơn hẳn việc không gộp.
    """
    try:
        root = Path(db.path).parent
        paths = {
            path
            for row in db.list_chapters()
            if (path := book_paths.safe_source(root, row["input_path"])) is not None
        }
    except Exception:  # noqa: BLE001
        return ""
    folders = {path.parent for path in paths if path.parent.is_dir()}
    files = sorted({found for folder in folders for found in folder.glob("*.txt")})
    chunks: list[str] = []
    for path in files or sorted(path for path in paths if path.is_file()):
        path = book_paths.safe_source(root, path)
        if path is None:
            continue
        try:
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(chunks)


def fold_for_source_search(text: str) -> str:
    """Chữ thường, bỏ hết dấu - để so một cái tên với văn xuôi viết hoa/thường tuỳ chỗ."""
    lowered = text.lower()
    # Tách dấu TỪNG ký tự khác nhau (vài trăm) rồi dịch cả cuốn bằng `translate`: `normalize("NFD")` trên cả cuốn 11
    # triệu ký tự tốn 21 giây, mỗi lần dựng sổ nhân vật. Kết quả y hệt (đo 27-09 trên cuốn 2).
    table: dict[int, str] = {}
    for char in set(lowered):
        folded = "".join(part for part in unicodedata.normalize("NFD", char) if not unicodedata.combining(part))
        if folded != char:
            table[ord(char)] = folded
    return lowered.translate(table)


def _fold_each_char(text: str) -> str:
    """Bỏ dấu, hạ chữ TỪNG ký tự (đ -> d), giữ nguyên độ dài: vị trí trong bản gấp là vị trí trong văn bản (NFC)."""
    table: dict[int, str] = {}
    for char in set(text):  # vài trăm ký tự khác nhau; dịch cả cuốn bằng `translate` (một cuốn là hàng triệu ký tự)
        base = "d" if char in "đĐ" else unicodedata.normalize("NFD", char)[0].lower()[:1]
        if base and base != char:
            table[ord(char)] = base
    return text.translate(table)


SENTENCE_OPENERS = ".!?…:;\"'“”‘’«»()[]-–—"


def _opens_a_sentence(text: str, start: int) -> bool:
    """Chữ ở `start` đứng đầu câu (đầu dòng, sau dấu chấm, sau gạch đầu lời thoại): viết hoa ở đó không nói nó là tên."""
    index = start - 1
    while index >= 0 and text[index] in " \t":
        index -= 1
    return index < 0 or text[index] in "\r\n" or text[index] in SENTENCE_OPENERS


def restore_source_marks(names: "Iterable[str]", source: str) -> dict[str, str]:
    """Tên mà sách không viết như thế, nhưng bỏ dấu ra chỉ khớp ĐÚNG MỘT cách viết tên trong sách -> cách của sách.
    Trả về {tên: tên theo sách}.

    Model 4B tinh chỉnh rơi dấu cả chương với tên chưa gặp - "HOANG CAI" cho Hoàng Cái - hay đặt sai dấu - "KHỐNG MINH"
    cho Khổng Minh (Tam quốc Hồi 50-52, 27-09). Giọng không sai vì thế (các lượt gom trước gom mọi cách viết của một
    người); sai là CHỮ trong danh sách nhân vật chủ sách đọc. Chỉ đếm chỗ sách viết như tên riêng - mọi chữ viết hoa
    đầu, và với tên một chữ thì không tính chỗ đầu câu - để "MINH" không thành đại từ "Mình" đầu câu; sách có viết đúng
    như nhãn ("Minh", "Du", "Hoàng Cái") thì giữ; bỏ dấu ra khớp nhiều cách viết ("Vân", "Văn" cho "VAN") thì không
    đoán. Kiểu chữ theo nhãn: nhãn in hoa ra in hoa, còn lại lấy đúng chữ của sách.
    """
    if not source:
        return {}
    # NFC từng dòng: `normalize` trên cả cuốn chậm vượt tuyến tính (21 giây cho cuốn 2, từng dòng 0,05 giây, y hệt)
    text = "\n".join(unicodedata.normalize("NFC", line) for line in source.split("\n"))
    folded = _fold_each_char(text)
    restored: dict[str, str] = {}
    for name in names:
        own = unicodedata.normalize("NFC", normalize_name(name))
        words = _fold_each_char(own).split()
        if not words or own.title() in text or own.upper() in text:
            continue  # sách viết đúng như nhãn (lối tắt: khỏi quét cả cuốn cho mỗi tên đã đúng)
        # Ranh giới trái kiểm ngoài regex: mẫu mở đầu bằng lookbehind mất lối tìm chữ nhanh của `re` (22 giây/cuốn 2).
        pattern = re.compile(r"\s+".join(re.escape(word) for word in words) + r"(?!\w)")
        spellings: Counter[str] = Counter()
        for match in pattern.finditer(folded):
            before = folded[match.start() - 1] if match.start() else ""
            if before.isalnum() or before == "_":
                continue
            spelling = " ".join(text[match.start():match.end()].split())
            if not all(word[:1].isupper() for word in spelling.split()):
                continue
            if len(words) == 1 and _opens_a_sentence(text, match.start()):
                continue
            spellings[spelling] += 1
        forms = {spelling.casefold() for spelling in spellings}
        if len(forms) != 1 or own in forms:
            continue
        if name.isupper():
            restored[name] = next(iter(forms)).upper()
        else:
            restored[name] = max(spellings, key=lambda spelling: (spellings[spelling], spelling))
    return restored


def source_occurrences(name: str, folded_source: str) -> int:
    """Số lần một cái tên xuất hiện NGUYÊN CHỮ trong nguồn đã bỏ dấu.

    Nguyên chữ, không phải chuỗi con: "AN DẬU" (model viết sai "ANH DẬU") bỏ dấu thành "an dau", nằm gọn trong "Nguyễn
    Văn Dậu" ("v|an dau"), nên phép đếm chuỗi con coi cái tên sai là có trong sách và luật gom tên vắng mặt bỏ qua nó -
    Tắt đèn 28-09: 3 câu của anh Dậu thành giọng thứ hai. `str.find` giữ tốc độ tìm của C (một cuốn 11 triệu ký tự);
    chỉ ở chỗ trùng mới xét ranh giới chữ."""
    needle = fold_for_source_search(name).strip()
    if not needle or not folded_source:
        return 0
    hits, start, width, size = 0, 0, len(needle), len(folded_source)
    while True:
        index = folded_source.find(needle, start)
        if index < 0:
            return hits
        end = index + width
        if (index == 0 or not folded_source[index - 1].isalnum()) and (end == size or not folded_source[end].isalnum()):
            hits += 1
            start = end
        else:
            start = index + 1


def _within_one_edit(left: str, right: str) -> bool:
    """Hai chuỗi lệch nhau đúng một ký tự (thay, thêm, hoặc bớt). Bằng nhau thì KHÔNG tính."""
    if left == right or abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        return sum(a != b for a, b in zip(left, right)) == 1
    longer, shorter = (left, right) if len(left) > len(right) else (right, left)
    return any(longer[:i] + longer[i + 1 :] == shorter for i in range(len(longer)))


# Nhãn vắng mặt trong sách mà lệch HAI ký tự: vẫn là cùng một người viết sai, nhưng chỉ gom khi đích duy nhất và
# nhãn đủ dài - hai ký tự trên bốn thì đã là một cái tên khác.
TWO_EDIT_MINIMUM_LENGTH = 5


def _within_two_edits(left: str, right: str) -> bool:
    """Lệch nhau đúng hai ký tự (thay/thêm/bớt). Bằng nhau hay lệch một thì KHÔNG tính - lệch một đã có luật riêng."""
    if left == right or abs(len(left) - len(right)) > 2 or _within_one_edit(left, right):
        return False
    previous = list(range(len(right) + 1))
    for index, letter in enumerate(left, 1):
        current = [index]
        for position, other in enumerate(right, 1):
            current.append(min(previous[position] + 1, current[position - 1] + 1,
                               previous[position - 1] + (letter != other)))
        previous = current
    return previous[-1] == 2


def _two_edit_candidates(folded_name: str, present: "Sequence[str]") -> list[str]:
    """Ứng viên cách hai ký tự, chỉ khi CHỈ CÓ MỘT cách viết đích - hai đích khác nhau thì không đoán."""
    if len(folded_name) < TWO_EDIT_MINIMUM_LENGTH:
        return []
    matches = [
        other
        for other in present
        if _within_two_edits(folded_name, fold_for_source_search(other).strip())
    ]
    if len({fold_for_source_search(other).strip() for other in matches}) != 1:
        return []
    return matches


def fold_to_source_spelling(
    names: "Sequence[str]",
    folded_source: str,
    counts: "Counter[str] | dict[str, int] | None" = None,
) -> dict[str, str]:
    """Trỏ cách viết KHÔNG có trong nguồn về cách viết CÓ. Trả về {tên thua: tên thắng}.

    Chỉ những tên vắng mặt hẳn (0 lần) mới được xét, và chỉ được trỏ về một tên **có mặt** mà
    lệch nó đúng một ký tự - hoặc lệch một ký tự với **từ đầu** của nó, để `SELNE VALKRYN` về
    được `SELENE` mà không cần biết `VALKRYN` là họ bịa.

    Người thắng là tên xuất hiện **nhiều nhất trong nguồn**; `counts` chỉ phá hoà - số câu thoại
    là đúng thứ đã bị vòng phản hồi làm nhiễm, nên nó không được quyết. Không bao giờ trỏ một
    tên có mặt về đâu cả: cuốn sách nói nó tồn tại thì nó tồn tại.
    """
    if not folded_source:
        return {}
    counted = {name: source_occurrences(name, folded_source) for name in names}
    present = [name for name, hits in counted.items() if hits > 0]
    if not present:
        return {}
    counts = counts or {}
    redirected: dict[str, str] = {}
    for name, hits in counted.items():
        if hits:
            continue
        folded_name = fold_for_source_search(name).strip()
        words = folded_name.split()
        # "Tên + họ bịa" là lỗi của tên kiểu Âu (`SELNE VALKRYN`). Tên kiểu Việt / Hán Việt mở bằng HỌ hay một âm tiết
        # thường: lệch một chữ ở đó là họ khác ("Tương" / "Lương") - Tam quốc 28-09, "TƯƠNG TỬ" bị trỏ về "LUONG".
        first_word = words[0] if words and not _vietnamese_order_name(name) else ""
        candidates = [
            other
            for other in present
            if _within_one_edit(folded_name, fold_for_source_search(other).strip())
            or (
                first_word
                and _within_one_edit(first_word, fold_for_source_search(other).strip())
            )
        ]
        if not candidates:
            # Lệch hai ký tự: `JOCLEYN` -> `Jocelyn`, `ARTELI` -> `ARTIL` (bạn cùng lỗi của nó, `ARTEL`, đã gom
            # bằng luật lệch một - một mình `ARTELI` đứng lại thành nhân vật riêng là vô nghĩa).
            candidates = _two_edit_candidates(folded_name, present)
        if not candidates:
            continue
        redirected[name] = max(
            candidates,
            key=lambda other: (counted[other], int(counts.get(other, 0)), other),
        )
    return redirected


def _vietnamese_order_name(name: str) -> bool:
    """Tên kiểu Việt / Hán Việt: mọi chữ (tách cả gạch nối) là một âm tiết tiếng Việt - "Tào Tháo", "Chu Du",
    "Triệu Tử-long". Tên kiểu Âu ("Lucien Evans") không qua: ở đó chữ CUỐI là họ, cả nhà dùng chung."""
    parts = [part for part in re.split(r"[\s-]+", normalize_name(name)) if part]
    return bool(parts) and all(is_vietnamese_syllable(part) for part in parts)


# Tên riêng của sách làm đích cho `snap_to_source_names`: chữ ngắn hơn thế có quá nhiều hàng xóm cách một ký tự, và chữ
# viết hoa giữa câu ít lần hơn thế thì chưa chắc là tên.
SOURCE_NAME_MINIMUM_LENGTH = 4
SOURCE_NAME_MINIMUM_COUNT = 3


def _source_proper_nouns(source: str) -> dict[str, "Counter[str]"]:
    """{chữ đã bỏ dấu, hạ chữ: {cách sách viết: số lần}} cho mọi chữ viết hoa đầu KHÔNG đứng đầu câu, đủ dài."""
    text = "\n".join(unicodedata.normalize("NFC", line) for line in source.split("\n"))
    seen: Counter[str] = Counter()
    for match in re.finditer(r"[^\W\d_]+", text):
        word = match.group(0)
        if word[0].isupper() and len(word) >= SOURCE_NAME_MINIMUM_LENGTH and not _opens_a_sentence(text, match.start()):
            seen[word] += 1
    nouns: dict[str, Counter[str]] = defaultdict(Counter)
    for word, count in seen.items():  # bỏ dấu từng chữ KHÁC NHAU, không từng lần gặp
        nouns[fold_for_source_search(word)][word] += count
    return nouns


def snap_to_source_names(names: "Sequence[str]", source: str, folded_source: str) -> dict[str, str]:
    """Nhãn KHÔNG có trong sách, và `fold_to_source_spelling` không có nhãn nào để trỏ về: trỏ về TÊN RIÊNG của sách
    cách nó một ký tự. Trả về {nhãn: tên theo sách}.

    LoRA v5 (29-09) chép "Glast" thành "GAST" ở mọi câu của ông ta (HDST 062: 21 câu) và không viết đúng lần nào - không
    có nhãn "Glast" để gom về, nên người thầy thành một nhân vật tên lạ với giọng riêng. Mỗi chữ vắng mặt của nhãn phải
    khớp ĐÚNG MỘT tên riêng của sách (viết hoa giữa câu từ `SOURCE_NAME_MINIMUM_COUNT` lần, dài từ
    `SOURCE_NAME_MINIMUM_LENGTH`) cách một ký tự, và cả tên sau khi thay phải có trong sách ("Krai Andrei" -> "Krai
    Andrey" chỉ khi sách viết "Krai Andrey"). Chỉ tên kiểu Âu / Nhật: tên Việt / Hán Việt mỗi chữ một âm tiết ngắn, lệch
    một ký tự đã là họ khác ("Tương" / "Lương" - xem `fold_to_source_spelling`). Kiểu chữ theo nhãn như
    `restore_source_marks`: nhãn in hoa ra in hoa, còn lại chữ thay lấy đúng chữ của sách.
    """
    if not source or not folded_source:
        return {}
    nouns: dict[str, Counter[str]] | None = None
    book: tuple[str, str] | None = None
    snapped: dict[str, str] = {}
    for name in names:
        own = normalize_name(name)
        if not own or source_occurrences(own, folded_source):
            continue
        if not _vietnamese_order_name(name):  # từng chữ cách một ký tự: tên Việt / Hán Việt thì đã là họ khác
            replaced: list[str] = []
            for word in name.split():
                if source_occurrences(word, folded_source):
                    replaced.append(word)
                    continue
                if nouns is None:
                    nouns = _source_proper_nouns(source)  # chỉ dựng khi có nhãn vắng mặt thật
                folded_word = fold_for_source_search(word)
                matches = [
                    folded
                    for folded, spellings in nouns.items()
                    if sum(spellings.values()) >= SOURCE_NAME_MINIMUM_COUNT and _within_one_edit(folded_word, folded)
                ]
                if len(matches) != 1:
                    break
                spellings = nouns[matches[0]]
                replaced.append(max(spellings, key=lambda spelling: (spellings[spelling], spelling)))
            else:
                candidate = " ".join(replaced)
                if candidate != " ".join(name.split()) and source_occurrences(candidate, folded_source):
                    snapped[name] = candidate.upper() if name.isupper() else candidate
                    continue
        # Luật từng chữ không đổi được nhãn: thử xem sách viết cùng các chữ cái ấy nhưng gộp chỗ cách. Cả tên Việt - ở đây
        # không chữ nào bị đổi, nên "Gu Yang Cheon" (đủ ba âm tiết hợp lệ) vẫn gộp được thành "Gu Yangcheon".
        if book is None:
            text = "\n".join(unicodedata.normalize("NFC", line) for line in source.split("\n"))
            book = (text, _fold_each_char(text))
        merged = _merged_spelling_in_source(name, *book)
        if merged:
            snapped[name] = merged.upper() if name.isupper() else merged
    return snapped


def _merged_spelling_in_source(name: str, text: str, folded: str) -> str:
    """Nhãn bị TÁCH âm tiết - "Kim Jae Hun" - mà sách viết liền "Kim Jaehun": cách viết của sách, hoặc "" nếu không có.

    Phiên Model đo B9 (06-10, "Nhân viên văn phòng Cục quái vật"): model ghi "Kim Jae Hun" / "KIM JAE HUN" cho nhân
    vật mà sách viết "Kim Jaehun" 755 lần; luật từng chữ không gộp được vì "Jae" và "Hun" không cách "Jaehun" một ký tự,
    nên trong sách thật nhân vật thành hai người, hai giọng. Dựng mẫu từ chính các chữ của nhãn (đã bỏ dấu), nối bằng
    cách / gạch nối tuỳ chọn Ở RANH GIỚI CHỮ CỦA NHÃN - không chèn giữa các chữ cái, nên không bịa ra chữ nào - rồi khớp
    nguyên từ hai đầu. Chỉ nhận cách viết KHÁC nhãn (đã có chỗ gộp hay thay cách bằng gạch nối; nhãn nguyên văn vắng mặt
    mới tới đây), mọi chữ viết hoa đầu, tổng từ `SOURCE_NAME_MINIMUM_COUNT` lần; nhiều cách viết thì lấy cách nhiều nhất.
    Nhãn một chữ không có gì để gộp.
    """
    words = [_fold_each_char(word) for word in normalize_name(name).split()]
    if len(words) < 2:
        return ""
    pattern = re.compile(r"[ \t-]?".join(re.escape(word) for word in words) + r"(?!\w)")
    own = " ".join(words)
    spellings: Counter[str] = Counter()
    for match in pattern.finditer(folded):
        before = folded[match.start() - 1] if match.start() else ""
        if before.isalnum() or before == "_":
            continue
        spelling = text[match.start():match.end()]
        if " ".join(folded[match.start():match.end()].split()) == own:
            continue
        if not all(part[:1].isupper() for part in re.split(r"[\s-]+", spelling)):
            continue
        spellings[spelling] += 1
    if sum(spellings.values()) < SOURCE_NAME_MINIMUM_COUNT:
        return ""
    return max(spellings, key=lambda spelling: (spellings[spelling], spelling))


# Một chữ romaji Hepburn: chuỗi âm tiết (phụ âm đầu tuỳ chọn, có thể kép "kk"/"tch", hoặc ghép "ky"/"sh"/"ts"...) + nguyên
# âm, hoặc "n" đứng riêng - "onizuki", "yuusei", "kuchinashi", "hokkaido". Tên Âu gần như luôn vấp một cụm phụ âm hay phụ âm
# cuối không có trong tiếng Nhật ("lucien", "evans", "grey", "krai", "andrey"), tên Hàn cũng vậy ("kim", "dokja").
ROMAJI_WORD_PATTERN = re.compile(
    r"(?:(?:kk|ss|tt|pp|tch|cch|ssh)?(?:ky|gy|ny|hy|by|py|my|ry|sh|ch|ts|[kgsztdnhbpmyrwfj])?[aiueo]|n)+"
)


def _japanese_order_name(name: str) -> bool:
    """Tên Nhật viết romaji: mọi chữ là chuỗi âm tiết romaji - "Onizuki Hina", "Kuchinashi Yoshihito". Bản dịch Việt của
    LN Nhật giữ thứ tự Nhật, HỌ TRƯỚC, nên như tên Việt: chữ CUỐI là tên gọi, "HINA" là "ONIZUKI HINA"."""
    parts = [part for part in re.split(r"[\s-]+", normalize_name(name)) if part]
    return bool(parts) and all(ROMAJI_WORD_PATTERN.fullmatch(part) for part in parts)


def _family_first_name(name: str) -> bool:
    """Tên mà chữ CUỐI là tên gọi riêng của người ấy (họ đứng trước): Việt / Hán Việt hoặc Nhật."""
    return _vietnamese_order_name(name) or _japanese_order_name(name)


# Hai chữ viết hoa liền nhau (một dấu cách) - ứng viên "Họ Tên" trong văn bản sách.
TWO_CAPITALIZED_WORDS_PATTERN = re.compile(r"\b([A-Z][a-z]+) ([A-Z][a-z]+)\b")
# Một cặp phải gặp ít nhất ngần này lần mới là tên của ai đó, không phải hai chữ tình cờ đứng cạnh nhau.
BOOK_FULL_NAME_MIN_COUNT = 2


def book_japanese_full_names(source: str) -> "Counter[str]":
    """Tên Nhật đủ, họ trước, mà SÁCH viết ra: "Kuchinashi Yoshihito" (Two Childhood Friends, 33 lần), "Onizuki Hina" (Yamiyo,
    62 lần). Cả hai chữ là romaji (`ROMAJI_WORD_PATTERN`); tên Âu ("Jane Grey") và tên Hán Việt không qua."""
    counts: Counter[str] = Counter()
    for line in source.splitlines():
        for family, given in TWO_CAPITALIZED_WORDS_PATTERN.findall(line):
            if ROMAJI_WORD_PATTERN.fullmatch(family.lower()) and ROMAJI_WORD_PATTERN.fullmatch(given.lower()):
                counts[f"{family} {given}"] += 1
    return Counter({name: count for name, count in counts.items() if count >= BOOK_FULL_NAME_MIN_COUNT})


def merge_into_book_full_names(representatives: dict[str, str], source: str) -> dict[str, str]:
    """Nhãn MỘT chữ là họ hoặc tên gọi của ĐÚNG MỘT tên Nhật đủ trong sách -> tên đủ ấy. Trả về {key: tên đích}.

    Đo 28-09 trên bộ LN (Two Childhood Friends 042): qwen3:8b ghi cùng một người lúc "KUCHINASHI" (họ), lúc "YOSHIHITO"
    (tên gọi), không lần nào tên đủ - luật tên gọi dựa trên nhãn không có gì để nối, và Yoshihito có hai giọng. Tên đủ thì
    sách đã viết. Họ mà cả nhà dùng chung (8 người họ Onizuki ở Yamiyo) khớp nhiều tên đủ -> không đoán; tên gọi thì riêng.
    Tên đích là nhãn đã có nếu model từng ghi tên đủ, không thì tên đủ viết HOA theo cách sách viết.

    Một người, hai thứ tự (08-10): Make Heroine 017a viết cả "Yakishio Remon" (5 lần) lẫn "Remon Yakishio" (4 lần) - đếm là
    hai tên đủ thì "REMON" và "YAKISHIO" đều khớp hai "người", không đoán, và cô có hai giọng (B9: 21 câu). Hai cách viết cùng
    hai chữ là MỘT người; đích theo thứ tự sách viết nhiều hơn. Nhãn hai chữ đảo thứ tự một tên đủ của sách ("SHIZUKA
    KASAGI" khi sách viết "Kasagi Shizuka") cũng về tên ấy."""
    full_names = book_japanese_full_names(source)
    if not full_names:
        return {}
    spellings: dict[frozenset[str], list[str]] = defaultdict(list)
    for full in full_names:
        spellings[frozenset(normalize_name(full).split())].append(full)
    owners: dict[str, set[frozenset[str]]] = defaultdict(set)
    for person in spellings:
        for word in person:
            owners[word].add(person)
    by_identity = {identity_key(name): name for name in representatives.values()}
    redirected: dict[str, str] = {}
    for key, name in representatives.items():
        words = normalize_name(name).split()
        if not _japanese_order_name(name):
            continue
        if len(words) == 1 and len(owners.get(words[0], set())) == 1:
            person = next(iter(owners[words[0]]))
        elif len(words) == 2 and frozenset(words) in spellings:
            person = frozenset(words)
        else:
            continue
        forms = sorted(spellings[person], key=lambda full: (-full_names[full], full))
        target = next((by_identity[identity_key(full)] for full in forms if identity_key(full) in by_identity),
                      forms[0].upper())
        if identity_key(target) != identity_key(name):
            redirected[key] = target
    return redirected


# Biệt danh rút gọn (08-10): ngắn hơn thế thì một chữ romaji như "Ai", "Yu" là tên riêng của người khác quá dễ.
NICKNAME_MINIMUM_LENGTH = 3
# Sách phải tự viết biệt danh ít nhất ngần này lần (viết hoa đầu) - một lần có thể là tiếng kêu, chữ đứt.
NICKNAME_MINIMUM_COUNT = 2
# Ranh giới "cùng một câu" khi soát hai tên có đứng cạnh nhau như hai người không: dấu câu và mọi dấu ngoặc kép - lời thoại
# gọi "Kou" và câu dẫn "Kenji hỏi Koutarou" ngay sau là hai câu.
NICKNAME_CLAUSE_PATTERN = re.compile(r"[.!?…“”\"«»\n]+")

# Một câu dài hơn thế quanh một chỗ gọi tên thì đã là đoạn văn, không còn là "cùng một câu".
NICKNAME_CLAUSE_WINDOW = 1000
LETTERS_PATTERN = re.compile(r"[^\W\d_]*")


def _letter_at(text: str, index: int) -> bool:
    return 0 <= index < len(text) and LETTERS_PATTERN.match(text, index).end() > index


def _capitalized_words_from(source: str, prefix: str) -> "Counter[str]":
    """{chữ hạ: số lần} của mọi chữ viết hoa đầu trong sách (kể cả đầu câu) mở bằng `prefix` - "kou" ra {"kou": 12,
    "koutarou": 230}. Tìm thẳng chữ mở đầu thay vì tách cả cuốn thành chữ (cuốn 10 triệu ký tự: 0,9 giây mỗi lần)."""
    found: Counter[str] = Counter()
    for match in re.finditer(re.escape(prefix), source, flags=re.IGNORECASE):
        start = match.start()
        if not source[start].isupper() or _letter_at(source, start - 1):
            continue
        found[source[start:LETTERS_PATTERN.match(source, match.end()).end()].casefold()] += 1
    return found


def _named_in_one_clause(source: str, first: str, second: str) -> bool:
    """Sách có một câu (`NICKNAME_CLAUSE_PATTERN`) nhắc cả hai chữ - như hai người ("Mai và Maika"). Chỉ xét quanh từng
    chỗ `first` xuất hiện."""
    for match in re.finditer(re.escape(first), source, flags=re.IGNORECASE):
        start, end = match.span()
        if _letter_at(source, start - 1) or _letter_at(source, end):
            continue
        head = NICKNAME_CLAUSE_PATTERN.split(source[max(0, start - NICKNAME_CLAUSE_WINDOW):start])[-1]
        tail = NICKNAME_CLAUSE_PATTERN.split(source[end:end + NICKNAME_CLAUSE_WINDOW])[0]
        if second in {word.casefold() for word in re.findall(r"[^\W\d_]+", head + " " + tail)}:
            return True
    return False


def merge_short_given_names(representatives: dict[str, str], source: str) -> dict[str, str]:
    """Nhãn MỘT chữ là biệt danh rút gọn tên gọi của một tên Nhật đủ trong sổ: "KOU" -> "SATOMI KOUTAROU". Trả về {key:
    tên đích}.

    Đo 08-10 trên cổng 22 lượt (Rokujouma 014/015): model ghi bạn thân gọi Koutarou là "Kou" thành nhãn "KOU" - 271 câu
    của nhân vật chính thành người thứ hai, giọng thứ hai. Chỉ khi chữ cho đủ bằng chứng, vì "Kou" và "Koutarou" cũng có
    thể là hai người:
    - cả hai là romaji (`ROMAJI_WORD_PATTERN`), nhãn ngắn dài từ `NICKNAME_MINIMUM_LENGTH`, cắt đúng ranh giới âm tiết
      (phần còn lại "tarou" cũng là romaji), và tên dài là chữ CUỐI (tên gọi) của một nhãn nhiều chữ - không phải họ;
    - đúng một nhãn như thế, và không nhãn nào khác có chữ mở bằng chữ ngắn;
    - sách viết chữ ngắn từ `NICKNAME_MINIMUM_COUNT` lần, tên dài NHIỀU hơn chữ ngắn (biệt danh là cách gọi phụ: "Kou"
      12 / "Koutarou" 230; "Miko" 140 / "Mikoto" 2 ở Yamiyo là hai thứ khác nhau), không chữ viết hoa nào khác của sách
      mở bằng chữ ngắn, chữ ngắn không là một phần tên đủ nào của sách;
    - không câu nào của sách nhắc cả hai (`_named_in_one_clause`) - hai người khác nhau thì sớm muộn đứng chung một câu.
    Quét Corpus 59 truyện (08-10): 86 cặp chữ viết hoa có dạng ấy, đa số là tiếng cười kéo dài ("Haha"/"Hahaha") hay cách
    viết khác ("Kocho"/"Kochou") - luật chỉ bắn khi model ghi CẢ HAI thành nhãn người nói. Trên 1.303 project của bộ đo
    nó chỉ bắn ở Rokujouma: "Kou", và "Shizu" mà sách dùng cho Shizuka ("Nhờ Kenji và Shizu giúp")."""
    if not source:
        return {}
    names = set(representatives.values())
    full_name_words: set[str] | None = None  # dựng khi có nhãn qua được phần nhãn: phần lớn sách không có
    redirected: dict[str, str] = {}
    for key, name in representatives.items():
        words = normalize_name(name).split()
        if len(words) != 1:
            continue
        short = words[0]
        if len(short) < NICKNAME_MINIMUM_LENGTH or not ROMAJI_WORD_PATTERN.fullmatch(short):
            continue
        owners: set[str] = set()
        rivals: set[str] = set()
        for other in names:
            other_words = normalize_name(other).split()
            if other == name or not any(word.startswith(short) for word in other_words):
                continue
            given = other_words[-1]
            if (
                len(other_words) >= 2
                and _japanese_order_name(other)
                and len(given) > len(short)
                and given.startswith(short)
                and ROMAJI_WORD_PATTERN.fullmatch(given[len(short):])
                and not any(word.startswith(short) for word in other_words[:-1])
            ):
                owners.add(other)
            else:
                rivals.add(other)
        if len(owners) != 1 or rivals:
            continue
        target = next(iter(owners))
        given = normalize_name(target).split()[-1]
        if full_name_words is None:
            full_name_words = {word for full in book_japanese_full_names(source) for word in normalize_name(full).split()}
        if short in full_name_words:
            continue
        book_words = _capitalized_words_from(source, short)
        if book_words[short] < NICKNAME_MINIMUM_COUNT or book_words[given] <= book_words[short]:
            continue
        if set(book_words) - {short, given}:
            continue
        if _named_in_one_clause(source, short, given):
            continue
        redirected[key] = target
    return redirected


# Câu sách tự nối hai tên của một người: "Tên đầy đủ là Matsudaira Kenji; cứ gọi tắt là Mackenzie cho gọn." Phần tên lấy là
# các chữ viết hoa đầu liền nhau ngay sau "là" (`_leading_capitalized`).
FULL_NAME_SENTENCE_PATTERN = re.compile(
    r"tên đầy đủ\b[^.!?…\n]*?\blà\s+(?P<full>[^.!?…\n]+?)\bgọi\s+(?:tắt\s+)?là\s+(?P<short>[^.!?…\n]+)",
    flags=re.IGNORECASE,
)
FULL_NAME_ANCHOR_PATTERN = re.compile(r"tên đầy đủ", flags=re.IGNORECASE)
SENTENCE_STOPS = ".!?…\n"
SENTENCE_PATTERN = re.compile(r"[^.!?…\n]+")


def _leading_capitalized(text: str) -> str:
    """Các chữ viết hoa đầu liền nhau ở đầu `text` ("Matsudaira Kenji nên cứ" -> "Matsudaira Kenji"), bỏ dấu ngoặc."""
    words: list[str] = []
    for token in text.split():
        word = token.strip("\"'“”‘’«»()[],;:")
        if not word or not word[0].isupper():
            break
        words.append(word)
        if token.rstrip("\"'“”‘’«»()[]").endswith((",", ";", ":")):
            break
    return " ".join(words)


def merge_named_short_forms(representatives: dict[str, str], source: str) -> dict[str, str]:
    """Nhãn là tên gọi tắt mà SÁCH tự nối với tên đủ trong một câu: "MACKENZIE" -> "MATSUDAIRA KENJI" khi sách viết
    "Tên đầy đủ là Matsudaira Kenji; cứ gọi tắt là Mackenzie cho gọn". Trả về {key: tên đích}.

    Đo 08-10 trên cổng 22 lượt (Rokujouma 014): bạn thân Koutarou có hai nhãn "MACKENZIE" / "MATSUDAIRA KENJI" - 83 câu
    sang giọng thứ hai. Tên gọi kiểu Âu của người Nhật (cả tên Hàn, Trung) không suy được từ chữ cái, chỉ tin câu nối:
    "tên đầy đủ ... là <tên đủ>" rồi "gọi (tắt) là <tên gọi>" trong CÙNG một câu, cả hai đã là nhãn, và câu không nhắc nhãn
    nào khác - "Koutarou đặt biệt danh Mackenzie cho bạn cùng tổ" (Koutarou là NGƯỜI GỌI) không có "tên đầy đủ" nên không tính.
    Quét Corpus 59 truyện (08-10): chỉ đúng câu này qua mẫu."""
    if not source:
        return {}
    by_identity = {identity_key(name): name for name in representatives.values()}
    redirected_names: dict[str, str] = {}
    for anchor in FULL_NAME_ANCHOR_PATTERN.finditer(source):  # tìm chữ neo trước: cắt cả cuốn thành câu là chậm
        start = max(source.rfind(stop, 0, anchor.start()) for stop in SENTENCE_STOPS) + 1
        sentence = SENTENCE_PATTERN.match(source, start)
        sentence = sentence.group(0) if sentence else ""
        match = FULL_NAME_SENTENCE_PATTERN.search(sentence)
        if not match:
            continue
        full = by_identity.get(identity_key(_leading_capitalized(match.group("full"))))
        short = by_identity.get(identity_key(_leading_capitalized(match.group("short"))))
        if not full or not short or full == short:
            continue
        folded = fold_for_source_search(sentence)
        if any(
            name not in (full, short) and source_occurrences(normalize_name(name), folded)
            for name in by_identity.values()
        ):
            continue
        redirected_names[short] = full
    return {key: redirected_names[name] for key, name in representatives.items() if name in redirected_names}


def _bare_word(word: str) -> str:
    return fold_for_source_search(word).replace("đ", "d")


# Chữ đứng sau tên như một tước, một lời xưng ("Trịnh lão", "Lý ca", "Vương gia"): một mình nó là "ông lão", "anh",
# không phải tên riêng của ai - không gom theo nó.
NAME_SUFFIX_TITLES = frozenset({"lão", "ca", "tỷ", "tỉ", "huynh", "đệ", "muội", "thúc", "gia", "nương"})

# Chữ xưng hô đứng TRƯỚC tên ("chị Dậu", "bác Cả", "mẹ Dần"): văn Việt gọi người theo tên chồng, tên con, chức vụ, nên
# chữ cuối có thể là tên của NGƯỜI KHÁC - "CHỊ DẬU" là vợ anh Dậu. Gom nhãn "DẬU" về đó là cho chồng đọc bằng giọng vợ
# (đáp án Tắt đèn, `voice_identity.py --gold-check`, 28-09). Tên như thế không làm đích gom. Cái giá: "DẬU" không gom
# về "ANH DẬU" khi sổ chỉ có anh - một người hai giọng, nhẹ hơn hai người một giọng.
NAME_PREFIX_TITLES = frozenset({
    "anh", "chị", "ông", "bà", "cô", "chú", "bác", "dì", "cậu", "mợ", "thím", "dượng", "cụ", "u", "bu", "bầm", "mẹ",
    "cha", "bố", "o", "mệ",
})


def merge_given_names(representatives: dict[str, str]) -> dict[str, str]:
    """Trỏ "DU" về "CHU DU", "THÁO" về "TÀO THÁO". Trả về {key thua: đại diện thắng}.

    Truyện Trung, Việt gọi người bằng TÊN - chữ cuối - và model chép đúng chữ gọi tại chỗ ("Du nói"), nên một người
    thành hai nhân vật, hai giọng. Đo 27-09 trên Tam quốc Hồi 50-52 (219 câu thoại có đáp án, ba model): "DU" 16-24
    câu, "THÁO" 17-18 câu; gom thì độ phủ B-cubed "một người một giọng" +10 điểm, F1 +4,5 đến +7 ở cả ba model
    (`scripts/model_eval/voice_identity.py`); TMA và YMP (tên kiểu Âu, Nhật) không đổi; nhãn đáp án của 11 truyện
    không nhập hai người nào.

    Chỉ tên kiểu Việt, cả nhãn lẫn tên đích (`_vietnamese_order_name`): tên kiểu Âu thì chữ cuối là họ chung của cả
    nhà, gom "EVANS" về "LUCIEN EVANS" là nhập cha với con. Chỉ khi đúng MỘT tên nhiều chữ trong sổ có chữ cuối ấy -
    hai tên cùng chữ cuối thì không đoán. Nhãn không mang dấu nào so theo chữ đã bỏ dấu ("VAN" -> "TRIỆU VÂN": model
    rơi dấu), nhãn có dấu so đúng dấu ("VÂN" không bao giờ thành "... VĂN"). Tên mở bằng chữ xưng hô
    (`NAME_PREFIX_TITLES`, "CHỊ DẬU") không làm đích.
    """
    exact: dict[str, set[str]] = defaultdict(set)
    bare: dict[str, set[str]] = defaultdict(set)
    for name in set(representatives.values()):
        words = normalize_name(name).split()
        if len(words) >= 2 and _family_first_name(name) and words[0] not in NAME_PREFIX_TITLES:
            exact[words[-1]].add(name)
            bare[_bare_word(words[-1])].add(name)
    redirected: dict[str, str] = {}
    for key, name in representatives.items():
        words = normalize_name(name).split()
        if len(words) != 1 or not _family_first_name(name) or words[0] in NAME_SUFFIX_TITLES:
            continue
        word = words[0]
        targets = exact.get(word) or (bare.get(word) if _bare_word(word) == word else None) or set()
        if len(targets) == 1:
            redirected[key] = next(iter(targets))
    return redirected


def canonical_speaker_names(
    counts: "Counter[str]",
    source: str,
    log: Callable[[str], None] = lambda _message: None,
) -> dict[str, str]:
    """{nhãn người nói gốc: nhân vật} sau các lượt gom tên - dùng chung cho dây chuyền (`_canonicalize_named_speakers`)
    và công cụ đo (`scripts/model_eval/voice_identity.py`), để phép đo chấm đúng thứ người nghe sẽ nghe. `counts`: số
    câu của từng nhãn; `source`: văn bản nguồn nguyên chữ (`_source_text`; "" thì tắt hai lượt theo sách - đánh vần
    và khôi phục dấu). Nhãn cục bộ, NARRATOR/UNKNOWN và đại từ không có trong kết quả."""
    from .name_snap import KINSHIP_PREFIX
    folded_source = fold_for_source_search(source)
    cleaned_counts: Counter[str] = Counter()
    cleaned_by_original: dict[str, str] = {}
    for original, count in counts.items():
        cleaned = strip_japanese_honorific(_canonical_speaker(original))
        cleaned_by_original[original] = cleaned
        normalized = normalize_name(cleaned)
        if (
            is_local_speaker(cleaned)
            or cleaned.casefold() in RESERVED_SPEAKERS
            or normalized in PRONOUNS
            or KINSHIP_PREFIX.match(cleaned)
        ):
            continue
        cleaned_counts[cleaned] += count

    representatives: dict[str, str] = {}
    variants_by_key: dict[str, Counter[str]] = defaultdict(Counter)
    for cleaned, count in cleaned_counts.items():
        variants_by_key[identity_key(cleaned)][cleaned] += count
    for key, variants in variants_by_key.items():
        representatives[key] = min(
            variants,
            key=lambda candidate: (-variants[candidate], candidate.casefold(), candidate),
        )
    # Pass thứ hai, sau khi mỗi key đã có đại diện: hai key mà một là bản rơi dấu của cái kia
    # thì trỏ về cùng một đại diện. Làm ở đây để vòng viết lại bên dưới xử nó y như mọi alias
    # khác - không có đường riêng để quên.
    for loser_key, winner in merge_dropped_mark_variants(representatives, cleaned_counts).items():
        representatives[loser_key] = winner

    # Nhãn "tên + họ bịa" trỏ về tên ngắn. Đặt ngay trước vòng viết lại để nó được xử như mọi
    # alias khác. Neo ở đây chứ không ở pass rơi dấu, để bản vá này và bản vá rơi dấu áp được
    # theo thứ tự nào cũng được - hai lớp lỗi độc lập thì hai bản vá phải độc lập.
    for loser_key, winner in merge_stray_surnames(representatives, cleaned_counts).items():
        representatives[loser_key] = winner

    # Một tên, hai thứ tự họ-tên ("HAJIKANO AYA" / "Aya Hajikano"): một người.
    for loser_key, winner in sorted(merge_reordered_names(representatives, cleaned_counts).items()):
        if representatives[loser_key] != winner:
            log(f"  {representatives[loser_key]} là {winner} viết đảo họ-tên: cùng một nhân vật.")
            representatives[loser_key] = winner

    # Nhãn mô tả gần nhau của một vai ("Người Phụ Nữ Bí Ẩn Qua/Trên Điện Thoại", "Người Phụ Nữ Gọi Điện Thoại").
    for loser_key, winner in sorted(merge_descriptive_variants(representatives, cleaned_counts).items()):
        if representatives[loser_key] != winner:
            log(f"  {representatives[loser_key]} là cách tả khác của {winner}: cùng một nhân vật.")
            representatives[loser_key] = winner

    # Pass cuối trong ba pass nhận dạng, và cố ý cuối: hai pass trên có thể đã trỏ một key về
    # `SELNE`, và pass này trỏ **giá trị** `SELNE` sang `SELENE`, nên nó dọn cả những key vừa
    # được trỏ tới - không cần đi vòng nào để nối hai luật lại.
    source_folded = fold_to_source_spelling(
        sorted(set(representatives.values())),
        folded_source,
        cleaned_counts,
    )
    if source_folded:
        for key, name in list(representatives.items()):
            if name in source_folded:
                representatives[key] = source_folded[name]
        for loser, winner in sorted(source_folded.items()):
            log(f"  Tên {loser} không có trong sách; đọc thành {winner}.")

    # Tên vắng mặt mà không nhãn nào gần nó (model viết sai MỌI lần - "GAST" cho Glast): trỏ về tên riêng của sách.
    snapped = snap_to_source_names(sorted(set(representatives.values())), source, folded_source)
    if snapped:
        for key, name in list(representatives.items()):
            if name in snapped:
                representatives[key] = snapped[name]
        for loser, winner in sorted(snapped.items()):
            log(f"  Tên {loser} không có trong sách; sách viết {winner}.")

    # Tên gọi (chữ cuối) về tên đủ - sau lượt đánh vần theo sách, để so trên cách viết đã sửa.
    given_names = merge_given_names(representatives)
    for key, winner in sorted(given_names.items()):
        log(f"  {representatives[key]} là tên gọi của {winner}: cùng một nhân vật.")
        representatives[key] = winner

    # Tên Nhật: nhãn một chữ (họ hoặc tên gọi) -> tên đủ mà SÁCH viết, khi đúng một người mang chữ ấy.
    for key, winner in sorted(merge_into_book_full_names(representatives, source).items()):
        if representatives[key] != winner:
            log(f"  {representatives[key]} là một phần tên {winner} trong sách: cùng một nhân vật.")
            representatives[key] = winner

    # Tên Nhật một chữ -> tên đủ duy nhất mang chữ ấy trong chính các nhãn.
    for key, winner in sorted(merge_lone_romaji_names(representatives).items()):
        if representatives[key] != winner:
            log(f"  {representatives[key]} là một phần tên {winner}: cùng một nhân vật.")
            representatives[key] = winner

    # Biệt danh - sau lượt tên đủ, để "KOUTAROU" đã thành "SATOMI KOUTAROU" trước khi "KOU" tìm chủ.
    for key, winner in sorted(merge_short_given_names(representatives, source).items()):
        log(f"  {representatives[key]} là cách gọi tắt {winner}: cùng một nhân vật.")
        representatives[key] = winner
    for key, winner in sorted(merge_named_short_forms(representatives, source).items()):
        log(f"  Sách viết {representatives[key]} là tên gọi tắt của {winner}: cùng một nhân vật.")
        representatives[key] = winner

    # Sau cùng, chỉ đổi CHỮ hiển thị (một tên thành một tên): tên rơi hết dấu viết lại theo sách.
    marked = restore_source_marks(sorted(set(representatives.values())), source)
    for key, name in list(representatives.items()):
        if name in marked:
            representatives[key] = marked[name]
    for plain, restored in sorted(marked.items()):
        log(f"  Tên {plain} viết theo sách: {restored}.")

    targets: dict[str, str] = {}
    for original, cleaned in cleaned_by_original.items():
        if KINSHIP_PREFIX.match(cleaned):
            targets[original] = cleaned
            continue
        normalized = identity_key(cleaned)
        if (
            is_local_speaker(cleaned)
            or cleaned.casefold() in RESERVED_SPEAKERS
            or normalized in PRONOUNS
        ):
            continue
        target_key = normalized
        honorific_target = _honorific_target(cleaned, folded_source)
        if honorific_target is not None:
            honorific_key = identity_key(honorific_target)
            if honorific_key in representatives:
                target_key = honorific_key
        targets[original] = representatives[target_key]
    return targets


def _listener_person_resolver(targets: dict[str, str]) -> Callable[[str], str]:
    """Đích của một bí danh người nghe, nói bằng TÊN SỔ đã gom (castfix 15-11). Bí danh ghi "Aya" -> "Aya Hajikano", còn các
    lượt gom tự động đã đưa "Aya Hajikano" về "HAJIKANO AYA" (thứ tự sách): so thẳng tên bí danh với đích thì thấy khác, và
    "Aya" bị tách thành người thứ hai (40 câu, giới chưa rõ, giọng nam). Tên bí danh là một nhãn đã gom -> đích của nhãn ấy;
    là một đích (không kể hoa/thường) -> chính đích ấy; cùng bộ chữ với đúng một đích (đảo họ-tên) -> đích ấy; không thì giữ."""
    from .aliases import key as alias_key

    by_key = {alias_key(target): target for target in targets.values()}
    by_key.update({alias_key(original): target for original, target in targets.items()})
    by_words: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for target in set(targets.values()):
        words = normalize_name(target).split()
        if len(words) >= 2 and not is_local_speaker(target):
            by_words[tuple(sorted(words))].add(target)

    def resolve(person: str) -> str:
        found = by_key.get(alias_key(person))
        if found is not None:
            return found
        same = by_words.get(tuple(sorted(normalize_name(person).split())), set())
        return next(iter(same)) if len(same) == 1 else person

    return resolve


def _canonicalize_named_speakers(
    db: ProjectDB,
    log: Callable[[str], None],
) -> dict[str, set[str]]:
    path = getattr(db, "path", None)  # db giả trong test không có đường dẫn: không có quyết định nào của người nghe
    # Quy ước 『』 của cả cuốn (bracket_rule.py - thẻ 『』 chọn "Cả cuốn"; "Làm tiếp cuốn này" chép sang phần sau): mọi câu
    # nói mở bằng 『 là của người ấy. TRƯỚC khi đếm nhãn, để người ấy vào sổ nhân vật và được cấp giọng như mọi người.
    from .bracket_rule import OPENER
    from .bracket_rule import load as bracket_speaker

    rule = bracket_speaker(Path(path).parent) if path else ""
    from .speaker_labels import load as speaker_labels

    authority = speaker_labels(db)
    if rule:
        with db.transaction() as conn:
            eligible = list(conn.execute(
                "SELECT * FROM segments WHERE kind != 'narration' AND speaker != ?"
                " AND substr(ltrim(text, ' ' || char(9) || char(10) || char(13)), 1, 1) = ?",
                (rule, OPENER),
            ))
            ids = [int(row["id"]) for row in eligible if authority.allows(row, rule)]
            conn.executemany("UPDATE segments SET speaker=? WHERE id=?", [(rule, segment_id) for segment_id in ids])
            moved = len(ids)
        if moved:
            log(f"  {moved} câu trong 『』 là của {rule}: quy ước người nghe chọn cho cả cuốn.")
    counts = Counter(str(row["speaker"]) for row in db.list_segments())
    targets = canonical_speaker_names(counts, _source_text(db), log)
    source_rows = list(db.list_segments())
    for original, target in list(targets.items()):
        own = [row for row in source_rows if str(row["speaker"]) == original]
        other = [row for row in source_rows if identity_key(str(row["speaker"])) == identity_key(target)]
        if other and not _compatible_local_traits(own, other, "gender"):
            targets[original] = _canonical_speaker(original)
    # Bí danh người nghe đã xác nhận (aliases.py - thẻ "Một người hai tên"; "Làm tiếp cuốn này" chép sang phần sau): nhãn
    # là bí danh thì về người ấy. Sau các lượt gom tự động, để cả nhãn gốc lẫn tên đã gom của nó đều được tra.
    from .aliases import key as alias_key
    from .aliases import load as listener_aliases

    confirmed = listener_aliases(Path(path).parent) if path else {}
    told: set[tuple[str, str]] = set()
    as_target = _listener_person_resolver(targets)
    for original, target in list(targets.items()):
        person = confirmed.get(alias_key(target)) or confirmed.get(alias_key(original))
        if person:
            person = as_target(person)
        if person and alias_key(person) != alias_key(target):
            if (target, person) not in told:
                told.add((target, person))
                log(f"  {target} là {person}: người nghe đã gộp.")
            targets[original] = person
    aliases_by_target: dict[str, set[str]] = defaultdict(set)
    # A guessed name merge must not redirect an answer to another person. Only
    # spelling changes and identity links supplied by the replay adapter qualify.
    for original, target in list(targets.items()):
        if any(not authority.allows(row, target) for row in source_rows if str(row["speaker"]) == original):
            targets[original] = original
    rewritten_segments = 0
    for original, target in targets.items():
        aliases_by_target[target].update((original, _canonical_speaker(original)))
        if original != target:
            rewritten_segments += db.rewrite_speaker(original, target)

    if rewritten_segments:
        alias_count = sum(
            len(aliases - {target})
            for target, aliases in aliases_by_target.items()
        )
        log(
            f"Đã chuẩn hóa {rewritten_segments} segment thuộc {alias_count} alias nhân vật "
            "rõ ràng trước khi khóa voice."
        )
    return aliases_by_target


# Luật "gọi tên thì không phải người ấy nói" (đo 09-10 trên 10 lượt cổng 19 chương): người đối thoại tìm trong 6 đoạn mỗi
# phía; chuỗi lượt xen kẽ tính từ 2 câu.
ADDRESS_PARTNER_WINDOW = 6
ALTERNATION_MIN_TURNS = 2


def _address_surfaces(aliases: Iterable[str]) -> set[str]:
    """Những cách một câu thoại gọi nhân vật mang các bí danh `aliases`: bí danh bỏ kính ngữ, từng chữ tên riêng (>= 3 chữ
    cái, không phải âm tiết tiếng Việt - "Kou" của "Kou Satomi"), hai chữ cuối của tên Việt từ ba chữ; mỗi dạng viết hoa
    chữ đầu hoặc viết hoa cả (nhãn hay VIẾT HOA, câu hét cũng thế). Tên Việt một âm tiết ("Tượng", "Minh") bỏ: trùng chữ
    thường quá dễ."""
    found: set[str] = set()
    for alias in aliases:
        name = strip_japanese_honorific(" ".join(str(alias).split()))
        if len(name) < 2 or not name[0].isalpha():
            continue
        words = name.split()
        vietnamese = all(is_vietnamese_syllable(word.casefold()) for word in words)
        if (vietnamese and len(words) < 2) or any(word[0].islower() for word in words):
            continue  # có chữ thường là nhãn mô tả ("Bạn của Saki"): "Saki" trong đó là người khác
        found.add(name)
        found.update(
            word for word in words
            if len(word) >= 3 and word[0].isupper() and not is_vietnamese_syllable(word.casefold())
        )
        if vietnamese and len(words) >= 3:
            found.add(" ".join(words[-2:]))
    surfaces: set[str] = set()
    for name in found:
        if name.casefold() in RESERVED_SPEAKERS:
            continue
        surfaces.update({
            name[0].upper() + name[1:],
            " ".join(word[0].upper() + word[1:].lower() for word in name.split()),
            name.upper(),
        })
    return surfaces


def _address_owners(
    rows: list[Any],
    aliases_by_speaker: dict[str, set[str]],
) -> tuple[set[str], dict[str, set[str]]]:
    """(những người có tên trong `rows`, {cách gọi: những người mang cách gọi ấy})."""
    from .name_snap import KINSHIP_PREFIX

    named = {
        speaker
        for speaker in {str(row["speaker"]) for row in rows}
        if not is_local_speaker(speaker) and speaker.casefold() not in RESERVED_SPEAKERS
    }
    owners: dict[str, set[str]] = defaultdict(set)
    for speaker in named:
        for surface in _address_surfaces(aliases_by_speaker.get(speaker, set()) | {speaker}):
            # A relative's label contains someone else's name. Only its full
            # surface can address that relative, never the child's bare name.
            if KINSHIP_PREFIX.match(speaker) and surface.casefold() != speaker.casefold():
                continue
            owners[surface].add(speaker)
    return named, owners


def address_index(
    rows: list[Any],
    aliases_by_speaker: dict[str, set[str]],
) -> tuple[set[str], Callable[[Any], set[str]]]:
    """(những người có tên trong `rows`, `addressed(row)`: những người mà câu thoại `row` GỌI hay kính ngữ - nhớ kết quả)."""
    named, owners = _address_owners(rows, aliases_by_speaker)
    surfaces = frozenset(owners)
    by_position = {(int(row["chapter_id"]), int(row["seq"])): row for row in rows}
    cache: dict[int, set[str]] = {}

    def addressed(row: Any) -> set[str]:
        key = int(row["id"])
        if key not in cache:
            previous = by_position.get((int(row["chapter_id"]), int(row["seq"]) - 1))
            previous_text = (
                str(previous["text"])
                if previous is not None and str(previous["kind"]) == "dialogue" else ""
            )
            cache[key] = (
                {speaker for surface in addressed_names(str(row["text"]), surfaces) for speaker in owners[surface]}
                if surfaces and str(row["kind"]) == "dialogue"
                and not is_name_answer(str(row["text"]), previous_text=previous_text, names=surfaces)
                else set()
            )
        return cache[key]

    return named, addressed


def self_addressed(
    rows: list[Any],
    aliases_by_speaker: dict[str, set[str]],
    wanted: Callable[[Any], bool] = lambda _row: True,
) -> dict[int, list[str]]:
    """segments.id -> những người có tên nói quanh câu (`speakers_near`, gần nhất trước), cho mỗi câu thoại (trong số `wanted`)
    gán cho người có tên mà chính câu ấy GỌI người đó: sai theo đáp án (không ai gọi tên chính mình). Sau
    `_repair_dialogue_turns_by_address` còn lại đúng những câu luật không sửa được (không có hoặc hơn một người đối thoại
    có tên) - Studio hỏi người nghe "ai nói câu này" ở đúng những câu ấy. `rows` là cả cuốn (có `id`, `chapter_id`, `seq`,
    `kind`, `speaker`, `text`): người có tên và cách gọi họ tính trên cả cuốn."""
    named, addressed = address_index(rows, aliases_by_speaker)
    by_chapter: dict[int, dict[int, Any]] = defaultdict(dict)
    for row in rows:
        by_chapter[int(row["chapter_id"])][int(row["seq"])] = row
    return {
        int(row["id"]): speakers_near(by_chapter[int(row["chapter_id"])], int(row["seq"]), str(row["speaker"]), named)
        for row in rows
        if wanted(row) and str(row["speaker"]) in named and str(row["speaker"]) in addressed(row)
    }


def _turn_runs(chapter_rows: list[Any]) -> list[list[Any]]:
    """Chuỗi câu thoại liền nhau trong một chương, mỗi câu một đoạn văn và mở một lượt mới (>= `ALTERNATION_MIN_TURNS`)."""
    paragraph_size = Counter(int(row["paragraph_index"]) for row in chapter_rows)

    def turn(row: Any) -> bool:
        return (
            str(row["kind"]) == "dialogue"
            and str(row["kind_hint"]) == "dialogue"
            and paragraph_size[int(row["paragraph_index"])] == 1
        )

    runs: list[list[Any]] = []
    current: list[Any] = []
    for row in chapter_rows:
        if (
            turn(row)
            and current
            and int(row["seq"]) == int(current[-1]["seq"]) + 1
            and int(row["paragraph_index"]) == int(current[-1]["paragraph_index"]) + 1
            and opens_a_new_turn(str(current[-1]["text"]), str(row["text"]))
        ):
            current.append(row)
            continue
        if len(current) >= ALTERNATION_MIN_TURNS:
            runs.append(current)
        current = [row] if turn(row) else []
    if len(current) >= ALTERNATION_MIN_TURNS:
        runs.append(current)
    return runs


def speakers_near(by_seq: dict[int, Any], seq: int, speaker: str, named: set[str]) -> list[str]:
    """Những người có tên khác `speaker` nói câu thoại trong `ADDRESS_PARTNER_WINDOW` đoạn quanh `seq`, người gần nhất trước."""
    near: dict[str, None] = {}
    for distance in range(1, ADDRESS_PARTNER_WINDOW + 1):
        for offset in (distance, -distance):
            row = by_seq.get(seq + offset)
            if row is not None and str(row["kind"]) == "dialogue" and str(row["speaker"]) in named and str(row["speaker"]) != speaker:
                near.setdefault(str(row["speaker"]))
    return list(near)


def _only_other_speaker(by_seq: dict[int, Any], seq: int, speaker: str, named: set[str]) -> str | None:
    """Người có tên DUY NHẤT khác `speaker` nói câu thoại trong `ADDRESS_PARTNER_WINDOW` đoạn quanh `seq`; không có hoặc
    có hơn một người thì None."""
    partners = speakers_near(by_seq, seq, speaker, named)
    return partners[0] if len(partners) == 1 else None


def _rewrite_speakers(db: ProjectDB, rows: list[Any], changes: dict[int, str]) -> int:
    rows_by_speaker: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        rows_by_speaker[str(row["speaker"])].append(row)
    repaired = 0
    for segment_id, speaker in sorted(changes.items()):
        repaired += db.rewrite_segment_speakers(
            [segment_id],
            speaker=speaker,
            gender=_majority(rows_by_speaker[speaker], "gender"),
            age=_majority(rows_by_speaker[speaker], "age"),
        )
    return repaired


def _repair_dialogue_turns_by_address(
    db: ProjectDB,
    log: Callable[[str], None],
    aliases_by_speaker: dict[str, set[str]],
) -> None:
    """Repair self-addressed lines and recover a uniquely anchored turn phase.

    Turn ordering is a heuristic for a contiguous two-person exchange, supported
    by a call and exactly one compatible phase. Name answers, introductions,
    nested quotes and names inside another person's role cannot supply anchors.
    """
    rows = sorted(db.list_segments(), key=lambda row: (int(row["chapter_id"]), int(row["seq"])))
    named, addressed = address_index(rows, aliases_by_speaker)
    if not named:
        return
    by_chapter: dict[int, list[Any]] = defaultdict(list)
    for row in rows:
        by_chapter[int(row["chapter_id"])].append(row)
    changes: dict[int, str] = {}
    for chapter_rows in by_chapter.values():
        by_seq = {int(row["seq"]): row for row in chapter_rows}
        for run in _turn_runs(chapter_rows):
            speakers = [str(row["speaker"]) for row in run]
            people = sorted(set(speakers))
            if len(people) != 2 or not set(people) <= named:
                continue
            anchors = [addressed(row) & set(people) for row in run]
            if not any(anchors):
                continue
            phases = [
                [order[index % 2] for index in range(len(run))]
                for order in (people, people[::-1])
            ]
            fitting = [phase for phase in phases
                       if all(want not in anchor for want, anchor in zip(phase, anchors))]
            if len(fitting) != 1:
                continue
            for row, speaker, want in zip(run, speakers, fitting[0]):
                if speaker != want:
                    changes[int(row["id"])] = want
        for row in chapter_rows:
            speaker = str(row["speaker"])
            if int(row["id"]) in changes or speaker not in named or speaker not in addressed(row):
                continue
            partner = _only_other_speaker(by_seq, int(row["seq"]), speaker, named)
            if partner is not None:
                changes[int(row["id"])] = partner
    if not changes:
        return
    repaired = _rewrite_speakers(db, rows, changes)
    log(f"Đã đổi người nói cho {repaired} câu thoại gọi đúng tên người được gán (không ai gọi tên chính mình).")


def _repair_dialogue_turns_by_lead_in(
    db: ProjectDB,
    log: Callable[[str], None],
    aliases_by_speaker: dict[str, set[str]],
) -> None:
    """Apply an unambiguous speech tag to its own line, without ABAB propagation."""
    rows = sorted(db.list_segments(), key=lambda row: (int(row["chapter_id"]), int(row["seq"])))
    named, owners = _address_owners(rows, aliases_by_speaker)
    if not owners:
        return
    names = set(owners)
    surfaces = frozenset(owners)

    def addressed(row: Any) -> set[str]:
        return {speaker for surface in addressed_names(str(row["text"]), surfaces) for speaker in owners[surface]}

    def introduced(row: Any) -> set[str]:
        return {speaker for surface in introduced_names(str(row["text"]), names) for speaker in owners[surface]}

    by_chapter: dict[int, list[Any]] = defaultdict(list)
    for row in rows:
        by_chapter[int(row["chapter_id"])].append(row)
    changes: dict[int, str] = {}
    for chapter_rows in by_chapter.values():
        by_seq = {int(row["seq"]): row for row in chapter_rows}
        leads: dict[int, str] = {}
        for row in chapter_rows:
            if str(row["kind"]) != "dialogue":
                continue
            seq = int(row["seq"])
            who: set[str] = set()
            for near_seq, after in ((seq + 1, True), (seq - 1, False)):
                near = by_seq.get(near_seq)
                if near is None or str(near["kind"]) != "narration":
                    continue
                name = lead_in_speaker(str(near["text"]), names, after=after)
                if name is None or len(owners[name]) != 1:
                    continue
                # Lời dẫn đứng GIỮA hai câu thoại có thể dẫn câu sau: khi câu sau đã gán cho chính người ấy thì không chắc là của câu trước.
                following = by_seq.get(near_seq + 1) if after else None
                if following is not None and str(following["kind"]) == "dialogue" and str(following["speaker"]) in owners[name]:
                    continue
                who |= owners[name]
            if len(who) != 1:
                continue
            speaker = next(iter(who))
            if speaker in addressed(row) or introduced(row) - {speaker}:
                continue
            leads[seq] = speaker
            if str(row["speaker"]) != speaker and str(row["speaker"]) in named:
                changes[int(row["id"])] = speaker

    if not changes:
        return
    repaired = _rewrite_speakers(db, rows, changes)
    log(f"Đã đổi người nói cho {repaired} câu thoại theo lời dẫn nêu tên người nói (\"X đáp\", \"X lên tiếng:\").")


# Vietnamese marks gender in the words it uses for people far more reliably than an
# English pronoun does, and the narration is full of them. Only unambiguous ones are here:
# "em", "con", "bác" and "người" are used for either, so counting them would add noise
# rather than evidence.
MALE_PERSON_WORDS = frozenset(
    {"cậu", "anh", "ông", "hắn", "gã", "chàng", "thằng", "chú", "lão"}
)
FEMALE_PERSON_WORDS = frozenset(
    {"cô", "chị", "bà", "nàng", "ả", "mụ", "dì", "thím", "nữ"}
)
# A scene puts a character beside people of the other gender, so the words in the segments
# that name them are never pure. The margin has to be wide enough that the character's own
# pronoun dominates: Noah's 36 segments carry 40 male words to 4 female, because "ông" for
# his father and "bà" for his mother are there too and still lose ten to one.
GENDER_EVIDENCE_MINIMUM_HITS = 5
GENDER_EVIDENCE_MINIMUM_RATIO = 3.0
WORD_PATTERN = re.compile(r"[^\W\d_]+", flags=re.UNICODE)
# Japanese given names borne by men and women alike, or whose sound reads feminine to a model
# that does not know them (romanised, Hepburn with and without long vowels). On such a name the
# analyser's vote is the name, not the book: sugaru_v5mac cast YUGAMI MIZUHO (Pain, Pain, Go
# Away) female in 551 of 551 segments and CHIHIRO AMAGAI (Your Story) in 265 of 275, while the
# same books analysed again voted male for both - and both are the books' male "tôi". So for
# a name in this list even a unanimous vote asks the text first, and a smaller margin is
# enough for the text to win (Chihiro: 28 male words to 11). A class of names, not a patch per
# character: the text still decides each one.
GENDER_AMBIGUOUS_GIVEN_NAMES = frozenset({
    "akira", "aoi", "asahi", "asuka", "chiaki", "chihiro", "haruka", "hibiki", "hikaru",
    "hinata", "hiromi", "itsuki", "izumi", "jun", "kaoru", "kazumi", "kei", "mahiro",
    "makoto", "masami", "masumi", "michiru", "mikoto", "mitsuki", "mizuho", "mizuki",
    "nagisa", "nao", "natsuki", "ren", "rin", "ritsu", "satsuki", "shinobu", "sora",
    "subaru", "tomomi", "tsubasa", "tsukasa", "yoshimi", "yu", "yuu", "yuki", "yuuki",
})
AMBIGUOUS_NAME_EVIDENCE_MINIMUM_RATIO = 2.0


def has_gender_ambiguous_given_name(names: Iterable[str]) -> bool:
    """Does any of these spellings of a character carry a given name from `GENDER_AMBIGUOUS_GIVEN_NAMES`?"""
    return any(
        word in GENDER_AMBIGUOUS_GIVEN_NAMES
        for name in names
        for word in WORD_PATTERN.findall(str(name).casefold())
    )


def _gendered_word_evidence(rows: list[Any], names: set[str]) -> Counter[str]:
    """Count male and female person-words in every segment that names this character.

    Read from the text rather than from the model, because the model is what is in doubt
    by the time this is called: for Noah it answered male twice, female twice and unknown
    ten times across fourteen segments, while the narration says "cậu" eighteen times.
    """
    wanted = {name.casefold() for name in names if name}
    counts: Counter[str] = Counter()
    if not wanted:
        return counts
    for row in rows:
        text = str(row["text"] or "")
        lowered = text.casefold()
        if not any(name in lowered for name in wanted):
            continue
        for word in WORD_PATTERN.findall(lowered):
            if word in MALE_PERSON_WORDS:
                counts["male"] += 1
            elif word in FEMALE_PERSON_WORDS:
                counts["female"] += 1
    return counts


# Chữ mang giới trong chính NHÃN người nói ("Người Phụ Nữ Gọi Điện Thoại", "Nam Sinh Tóc Húi Cua", "Em gái Yadomura"): khi
# phiếu và văn bản đều không quyết được, tên tự nói. Rộng hơn MALE/FEMALE_PERSON_WORDS vì ở đây là danh từ chỉ người, không
# phải đại từ ngữ cảnh: "nam", "trai", "gái", "mẹ", "vợ".
NAME_MALE_WORDS = MALE_PERSON_WORDS | frozenset({"nam", "trai", "bố", "cha", "chồng", "ông", "cậu", "boy", "man", "mr"})
NAME_FEMALE_WORDS = FEMALE_PERSON_WORDS | frozenset({"gái", "mẹ", "vợ", "girl", "woman", "lady", "mrs", "ms", "miss"})


def gender_from_name(names: Iterable[str]) -> str | None:
    """Giới mà chữ trong các cách viết tên chỉ ra, khi chỉ một giới có mặt; None khi không có hoặc lẫn cả hai."""
    found = set()
    for name in names:
        label = local_speaker_label(name) if is_local_speaker(name) else str(name)
        for word in WORD_PATTERN.findall(label.casefold()):
            if word in NAME_MALE_WORDS:
                found.add("male")
            elif word in NAME_FEMALE_WORDS:
                found.add("female")
    return next(iter(found)) if len(found) == 1 else None


def _decisive(counts: Counter[str], ratio: float = GENDER_EVIDENCE_MINIMUM_RATIO) -> str | None:
    """The gender the evidence points at, or None when it does not point hard enough."""
    male, female = counts.get("male", 0), counts.get("female", 0)
    winner, loser = ("male", female) if male >= female else ("female", male)
    top = max(male, female)
    if top < GENDER_EVIDENCE_MINIMUM_HITS:
        return None
    if loser > 0 and top / loser < ratio:
        return None
    return winner


def resolve_gender(
    identity_rows: list[Any],
    all_rows: list[Any],
    locked: dict[str, str] | None = None,
) -> tuple[str, str]:
    """One answer for a character's gender, used by the gate and by the casting alike.

    Two places used to decide this and they disagreed by construction: the gate refused any
    disagreement at all, while _majority() answered "unknown" on a tie. So a character the
    model split 2-2 could only ever fail the run, and passing the gate by loosening it
    would have cast that character with no gender at all. This is the single place now.

    A listener's pinned answer outranks everything: they have read the book and the model
    has not. Otherwise the model's own votes win when they have a majority, and when they
    tie - the case that used to kill a run after ninety minutes of analysis - the text is
    asked instead. It answers far better than the model does, because Vietnamese marks
    gender in nearly every word it uses for a person.

    A gender-ambiguous Japanese given name (`GENDER_AMBIGUOUS_GIVEN_NAMES`) asks the text even
    when the votes agree, and lets it win on a smaller margin: there the votes read the name.
    """
    if locked:
        for row in identity_rows:
            pinned = locked.get(canonical_key(str(row["speaker"])))
            if pinned:
                return pinned, "listener"
    votes = Counter(
        str(row["gender"])
        for row in identity_rows
        if str(row["gender"]) in {"male", "female"}
    )
    ranked = votes.most_common()
    names = {str(row["speaker"]) for row in identity_rows}
    if has_gender_ambiguous_given_name(names):
        evidence = _gendered_word_evidence(all_rows, names)
        decided = _decisive(evidence, AMBIGUOUS_NAME_EVIDENCE_MINIMUM_RATIO)
        if decided is not None:
            return decided, f"text_ambiguous_name:{evidence.get('male', 0)}nam/{evidence.get('female', 0)}nữ"
    if len(ranked) == 1:
        return ranked[0][0], "model"
    # Phiếu CHIA (cả hai giới đều có phiếu) nghĩa là model đang lưỡng lự, nên hỏi văn bản TRƯỚC khi đếm đa số:
    # một đa số mỏng vẫn thắng được thì văn bản không bao giờ được hỏi, và NEESHKA (9 nam/12 nữ trong khi văn bản
    # 23 nam/7 nữ, gọi "Ngài Neeshka", "quý ông"), CHLOE, LAUREN đều bị đọc bằng giọng nữ vì thế.
    evidence = _gendered_word_evidence(all_rows, names)
    decided = _decisive(evidence)
    if decided is not None:
        return decided, f"text:{evidence.get('male', 0)}nam/{evidence.get('female', 0)}nữ"
    if ranked and ranked[0][1] > ranked[1][1]:
        return ranked[0][0], "model_majority"
    # Không phiếu, không đủ chữ quanh tên: chữ mang giới trong chính nhãn (castfix 15-11: "Người Phụ Nữ Bí Ẩn Qua Điện Thoại"
    # giới chưa rõ đã được cấp giọng nam).
    named = gender_from_name(names)
    if named is not None:
        return named, "name"
    return "unknown", "unresolved"


def _validate_casting_inputs(
    rows: list[Any],
    minimum_named_mentions: int,
    log: Callable[[str], None] = lambda _message: None,
    locked: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Trả về những nhân vật không phán xử được giới tính. Không còn ném lỗi vì chúng."""
    rows_by_identity: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        speaker = str(row["speaker"])
        normalized = normalize_name(speaker)
        if speaker.casefold() in RESERVED_SPEAKERS or normalized in PRONOUNS:
            continue
        rows_by_identity[canonical_key(speaker)].append(row)

    gender_conflicts: dict[str, dict[str, Any]] = {}
    resolved_conflicts: dict[str, tuple[str, str, dict[str, int]]] = {}
    missing_named_genders: dict[str, int] = {}
    identity_instability: dict[str, dict[str, list[Any]]] = {}
    for identity, identity_rows in rows_by_identity.items():
        gender_counts = Counter(
            str(row["gender"])
            for row in identity_rows
            if str(row["gender"]) in {"male", "female"}
        )
        if len(gender_counts) > 1:
            # A disagreement is only fatal when nothing settles it. It used to be fatal
            # always: alpha.30 died here after ninety minutes of analysis because the model
            # called Noah male twice and female twice, while the narration says "cậu"
            # eighteen times. The resolver is the same one the casting uses, so passing
            # here means the character is cast as what passed rather than as "unknown".
            resolved, reason = resolve_gender(identity_rows, rows, locked)
            if resolved == "unknown":
                gender_conflicts[identity] = {
                    **dict(sorted(gender_counts.items())),
                    "text_evidence": dict(
                        _gendered_word_evidence(
                            rows, {str(row["speaker"]) for row in identity_rows}
                        )
                    ),
                }
            else:
                resolved_conflicts[identity] = (resolved, reason, dict(gender_counts))
        if (
            len(identity_rows) >= minimum_named_mentions
            and not gender_counts
            and not is_local_speaker(str(identity_rows[0]["speaker"]))
            # Giới tính do NGƯỜI ghim (`cli cast --character X --gender ...`) là bằng chứng, và là
            # bằng chứng mạnh nhất có thể có. Không đọc nó thì chính cách chữa mà thông điệp lỗi
            # mách - và mà `_command_cast` tồn tại vì nó, "readable before casting has ever run" -
            # không mở được cổng: người nghe trả lời đúng câu hỏi ấy mà cổng vẫn chặn.
            and not str((locked or {}).get(identity, "")).strip()
        ):
            missing_named_genders[identity] = len(identity_rows)

        surfaces = sorted({str(row["speaker"]) for row in identity_rows}, key=str.casefold)
        character_ids = sorted(
            {int(row["canonical_character_id"]) for row in identity_rows if row["canonical_character_id"] is not None}
        )
        profile_ids = sorted(
            {int(row["voice_profile_id"]) for row in identity_rows if row["voice_profile_id"] is not None}
        )
        if len(surfaces) > 1 or len(character_ids) > 1 or len(profile_ids) > 1:
            identity_instability[identity] = {
                "speakers": surfaces,
                "character_ids": character_ids,
                "voice_profile_ids": profile_ids,
            }

    for identity, (resolved, reason, votes) in sorted(resolved_conflicts.items()):
        log(
            f"Giới tính của {identity} bị model trả lời mâu thuẫn ({dict(votes)}); "
            f"đã xác định là {resolved} theo {reason}."
        )

    # Mâu thuẫn giới tính **không** giết lượt chạy nữa.
    #
    # Nó đã giết lô 1b ngày 2026-09-08, sau **4 giờ phân tích trọn vẹn 3.727 đoạn**, vì một
    # nhân vật phụ có đúng hai câu thoại mà model gán một nữ một nam. Văn bản trả lời rõ ràng
    # (3 nữ / 0 nam, và narration viết thẳng *"người phụ nữ… cô ta"*) nhưng
    # `GENDER_EVIDENCE_MINIMUM_HITS = 5` nên `_decisive` không dám quyết.
    #
    # Cổng này vi phạm nguyên tắc dự án đã chốt ở docs/SHIPPING_WITHOUT_A_LISTENER.md — *một
    # phép kiểm không phán xử được thì không được chặn* — và vi phạm nặng hơn cổng cảnh báo
    # segment: chương hỏng thì mất một chương, cổng này hỏng thì mất **cả cuốn sách**, ngay
    # sau khi đã trả xong phần đắt nhất của lượt chạy.
    #
    # KHÔNG hạ `GENDER_EVIDENCE_MINIMUM_HITS`. Đã đo trên mọi project đã lưu: bằng chứng văn
    # bản nhất trí ở 3 hit **mâu thuẫn với model 5 lần trên 13**, ở 1 hit thì đúng bằng tung
    # đồng xu (17 khớp / 18 lệch). Ngưỡng 5 không tuỳ tiện; đổi nó là mua một lỗi im lặng để
    # tránh một lỗi ồn ào.
    #
    # Nên: đúc bằng `unknown` (đường ống đã hỗ trợ - `casting_presets` nới rộng khi thiếu
    # giọng), ghi log to, và trả danh sách ra cho chỗ gọi phát `db.event`. Người nghe sửa
    # sau bằng một lệnh: `cli cast --character X --gender female`.
    for identity, detail in sorted(gender_conflicts.items()):
        log(
            f"Giới tính của {identity} không phán xử được ({detail}); đúc bằng giọng "
            f"trung tính và đi tiếp. Sửa bằng: cli cast --character {identity} --gender ..."
        )

    # Thiếu bằng chứng giới tính cũng **không** giết lượt chạy nữa, vì đúng lý lẽ đã viết ở trên
    # cho ca mâu thuẫn - và ca này còn nhẹ hơn: mâu thuẫn là model nói hai điều, thiếu là model
    # không nói gì. Cuốn 2 lô 2 chết ở đây lúc 19:30 ngày 14-09 sau 5,5 giờ phân tích trọn 3.749
    # đoạn, vì hai cái tên bảy câu thoại: `Luke` (người thật, model không đoán được) và `Nghe`
    # (không phải người - chữ mở đầu câu tường thuật ngay sau lời thoại bị nhận thành tên).
    #
    # Đường ra vẫn như ca mâu thuẫn: đúc bằng giọng trung tính, log to, và trả về cho chỗ gọi
    # phát `CASTING_GENDER_UNRESOLVED` để nó nằm trong báo cáo. Người nghe sửa bằng một lệnh.
    for identity, mention_count in sorted(missing_named_genders.items()):
        detail = {
            "gender_evidence": "none",
            "mentions": int(mention_count),
            "cast_as": "unknown",
        }
        log(
            f"Giới tính của {identity} không có bằng chứng nào ({mention_count} câu); đúc bằng "
            f"giọng trung tính và đi tiếp. Sửa bằng: cli cast --character {identity} --gender ..."
        )
        gender_conflicts.setdefault(identity, detail)
    # Một danh tính mang hai voice profile thì VẪN ném: đó là dữ liệu tự mâu thuẫn, không phải
    # một câu hỏi không trả lời được, và đi tiếp là xuất bản hai giọng cho một người.
    if identity_instability:
        raise RuntimeError(
            "Casting input quality gate failed: voice identity instability="
            f"{identity_instability}"
        )
    return gender_conflicts


def _majority(rows: list[Any], column: str, default: str = "unknown") -> str:
    counts = Counter(
        str(row[column])
        for row in rows
        if str(row[column]) not in {"", "unknown"}
    )
    if not counts:
        return default
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return default
    return ranked[0][0]


def preset_gender_of_voice_key(voice_key_value: str) -> str | None:
    """Phái của preset trong khoá bảng, không suy tuổi từ giọng."""
    from .voice_balance import voice_key, engine_version
    for preset in (*VIENEU_PRESETS, *ENGINE_VOICES):
        engine = str(preset.get("engine", ENGINE_VIENEU))
        if voice_key(engine, engine_version(engine), str(preset["name"])) == str(voice_key_value):
            return str(preset["gender"])
    return None


def _preset_by_name(name: str) -> dict[str, str]:
    try:
        return preset_by_name(name)
    except ValueError as exc:
        raise ValueError(f"VieNeu narrator preset is not in the locked catalog: {name!r}") from exc


def casting_gender(gender: str, age: str) -> str:
    """The preset gender a person is cast from: a child, boy or girl, reads in a female preset.

    Owner 05-11: "trẻ con thì dùng giọng của nữ đi, đừng bóp nữa, bóp đem đến âm thanh quá tệ".
    The voice is the preset untouched; 06-11 removed every pitch and formant change by age.
    """
    return GENDER_FEMALE if str(age) == "child" else str(gender)


def preset_fits_person(preset_gender: str | None, gender: str | None, age: str | None) -> bool:
    """A preset of this gender may read this person: same gender, or a female preset for a child.

    Unknown on either side convicts nothing. A boy keeps a male preset someone chose for him too:
    the child rule says which presets casting picks from, not that a boy's own voice is wrong.
    """
    if not gender or not preset_gender or preset_gender == gender:
        return True
    return str(age) == "child" and preset_gender == GENDER_FEMALE


# Hai người "nói kề nhau" khi câu thoại của họ cách nhau tối đa chừng này đoạn (kể cả câu dẫn) trong cùng một cảnh: một
# cuộc đối thoại qua lại. Hai người như thế mà chung giọng thì người nghe không biết ai đang nói.
DIALOGUE_PARTNER_MAX_SEGMENT_GAP = 3


def speaking_cooccurrence(
    rows: Iterable[Any], who_of: Callable[[Any], str | None],
) -> tuple[dict[str, Counter[tuple[int, int]]], dict[str, set[str]]]:
    """Ai nói ở cảnh nào (bao nhiêu câu) và ai nói kề ai, cho `PresetAllocator.note_scenes/note_partners`.

    Cảnh = (chapter_id, số dấu ngăn cảnh đã qua trong chương): đoạn mang `scene_break` là đoạn CUỐI của một cảnh
    (`text_processing`, dòng ngăn cảnh không thành đoạn). `who_of(row)` trả khoá người nói như `choose(who=...)` nhận, None
    cho người kể. Tất định: chỉ phụ thuộc thứ tự (chapter_id, seq).
    """
    scenes: dict[str, Counter[tuple[int, int]]] = defaultdict(Counter)
    partners: dict[str, set[str]] = defaultdict(set)
    chapter: int | None = None
    scene = 0
    last: tuple[str, int, int] | None = None  # (ai, seq, cảnh) của câu thoại gần nhất trong chương
    for row in sorted(rows, key=lambda row: (int(row["chapter_id"]), int(row["seq"]))):
        if int(row["chapter_id"]) != chapter:
            chapter, scene, last = int(row["chapter_id"]), 0, None
        seq = int(row["seq"])
        who = who_of(row)
        if who:
            scenes[who][(chapter, scene)] += 1
            if last is not None and last[0] != who and last[2] == scene and seq - last[1] <= DIALOGUE_PARTNER_MAX_SEGMENT_GAP:
                partners[who].add(last[0])
                partners[last[0]].add(who)
            last = (who, seq, scene)
        if "scene_break" in row.keys() and row["scene_break"]:
            scene += 1
    return dict(scenes), dict(partners)


class PresetAllocator:
    """Chỉ giọng ĐẠT (`voice_catalog.auto_rank`); một preset là một giọng; giọng chưa ai giữ đi trước.

    Hết giọng đạt thì DÙNG CHUNG giọng đạt, không bao giờ với xuống giọng chưa đạt (chủ sách 15-11). Người chung giọng chọn
    như tô màu đồ thị đồng xuất hiện: tránh người nói kề nó trong một cuộc đối thoại, rồi người cùng cảnh, rồi cùng chương,
    rồi chọn người giữ ở xa nó nhất trong sách, rồi người giữ ít câu (vai nhiều câu giữ được giọng riêng). Vòng gọi theo số
    câu giảm dần, nên vai chính nhận giọng riêng trước. Tất định: mọi phép hoà rơi về thứ tự danh mục.
    """
    def __init__(self, narrator_voice: str, other_narrators: Iterable[str] = ()) -> None:
        self.narrator_voice = narrator_voice
        self.not_for_characters = frozenset({str(narrator_voice), *map(str, other_narrators)})
        self.usage: Counter[str] = Counter()
        self.holders: dict[str, set[str]] = {}
        self.chapters_of: dict[str, set[int]] = {}
        self.scenes_of: dict[str, Counter[tuple[int, int]]] = {}
        self.partners_of: dict[str, set[str]] = {}

    def note_chapters(self, who: str, chapters: set[int]) -> None:
        self.chapters_of[str(who)] = set(chapters)

    def note_scenes(self, who: str, scenes: dict[tuple[int, int], int]) -> None:
        """Cảnh (chapter_id, số thứ tự cảnh) người này nói, kèm số câu ở mỗi cảnh."""
        self.scenes_of[str(who)] = Counter(scenes)

    def note_partners(self, who: str, partners: Iterable[str]) -> None:
        """Những người nói kề người này trong một cuộc đối thoại (`speaking_cooccurrence`)."""
        self.partners_of[str(who)] = set(map(str, partners))

    def _pool(self, gender: str) -> list[dict[str, str]]:
        genders = (gender,) if gender in (GENDER_MALE, GENDER_FEMALE) else (GENDER_FEMALE, GENDER_MALE)
        pool = [p for g in genders for p in casting_presets(g, automatic=True)]
        candidates = [p for p in pool if p["name"] not in self.not_for_characters]
        if not candidates:
            # Mọi giọng đạt đều đã từng kể sách này: giọng dẫn CŨ nhường lại, giọng dẫn hiện tại thì không.
            candidates = [p for p in pool if p["name"] != self.narrator_voice]
        if not candidates:
            raise RuntimeError(f"Không còn giọng đạt nào cho giới {gender!r} ngoài giọng người kể {self.narrator_voice!r}")
        return candidates

    def choose(self, gender: str, *, npc: bool, age: str = "unknown", who: str = "") -> dict[str, str]:
        gender = casting_gender(gender, age)
        if gender not in (GENDER_MALE, GENDER_FEMALE):
            return self._choose_unknown(npc=npc, age=age, who=who)
        return self._choose_ranked(gender, who=who)

    def _choose_ranked(self, gender: str, *, who: str) -> dict[str, str]:
        """Apply the same approved-pool graph priorities for either gender or both."""
        candidates = self._pool(gender)
        mine = self.chapters_of.get(who, set())
        my_scenes = self.scenes_of.get(who, Counter())
        my_partners = self.partners_of.get(who, set())
        # Hoà giữa hai giới (giới chưa rõ) theo khoá tên ổn định, cùng khoá với luật trung tính của castfix: chẵn nữ, lẻ nam.
        leaning = GENDER_FEMALE if stable_int(f"unknown-gender::{who}") % 2 == 0 else GENDER_MALE

        def rank(preset: dict[str, Any]) -> tuple[Any, ...]:
            name = str(preset["name"])
            holders = sorted(self.holders.get(name, ()))
            occupied = set().union(*(self.chapters_of.get(h, set()) for h in holders))
            scenes = set().union(*(self.scenes_of.get(h, Counter()).keys() for h in holders))
            nearest = min((abs(a - b) for a in mine for b in occupied), default=None)
            lines = sum(sum(self.scenes_of.get(h, Counter()).values()) for h in holders)
            return (self.usage[name] > 0,
                    sum(1 for h in holders if h in my_partners),
                    len(set(my_scenes) & scenes),
                    len(mine & occupied),
                    -(nearest if nearest is not None else 1 << 30),
                    str(preset["gender"]) != leaning if gender not in (GENDER_MALE, GENDER_FEMALE) else False,
                    self.usage[name], lines,
                    auto_rank(name, str(preset["gender"])),
                    *casting_preset_priority(preset))
        selected = min(candidates, key=rank)
        self.reserve(str(selected["name"]), who=who)
        return selected

    def _choose_unknown(self, *, npc: bool, age: str, who: str) -> dict[str, str]:
        """Neutral casting keeps graph priorities ahead of the stable gender tie-break."""
        return self._choose_ranked("unknown", who=who)

    def reserve(self, preset_name: str, who: str | None = None) -> None:
        self.usage[str(preset_name)] += 1
        if who:
            self.holders.setdefault(str(preset_name), set()).add(str(who))


def character_preset_allowed(preset: str, excluded: Any) -> bool:
    """Every character voice, including a pin, excludes the narration presets."""
    return str(preset) not in excluded


def _pinned_profile_id(
    db: ProjectDB,
    locked_voices: dict[str, str],
    canonical: str,
    allocator: Any,
    local: bool,
    log: Any,
) -> int | None:
    """The voice a previous run gave this character, if somebody carried it over.

    Returns None when nothing is pinned, which is every character until `port_casting.py`
    runs - so a project that never used it casts exactly as it did before.

    A pinned key that names no profile in this project is reported and ignored rather than
    raising: the run should not die because a carried decision has gone stale, and casting
    afresh is a defensible answer. It is logged because silently re-casting a voice somebody
    chose is not.
    """
    # `canonical` has already been through canonical_key at the call site, and
    # locked_character_voices keys the same way; applying it again is idempotent and says so.
    voice_key = locked_voices.get(canonical_key(canonical), "")
    if not voice_key:
        return None
    try:
        row = db.voice_profile_by_key(voice_key)
    except KeyError:
        log(f"Giọng đã ghim {voice_key!r} cho {canonical!r} không có trong project; cấp phát lại.")
        return None
    if not character_preset_allowed(str(row["preset_name"]), allocator.not_for_characters):
        log(f"Giọng đã ghim của {canonical!r} trùng giọng người kể; cấp phát lại.")
        return None
    # No reserve() here: reserve_pinned_voices has already counted every pinned preset once,
    # before any casting began. Counting again for the characters that happen to speak would
    # make their voices look more used than the pinned voices of silent characters, which is
    # the ranking reading a difference that does not exist.
    return int(row["id"])


def reserve_pinned_voices(
    db: ProjectDB,
    locked_voices: dict[str, str],
    allocator: Any,
    log: Callable[[str], None],
) -> int:
    """Take every pinned voice out of circulation before a single character is cast.

    `reserve` explains why a pinned voice must be counted at all. This is the other half:
    counting it for **every** pinned character, not only the ones with something to say in
    this batch.

    A character who is pinned and silent used to leave its voice looking free, and an unused
    preset always sorts first. Measured on alpha.56: THEOSBANE said nothing across chapters
    010-018, so nothing reserved `preset_thanh_binh_f093_p-04`, and the allocator handed that
    exact voice to SAMAEL. alpha.55, whose pinned characters all spoke, had no collisions at
    all. THEOSBANE appears in 156 of the book's 478 chapters, so the two would have gone on
    sharing a voice for a third of the book.

    Returns how many were reserved. A pin naming a profile this project does not have is
    reported and skipped - the run should not die because a carried decision went stale, and
    it is said out loud because silently re-casting a voice somebody chose is not acceptable.
    """
    reserved = 0
    for canonical, voice_key in sorted(locked_voices.items()):
        if not voice_key:
            continue
        try:
            row = db.voice_profile_by_key(voice_key)
        except KeyError:
            log(
                f"Giọng đã ghim {voice_key!r} cho {canonical!r} không có trong project;"
                " bỏ qua khi giữ chỗ."
            )
            continue
        # Mỗi preset là một giọng; pin giữ chỗ trước lượt phân vai theo số câu.
        if not character_preset_allowed(str(row["preset_name"]), allocator.not_for_characters):
            log(f"Không giữ chỗ giọng đã ghim của {canonical!r}: trùng giọng người kể.")
            continue
        allocator.reserve(str(row["preset_name"]), who=canonical)
        reserved += 1
    return reserved


def voice_profile_spec(preset: dict[str, str]) -> dict[str, Any]:
    """Khoá và seed thuộc preset; hai người dùng chung giọng nghe giống nhau."""
    name = str(preset["name"])
    engine = str(preset.get("engine", ENGINE_VIENEU))
    from .voice_balance import voice_key, engine_version
    key = voice_key(engine, engine_version(engine), name)
    from .voice_balance import constants_for_key
    constants_for_key(key)
    return {"voice_key": key, "engine": engine, "preset_name": name,
            "description": preset["description"], "seed": stable_int(f"voice::{key}"), "status": "ready"}


def _profile_for_preset(db: ProjectDB, preset: dict[str, str], cache: dict[str, int]) -> int:
    spec = voice_profile_spec(preset)
    if spec["voice_key"] not in cache:
        cache[spec["voice_key"]] = db.upsert_voice_profile(spec)
    return cache[spec["voice_key"]]


def _legacy_personality_hint(note: Any) -> str | None:
    match = LEGACY_PERSONALITY_PREFIX_PATTERN.match(str(note or ""))
    if match is None:
        return None
    value = " ".join(match.group(1).split())
    if (
        not value
        or not any(character.isalpha() for character in value)
        or any(
            not (
                character.isalnum()
                or character.isspace()
                or character in {"_", "-", "'", "’"}
            )
            for character in value
        )
    ):
        return None
    return value


def _personality(rows: list[Any]) -> str:
    return next(
        (
            personality
            for row in rows
            if (personality := _legacy_personality_hint(row["analysis_notes"]))
            is not None
        ),
        "",
    )


def _merge_local_speakers_with_named_identity(
    db: ProjectDB,
    log: Callable[[str], None],
) -> None:
    rows = list(db.list_segments())
    named_by_chapter_and_label: dict[tuple[int, str], Counter[str]] = defaultdict(Counter)
    for row in rows:
        speaker = str(row["speaker"])
        normalized = normalize_name(speaker)
        if (
            is_local_speaker(speaker)
            or speaker.casefold() in RESERVED_SPEAKERS
            or normalized in PRONOUNS
        ):
            continue
        named_by_chapter_and_label[(int(row["chapter_id"]), normalized)][speaker] += 1

    local_speakers = {
        str(row["speaker"])
        for row in rows
        if is_local_speaker(row["speaker"])
    }
    for local_speaker in sorted(local_speakers, key=str.casefold):
        matching_rows = [row for row in rows if str(row["speaker"]) == local_speaker]
        if not matching_rows:
            continue
        chapter_id = int(matching_rows[0]["chapter_id"])
        label = normalize_name(local_speaker_label(local_speaker))
        candidates = named_by_chapter_and_label.get((chapter_id, label))
        if not candidates:
            candidates = _named_description_owner(named_by_chapter_and_label, chapter_id, label)
        if not candidates:
            continue
        named_rows = [r for r in rows if str(r["speaker"]) in candidates]
        if not all(_compatible_local_traits(matching_rows, named_rows, field) for field in ("gender", "age")):
            continue
        named_speaker = sorted(
            candidates,
            key=lambda candidate: (-candidates[candidate], candidate.casefold()),
        )[0]
        rewritten = db.rewrite_speaker(local_speaker, named_speaker)
        if rewritten:
            log(
                f"Hợp nhất nhân vật cục bộ cùng chapter: "
                f"{local_speaker_display(local_speaker)} → {named_speaker} "
                f"({rewritten} segment)."
            )


def _named_description_owner(
    named_by_chapter_and_label: dict[tuple[int, str], Counter[str]], chapter_id: int, label: str,
) -> Counter[str] | None:
    """Vai cục bộ trơn ("người phụ nữ", "cô gái": chỉ chữ chỉ người) trong một chương mà ĐÚNG MỘT nhân vật có nhãn mô tả mở
    bằng chính cụm ấy cũng nói ("Người Phụ Nữ Bí Ẩn Qua Điện Thoại"): là người ấy. castfix 15-11: người phụ nữ gọi điện
    vừa là nhãn mô tả, vừa là "người phụ nữ" cục bộ ở chương 1, 2, 9 - mỗi chương một giọng mới. Hai nhân vật mô tả cùng
    mở bằng cụm ấy trong chương: mơ hồ, giữ nguyên."""
    words = label.split()
    if len(words) < 2 or not all(word in DESCRIPTIVE_PERSON_WORDS for word in words):
        return None
    owners = [(named, candidates) for (chapter, named), candidates in named_by_chapter_and_label.items()
              if chapter == chapter_id and named.startswith(label + " ") and _descriptive_content(named) is not None]
    return owners[0][1] if len(owners) == 1 else None


def _compatible_local_traits(left: list[Any], right: list[Any], field: str) -> bool:
    left_values = {str(row[field]) for row in left if str(row[field]) != "unknown"}
    right_values = {str(row[field]) for row in right if str(row[field]) != "unknown"}
    return not left_values or not right_values or bool(left_values & right_values)


def _semantic_local_label(label: str) -> str:
    tokens = [
        token
        for token in slugify(label).split("_")
        if token and token not in LOCAL_LABEL_STOPWORDS
    ]
    return "_".join(tokens)


def _local_continuity_family(speaker: str, rows: list[Any]) -> str:
    label = normalize_name(local_speaker_label(speaker))
    if any(
        label == prefix or label.startswith(f"{prefix} ")
        for prefix in LOCAL_CHILD_LABEL_PREFIXES
    ):
        return f"child::{_majority(rows, 'gender')}"
    return f"label::{_semantic_local_label(label)}"


def _local_speaker_with_label(speaker: str, label: str) -> str | None:
    if not is_local_speaker(speaker):
        return None
    prefix, _separator, _old_label = speaker.rpartition("::")
    return f"{prefix}::{label}" if prefix else None


def _repair_cross_batch_dialogue_continuations(
    db: ProjectDB,
    log: Callable[[str], None],
) -> None:
    rows = sorted(db.list_segments(), key=lambda row: (int(row["chapter_id"]), int(row["seq"])))
    previous: dict[str, Any] | None = None
    repaired = 0
    for row in rows:
        current = {
            "row": row,
            "kind": str(row["kind"]),
            "speaker": str(row["speaker"]),
            "gender": str(row["gender"]),
            "age": str(row["age"]),
        }
        if previous is not None:
            previous_row = previous["row"]
            same_chapter = int(previous_row["chapter_id"]) == int(row["chapter_id"])
            adjacent_seq = int(row["seq"]) == int(previous_row["seq"]) + 1
            adjacent_paragraph = int(row["paragraph_index"]) == int(
                previous_row["paragraph_index"]
            ) + 1
            previous_text = str(previous_row["text"]).rstrip()
            text = str(row["text"]).lstrip()
            continuation = bool(
                same_chapter
                and adjacent_seq
                and adjacent_paragraph
                and previous["kind"] == "dialogue"
                and current["kind"] == "dialogue"
                # Cùng phép thử với bước sửa trong lô: gạch đầu dòng ("- ...") hay ngoặc đơn cũng mở lượt mới,
                # không chỉ dấu ngoặc kép - sách thoại gạch từng bị chép người nói câu đầu cho cả cuộc thoại.
                and not opens_a_new_turn(previous_text, text)
            )
            if continuation and current["speaker"] != previous["speaker"]:
                changed = db.rewrite_segment_speakers(
                    [int(row["id"])],
                    speaker=str(previous["speaker"]),
                    gender=str(previous["gender"]),
                    age=str(previous["age"]),
                )
                repaired += changed
                if changed:
                    current.update(
                        {
                            "speaker": previous["speaker"],
                            "gender": previous["gender"],
                            "age": previous["age"],
                        }
                    )
        previous = current
    if repaired:
        log(f"Đã giữ identity xuyên batch cho {repaired} câu thoại nối tiếp.")


def _repair_crowd_dialogue_blocks(
    db: ProjectDB,
    log: Callable[[str], None],
) -> None:
    rows = sorted(db.list_segments(), key=lambda row: (int(row["chapter_id"]), int(row["seq"])))
    attribution_by_stable_id = {
        str(row["stable_id"]): {
            "kind": str(row["kind"]),
            "speaker": str(row["speaker"]),
            "confidence": float(row["confidence"]),
        }
        for row in rows
    }
    repaired = 0
    for index, row in enumerate(rows):
        if (
            str(row["kind_hint"]) != "narration"
            or str(row["kind"]) == "dialogue"
            or CROWD_ATTRIBUTION_PATTERN.search(str(row["text"])) is None
        ):
            continue
        block: list[Any] = []
        cursor = index - 1
        expected_seq = int(row["seq"]) - 1
        block_speaker: str | None = None
        while cursor >= 0 and len(block) < CROWD_DIALOGUE_BLOCK_MAX_SEGMENTS:
            candidate = rows[cursor]
            if int(candidate["chapter_id"]) != int(row["chapter_id"]):
                break
            if int(candidate["seq"]) != expected_seq:
                break
            if str(candidate["kind"]) != "dialogue":
                break
            candidate_speaker = str(candidate["speaker"])
            if block_speaker is None:
                block_speaker = candidate_speaker
            elif candidate_speaker != block_speaker:
                break
            attributed_speaker = _explicit_speaker_attribution(
                rows,
                cursor,
                attribution_by_stable_id,
            )
            if (
                attributed_speaker is not None
                and attributed_speaker.casefold()
                != f"{LOCAL_SPEAKER_REQUEST_PREFIX}người dân".casefold()
            ):
                break
            block.append(candidate)
            expected_seq -= 1
            cursor -= 1
        if not block:
            continue
        by_target: dict[str, list[int]] = defaultdict(list)
        for candidate in block:
            target = _local_speaker_with_label(str(candidate["speaker"]), "người dân")
            if target is not None:
                by_target[target].append(int(candidate["id"]))
        for target, segment_ids in by_target.items():
            candidates_by_id = {int(candidate["id"]): candidate for candidate in block}
            for segment_id in segment_ids:
                candidate = candidates_by_id[segment_id]
                repaired += db.rewrite_segment_speakers(
                    [segment_id],
                    speaker=target,
                    gender="unknown",
                    age="unknown",
                )
    if repaired:
        log(f"Đã sửa {repaired} câu hô của đám đông từ lời dẫn tập thể kế tiếp.")


def _merge_adjacent_local_speakers(
    db: ProjectDB,
    log: Callable[[str], None],
) -> None:
    rows = list(db.list_segments())
    identities: dict[tuple[int, str], list[Any]] = defaultdict(list)
    for row in rows:
        speaker = str(row["speaker"])
        if not is_local_speaker(speaker):
            continue
        identities[(int(row["chapter_id"]), speaker)].append(row)

    grouped: dict[tuple[int, str], dict[str, list[Any]]] = defaultdict(dict)
    for (chapter_id, speaker), speaker_rows in identities.items():
        family = _local_continuity_family(speaker, speaker_rows)
        grouped[(chapter_id, family)][speaker] = speaker_rows

    for (_chapter_id, family), identities in grouped.items():
        ordered = sorted(
            identities.items(),
            key=lambda item: min(int(row["seq"]) for row in item[1]),
        )
        if len(ordered) < 2:
            continue
        # Repeated generic labels and proximity do not prove a shared person.
        from .name_snap import is_name_label
        if not all(is_name_label(local_speaker_label(speaker)) and _looks_like_proper_name(local_speaker_label(speaker))
                   for speaker, _speaker_rows in ordered):
            continue
        canonical_speaker, canonical_rows = ordered[0]
        canonical_last_seq = max(int(row["seq"]) for row in canonical_rows)
        for speaker, speaker_rows in ordered[1:]:
            first_seq = min(int(row["seq"]) for row in speaker_rows)
            compatible = _compatible_local_traits(
                canonical_rows,
                speaker_rows,
                "gender",
            ) and _compatible_local_traits(canonical_rows, speaker_rows, "age")
            gap = first_seq - canonical_last_seq
            if (
                gap <= 0
                or gap > LOCAL_SPEAKER_CONTINUITY_MAX_SEGMENT_GAP
                or not compatible
                or normalize_local_label(local_speaker_label(speaker)) != normalize_local_label(local_speaker_label(canonical_speaker))
            ):
                canonical_speaker = speaker
                canonical_rows = speaker_rows
                canonical_last_seq = max(int(row["seq"]) for row in speaker_rows)
                continue
            rewritten = db.rewrite_speaker(speaker, canonical_speaker)
            if rewritten:
                log(
                    "Hợp nhất NPC cục bộ liền cảnh: "
                    f"{local_speaker_display(speaker)} → "
                    f"{local_speaker_display(canonical_speaker)} ({rewritten} segment)."
                )
            canonical_rows = [*canonical_rows, *speaker_rows]
            canonical_last_seq = max(
                canonical_last_seq,
                max(int(row["seq"]) for row in speaker_rows),
            )


def assert_voice_stability(db: ProjectDB, log: Callable[[str], None] = lambda _m: None) -> None:
    """Refuse a casting where one person would be read by two different voices."""
    # One character, one voice - checked on the resolved character rather than on the
    # speaker label. Checking labels was a blind spot with real consequences: a boy who
    # appeared as a named character in one chapter and as a local NPC in another held two
    # voices three semitones apart, and every label individually had exactly one voice, so
    # this reported success. Local labels were skipped outright, which made the gap worse.
    profiles_by_character: dict[int, set[int]] = defaultdict(set)
    profiles_by_speaker: dict[str, set[int]] = defaultdict(set)
    # Explicit narration presentation is tracked separately from character identity.
    presented: set[int] = set()
    if callable(getattr(db, "connect", None)):
        with db.connect() as conn:
            presented = {int(r[0]) for r in conn.execute(
                "SELECT s.id FROM segments s JOIN chapter_teller_lines t ON t.segment_id=s.id "
                "WHERE t.original_speaker=s.speaker "
                "AND t.original_character_id IS s.canonical_character_id "
                "AND t.applied_character_id IS s.canonical_character_id AND t.applied_profile_id=s.voice_profile_id")}
    for row in db.list_segments():
        if presented and int(row["id"]) in presented:
            continue
        speaker = str(row["speaker"])
        normalized = normalize_name(speaker)
        profile_id = row["voice_profile_id"]
        character_id = row["canonical_character_id"]
        if speaker != "UNKNOWN" and not is_local_speaker(speaker) and normalized not in PRONOUNS:
            if profile_id is None:
                raise RuntimeError(f"Speaker {speaker!r} has no locked voice profile")
            profiles_by_speaker[normalized].add(int(profile_id))
        if character_id is not None and profile_id is not None:
            profiles_by_character[int(character_id)].add(int(profile_id))
    unstable = {
        speaker: sorted(profile_ids)
        for speaker, profile_ids in profiles_by_speaker.items()
        if len(profile_ids) != 1
    }
    if unstable:
        raise RuntimeError(f"A speaker name resolved to multiple voice profiles: {unstable}")
    split_characters = {
        character_id: sorted(profile_ids)
        for character_id, profile_ids in profiles_by_character.items()
        if len(profile_ids) != 1
    }
    if split_characters:
        raise RuntimeError(
            f"A character resolved to multiple voice profiles: {split_characters}"
        )

    # And the other direction, which nothing checked until alpha.55 produced it. Two
    # characters on one profile sound like the same person, and no gate downstream can tell:
    # every segment is verified, every chapter publishes, and only a listener finds it.
    #
    # It is reported rather than raised because at some book size sharing becomes
    # unavoidable - there are only so many presets - and killing a
    # run over an inevitability would be worse than saying so. alpha.54 cast 23 characters
    # into 23 distinct voices, so at this scale a collision means something is wrong, not
    # that the catalogue ran out.
    shared_profiles = {
        profile_id: sorted(character_ids)
        for profile_id, character_ids in _characters_by_profile(profiles_by_character).items()
        if len(character_ids) > 1
    }
    if shared_profiles:
        log(
            "CẢNH BÁO: nhiều nhân vật dùng chung một giọng, người nghe sẽ tưởng là cùng "
            f"một người: {shared_profiles}"
        )


def _characters_by_profile(
    profiles_by_character: dict[int, set[int]],
) -> dict[int, list[int]]:
    inverted: dict[int, list[int]] = defaultdict(list)
    for character_id, profile_ids in profiles_by_character.items():
        for profile_id in profile_ids:
            inverted[int(profile_id)].append(int(character_id))
    return inverted


def _book_exposure(db: Any) -> dict[str, int]:
    """Số câu cộng dồn qua cả chuỗi lô, theo `canonical_key` - sổ `character_exposure`.

    Sổ do `scripts/backfill_exposure.py` ghi vào project trước mỗi lô; project không có sổ (cũ, test,
    một bản sao) trả rỗng, và mọi phép xếp hạng dùng nó trở về như khi chưa có nó.
    """
    try:
        with db.connect() as conn:
            rows = conn.execute("SELECT canonical_name, dialogue_lines FROM character_exposure").fetchall()
    except Exception:  # noqa: BLE001 - bảng vắng, db giả trong test: không có sổ thì không xếp theo sổ
        return {}
    exposure: dict[str, int] = {}
    for name, lines in rows:
        key = canonical_key(str(name))
        exposure[key] = max(exposure.get(key, 0), int(lines or 0))
    return exposure


def _drop_pins_that_share_a_chapter(
    rows: list[Any],
    locked_voices: dict[str, str],
    log: Any,
    exposure: dict[str, int] | None = None,
) -> dict[str, str]:
    """Bỏ pin của người ít câu hơn khi hai người CÙNG GHIM một giọng và CÙNG NÓI một chương.

    `_pinned_profile_id` giữ pin hợp lệ với giọng người kể; còn khi pin được phép
    dùng chung: từ 11:00 ngày 2026-09-15 `pin_the_book_cast` cho hai người **chưa từng cùng
    chương** chia một giọng (đúng luật holder của bộ cấp giọng). Ở lô sau họ có thể gặp nhau, và
    lô 3 cuốn 2 gặp ngay: **5 va chạm cùng chương, cả 5 là pin gặp pin** — Verdi + Christopher ở
    chương 12 và 14, Rhine + ORVARIT ở 16, SMILE + SARD ở 32, Camil + Nghe ở 36.

    Doanh nghĩa của dự án xếp "hai người một giọng trong cùng chương" **nặng hơn** "một người đổi
    giọng giữa các chương" (người nghe tưởng là cùng một người, ngay trong một cảnh). Nên ở đúng
    chỗ hai điều ấy xung đột, nhất quán phải nhường.

    Ai giữ: người **quen hơn trên cả cuốn** - số câu cộng dồn qua chuỗi lô (`exposure`, sổ
    `character_exposure`), rồi mới tới số câu trong lô. Bản trước xếp theo số câu trong lô, và lô 8 cuốn 2
    (19-09) bỏ pin của VICTOR - 329 câu qua 18 lô, 64 chương một giọng - vì MORRIS (54 câu cả cuốn) nói
    nhiều hơn trong riêng lô ấy; VICTOR đổi giọng ở 4 chương. Không có sổ thì như cũ. Người kia mất pin và
    đi qua `allocator.choose()`, thứ đã tránh người cùng chương sẵn.
    """
    exposure = exposure or {}
    if not locked_voices:
        return locked_voices
    chapters: dict[str, set[int]] = {}
    lines: dict[str, int] = {}
    for row in rows:
        speaker = str(row["speaker"])
        if speaker.casefold() in RESERVED_SPEAKERS:
            continue
        identity = canonical_key(speaker)
        if identity not in locked_voices:
            continue
        chapters.setdefault(identity, set()).add(int(row["chapter_id"]))
        lines[identity] = lines.get(identity, 0) + 1
    by_voice: dict[str, list[str]] = {}
    for identity, voice in locked_voices.items():
        if identity in chapters:
            by_voice.setdefault(voice, []).append(identity)
    dropped: set[str] = set()
    for voice, identities in sorted(by_voice.items()):
        if len(identities) < 2:
            continue
        # Người quen hơn trên cả cuốn trước, rồi người nhiều câu trong lô; ai đã giữ thì người sau chỉ
        # mất pin nếu CHẠM chương của họ.
        ranked = sorted(
            identities,
            key=lambda name: (-exposure.get(name, 0), -lines.get(name, 0), name),
        )
        holders: list[str] = []
        for identity in ranked:
            clash = next(
                (
                    holder
                    for holder in holders
                    if chapters[identity] & chapters[holder]
                ),
                None,
            )
            if clash is None:
                holders.append(identity)
                continue
            dropped.add(identity)
            shared = sorted(chapters[identity] & chapters[clash])
            log(
                f"Bỏ giọng đã ghim của {identity} ({lines.get(identity, 0)} câu, "
                f"{exposure.get(identity, 0)} cả cuốn): trùng {voice} với {clash} "
                f"({lines.get(clash, 0)} câu, {exposure.get(clash, 0)} cả cuốn) ở chương {shared}. "
                "Hai người một giọng trong cùng chương nặng hơn một người đổi giọng."
            )
    if not dropped:
        return locked_voices
    return {name: voice for name, voice in locked_voices.items() if name not in dropped}


def _drop_pins_that_contradict_a_person(
    db: Any,
    locked_voices: dict[str, str],
    locked_genders: dict[str, str],
    locked_ages: dict[str, str],
    log: Any,
) -> dict[str, str]:
    """Giữ preset hợp với phái người nghe đã ghim; trẻ con giữ được preset nữ (`preset_fits_person`)."""
    kept: dict[str, str] = {}
    for key, voice_key in locked_voices.items():
        gender = locked_genders.get(key)
        age = locked_ages.get(key)
        preset = preset_gender_of_voice_key(voice_key)
        contradicts = not preset_fits_person(preset, gender, age)
        if not contradicts:
            kept[key] = voice_key
            continue
        reason = f"là preset {preset}, còn người nghe đã ghim {gender}" + (f"/{age}" if age else "")
        log(f"Bỏ giọng ghim của {key}: {voice_key} {reason} - cấp lại giọng.")
        db.event(
            "warning",
            "CASTING_PIN_CONTRADICTS_A_PERSON",
            f"{key}: dropped ported voice {voice_key}",
            {"character": key, "voice_key": voice_key, "preset_gender": preset,
             "locked_gender": gender, "locked_age": age},
        )
    return kept


def _resolve_first_person_labels_by_chapter(
    db: ProjectDB,
    identity: str,
    chapters: dict[int, str],
    log: Callable[[str], None],
    sections: dict[int, list[dict[str, Any]]] | None = None,
) -> int:
    """Người kể theo chương (`voices.first_person_chapters`): nhãn đại từ ngôi thứ nhất của mỗi chương về đúng người kể
    của CHƯƠNG ấy (chương không đặt thì về người kể cả cuốn; chương kể ngôi ba thì để nguyên như cuốn ngôi ba).

    `sections`: các đoạn người kể người dùng đã nhận (narrator_sections.accepted) - câu nằm trong đoạn thì theo người kể của
    ĐOẠN (rỗng = ngôi ba, để nguyên), không theo chương. Không có đoạn nào thì y như trước."""
    if identity and normalize_name(identity) in PRONOUNS:
        identity = ""
    narrator_of: dict[int, str] = {}
    from .analysis import _chapter_index_of

    for chapter in db.list_chapters():
        narrator = chapters.get(_chapter_index_of(chapter), identity)
        if narrator and normalize_name(narrator) not in PRONOUNS:
            narrator_of[int(chapter["id"])] = canonical_key(narrator)
    labels = sorted({str(row["speaker"]) for row in db.list_segments()
                     if normalize_name(str(row["speaker"])) in FIRST_PERSON_PRONOUNS})
    moved = 0
    notes: list[str] = []
    # Đoạn đã nhận -> (chương, từ seq, đến seq) theo từng người kể; câu trong đoạn không đi theo người kể của chương.
    chapter_of = {_chapter_index_of(chapter): int(chapter["id"]) for chapter in db.list_chapters()}
    spans: dict[str, list[tuple[int, int, int]]] = {}
    all_spans: list[tuple[int, int, int]] = []
    for index, entries in sorted((sections or {}).items()):
        for entry in entries:
            if index not in chapter_of:
                continue
            span = (chapter_of[index], int(entry["from_seq"]), int(entry["to_seq"]))
            all_spans.append(span)
            narrator = str(entry.get("narrator") or "").strip()
            if narrator and normalize_name(narrator) not in PRONOUNS:
                spans.setdefault(canonical_key(narrator), []).append(span)
    for canonical in sorted(set(narrator_of.values()) | set(spans)):
        ids = [chapter_id for chapter_id, name in narrator_of.items() if name == canonical]
        for speaker in labels:
            if canonical_key(speaker) == canonical:
                continue
            rewritten = 0
            if ids:
                rewritten += db.rewrite_speaker(speaker, canonical, chapter_ids=ids,
                                                **({"except_ranges": all_spans} if all_spans else {}))
            if spans.get(canonical):
                rewritten += db.rewrite_speaker(speaker, canonical, only_ranges=spans[canonical])
            if rewritten:
                moved += rewritten
                notes.append(f"{speaker}->{canonical}={rewritten}")
    if moved:
        log(f"{moved} câu mang nhãn đại từ ngôi thứ nhất về người kể của chương ({', '.join(notes)}).")
        db.event(
            "info",
            "FIRST_PERSON_LABELS_RESOLVED",
            f"{moved} first-person pronoun lines were attributed to each chapter's narrator",
            {"identity": canonical_key(identity) if identity else "", "labels": notes,
             "chapters": {str(index): name for index, name in sorted(chapters.items())}},
        )
    return moved


def resolve_first_person_labels(
    db: ProjectDB,
    settings: dict[str, Any],
    log: Callable[[str], None],
) -> int:
    """Một cuốn kể ngôi thứ nhất: nhãn `tôi` / `ta` / `me` là lời của CHÍNH người kể.

    Không có `voices.first_person_identity` thì hàm này không làm gì - và đó là mặc định, vì
    "tôi là ai" là **một sự thật về cuốn sách**, không phải thứ máy suy ra được. Cùng họ với
    `EBOOK_SOURCE_DIR`, `EBOOK_PLAN`, `EBOOK_ALBUM`: chủ sách nói, dự án ghi vào project.

    Đo lúc 04:00 ngày 2026-09-16 trên dữ liệu thật của hai cuốn, và hai cuốn cho hai câu trả lời
    trái nhau - đó là lý do phải có công tắc thay vì một luật chung:

    - **Cuốn 1** (kể ngôi thứ nhất): 129 câu mang nhãn ngôi thứ nhất, ba cách viết (`ME` 94,
      `Tôi` 34, `TÔI` 1), tất cả là lời của nhân vật chính. Trước bản vá chúng bị cast thành
      **hai giọng nam khác** anh ta; sau `patch_a_pronoun_is_not_a_character` chúng về nhóm vô
      danh - một giọng sai nhưng nhất quán; với `first_person_identity=SAMAEL` chúng về đúng
      giọng mà 451 câu khác của anh ta đang dùng.
    - **Cuốn 2** (kể ngôi thứ ba): 10 câu mang nhãn `Mình`, và **cả 10 là nhật ký của nữ phù
      thủy** mà Lucien đang đọc (chương 022/023/032) - tức lời của người thứ ba, không phải của
      người kể. Nếu luật này tự bật thì nó sẽ gán nhật ký ấy cho một danh tính sai. Cuốn 2 để
      trống công tắc và không đổi một chút nào.

    Viết lại nhãn trong SQLite (`rewrite_speaker`) chứ không chỉ đổi lúc phân vai: sau đó mọi
    tầng dưới - báo cáo, `one_person_one_voice`, số lần nhắc, pin - đều thấy cùng một người, và
    đó chính là lối `RESERVED_SPEAKERS` ở trên đã đi cho `NARRATOR`/`UNKNOWN`.
    """
    identity = str(settings.get("voices", {}).get("first_person_identity", "")).strip()
    from .analysis import first_person_chapters

    chapters = first_person_chapters(settings)
    # Đoạn người kể người dùng đã nhận (narrator_sections.json cạnh sổ): chỉ có nghĩa khi sách có người kể "tôi".
    root = getattr(getattr(db, "path", None), "parent", None)
    sections = narrator_sections.accepted(narrator_sections.load(root)) if root is not None and (identity or chapters) else {}
    if chapters or sections:
        return _resolve_first_person_labels_by_chapter(db, identity, chapters, log, sections or None)
    if not identity:
        return 0
    if normalize_name(identity) in PRONOUNS:
        # Một đại từ không thể là câu trả lời cho "tôi là ai": phép so ở `build_registry_and_cast`
        # gấp chữ, nên dù có viết lại nhãn thành `TÔI` thì nó vẫn khớp `PRONOUNS` và vẫn về nhóm
        # vô danh - công tắc sẽ im lặng vô dụng. `cli create --first-person` từ chối thẳng; ở đây
        # thì nói ra rồi không làm gì, vì nổ giữa lúc phân tích là làm chết cả lô.
        log(f'"{identity}" là một đại từ, không phải một danh tính - bỏ qua first_person_identity.')
        db.event(
            "warning",
            "FIRST_PERSON_IDENTITY_IS_A_PRONOUN",
            f"voices.first_person_identity={identity!r} is a pronoun, not a character",
            {"identity": identity},
        )
        return 0
    canonical = canonical_key(identity)
    moved = 0
    labels: list[str] = []
    for speaker in sorted({str(row["speaker"]) for row in db.list_segments()}):
        if normalize_name(speaker) not in FIRST_PERSON_PRONOUNS:
            continue
        if canonical_key(speaker) == canonical:
            continue
        rewritten = db.rewrite_speaker(speaker, canonical)
        if rewritten:
            moved += rewritten
            labels.append(f"{speaker}={rewritten}")
    if moved:
        log(
            f"{moved} câu mang nhãn đại từ ngôi thứ nhất về {canonical} "
            f"({', '.join(labels)}): cuốn này kể ở ngôi thứ nhất."
        )
        db.event(
            "info",
            "FIRST_PERSON_LABELS_RESOLVED",
            f"{moved} first-person pronoun lines were attributed to {canonical}",
            {"identity": canonical, "labels": labels},
        )
    return moved


def snap_labels_to_chapter_names(
    db: ProjectDB,
    settings: dict[str, Any],
    log: Callable[[str], None],
) -> int:
    """Nhãn người nói mà chữ chương không viết về dạng tên chương viết (luật ở name_snap.py) - TRƯỚC mọi lượt gom tên, để
    "Toko" không thành nhân vật thứ hai bên cạnh Tooko. Tên đã biết: sổ nhân vật (cả bí danh), người kể ngôi thứ nhất (cả
    cuốn, theo chương, đoạn người dùng đã nhận) và người mà bí danh người nghe trỏ tới. Nhãn người nghe đã gộp (aliases.json)
    thì không đụng: quyết định của người nghe áp sau, ở `_canonicalize_named_speakers`. Trả về số câu đổi nhãn."""
    from .aliases import key as alias_key
    from .aliases import load as listener_aliases
    from .analysis import first_person_chapters
    from .name_snap import is_name_label, snap_map

    root = getattr(getattr(db, "path", None), "parent", None)
    confirmed = listener_aliases(root) if root is not None else {}
    known = {str(row["canonical_name"]) for row in db.list_characters()}
    with db.connect() as conn:
        known.update(str(row["alias"]) for row in conn.execute("SELECT alias FROM character_aliases"))
    known.update(confirmed.values())
    identity = str(settings.get("voices", {}).get("first_person_identity", "") or "").strip()
    if identity.casefold() not in FIRST_PERSON_PRONOUNS:
        known.add(identity)
    known.update(first_person_chapters(settings).values())
    if root is not None:
        known.update(entry["narrator"] for entries in narrator_sections.accepted(narrator_sections.load(root)).values()
                     for entry in entries)
    known = {
        name for name in known
        if name and is_name_label(name) and not is_local_speaker(name) and not name.upper().startswith("ANONYMOUS_")
    }
    chapter_index = {int(row["id"]): int(row["chapter_index"]) for row in db.list_chapters()}
    by_chapter: dict[int, list[Any]] = defaultdict(list)
    for row in db.list_segments():
        by_chapter[int(row["chapter_id"])].append(row)
    moved = 0
    for chapter_id, rows in sorted(by_chapter.items()):
        snapped = snap_map(((str(row["speaker"]), str(row["text"])) for row in rows), known)
        for label, name in sorted(snapped.items()):
            if alias_key(label) in confirmed:
                continue
            own = [row for row in rows if str(row["speaker"]) == label]
            other = [row for row in rows if identity_key(str(row["speaker"])) == identity_key(name)]
            if other and not _compatible_local_traits(own, other, "gender"):
                continue
            lines = db.rewrite_speaker(label, name, chapter_ids=[chapter_id])
            if not lines:
                continue
            moved += lines
            index = chapter_index.get(chapter_id, chapter_id)
            log(f"  Chương {index}: chữ không viết {label}, chỉ viết {name} - {lines} câu về {name}.")
            db.event(
                "info",
                "SPEAKER_LABEL_SNAPPED_TO_TEXT",
                f"chapter {index}: {lines} lines labelled {label!r} -> {name!r} (the only close name the chapter writes)",
                # stable_ids: câu đã đổi - thẻ "cùng một người?" của Studio trả đúng những câu ấy về nhãn cũ khi người nghe bảo khác.
                {"chapter_index": index, "label": label, "name": name, "lines": lines,
                 "stable_ids": [str(row["stable_id"]) for row in rows if str(row["speaker"]) == label]},
            )
    return moved


def build_registry_and_cast(
    db: ProjectDB,
    settings: dict[str, Any],
    log: Callable[[str], None],
) -> None:
    normalized_thoughts = db.normalize_thought_speakers()
    if normalized_thoughts:
        log(
            f"{normalized_thoughts} đoạn nội tâm không xác định được người nghĩ; "
            "giao cho người kể."
        )

    for speaker in {str(row["speaker"]) for row in db.list_segments()}:
        reserved = RESERVED_SPEAKERS.get(speaker.casefold())
        if reserved and speaker != reserved:
            db.rewrite_speaker(speaker, reserved)

    resolve_first_person_labels(db, settings, log)
    snap_labels_to_chapter_names(db, settings, log)

    _repair_cross_batch_dialogue_continuations(db, log)
    _repair_crowd_dialogue_blocks(db, log)
    aliases_by_speaker = _canonicalize_named_speakers(db, log)
    _repair_dialogue_turns_by_address(db, log, aliases_by_speaker)
    _repair_dialogue_turns_by_lead_in(db, log, aliases_by_speaker)
    _merge_adjacent_local_speakers(db, log)
    _merge_local_speakers_with_named_identity(db, log)

    rows = [row for row in db.list_segments() if str(row["status"]) != "pending"]
    voice_cfg = settings["voices"]
    minimum_main_mentions = int(voice_cfg["minimum_named_character_mentions"])
    locked_genders = db.locked_character_genders()
    locked_ages = db.locked_character_ages()
    locked_voices = db.locked_character_voices()
    locked_voices = _drop_pins_that_contradict_a_person(
        db, locked_voices, locked_genders, locked_ages, log
    )
    # Sau khi pin đã qua phép kiểm "đúng phái", tới phép kiểm "không hai người một giọng trong
    # một chương". Thứ tự này có chủ ý: một pin sai phái thì bỏ dù có va chạm hay không, còn
    # phép kiểm dưới đây chỉ nói về những pin còn lại.
    locked_voices = _drop_pins_that_share_a_chapter(
        rows, locked_voices, log, exposure=_book_exposure(db)
    )
    unresolved_genders = _validate_casting_inputs(
        rows, minimum_main_mentions, log, locked_genders
    )
    for identity, detail in sorted(unresolved_genders.items()):
        # Không im lặng: cùng khuôn với cơ chế máy tự cho qua. Chương vẫn ra sản phẩm, nhưng
        # con số này phải nằm trong báo cáo để người nghe biết mà sửa nếu muốn.
        db.event(
            "warning",
            "CASTING_GENDER_UNRESOLVED",
            f"{identity}: {detail}",
        )
    by_speaker: dict[str, list[Any]] = defaultdict(list)
    anonymous_by_gender: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        speaker = str(row["speaker"])
        normalized = normalize_name(speaker)
        if speaker.casefold() == "unknown" or normalized in PRONOUNS:
            gender = str(row["gender"])
            anonymous_by_gender[gender if gender in {"male", "female"} else "unknown"].append(row)
        else:
            by_speaker[speaker].append(row)

    narrator_voice = str(voice_cfg["narrator_voice"])
    narrator_preset = _preset_by_name(narrator_voice)
    allocator = PresetAllocator(
        narrator_voice,
        other_narrators=tuple(voice_cfg.get("other_narrators", ())),
    )
    # Before anyone is cast: a voice that belongs to somebody is taken, whether or not that
    # somebody speaks in this batch.
    reserved_pins = reserve_pinned_voices(db, locked_voices, allocator, log)
    if reserved_pins:
        log(f"Giữ chỗ {reserved_pins} giọng đã ghim trước khi phân vai.")
    profile_cache: dict[str, int] = {}

    narrator_rows = by_speaker.pop("NARRATOR", [])
    narrator_character_id = db.upsert_character(
        canonical_name="NARRATOR",
        display_name="Người kể",
        gender=narrator_preset["gender"],
        age="unknown",
        personality="professional audiobook narrator",
        mentions=len(narrator_rows),
        importance="narrator",
        confidence=1.0,
    )
    narrator_profile = db.upsert_voice_profile({
        "voice_key": "narrator", "engine": "vieneu", "preset_name": narrator_voice,
        "description": str(voice_cfg["narrator_description"]),
        "seed": stable_int("voice::narrator"), "status": "ready",
    })
    profile_cache[narrator_voice] = narrator_profile
    db.set_character_for_speaker("NARRATOR", narrator_character_id)
    db.set_voice_for_character_segments(narrator_character_id, narrator_profile)

    speaker_groups = sorted(
        by_speaker.items(),
        key=lambda item: (-len(item[1]), item[0].casefold()),
    )
    # Giới đã biết từ trước (phần trước của bộ qua `continuation`, lần phân vai trước): bằng chứng tốt hơn luật trung tính
    # của `choose()` khi phiếu, văn bản lẫn tên đều im lặng. Đọc TRƯỚC vòng dưới vì vòng ấy ghi đè dòng nhân vật.
    known_genders = {str(row["canonical_name"]): str(row["gender"]) for row in db.list_characters()
                     if str(row["gender"]) in (GENDER_MALE, GENDER_FEMALE)}
    # Ai có mặt ở chương nào - cho MỌI người, trước lần `choose()` đầu tiên. Ghi theo tên chuẩn
    # vì đó là tên `choose()` và `reserve()` nhận. Thứ tự vòng lặp bên dưới là theo số câu giảm
    # dần, nên nếu ghi ở trong vòng thì một nhân vật xử lý sau sẽ vô hình với lần chọn ép buộc
    # của người xử lý trước - đúng lúc cần thấy nhất.
    for speaker, speaker_rows in speaker_groups:
        allocator.note_chapters(
            canonical_key(speaker),
            {int(row["chapter_id"]) for row in speaker_rows},
        )
    # Cả ba nhóm NPC vô danh cũng phải khai, vì chúng cũng được `choose()` - ở khối riêng bên
    # dưới - và "cho MỌI người" ở trên phải đúng nghĩa. Không khai thì `chapters_of` của chúng
    # rỗng, `shared_chapters` trả 0 cho mọi bậc, và khi thang bậc đã cạn chỗ trống thì tie-break
    # lùi về bậc thấp nhất - đúng bậc người đông lời nhất đang giữ. Cuốn 2 lô 1: nhóm "NPC vô
    # danh nam" rơi vào bậc 1,00 của Thanh Bình, tức giọng của LUCIEN, ở ba chương 022/023/032;
    # chương 022 đã lên sách với nhân vật chính tự nói với mình 6 câu.
    for anonymous_gender, anonymous_gender_rows in anonymous_by_gender.items():
        if not anonymous_gender_rows:
            continue
        allocator.note_chapters(
            f"ANONYMOUS_{anonymous_gender.upper()}",
            {int(row["chapter_id"]) for row in anonymous_gender_rows},
        )
    # Ai nói cùng cảnh, ai nói kề ai: để khi hết giọng đạt, người chung giọng là người KHÔNG BAO GIỜ gặp nhau (voicepool).
    def _who_speaks(row: Any) -> str | None:
        speaker = str(row["speaker"])
        if speaker == "NARRATOR":
            return None
        if speaker.casefold() == "unknown" or normalize_name(speaker) in PRONOUNS:
            gender = str(row["gender"])
            return f"ANONYMOUS_{(gender if gender in {'male', 'female'} else 'unknown').upper()}"
        return canonical_key(speaker)
    scenes_by_who, partners_by_who = speaking_cooccurrence(db.list_segments(), _who_speaks)
    for who_key in sorted(scenes_by_who):
        allocator.note_scenes(who_key, scenes_by_who[who_key])
        allocator.note_partners(who_key, partners_by_who.get(who_key, ()))
    local_count = 0
    for speaker, speaker_rows in speaker_groups:
        # The same resolver the gate used, so a character that passed the gate on text
        # evidence is cast as what passed rather than as "unknown".
        gender, _reason = resolve_gender(speaker_rows, rows, locked_genders)
        age = _majority(speaker_rows, "age")
        local = is_local_speaker(speaker)
        display_name = local_speaker_display(speaker) if local else speaker
        canonical = canonical_key(speaker if local else display_name)
        if gender not in (GENDER_MALE, GENDER_FEMALE) and canonical in known_genders:
            gender = known_genders[canonical]
        confidence = sum(float(row["confidence"]) for row in speaker_rows) / max(1, len(speaker_rows))
        importance = "minor" if local or len(speaker_rows) < minimum_main_mentions else "main"
        character_id = db.upsert_character(
            canonical_name=canonical,
            display_name=display_name,
            gender=gender,
            age=age,
            personality=_personality(speaker_rows),
            mentions=len(speaker_rows),
            importance=importance,
            confidence=confidence,
        )
        for alias in sorted(aliases_by_speaker.get(speaker, {speaker}), key=str.casefold):
            db.add_alias(character_id, alias, normalize_name(alias), confidence, "analysis")
        db.set_character_for_speaker(speaker, character_id)
        profile_id = _pinned_profile_id(db, locked_voices, canonical, allocator, local, log)
        if profile_id is None:
            preset = allocator.choose(
                gender,
                npc=local,
                age=age,
                who=canonical,
            )
            profile_id = _profile_for_preset(
                db, preset, profile_cache
            )
        db.set_voice_for_character_segments(character_id, profile_id)
        local_count += int(local)

    anonymous_labels = {
        "male": "NPC vô danh nam",
        "female": "NPC vô danh nữ",
        "unknown": "NPC vô danh chưa rõ giới tính",
    }
    anonymous_count = 0
    for gender in ("male", "female", "unknown"):
        anonymous_rows = anonymous_by_gender.get(gender, [])
        if not anonymous_rows:
            continue
        display_name = anonymous_labels[gender]
        confidence = sum(float(row["confidence"]) for row in anonymous_rows) / len(anonymous_rows)
        character_id = db.upsert_character(
            canonical_name=f"ANONYMOUS_{gender.upper()}",
            display_name=display_name,
            gender=gender,
            age=_majority(anonymous_rows, "age"),
            personality="minor local characters without a stable identity",
            mentions=len(anonymous_rows),
            importance="minor",
            confidence=confidence,
        )
        # The anonymous groups are cast here rather than in the loop above, and they carry
        # a pinned voice for the same reason a named character does: a listener hears "the
        # unnamed men in this scene" as a voice, and it changing between versions is the
        # same defect however minor the characters are.
        anonymous_canonical = f"ANONYMOUS_{gender.upper()}"
        profile_id = _pinned_profile_id(
            db, locked_voices, anonymous_canonical, allocator, True, log
        )
        if profile_id is None:
            preset = allocator.choose(
                gender,
                npc=True,
                age=_majority(anonymous_rows, "age"),
                who=anonymous_canonical,
            )
            profile_id = _profile_for_preset(
                db, preset, profile_cache
            )
        db.set_character_and_voice_for_segments(
            [int(row["id"]) for row in anonymous_rows],
            character_id,
            profile_id,
        )
        anonymous_count += 1

    used_voices = len({str(profile["preset_name"]) for profile in db.list_voice_profiles()})
    voice_variants = len(profile_cache)
    assert_voice_stability(db, log)
    log(
        f"Đã khóa voice casting VieNeu: dùng {used_voices}/{len(VIENEU_PRESETS)} preset; "
        f"{voice_variants} giọng; "
        f"{local_count} NPC có danh tính cục bộ, {anonymous_count} nhóm NPC generic theo giới tính."
    )


def book_allocator(conn: Any, voices: dict[str, Any], *, leave_out: str) -> PresetAllocator:
    """Giữ các preset của sách, trừ nhân vật đang đổi giọng; biết ai cùng chương để giảm trùng."""
    allocator = PresetAllocator(
        str(voices["narrator_voice"]),
        other_narrators=tuple(voices.get("other_narrators", ())),
    )
    chapters: dict[str, set[int]] = defaultdict(set)
    held: dict[str, set[str]] = defaultdict(set)
    rows = conn.execute(
        """
        SELECT c.canonical_name, s.chapter_id, s.seq, s.scene_break, v.preset_name FROM segments s
        LEFT JOIN characters c ON c.id = s.canonical_character_id
        LEFT JOIN voice_profiles v ON v.id = s.voice_profile_id
        """
    ).fetchall()
    scenes, partners = speaking_cooccurrence(
        rows, lambda row: None if row["canonical_name"] in (None, "NARRATOR") else str(row["canonical_name"]))
    for who in sorted(scenes):
        allocator.note_scenes(who, scenes[who])
        allocator.note_partners(who, partners.get(who, ()))
    for row in rows:
        if row["canonical_name"] in (None, "NARRATOR") or row["preset_name"] is None:
            continue
        who = str(row["canonical_name"])
        chapters[who].add(int(row["chapter_id"]))
        if who != leave_out and row["preset_name"]:
            held[who].add(str(row["preset_name"]))
    for who in sorted(chapters):
        allocator.note_chapters(who, chapters[who])
    for who in sorted(held):
        for preset_name in sorted(held[who]):
            allocator.reserve(preset_name, who=who)
    return allocator


def listener_voice_choice(
    conn: Any,
    voices: dict[str, Any],
    character: str,
    *,
    gender: str,
    age: str,
    preset_name: str = "",
    chapters: set[int] | None = None,
) -> dict[str, Any]:
    """The voice profile `character` should have: the preset a listener picked, or - with no
    preset - the one casting picks for this gender with everybody else in place.

    `chapters`: where a character a listener just CREATED will speak - they have no segments
    yet, so without this the allocator would not know whose voice to stay clear of.
    """
    allocator = book_allocator(conn, voices, leave_out=character)
    if preset_name and not character_preset_allowed(preset_name, allocator.not_for_characters):
        raise ValueError("Giọng nhân vật trùng giọng người kể")
    if chapters:
        allocator.note_chapters(character, set(chapters))
    other_engine = engine_voice(preset_name) if preset_name else None
    if other_engine is not None:
        # Giọng máy khác: một bậc duy nhất, không kéo theo tuổi (voice_profile_spec).
        return voice_profile_spec(other_engine)
    if preset_name:
        preset = preset_by_name(preset_name)
    else:
        preset = allocator.choose(gender, npc=is_local_speaker(character), age=age, who=character)
    return voice_profile_spec(preset)

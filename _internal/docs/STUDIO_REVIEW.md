# "Việc cần duyệt" - người can thiệp vào sản xuất mà không chặn dây chuyền

> Đối soát 02-12-2026: xem [catalog/cổng 181](CATALOG_GATES_181.md). Phần dưới là nhật ký và số đo theo mốc ghi tại từng mục; không suy trạng thái ship hay hiệu năng hiện tại từ nhãn cũ. Package hiện hành: `abook`; desktop native Qt.

Chủ sách, 27-09: *"quy trình sản xuất phải cho phép người dùng can thiệp ở mức sâu một cách dễ dàng, đơn giản, trên mọi
khía cạnh, tại mọi thời điểm mà có thể cần người dùng, thậm chí sort các phần cần can thiệp theo mức độ để người dùng can
thiệp ít nhất mà lại hiệu quả nhất, thậm chí đưa ra các option để chọn, mô tả vấn đề đang cần can thiệp. nhưng cũng không
phải theo dạng luôn bắt người dùng phải thao tác chọn chọn mới sang bước tiếp theo"*.

Vì sao cần: model không bao giờ đúng 100% (652/1.827 câu gold có hơn một người nói hợp lý; cảm xúc là cảm nhận), nhưng nó
BIẾT câu nào không chắc - xác suất token đầu của tên người nói (`speaker_logprobs`): AUROC bắt câu sai 0,746 (ANALYSIS_RESEARCH.md).
Người duyệt đúng những câu ấy là cách rẻ nhất để đạt 100% với người nghe.

## Nguyên tắc

1. **Không bao giờ chặn.** Máy luôn tự quyết trước (lựa chọn tốt nhất của nó) và chạy tiếp; AGENTS.md cấm hỏi giữa job.
   Can thiệp là GHI ĐÈ đặt lên quyết định của máy, áp ở ranh giới an toàn gần nhất.
2. **Xếp theo lợi trên mỗi lần bấm**, không theo thứ tự thời gian: `lợi = số câu bị ảnh hưởng x khả năng máy sai x độ chói
   tai`, cộng thưởng **khẩn**: câu SẮP được thu âm đứng trước (sửa trước khi thu thì không tốn thu lại).
3. **Mỗi việc tự giải thích**: vấn đề là gì, vì sao máy nghi ngờ (bằng chứng: câu dẫn, hai nguồn bất đồng, độ tin cậy),
   các lựa chọn kèm độ tin cậy, lựa chọn đang áp, nghe thử (câu mẫu giọng, câu thu thử cách đọc tên).
4. **Gom việc giống nhau**: "Khổng Minh / Gia-cát Lượng là một người?" sửa một lần cho 300 câu; "giọng của Tào Tháo"
   là một việc, không phải 400 việc.
5. **Mọi khía cạnh**, mọi lúc: sau phân tích, sau phân vai, sau thu âm, cả khi sách đã xong (sửa rồi thu lại phần đổi).
6. **Chỉ thu lại phần bị đổi**, tất định: ghi đè gắn đúng câu (stable ID + băm văn bản), vào dấu vân tay stage như mọi
   thay đổi casting, nên dừng/chạy tiếp không đổi kết quả.
7. **Mỗi lần sửa là một nhãn**: xuất thành dòng kiểu gold -> dữ liệu học cho LoRA và bộ chấm, đúng chỗ model yếu nhất (học
   chủ động).

## Danh mục việc

| # | Khía cạnh | Máy nghi ngờ khi | Lựa chọn đưa ra | Áp bằng (đã có trong SQLite?) | Chi phí khi sửa |
|---|---|---|---|---|---|
| 1 | Giọng / giới / tuổi của nhân vật | độ tin cậy giới thấp; hai nhân vật dùng chung giọng (voice_pool_pressure); nhân vật chính mang giọng chung chung | preset + cao độ, nghe thử từng giọng; nam/nữ/chưa rõ; tuổi | `characters.locked_voice_key`, `locked` (giới), `locked_age` - CÓ | thu lại mọi câu của nhân vật |
| 2 | Bí danh: một người hay hai? | hai tên cùng giới, ít khi cùng cảnh, tên này chứa họ/tự của tên kia (Khổng Minh / Gia-cát Lượng, Vân-trường / Quan Vũ) | gộp vào X / để riêng | `character_aliases` - CÓ | thu lại câu của tên bị gộp |
| 3 | Ai nói câu này | tin cậy thấp (p_first của chính model); nhãn NPC mà chương có người được gọi tên sau đó; hai đoạn thoại liền nhau (đóng ngoặc -> mở ngoặc, không lời dẫn) cùng một người - 38/42 cặp như thế là máy sai (28-09) | 3 ứng viên hàng đầu + người kể + "người không tên" | `overrides.json` + `apply_listener_speaker` - CÓ (0b44c3eb, 28-09) | thu lại một câu |
| 4 | Loại đoạn: kể / thoại / nội tâm | "nói thầm", "khen thầm", ngoặc nhấn mạnh, thoại gạch ngang lạ | 3 loại | `overrides.json` + `apply_listener_line` - CÓ (9536f109, 28-09) | thu lại một câu |
| 5 | Cảm xúc, cường độ, nhịp, âm lượng | critic bất đồng; luật host từ chối; tin cậy thấp | vài cảm xúc hàng đầu + nghe thử | cảm xúc, cường độ: `apply_listener_line` - CÓ (9536f109, 28-09); nhịp, âm lượng từng câu - CHƯA | thu lại một câu |
| 6 | Cách đọc tên riêng | tin cậy phiên âm thấp; Whisper nghe tên khác xa (hàng chờ "Cần nghe lại") | 2-3 cách đọc, mỗi cách một câu thu thử | `pronunciations.locked` - CÓ | thu lại mọi câu có tên ấy |
| 7 | Lỗi chữ / văn bản nguồn lạ | Whisper lệch có hệ thống ở cùng một từ; từ không có trong từ điển | sửa chữ (chỉ `spoken_text`, không đụng nguồn) | ghi đè `spoken_text`: `apply_listener_line(spoken=...)` - CÓ (25adc816, 29-09) | thu lại câu có chữ ấy |
| 8 | Bản thu lỗi | hàng chờ "Cần nghe lại" (hỏng, chưa kiểm được, tên lệch) | ổn / thu lại (seed khác) / đổi cách đọc | `listener_audio_acceptances` + danh sách đúc lại - CÓ | thu lại một câu |
| 9 | Truyện ngôi thứ nhất | tỉ lệ "tôi" trong lời kể cao | "tôi" là ai (gợi ý tên) | `voices.first_person_identity` - CÓ (27-09) | phân tích lại |

## Luồng dữ liệu

### Tách nhóm có xem trước

Trong Kịch bản, **Tách nhóm** mở bốn phạm vi giống nhau trên web, Qt và Android: **Câu này**, **Vai trong cảnh**,
**Vai trong chương**, **Quãng tự chọn**. Cảnh chỉ là quãng suy ra từ dấu ngăn đã lưu; dấu ngăn nằm sau câu mang cờ,
kể cả câu kể. Không có dấu ngăn thì không có phạm vi cảnh. Quãng thủ công cho chỉnh **Từ câu / Đến câu** và bỏ từng ngoại lệ.
Mọi phạm vi chỉ lấy câu thoại/nội tâm của đúng mã vai gốc, không gom theo tên hiển thị, không chọn lời kể xen giữa.

Bảng hiện số câu chọn, số quyết định riêng và người trước → sau trên từng câu. Câu có wish người nói hoặc cách đọc được
bỏ chọn sẵn; chỉ chọn lại từng câu mới thay quyết định ấy. Danh sách dùng toàn bộ chương, không chỉ trang đang nhìn.
Người đích có thể có sẵn hoặc được đặt tên + giới. Mở bảng không ghi gì; **Ghi nhóm** tải lại chương để đối chiếu bản xem
trước rồi gửi danh sách stable ID + hash vào `/speaker` hiện có. Android kiểm lại cả sau khoảng giữ Hoàn tác.
Nguồn/dấu ngăn/quyết định đổi thì yêu cầu chọn lại; backend tiếp tục kiểm băm nguồn của mọi câu trước khi nhận cả nhóm.

Sách đóng gói dùng chữ đọc theo và wish trong lớp sửa, không mở SQLite. Thiếu marker luôn cho chọn quãng thủ công,
không tự dựng cảnh. Nhãn hiển thị khớp nhiều mã người được giữ riêng từng câu, không suy đồng nhất người từ nhãn ấy.
Đây là sửa nhóm được chọn; không tạo alias, không phân tích lại, không sửa chữ nguồn và không phải phục hồi lịch sử gộp đã áp.

- Dây chuyền (worker) là nơi DUY NHẤT ghi SQLite của sách. Giao diện ghi YÊU CẦU vào file riêng cạnh sách (như
  `reviews.json` của hàng chờ "Cần nghe lại"); worker đọc và áp ở ranh giới an toàn, ghi `runtime_events` từng lần áp.
- Ghi đè theo câu khoá bằng `stable_id` + `text_sha256`: nguồn đổi thì ghi đè tự rơi (không áp nhầm câu khác).
- Câu chưa thu: áp ngay trước khi thu, không tốn gì. Câu đã thu: vào danh sách đúc lại của ranh giới kế tiếp (đúng cơ chế
  đúc lại đang có), chỉ các câu ấy, rồi dựng lại MP3 của chương.
- Việc được tính lại sau mỗi stage (phân tích, phân vai, thu chương); việc đã xử lý không hiện lại trừ khi bằng chứng đổi.

## Duyệt trước khi thu (04-10)

Lối vào ĐÚNG LÚC cho mọi thứ ở trên: phân vai vừa khoá (không còn câu `pending`, `casting_finalized`) mà chưa thu xong
chương nào - sửa lúc này không phải thu lại gì. Studio có người gác (`webui/precast.py`, `App._precast_tick`, 10 giây một
vòng khi có cuốn đang chạy) báo mốc ấy MỘT lần mỗi cuốn: thông báo Windows, dải mời trên trang dự án và lời mời trong mọi
trang Studio (cả Studio từ xa trên điện thoại, cùng giao diện). Tab "Duyệt trước khi thu" dẫn qua ba bước, mỗi bước là thẻ /
dòng sẵn có, bỏ qua được: (a) sáu người nói nhiều nhất (đổi giọng, giới, gộp) + thẻ giới / bí danh / chung giọng, (b) cách
đọc tên máy tự đoán, kém chắc trước, (c) thẻ "ai nói câu này" có câu ở ba chương sắp thu (`work_items` ghi `chapters` cho
mỗi thẻ). Tuỳ chọn "Chờ tôi duyệt trước khi thu" (mặc định TẮT; đặt lúc tạo sách hay ở trang dự án trước mốc, sổ
`studio_precast.json` cạnh dự án): bật thì SUPERVISOR của lượt chạy (`background_runner._hold_for_review`, cùng nhịp kiểm
nguồn điện, sống cả khi app đóng) TẠM DỪNG cuốn đúng một lần ở mốc như nút "Tạm dừng" (không bao giờ dừng - AGENTS.md)
và ghi `studio_precast_held.json`; nút "Thu âm" là "Tiếp tục", và đã giữ một lần thì không giữ lại. Studio chỉ BÁO, không
quyết giữ - hai tiến trình ghi hai file riêng. Tắt thì dây chuyền thu luôn; màn duyệt nói đã thu tới chương nào - sửa ở
chương sau đó vẫn miễn phí. Lời báo cần app mở: app đóng đúng lúc mốc thì không báo, nhưng sách vẫn đứng chờ nếu bật chờ.

## Thứ tự làm

1. **Hộp việc chỉ đọc**: dựng danh mục việc 1-2-3-6-8 từ SQLite đang có (độ tin cậy, sổ nhân vật, bí danh, phiên âm, hàng
   chờ), xếp hạng, giải thích, nghe thử. Chưa sửa được, nhưng đo được: bao nhiêu việc, lợi dự kiến bao nhiêu.
2. **Sửa cấp nhân vật** (1, 2, 6): các cột ghim đã có - chỉ thiếu giao diện + đường áp ở ranh giới + đúc lại có chọn lọc.
   - **6 (cách đọc tên) XONG 27-09**: thẻ có câu đã thu để nghe, "Đúng rồi" hoặc gõ cách đọc khác -> `overrides.json`
     (`listener_overrides.py`, file là trạng thái mong muốn, áp lại không làm gì) -> dây chuyền áp lúc khởi động và ở mỗi
     ranh giới chương sau khi phân vai khoá (`pipeline._apply_listener_overrides`): ghim + đặt lại câu đã thu có tên ấy
     trong MỘT transaction (`ProjectDB.apply_listener_pronunciation`), chương đã qua được thu lại ở vòng sau, sách đã xong
     cũng vậy. `cli pronounce` đi cùng đường. Thử trên bản sao Tập 18: "Hailkes" Hain -> Hên-khơ đặt lại 23 câu đã thu ở 4
     chương (70 câu còn lại chưa thu, tự đọc cách mới).
   - **2 (bí danh) sửa được 28-09, bằng đường ghi đè nhóm câu của mục 3** (không cần bảng mới): "Gộp vào X" gán mọi câu
     của tên ít câu hơn cho tên nhiều câu hơn. Trước đó thẻ chỉ bắt cặp khi tên DÀI nói nhiều hơn - bỏ sót trường hợp
     thường gặp nhất (lô 18 cuốn 2: 0 thẻ -> 2 cặp thật, "Tiers" / "Sứa Hắc Ám Tiers", "Kati" / "St. Kati"). **29-09
     (0.4.1):** gộp còn ghi cấp TÊN vào `aliases.json` (`abook/aliases.py`); trong một dự án không có "chương
     phân tích sau" (phân vai chạy một lần), nên cái lợi nằm ở PHẦN SAU của cuốn: "Làm tiếp cuốn này" chép file sang, bước
     gom tên (`character_registry._canonicalize_named_speakers`) trỏ nhãn bí danh về người ấy trước khi phân vai.
   - **3b (lời trong 『』) theo CẢ CUỐN, 29-09 (0.4.2):** đo trên bộ LN (`bracket_flip.py`), lỗi 『』 phần lớn là quy
     ước riêng của từng cuốn (TCF: lời kể/thông báo; Yamiyo: một linh thể) mà model không thể biết. Thẻ 『』 có phạm vi
     "Chương này / Cả cuốn"; "Cả cuốn" gán mọi câu 『』 của dự án và ghi `bracket_rule.json`
     (`abook/bracket_rule.py`) - phần sau nhận qua "Làm tiếp cuốn này", bước gom tên gán mọi câu nói mở bằng 『 cho
     người ấy trước khi đếm nhãn.
   - **1 (giới / giọng của nhân vật) sửa được 28-09**: thẻ "Nam hay nữ" và "Chung giọng" -> `overrides.json` mục
     `voices` (nhân vật -> giới, preset hay "để máy chọn", giọng phải tránh) -> `ProjectDB.apply_listener_voice` ở
     ranh giới chương, một transaction. Giọng mới do CHÍNH bộ cấp giọng của bước phân vai chọn, dựng lại từ trạng thái
     sách với mọi người khác giữ nguyên bậc giọng (`character_registry.book_allocator` + `listener_voice_choice`), nên
     không trùng bậc với người cùng chương; mọi câu của người ấy sang giọng mới cùng lúc (`assert_voice_stability` vẫn
     qua), câu đã thu được đặt lại; giới + giọng ghim (`locked`, `locked_voice_key`) cho lô sau. Giọng đang có đã đúng
     giới thì chỉ ghim giới, không thu lại câu nào. Thử trên bản sao lô 18: 9 thẻ giới; "Người Dân" (giọng nữ, 3 câu)
     -> nam: `manh_dung_f100`, đặt lại đúng 3 câu. Màn chọn giọng cụ thể (tab Nhân vật, nút
     "Đổi giọng", `webui/voice_picker.py`) XONG cùng ngày: mọi giọng dùng được, nghe thử, giọng máy gợi ý mỗi giới,
     người CÙNG CHƯƠNG đang dùng giọng gốc ấy - chọn thì POST /voice kèm `preset`, cùng đường áp.
3. **Sửa cấp câu** (3, 4, 5, 7): bảng ghi đè mới trong SQLite (thay đổi `database.py`/`pipeline.py` - kèm test crash/reopen
   như AGENTS.md đòi).
   - **3 (ai nói câu này) XONG 27-09**, không cần bảng mới: thẻ có một nút cho mỗi ứng viên + "Giữ" -> `overrides.json`
     `speakers` (mã câu + băm chữ) -> `ProjectDB.apply_listener_speaker`: câu mượn đúng nhãn và giọng sẵn có của người
     được chọn (`listener_overrides.speaker_target`, dùng chung với giao diện để từ chối tại chỗ), nên "một người một
     giọng" vẫn đúng; thu lại chỉ khi giọng đổi. Thử trên bản sao Tập 18: câu nội tâm chương 734 Người kể -> Nasdell,
     `assert_voice_stability` cả cuốn vẫn qua. Lưu ý: nội tâm hiện vẫn đọc bằng giọng người kể (`tts._spoken_row`), nên
     với câu nội tâm lần thu lại cho ra cùng giọng cho tới khi bản vá "nội tâm = giọng người nghĩ" được áp.
   - **Tab "Kịch bản" XONG 28-09** (`webui/casting_review.py`, `ui/src/studio/ScriptTab.tsx`): hộp việc chỉ đưa chỗ
     máy nghi, tab này cho duyệt CẢ chương - mọi câu thoại/nội tâm có chip người nói bấm đổi được, đi đúng đường ghi đè
     của mục 3 (không có đường ghi thứ hai). Chỗ nghi dùng chung tín hiệu với hộp việc (lượt đối đáp,
     lời gọi); câu "liền nhau cùng người" gợi ý người khác gần nhất vừa nói trước cặp ấy. Xác nhận "Đúng là X" cũng
     ghi thành yêu cầu (= nhãn cho vòng học, bước 4). Thử trên bản sao lô 18 cuốn 2: 43 chương, 31 chỗ nghi. Chương 725: hai
     chỗ nghi đều là lỗi thật (khán giả trầm trồ mà gán cho Louise đang thuyết minh), và đọc quanh chúng thấy thêm hai
     lỗi không tín hiệu nào bắt: câu giới thiệu của Louise gán cho người kể, câu Ali lắp bắp gán cho Louise - lý do tab
     này cần có cạnh hộp việc.
   - Trên đường làm, lộ một lỗi có sẵn: câu bị đặt lại vẫn giữ ứng viên vòng sửa `promoted` của bản thu đã bỏ, và
     recovery lần sau chết ("promoted candidate is not the current segment artifact"). Đã sửa: đặt lại câu xoá lịch sử
     vòng sửa của nó, trong một transaction (`tests/test_a_reset_line_forgets_its_repairs.py`).
   - **4 + 5 (loại đoạn, cảm xúc, cường độ) XONG 28-09**, không cần bảng mới: overrides.json `lines` (mã câu + băm
     chữ -> loại đoạn / cảm xúc / cường độ) -> `ProjectDB.apply_listener_line` ở ranh giới chương, TRƯỚC các yêu cầu
     "ai nói câu này" (lời kể thành lời thoại gán người nói ngay trong cùng lượt; Studio ghi cả hai trong một lần ghi
     file). Cường độ đi qua đúng phép hiệu chỉnh của khâu phân tích (`_calibrated_intensity`). Thành lời kể thì câu về
     người kể và giọng người kể. Giao diện: nhãn cách đọc trên từng câu ở tab Kịch bản.
   - **7 (lỗi chữ / cách viết lạ) XONG 29-09**, nhánh feat/line-text (FILE KHOÁ): cột `segments.listener_text` - chữ
     người nghe sửa cho RIÊNG câu ấy - đi cùng mục `lines` của overrides.json (`spoken`, "" = trả về chữ sách) và cùng
     `apply_listener_line`. `tts.spoken_text_with_anchors` đọc cột ấy thay `text`, nên giọng đọc, cách đọc tên, phép so
     của Whisper và băm chuỗi nói đều dẫn ra từ một chuỗi; văn bản sách, băm chữ và phần đọc theo giữ nguyên. Chặn: không
     chữ cái, ký tự điều khiển, quá 2000 ký tự hay dài hơn bốn lần câu gốc (sửa chữ, không viết lại đoạn). Ghi yêu cầu GỘP
     với yêu cầu cũ của câu (đổi cảm xúc không xoá chữ đã sửa và ngược lại). Sách cũ chưa có cột: giao diện vẫn xét được,
     lần dây chuyền mở DB kế tiếp tự thêm cột. Giao diện: ô "Chữ đem đọc" trong bảng cách đọc của tab Kịch bản, dòng "Đọc
     là: …" dưới câu đã sửa.
4. **Vòng học**: xuất mọi lần sửa thành dòng kiểu gold, đưa vào dữ liệu LoRA/bộ chấm; đo model mới trên chính những câu
   người đã sửa.
   - **Xuất nhãn XONG 28-09** (`scripts/model_eval/listener_labels.py`): mọi quyết định của người nghe trong mọi dự án
     (người nói, cách đọc, giới/giọng, cách đọc tên) thành JSONL, kèm nhãn GỐC của máy lấy từ sự kiện áp đầu tiên (sau
     khi áp SQLite chỉ còn nhãn mới), `confirmed` khi người nghe giữ nhãn máy, và ba câu trước/sau làm ngữ cảnh. Nút
     "Chương này đúng" ở cuối mỗi chương trong tab Kịch bản sinh nhãn xác nhận hàng loạt (bản sao lô 18: một lần bấm =
     22 nhãn). Còn làm: đưa nhãn vào dữ liệu LoRA/bộ chấm và đo model trên chính các câu ấy.

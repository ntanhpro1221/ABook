# ABook - Hệ thiết kế

Chuẩn cho mọi màn của app máy tính và app điện thoại. Mục tiêu của chủ sách: **tối giản nhưng sang trọng, hợp lý, đủ tính
năng, chuyển động mượt** - và **luồng sử dụng được thiết kế hẳn hoi**. Thứ tự làm: luồng (mục 2) -> kiến trúc thông tin
(mục 3) -> nguyên tắc + token (4, 5) -> thành phần (6) -> từng màn (7). Sửa giao diện mà không khớp tài liệu này thì sửa
tài liệu trước (có lý do), không lệch âm thầm.

Ảnh hiện trạng: `npm run gallery:build` rồi `npm run gallery:shots` (`ui/src/gallery/README.md`) - mọi màn, mọi trạng thái,
sáng và tối. Mỗi thay đổi giao diện kèm ảnh trước/sau của các mục bị ảnh hưởng.

## 1. Người dùng và việc chính

Một người nghe sách nói tiếng Việt, chủ yếu trên điện thoại, đôi khi trên máy tính; sách là file của họ (EPUB, TXT, DOCX,
PDF) hoặc sách nói `.abook`. Máy tính có thể dựng sách nói bằng Studio (lâu, chạy nền). Việc theo tần suất:

1. **Nghe tiếp** cuốn đang nghe (mỗi ngày, nhiều lần) - phải nhanh nhất.
2. Điều khiển khi đang nghe: tua, chương, tốc độ, hẹn giờ ngủ, đọc theo chữ.
3. Chọn cuốn khác trong thư viện.
4. Thêm sách (file mới, hay sách từ máy kia).
5. Tạo sách nói từ truyện (Studio) và theo dõi tiến độ; sửa cách đọc / ai nói khi cần.
6. Cài đặt (hiếm).

Hệ quả: màn đầu tiên là thư viện với "nghe tiếp" một chạm; trình phát là lớp luôn sẵn; Studio và Cài đặt lùi về sau.

## 2. Luồng sử dụng (đích, đếm số chạm từ màn mở app)

Mỗi luồng có: điểm vào, các bước, số chạm đích, trạng thái rỗng/lỗi. Đổi giao diện mà làm một luồng dài thêm là lùi.

| # | Luồng | Đích | Các bước |
|---|---|---|---|
| L1 | **Lần đầu mở** -> nghe được | ≤ 4 chạm | Thư viện trống: một lời mời "Thêm sách" (nút chính) + dòng phụ "Có máy tính? Nối máy" -> chọn file -> hộp xác nhận (tên, bìa đoán sẵn; chỉ hỏi khi thật cần) -> trang sách -> "Nghe ngay" (đọc máy) hay "Tạo sách nói" (Studio, máy tính) |
| L2 | **Nghe tiếp** | 1 chạm | Đầu Thư viện: hàng "Đang nghe" (bìa, tên, chương, còn bao lâu, nút phát). Thanh phát thu nhỏ luôn ở đáy mọi màn, kể cả màn con (trang sách, Cài đặt, Studio); chỉ nhường chỗ ở màn có thanh hành động đáy riêng (Thêm sách, Rà soát, Sửa, Cắt bìa, Tìm bìa, Xuất, Dự án mới). Trang sách ↔ trình phát 1 chạm (L3b, L3c). Gốc tab Studio là danh sách dự án, giữ cả thanh phát và thanh tab |
| L3 | Mở trình phát | 1 | chạm thanh phát thu nhỏ -> trình phát trượt lên; vuốt xuống / Back để thu |
| L3b | Trang sách -> trình phát của cuốn đó | 1 | cuốn đang nạp: chạm bìa hay dòng chương đang phát (icon đầu dòng vẫn chỉ phát / dừng); nút chính "Nghe tiếp" phát rồi mở trình phát. Nút đang là "Tạm dừng" thì chỉ dừng |
| L3c | Trình phát -> trang sách | 1 | chạm tên sách dưới tên chương -> trình phát thu lại, tới trang sách (đã có trong ngăn thì quay về đó, không đẩy trùng); Back về màn trước. Máy tính: tên sách trên thanh phát cũng vậy |
| L4 | Nhảy chương | 2 | trình phát -> "Chương" -> chạm chương |
| L5 | Hẹn giờ ngủ / tốc độ | 2 | trình phát -> nút -> chọn mức (bảng trượt, Back đóng) |
| L7 | Đọc theo chữ | 1 | trình phát -> "Đọc theo"; thanh điều khiển tự mờ khi đọc, chạm hiện lại |
| L8 | Chọn cuốn khác | 2 | Thư viện -> chạm bìa (vào trang sách) -> "Nghe" ; hay chạm giữ bìa -> phát ngay |
| L9 | Sách ở máy kia | 2 | máy đã ghép: sách máy kia nằm NGAY trong Thư viện (dấu nhỏ "Trên máy tính"), chạm là nghe (stream) hay tải; chưa ghép: Cài đặt > Thiết bị > Nối máy (một lần) |
| L10 | Tạo sách nói (máy tính) | ≤ 3 | Studio -> "Dự án mới" -> chọn file -> "Bắt đầu" (một trang; giọng, chất lượng, cách bắt đầu chọn sẵn theo mặc định tốt, gập dưới "Tuỳ chọn"; chỉnh được nhưng không bắt chỉnh) |
| L11 | Theo dõi / can thiệp Studio | 1 | tiến độ ở thanh bên (máy tính) và ở Studio (điện thoại ghép); "Việc cần bạn" chỉ hiện khi có, không chặn dây chuyền |
| L12 | Sửa cách đọc / ai nói | 2 | đang đọc theo -> chạm giữ câu -> sửa -> ghi vào hàng chờ Studio (mọi player đều sửa được) |
| L13 | Cài đặt | ≤ 2 cấp | Cài đặt -> nhóm; mục gập tại chỗ có chuyển động, không đẩy màn thứ hai. Bảng trượt đóng trước khi Back rời nhóm. Ngoại lệ tạm thời: Nhạc của tôi giữ đường cũ để nhánh dev/musiclib chuyển sang tab Nhạc |
| L14 | Tìm / nghe thử / tải một bài nhạc | 3 | Nhạc -> "Kho nhạc" -> gõ tên hay chạm chip lọc -> nút nghe thử / nút tải trên dòng |
| L15 | Lưu bài đang phát trong sách | 2 | trình phát: chạm dòng "Nhạc nền" -> "Lưu" (tải + ghim vào Đã lưu; chạm lại = bỏ lưu) |
| L16 | Đổi bài một đoạn bằng cả kho | 3 | "Đổi bài" của đoạn -> "Xem cả kho ›" -> "Dùng" trên bài (quay lại, đoạn đã đổi) |
| L17 | Tách vai trong cảnh | ≤ 5 + k | Kịch bản -> "Tách nhóm" ngay câu -> chọn người (hoặc tên + giới) -> "Ghi nhóm"; mặc định "Vai trong cảnh" khi có dấu ngăn, k câu ngoại lệ thêm k chạm. Thiếu dấu ngăn dùng "Quãng tự chọn" |

Số chạm do máy đếm (`ui/src/gallery/flowTaps.phone.dom.test.tsx`, `flowTaps.desktop.dom.test.tsx`): mỗi cú bấm trong app một chạm, mỗi lần mở
hộp chọn file của hệ thống cũng một chạm. Hộp hỏi trước lần đầu gửi chữ tới giọng trực tuyến là quyết định quyền riêng tư, tính riêng.

Trạng thái chung cho mọi luồng: **đang tải** = khung xám mờ đúng hình nội dung (không xoay vòng giữa màn); **rỗng** = một
câu + một nút dẫn tới việc tạo nội dung; **lỗi** = tại chỗ, một câu nói cách sửa + "Thử lại"; **mất mạng** = dải mảnh đầu
màn, nội dung đã có vẫn dùng được. Không bao giờ hộp thoại chặn cho lỗi không cần quyết định.

## 3. Kiến trúc thông tin

Hai nền tảng cùng một mô hình; khác nhau ở bố cục, không ở chỗ để đồ.

- **Thư viện** - mọi cuốn nghe được: file trên máy này + sách của máy đã ghép (một danh sách, dấu nguồn nhỏ). Thêm sách
  ở đây. Trang sách là tầng con.
- **Studio** - dự án tạo sách nói. Máy tính: đầy đủ. Điện thoại: Studio từ xa khi đã ghép máy tính; tab mở thẳng danh sách dự án (một chạm), từ hai máy trở lên có bộ chọn tên máy ở đầu; chưa ghép thì
  một câu + "Nối máy tính". Danh sách tại gốc giữ thanh tab và thanh phát; mở dự án rồi Back về đúng máy đã chọn.
- **Nhạc** - nhạc là NỘI DUNG, không phải cài đặt: "Đã lưu" (bài người dùng lưu / tải từ kho + "Nhạc của tôi" = nhạc tự nhập, một
  chỗ duy nhất) và "Kho nhạc" (cả danh mục nhạc nền ký số: tìm, lọc, nghe thử, tải về). Cài đặt › Nghe chỉ còn công tắc "Tự chọn
  nhạc nền"; Sửa sách / Studio › Nhạc nền chỉ còn lối "Mở Nhạc ›".
- **Cài đặt** - gồm cả Thiết bị (ghép máy, chẩn đoán).
- **Trình phát** - lớp nổi trên mọi màn (thu nhỏ / đầy đủ), không phải một tab.

Điện thoại: thanh tab đáy 4 mục **Thư viện · Nhạc · Studio · Cài đặt** (bỏ tab "Tải sách": sách máy kia vào Thư viện, ghép máy vào
Cài đặt > Thiết bị, nút Studio vào tab Studio). Máy tính (web / Qt): thanh bên **Thư viện · Nhạc · Studio** (+ danh sách dự án đang
chạy rút gọn dưới Studio) và **Cài đặt** ở đáy, cùng thứ tự; không nhóm tiêu đề "NGHE / STUDIO" thừa.
Tab đang mở của thanh tab đáy điện thoại: icon + chữ hổ phách (quy ước nền tảng). Mọi điều hướng khác theo mục "Điều hướng" ở §6.

## 4. Nguyên tắc

Hẹn giờ ngủ là lựa chọn được giữ trên Android, Qt và web: hết lượt thì nhỏ dần, dừng phát, giữ nút mặt trăng sáng và trả số đếm về đủ mức đã chọn, đứng chờ phát tiếp. Chỉ thao tác tắt hẹn giờ mới bỏ lựa chọn. Không có hạn tự tắt khi tạm dừng, không tự hẹn vì lâu không tương tác. Dòng dưới “Tắt sau” khi dừng: **Đang tạm dừng - đồng hồ cũng dừng.**

“Thao tác hẹn lại” mặc định bật: chạm, cuộn, phím, mở lại app và điều khiển media đưa lượt đếm về đủ mức đã chọn, trả âm lượng ngay. Hẹn theo chương tính lại đủ số chương từ chương hiện tại. Thay đổi này dùng các chuyển động hiện có của nút mặt trăng, số đếm và bảng chọn; không rung hoặc phát âm khi tự dừng. Lịch đêm chỉ giữ trong khung đêm đã hẹn; tắt tay thì đêm ấy không tự hẹn lại.

1. **Một việc chính mỗi màn** - đúng MỘT nút chính (nền hổ phách). Còn lại là phụ.
2. **Khoảng trắng thay khung** - không thẻ/viền/bóng quanh nhóm trừ vật thể độc lập (bìa, thanh phát, hộp thoại, bảng
   trượt, menu). Nhóm bằng khoảng cách + tiêu đề nhỏ. Không thẻ lồng thẻ.
3. **Tiết lộ dần** - hiện 3-5 điều khiển hay dùng; còn lại vào "Thêm" (…) đặt CÙNG hàng với nút khác.
4. **Nội dung là trung tâm** - bìa thật lớn, chữ đọc thoáng; chrome mảnh, lùi lại.
5. **Không che nội dung** - gợi ý/thông báo nằm trong dòng chảy (đẩy nội dung, có chuyển động) hay toast ngắn có Back;
   không thẻ nổi có nút x đè lên nội dung hay thanh phát.
6. **Chuyển động ở mọi nơi** - không gì hiện/ẩn/đổi cỡ cứng; dùng MotionPresence / MotionRegion / Collapse /
   useListPresence và token MOTION. Mọi lớp vào ngăn xếp Back; Back không bao giờ thoát app khi còn lớp mở.
7. **Chữ ngắn** - nhãn 1-4 chữ, mô tả tối đa một dòng; xưng "bạn".
8. **Hai nền tảng một giọng** - cùng tên, cùng biểu tượng, cùng thứ tự cho cùng một việc.
9. **Mọi giá trị số = chip tiêu biểu + chọn tự do** (chủ sách 09-11) - không cài đặt số nào chỉ cho một danh sách mức cố
   định (lưới ô, menu, segmented, ô chọn). Luôn dùng bộ chọn giá trị (mục 6 "Chọn giá trị"): vài giá trị tiêu biểu chạm
   một lần, và mọi giá trị khác trong miền ra được trong ≤ 2 thao tác (mở + kéo, hay mở + chạm số + gõ).

## 5. Token

### Tín hiệu bấm được (soát 15-11)

- **Hàng hành động** cuối danh sách (Thêm…, Tải thêm, Xem tất cả): dùng `InlineActionRow` (Compose/Qt) hoặc `ActionRow` (web), icon chỉ việc + chữ `accentText`, cả hàng nhận chạm. Không dùng hàng chữ thân thường. Tối thiểu 48 dp, có tên trợ năng và phản hồi nhấn chuẩn §5.2.
- **Liên kết chữ** mở trang hoặc ngữ cảnh: chữ `accentText`, mũi tên › khi điều hướng; đường ngoài có icon mở liên kết. Tên sách dưới tên chương có › và chữ nhấn khi bấm được; thông tin thay vào chỗ đó dùng mực phụ.
- **Nút văn bản** làm việc tại chỗ: chữ nhấn, kiểu label, vùng chạm chuẩn; việc nguy hiểm dùng màu danger. Lựa chọn chưa chọn có vòng chọn/icon hoặc chữ nhấn; lựa chọn hiện tại giữ gạch chân/dấu chọn. Tab và bộ lọc giữ chữ đậm + gạch chân ở mục hiện tại, các mục còn lại chữ nhấn.
- **Nút phụ** đi cùng nút chính: viền `controlLine`, chữ thường, cùng chiều cao. Mục menu có icon hoặc mũi tên; hàng dẫn tới màn/sheet có ›. Không thêm viền/thẻ quanh nhóm nội dung.
- Nội dung đọc có thao tác nghe từ đây mang icon phát nhỏ ở đầu câu/đoạn; chữ truyện vẫn dùng mực đọc. Đoạn không nghe được không khai báo hành động nghe trong cây trợ năng.
- Chữ thông tin, tên phần/tập, trạng thái chờ và mô tả không có hành động dùng `text`/`text2`/`text3` hoặc màu trạng thái có nghĩa; không dùng `accentText` hay kiểu nút. Icon trạng thái, tiến độ và vùng tô câu đang đọc vẫn theo token riêng. Điều khiển bị vô hiệu hoá dùng mực phụ, giữ giải thích trạng thái.
- Máy dò: `scripts/affordance_audit.py` đọc cây Compose/Qt cạnh ảnh (kiểm checksum); `ui/scripts/probes/affordance.js` đọc DOM gallery. Chữ thân có onClick mà thiếu icon/màu nhấn/viền/mũi tên bị FAIL; chữ nhấn ngoài hành động bị FAIL. Icon của nút con không được dùng để che lỗi của hàng cha.

### 5.1 Màu - "phòng nghe ấm"

Bộ hiện có (xám lạnh #f4f5f7 + hổ phách) chỉnh lại có chủ đích: nền ấm như giấy, mực gần đen hơi nâu, hổ phách sẫm như
đồng thau; một màu nhấn duy nhất, mọi màu trạng thái trầm. Tên token giữ như `styles.css` để đổi một chỗ.

| Vai | Sáng | Tối | Dùng cho |
|---|---|---|---|
| `--bg` nền | #f5f3ef | #121110 | nền màn |
| `--panel` mặt nổi | #ffffff | #1b1a18 | thanh phát, bảng trượt, hộp thoại, menu |
| `--bg-sunken` mặt chìm | #ece9e3 | #0c0b0a | ô nhập, rãnh thanh tiến độ |
| `--line` vạch | #e3dfd7 | #2e2b27 | vạch chia hàng |
| `--text` mực | #1a1814 | #ece8e1 | chữ chính, icon chính |
| `--text-2` mực phụ (Tailwind `fg-2`) | #4f4a43 | #bab3a8 | chữ phụ (≥ 4,5:1 trên nền); cách --text-3 rõ một bậc |
| `--text-3` mực ba (Tailwind `fg-3`) | #67615a | #a0998e | chữ phụ bậc ba, cả trên `--bg-sunken` / các lớp `*-soft` (≥ 4,5:1) |
| `--fg-3` mực mờ (Tailwind `fg-faint`) | #8a8478 | #7a746a | chỉ icon phụ / chữ ≥ 18px (≥ 3:1) |
| `--accent` đồng thau | #d4912b | #e9a945 | nút chính, thanh tiến độ, tab đang chọn |
| `--accent-ink` chữ trên nhấn | #1d1304 | #1b1204 | chữ/icon trên nền hổ phách |
| `--accent-text` chữ nhấn | #8a5309 | #f0b961 | chữ màu nhấn trên nền |
| `--accent-soft` nhấn nhạt | #f7ead5 | rgb(233 169 69 / .14) | câu đang đọc, hàng đang phát |
| `--success` / `--danger` | #2a7554 / #b23b33 | #5cc596 / #ef7b70 | chỉ cho trạng thái, kèm chữ/icon |
| `--success-ink` chữ trên xanh lục | #ffffff | #0c241a | chữ/icon trên nền đặc `--success` (dấu xong của "Các bước") |
| `--warning` vàng đất | #905b10 | #e8b64c | chữ cảnh báo nhỏ (bài nhạc không phát được...), ≥ 4,5:1 cả trên `--bg-sunken` |
| `--warning-soft` vàng nhạt | #fcf1dc | rgb(232 182 76 / 0.13) | nền dải cảnh báo (máy kia không trả lời, chỉ được nghe) |
| `--info-soft` nền báo tin | #ece9e3 | rgb(236 232 225 / 0.08) | nền dải báo tin ("Đang mở Studio của ...") |
| `--focus` vòng tiêu điểm | #a0600c | #e9a945 | vòng tiêu điểm, rãnh công tắc đang bật (≥ 3:1 với mọi nền) |
| `--switch-off` rãnh công tắc tắt | #857e72 | #75706a | rãnh công tắc đang tắt (≥ 3:1 trên nền) |
| `--switch-thumb` núm công tắc | #ffffff | #1b1204 | núm công tắc trên cả hai rãnh |
| `--hover` nền rê chuột | #efece6 | #252320 | nền hàng / nút chữ khi rê chuột, mục đang mở của danh sách điều hướng |
| `--control-line` viền điều khiển | #857e72 | #75706a | viền ô nhập / ô chọn chưa có tiêu điểm (≥ 3:1 trên nền) |
| `--danger-soft` đỏ nhạt | #fbe4e4 | rgb(239 123 112 / .13) | nền nút nguy hiểm (Xoá, Gỡ) |
| `--scrim` lớp mờ | rgb(20 17 13 / .45) | rgb(6 5 4 / .62) | nền mờ sau hộp thoại |

- Mặt đọc theo có 3 nền riêng, chọn trong Giao diện > "Nền đọc": Giấy #fbfaf7 / mực #1b1a17; Ngà #f3ead8 / #3b2f1e; Đêm #121110 / #d9d3c8
  (mặc định "Tự động" = Giấy khi sáng, Đêm khi tối). Trong vùng đọc, chữ phụ và chữ nhấn theo mặt đọc (`.reading-surface`).
- Trình phát đầy đủ lấy màu chủ đạo của bìa, pha 6 % (sáng) / 12 % (tối) vào `--bg` làm nền màn (trần mà chữ phụ còn ≥ 4,5:1 kể cả với bìa đen / trắng) - mỗi cuốn một không
  khí; đổi cuốn thì mờ chéo màu nền theo `--motion-slow`. Bìa không có màu rõ: giữ `--bg`.
- Mọi cặp chữ/nền kiểm tỉ lệ tương phản bằng test (`ui/src/shared/palette.test.ts`; WCAG AA: 4,5:1 chữ thường, 3:1 chữ lớn/icon) ở cả hai
  chủ đề; test cũng đối chiếu bảng này với `styles.css`. `--success` sẫm hơn bản nháp (#2f7d5b) để chữ trên `--success-soft` đạt 4,5:1.
- `npm run contrast` (`ui/scripts/check_contrast.mjs`) đọc thẳng `styles.css` và đo MỌI cặp token thực dùng: chữ trên từng nền (kể cả lớp `*-soft` chồng lên nền),
  viền / rãnh công tắc / vòng tiêu điểm (3:1), ba mặt đọc x hai giao diện, nền màn Đang nghe với mọi màu bìa, chữ cái đầu nhân vật với mọi sắc. Thoát khác 0 nếu
  một cặp trượt. Không thành phần nào dùng màu thô: chữ / icon trên ảnh bìa dùng `--cover-ink` trên `--cover-overlay`; chữ trên nền đặc trạng thái dùng `--success-ink` /
  `--danger-ink`; núm công tắc dùng `--switch-thumb`. Màn chờ và thanh hệ thống Android lấy `app_bg` (values / values-night) bằng đúng `--bg`.
- Thông tin (`--info`) là xám ấm, không có sắc thứ hai: ngoài hổ phách chỉ có xanh lục / đỏ / vàng đất của trạng thái.
- Không gradient trang trí, không màu thứ hai cho nút. Màu chỉ để nói trạng thái hay hướng mắt tới việc chính.

### 5.2 Chuyển động và hiệu ứng (VFX)

Token có sẵn (`shared/motion.ts` = `--motion-*` trong `styles.css`): nhanh 120/90 ms, vừa 220/150, chậm 300/200 (vào/ra);
đường cong Material 3 (vào = decelerate, ra = accelerate, đổi chỗ = standard). Quy tắc:

- **Vào chậm hơn ra**; ra luôn dùng thời lượng `*Out`. Ngoại lệ Thư viện ↔ trang sách: một container transform đối xứng 350 ms
  (`timing.bookTransformMs`), cả hai chiều dùng emphasized cubic-bezier(0.4, 0, 0.2, 1). Bìa đo trong hệ tọa độ gốc, từ ô lưới thật
  (giữ chỗ cuộn) đến đầu trang; cùng bitmap suốt đường. Thư viện giữ dưới trang, lùi cỡ 1,5% (`bookRecede`), trang hiện đồng thời
  theo cùng tiến trình; không có pha nền trống. Tiêu đề → nút nghe → danh sách lệch nhịp 0 / 0,06 / 0,12 phần tiến trình
  (`bookTitleDelay`, `bookActionDelay`, `bookListDelay`), xong hẳn ở 0,96 (`bookRevealEnd`) để đầu và cuối đường chỉ còn bìa và độ đục
  trang (tuyến tính theo tiến trình) - mở và đóng rời / đáp cùng thời lượng; dịch tối đa 12 dp (`bookDrift`). Đảo chiều, kéo Back và huỷ kéo dùng đúng
  các hàm hình học ấy. Thanh tab / thanh phát nhỏ ở ngoài vùng biến đổi. Giảm chuyển động giữ mờ tối đa 120 ms, bỏ hình học.
- **Đổi trang và bộ lọc**: hai trang dịch chuyển đồng thời trong hai vùng kề nhau, cùng thời lượng/đường cong. Không có khoảng chờ trang cũ ra hết,
  không bóp ngang bìa và không giữ các hàng đang thoát bên trong trang mới. Android dùng HorizontalPager cho bộ lọc; số cuốn theo kết quả đang chọn.
  Bìa Thư viện ↔ trang sách là container transform trong SharedTransitionLayout, nội dung còn lại hiện đồng thời trên cùng clock (kể cả predictive Back/huỷ).
  Đây là ngoại lệ fade có chủ đích. Nội dung dữ liệu về muộn hiện dần 150 ms. Mở/khép hàng riêng vẫn dùng Collapse/Reveal.
  Ngoại lệ: nền scrim / đổi màu, phản hồi trạng thái nhỏ và chế độ giảm chuyển động của hệ điều hành.
- **Đi / về cùng đường, ngược chiều**: màn con thường vào từ phải, Back ra phải và trang dưới trở lại từ trái; bìa trang sách đi/về theo đúng đường chung; tab ngang cấp trượt theo thứ tự tab.
  Lớp phủ (sheet, menu, hộp) không đổi khung, kích cỡ hay vị trí bố cục phía dưới trong bất kỳ khung hình nào.
- **Phần tử chung giữa hai màn** (shared element): thanh phát thu nhỏ nở thành trình phát đầy đủ (khung + bìa bay từ ô nhỏ ra
  ô lớn; `listen/nowPlayingMorph.ts`, Web Animations trên chính phần tử, không chụp ảnh tài liệu); bìa ở Thư viện bay vào vị trí bìa ở trang sách.
- **Thanh đáy của vỏ** nằm ngoài vùng chuyển cảnh. Thanh tab và thanh phát nhỏ giữ nguyên baseline ở mọi màn con thường; màn có hàng hành động đáy riêng
  cho thanh vỏ trượt xuống mượt. Chọn tab từ màn con về gốc của tab đó. Không có hàng "Phát trên / Chọn nơi phát" thường trực: icon cast cạnh nút phát
  mở bộ chọn. Chỉ máy khác đang phát mới có dải một dòng ≤36 dp "Đang phát trên <tên> ›", hiện/ẩn có chuyển động.
- **Căn giữa trục chéo**: thành phần dùng chung (bìa, icon) không tự mang `self-*`; hàng quyết định căn (máy dò CROSS CENTER).
- **Icon trạng thái**: dùng StateIcon chung, mờ chéo và co nhẹ 0,8 → 1 trong 180 ms ngay tại ô của nó; không dịch ngang/dọc.
  Phát/tạm dừng giữ phép biến hình đường nét đã có. Số %, đồng hồ và vị trí tua đổi tại chỗ, không khởi động lại hiệu ứng.
  Vòng tải vào/ra cùng nhịp với icon, vùng bấm không đổi kích thước. Giảm chuyển động chỉ mờ theo clock giảm chuyển động.
- **Thao tác phải chờ**: khoá bấm lặp ngay khung đầu; spinner tại nút sau 180 ms, nội dung chưa có dùng skeleton.
  Trạng thái đích chỉ hiện sau kết quả thật. Mọi bộ phát công bố đang đệm trước tiếng đầu và khi thiếu dữ liệu giữa bài;
  lỗi giữ đường thử lại. Web Button/IconButton giữ promise; Qt Button/IconButton giữ request; Compose nối pending của model vào điều khiển chung.
- **Danh sách**: thêm/xoá hàng mở/khép tại chỗ (useListPresence), hàng khác trượt theo, không nhảy.
- **Phản hồi chạm**: nhấn = thu 0,97 + tối nền 6 % trong 90 ms, thả = về trong 120 ms; nút phát đổi icon phát/dừng bằng mờ
  chéo tại chỗ. Không nảy, không vượt đích - sang trọng là dứt khoát (mọi `cubic-bezier` giữ tung độ trong [0, 1]).
- **Ai đổi thì người ấy mang chuyển động** (soát 139): `MotionRegion` chỉ thấy cây React truyền vào nó, nên thành phần tự lấy dữ liệu
  (truy vấn, state riêng) tự bọc `MotionPresence` / `MotionRegion` của mình. Hiện / ẩn = `MotionPresence` (lỗi: `open` của
  `InlineError` / `LoadError`), không `{điều kiện && <…>}` trần; vùng có `motionKey` thì thứ đứng ngoài khoá cần vùng riêng; danh sách
  dùng useListPresence, vùng lớn quanh nó mang `data-motion-live` để không mờ cả khối theo từng hàng (`shared/motionLint.test.ts`).
- **Câu đang đọc**: dải tô nhạt cho câu, một ô từ đậm hơn trượt và co giãn theo khung chữ. Dùng motionFast (120 ms), easeStandard; chặn thời lượng ở khoảng cách mốc từ chia tốc độ phát. Chỉ bỏ dấu câu ở hai mép trong lớp UI, giữ gạch nối giữa từ; token toàn dấu giữ khung chữ ngay trước. Xuống dòng thu ô cũ về rộng 0 rồi mở ô mới, mỗi pha nửa thời lượng: tránh đường chéo quét qua chữ. Tua/nhảy qua từ, dàn lại chữ và giảm chuyển động đặt ngay. Các số lấy từ ui_design/tokens.json qua bộ sinh chung.
- **Theo giọng và quay lại**: cuộn motionSlow (300 ms), easeStandard, đưa dòng đang đọc về 30% chiều cao vùng chữ. Xa quá hai màn thì đặt gần đích rồi lướt tối đa một màn cuối; giảm chuyển động đặt ngay. Nút quay lại nổi cách đáy vùng chữ s8, có nền và viền riêng, không chừa hàng trống khi ẩn và không nằm trên thanh tua, nhãn giờ hay điều khiển. Cùng luật cho Android, web và Qt.
- **Đang tải**: khung xám đúng hình nội dung, nhịp mờ 0,6 <-> 1 chu kỳ 1,6 s; không vòng xoay giữa màn, không ánh lấp lánh.
- **Thanh tiến độ chạy theo việc thật** (chủ sách 11-11): byte đã chép / kiểm, mục đã xong trên tổng - không gán mốc cứng, không bò tới một số
  rồi đứng. Chưa biết tổng thì dạng không xác định: một đoạn 2/5 rãnh chạy qua lại liên tục (1,4 s, web `.indeterminate-bar`, Android
  `StageProgress(known = false)`, Qt `StudioBar.indeterminate`); đổi giữa hai dạng mờ chéo motionMedium; giảm chuyển động thì đoạn đứng giữa rãnh.
  Việc nhiều bước (nhập file sách: chép rồi kiểm) chia thanh thành khoảng theo bước, chữ dưới tên nói bước ("Đang chép · 412 MB / 1,5 GB");
  cập nhật tối đa 10 lần/giây.
- **Chỉ animate transform/opacity** (và chiều cao trong Collapse/MotionRegion); 60 fps trên máy Android tầm trung.
- **Giảm chuyển động** (cài đặt hệ điều hành): bỏ trượt/bay/tween cỡ, giữ mờ ≤ 120 ms.
- Không: thị sai, hạt, hiệu ứng nền chạy mãi, chuyển trang kiểu lật sách.

### 5.3 Âm thanh giao diện (SFX)

App nghe sách: âm thanh giao diện giữ thưa để không ngắt mạch nghe.

- **Tự im khi đang phát**: mọi tiếng chạm tắt khi sách đang phát, trừ báo hẹn giờ ngủ sắp tắt và xác nhận hẹn lại chủ động (lắc máy, nút/phím gia hạn).
- **Bộ tiếng** (ngắn ≤ 250 ms, mềm, cùng một âm sắc "đồng thau gõ nhẹ", tự tổng hợp bằng mã - Web Audio / Android AudioTrack -
  không file thu âm, không giấy phép ngoài; nốt xác nhận có đỉnh −24 dBFS, không tự cân theo nội dung sách):
  - *chạm* (tick rất khẽ): chỉ cho công tắc, chọn mức tốc độ/hẹn giờ; KHÔNG cho mọi nút.
  - *xác nhận* (hai nốt đi lên, quãng ba): thêm sách xong, ghép máy xong.
  - *xong việc* (ba nốt): sách nói Studio làm xong (máy tính phát; điện thoại qua thông báo).
  - *hẹn giờ* (một nốt trầm, 30 giây trước khi tắt, rồi lời đọc nhỏ dần 10 giây).
  - *hẹn lại* dùng đúng hai nốt xác nhận C6/E6 (1046,5/1318,5 Hz, 250 ms, −24 dBFS), nổi khác nốt trầm báo sắp hết; phát một lần cùng rung CONFIRM, kể cả khi đang mờ dần. Không tăng âm lượng sách, không xin audio focus, không dùng luồng báo thức. Android AudioTrack dùng USAGE_ASSISTANCE_SONIFICATION, chạy từ lõi phát khi màn tắt; mức chuông im/rung và công tắc Âm thanh chạm vẫn được tôn trọng. Mức −24 dBFS là biên độ tín hiệu tổng hợp, không bảo đảm chênh −24 dB với mọi bản thu/thiết bị.
  - *hết hẹn* im cả âm lẫn rung: người nghe có thể đã ngủ. Không lặp tiếng trong pha mờ dần; chỉ báo trước 30 giây một lần, hẹn lại vượt mốc cho phép báo lại. Áp dụng cả hẹn phút và hết chương.
  - Lỗi: không tiếng - dùng chữ + rung.
- Theo âm lượng/chế độ im của hệ thống (Android: USAGE_ASSISTANCE_SONIFICATION). Cài đặt > "Âm thanh chạm" bật/tắt, mặc
  định bật.

### 5.4 Rung (điện thoại)

Dùng hằng số phản hồi xúc giác của hệ điều hành (`View.performHapticFeedback`) - tự theo cài đặt rung của máy, cảm giác
giống app hệ thống; không tự chế chuỗi rung dài.
Riêng cử chỉ khi màn tắt không có View: dùng hiệu ứng CLICK sẵn của Vibrator (API 29+; 20 ms ở API cũ), kiểm công tắc Rung và cài đặt xúc giác hệ thống. Âm bắt đầu rồi gửi rung ngay cùng lượt; không delay hay chuyến đi qua Activity.

| Lúc | Hằng số Android | Ghi chú |
|---|---|---|
| phát / dừng | CONTEXT_CLICK | nhẹ |
| kéo thanh tiến độ qua mốc chương / mỗi 15 giây | CLOCK_TICK | chỉ khi đang kéo |
| đổi mức tốc độ, hẹn giờ, công tắc | SEGMENT_TICK (API 34+), không có thì CLOCK_TICK | |
| chạm giữ (menu bìa, sửa câu) | LONG_PRESS | |
| vuốt đóng trình phát / bảng trượt qua ngưỡng | GESTURE_THRESHOLD_ACTIVATE (34+) / bỏ qua | |
| thêm sách xong | CONFIRM (30+) | |
| lắc / bấm hẹn lại | CONFIRM (30+) | âm xác nhận cùng lượt; màn tắt dùng CLICK như trên |
| lỗi cần người dùng làm gì | REJECT (30+) | |

- Không rung: hẹn giờ ngủ tắt (người có thể đã ngủ), tiến độ chạy, sự kiện nền, cuộn đọc.
- Cài đặt > "Rung" bật/tắt, mặc định bật. Máy tính không rung.

### 5.5 Kích thước

#### Khổ cửa sổ

Cửa sổ nội dung thấp dưới 480 dp/px dùng nhóm chiều cao compact, cùng quy tắc cho điện thoại xoay ngang, chia màn hình và máy tính bảng. Từ khổ medium ở nhóm này, trình phát có hai vùng điều khiển/chữ, trang sách và Cài đặt dùng hai cột; Studio xếp dự án thành hai cột, Kho nhạc đặt bộ lọc cạnh danh sách. Vùng điều khiển dài cuộn độc lập; không giảm vùng chạm hoặc cắt nhãn để ép vừa. Tấm dùng hộp tối đa 560 dp/px với lề 16, nội dung cuộn trong chiều cao còn lại. Trạng thái tab, tấm và anchor cuộn thuộc cửa sổ, giữ nguyên khi đổi khổ. Mọi phép trừ khoảng dành riêng phải chặn ở 0 trước khi làm padding/kích thước.

Cả ba nền tảng tính khổ theo bề ngang **nội dung sau thanh bên** (dp / px), năm khổ,
MỘT bảng này là nguồn (`scripts/gen_native_tokens.py` sinh `WidthClass` cho điện thoại
và `shared/widthClass.generated.ts` cho web; `desktop_qt/tools/gen_theme.py` sinh
`Theme.widthClass`). Không viết tay số 600 / 840 / 1200 / 1600 để quyết bố cục.

| Khổ | Từ |
|---|---|
| `compact` | 0 |
| `medium` | 600 |
| `expanded` | 840 |
| `large` | 1200 |
| `extraLarge` | 1600 |

Không suy khổ từ độ phân giải màn hình. Lưới sách tăng số cột, bìa tối đa
200 px; trang sách từ expanded đặt bìa và thông tin cạnh danh sách chương,
cả khối tối đa 1360 px. Đang nghe từ large đặt điều khiển cạnh mặt đọc;
chữ đọc tối đa 640 px, khoảng 65–75 ký tự theo cỡ chữ người nghe chọn.

Cài đặt từ expanded giữ nhóm bên trái và nội dung bên phải (tối đa 1180 px).
Thiết bị chia Máy này / Máy đã ghép khi **cột nội dung** đạt expanded.
Hộp Thêm sách ở bước xem trước và Sửa sách là ngoại lệ cho trần hộp 560 px:
từ expanded dùng hai cột, tối đa 1160 px, mỗi cột chữ tối đa khoảng 640 px.
Hẹp trở lại một cột; giữ bản nháp, mục đang chọn và vị trí cuộn khi đổi khổ.
Studio: lời nhắc trạng thái (chưa tải được, thiếu thư mục thư viện, chưa có dự án)
dùng biểu tượng cạnh lời nhắc ở expanded, xếp dọc khi hẹp, tối đa 640 px.
Danh sách chữ không có các cột dữ liệu riêng (chương, thiết bị, hàng chờ nhập,
mẫu sách, cách đọc chung, giọng đọc) giữ cả hàng rộng tối đa 640 px, kể cả hành động và
thời lượng; căn theo đầu cột nội dung. Trong cột Cài đặt (đã có trần, mọi hàng chạy hết cột)
danh sách chạy hết cột như các hàng quanh nó, không để mép phải lởm chởm. Lưới bìa tiếp tục tăng số cột. Bảng dự
án Studio dùng các cột tên · trạng thái · tiến độ · cập nhật khi khung chữ từ 1000 px;
từ 700 px bỏ cột cập nhật; hẹp hơn thì trạng thái và tiến độ xếp dưới tên. Trang một
dự án giữ cột chữ tối đa 960 px; hàng chương rộng từ 720 px mới có cột riêng.
Cửa sổ mini mở ở 360 px; có thể kéo rộng: từ medium đặt nút phát cạnh tên,
giữ tên trong cột tối đa 640 px, thanh tua dùng phần rộng còn lại.
Đổi khổ dùng motionMedium/easeStandard; giảm chuyển động bỏ tween hình học.

- **Khoảng cách**: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 px. Lề màn: điện thoại 20, máy tính 40. Giữa các phần của một màn: 32
  (điện thoại) / 48 (máy tính); trong một phần: 12-16.
- **Chữ** (Be Vietnam Pro): 12 phụ chú · 14 thân phụ · 16 thân · 18 tiêu đề mục · 24 tiêu đề màn điện thoại · 32 tiêu đề màn
  máy tính · 20/1.7 chữ đọc theo. Đậm: 400 / 500 / 700 - tối đa ba mức một màn. Chữ hoa giãn chỉ cho nhãn phần (12, 500, +0.06em).
- **Chữ số**: chữ số đều độ rộng (`tnum`) chỉ dùng cho số đang đổi tại chỗ (đồng hồ phát, đếm ngược, phần trăm đang chạy) và cột số của bảng.
  Số trong câu ("12 chương", "5 giờ", "0 dB", "1,15×") dùng số tỉ lệ. Giá trị bằng 0 viết "0" kèm đơn vị, không "0.0" hay "0,0". Dấu thập phân là
  dấu phẩy; dấu nhân "×" cùng cỡ với số, không khoảng trắng. Trong code: điện thoại `ClockLabel`, Qt `ClockLabel` + ô bảng đánh dấu `// tnum-ok:`, web
  `.tabular-cell`; máy dò `TabularDigitsRulesTest.kt`, `tests/test_qt_tabular_digits.py`, `shared/tabularDigits.test.ts` (soát 10-11 L2).
- **Bo góc**: 8 điều khiển · 12 bìa/ảnh · 20 bảng trượt/hộp thoại · tròn cho nút tròn. Danh sách không bo khung. Theo vai: ô lựa chọn, nền câu
  đang đọc, phím, chip, ô nhập, nút = 8; bìa, thẻ, menu = 12; sheet, hộp thoại = 20; nút phát, công tắc, núm = tròn. Nền câu đang đọc: một khối
  ôm chữ, đệm ngang 4, không vượt lề chữ; cả ba nền tảng cùng hình (Qt `ReadingInk.js`, web `readingInk.ts`, điện thoại `ReadAlongPane`).
- **Viền**: 1px `--line` chỉ làm vạch chia hàng trong danh sách dài, thụt theo nội dung.
- **Bóng**: chỉ lớp nổi (thanh phát, bảng trượt, menu, hộp thoại). Bóng không thấy được trên nền tối (bảng `--panel` #1b1a18 chỉ hơn nền #121110 một bậc),
  nên bờ của bảng trượt / hộp ở chế độ tối do ba thứ: màn mờ `--scrim` tối rgb(6 5 4 / .62) (sáng rgb(20 17 13 / .45); điện thoại `AbookColors.scrim`), vạch 1 px
  `--line` theo mép trên (điện thoại `Modifier.sheetEdge`), và chính bóng (vô hình ở tối nhưng vẫn khai báo cho sáng).
  Bóng, mặt và viền thuộc cùng lớp chuyển động: cùng dịch chuyển, phóng và alpha từ khung đầu đến khung cuối, kể cả khi kéo tay hay giảm chuyển động.
  Lớp gộp alpha phải chừa đủ vùng bóng ngoài khung; không vẽ dải chữ nhật giả bóng trên scrim hay tại vị trí đứng yên cuối chuyển động.
- **Chữ xuống dòng**: không để MỘT chữ lẻ ở dòng cuối (`text-wrap: pretty` / `balance` web; điện thoại `LineBreak.Strategy.Balanced` trong mọi kiểu chữ của
  `Theme.kt`, riêng chữ đọc dài của Đọc theo dùng `LineBreak.Paragraph`), không gạch nối giữa chữ; địa chỉ web đi nguyên một khối, chỉ khi rộng hơn cả dòng mới đứt ở dấu "/" (`keepUrlTogether`).
- **Dấu ngăn "·"**: không bao giờ đứng đầu HAY cuối dòng, kể cả dấu có sẵn trong tên sách ("Thành Phố Sương Mù · Tập 2"). Web: mảnh ghép qua `DotJoin`, mọi
  chữ khác qua `installKeepDots` (khoảng trắng hai bên dấu thành khoảng không ngắt ở mọi nút chữ, trừ chữ của sách ở mặt đọc). Máy tính Qt: chuỗi ghép viết
  dấu dính cả hai mảnh, `FlowDetail` cho khúc Flow, chữ từ dữ liệu qua `TextWrap.keepDots`. Điện thoại: `WrapText` dắt dấu theo chữ trước và vẽ trong suốt dấu
  rơi cuối dòng. Máy dò: LINE BREAK (gallery_inspect), `Separators.js` (bốn dạng, mọi cảnh width test), `test_qt_layout_lints.py`, `TextWrapRulesTest`.
- **Hàng chip / tab ngang**: khe giữa hai chữ tối thiểu 16 px (24 khi dư chỗ); thiếu chỗ (màn 320, chữ hệ thống to) thì hàng CUỘN ngang với mép mờ
  (`fadeEdgesHorizontal`, `useRowFade` bên web) - không ép sát nút bên cạnh, không xuống dòng, không cụt chữ; mục đang chọn tự cuộn vào khung.
- **Chân màn**: thanh đáy (thanh tab, thanh phát nhỏ, chân màn con) chừa dưới nó đúng thanh điều hướng khi máy có thanh; máy giấu thanh (ColorOS cử chỉ: inset 0)
  thì chừa vùng hệ thống nuốt chạm (`mandatorySystemGestures`, OPPO 4 dp) + 8 dp thở - không sàn cứng. Một chỗ duy nhất: điện thoại `bottomClearance`.
- **Việc không lấy lại được** (xoá nhật ký, xoá khỏi máy, bỏ ghép, gỡ giọng, xoá khoá / bài nhạc, bỏ thay đổi): luôn hỏi lại bằng bước xác nhận chung (điện thoại
  `ConfirmPage` / `DestructiveConfirm`, web `useDestructiveConfirm` trên `Dialog`, Qt `DestructiveConfirm` trên `Modal`). Tiêu đề nêu
  hành động và đối tượng, thân nói hậu quả; Huỷ mặc định bên trái, nút nguy hiểm bên phải. Back/Escape/chạm ngoài là huỷ.
  Việc có hoàn tác dùng snackbar ghi rõ Hoàn tác và giữ đủ dữ liệu để khôi phục. Máy dò `scripts/check_ui_actions.py` giữ bản rà
  từng lời gọi, chặn lời gọi mới chưa được xét; không coi việc quét chữ là chứng minh runtime.
- **Tên một dòng** (tên giọng, tên nhân vật, tên thiết bị/máy/điện thoại, thiết bị phát và hồ sơ nghe; cả tên sách, tên chương, dòng đầu file, tên mẫu,
  đường dẫn người chọn - và "· chương" trong nút chính trang sách, nút ấy cao thêm khi phải xuống dòng): chữ thu cỡ tới 0.75 cỡ gốc cho vừa một dòng; thu tới đó vẫn không vừa thì
  xuống dòng ở cỡ gốc - không bao giờ "…". Một thành phần: điện thoại `OneLineFit`, web `OneLineFit`, Qt `OneLineFit.qml`; máy dò `TextCutScanTest`,
  `check_text_cut.py`, `shared/userTextClip.test.ts` (cây JSX thật, kiểm kê từng chỗ cắt đúng số lần). Chỗ cắt chữ sách còn giữ (mỗi chỗ một lý do, cùng ở ba nền): tên dưới
  bìa ô thư viện đúng 2 dòng, tên bài nhạc tối đa 2 dòng - danh sách ở `keptBookCuts` / `INVENTORY` / `text-cut-ok`. Câu trích (tóm tắt buổi sáng, hộp việc,
  câu đang sửa) xuống dòng ở cả ba nền; thanh phát thu nhỏ và thanh phát chạy chữ ("Ô tên CAO CỐ ĐỊNH" dưới đây). Tên sách trên bìa vẽ thu cỡ cho vừa bìa (web `FitBox`, điện thoại FitText,
  Qt `fontSizeMode: Text.Fit`). Chữ tự đo không được đặt thẳng trong khung cao cố định (`min-h-*`); nút chung tự cao thêm khi chữ xuống dòng.
  Hàng chứa tên tăng chiều cao theo chữ, kể cả hàng chọn nơi phát và thanh báo đang phát trên thiết bị khác. Câu giải thích dài có tên vẫn xuống dòng đầy đủ.
  Ngoại lệ duy nhất cho tên thiết bị: thanh phiên điện thoại thu nhỏ trên web (`RemotePhone`, cao cố định 48/56 px) dùng `ShortName`, giữ đầu/đuôi ở khổ hẹp
  và tên đầy đủ trong tooltip; các hàng và menu có thể tăng chiều cao dùng `OneLineFit`. Chữ hiển thị và mẫu câu lấy cùng kho chữ ở cả ba nền.
  Ô tên CAO CỐ ĐỊNH (thanh phát thu nhỏ, thanh phát, dòng tên sách của màn Đang nghe): cùng luật thu cỡ, nhưng thu tới 0.75 vẫn không vừa thì
  CHẠY CHỮ thay vì xuống dòng - đứng `marqueeDelayMs` ở đầu, trượt chậm `marqueeSpeed` px/giây, bản chép thứ hai cách `marqueeGap`, rồi lại đứng;
  giảm chuyển động thì nhảy từng đoạn, không trượt, không mờ đuôi; đổi giữa đứng yên và chạy chữ thì mờ chéo. Ô luôn cao đúng một dòng ở cỡ gốc nên
  bìa và nút phát không bao giờ dời (máy dò R7).
  **Tên chương màn Đang nghe** (toàn màn, không phải thanh phát): XUỐNG DÒNG ở cỡ gốc, không chạy chữ, không "…" - đây là chỗ đọc tên, chạy chữ ở cỡ
  lớn khó đọc. Ô cao TỐI THIỂU HAI dòng: tên một hay hai dòng (gần như mọi tên chương) thì khối tên cao như nhau nên bìa, thanh tua và nút phát
  không dời (R7); tên dài hơn hai dòng thì ô cao thêm (bìa nhường chỗ) - chữ sách không bao giờ bị cắt. Chọn "tối thiểu hai dòng" thay cho "đúng
  hai dòng": đúng hai dòng sẽ phải cắt tên dài. Hoạt cảnh thanh phát <-> toàn màn: chữ bay xuống dòng theo bề ngang khung đang giãn, dòng đầu bám
  mép trên, khung cao dần từ một dòng tới ô hai dòng. Một chỗ ở ba nền: điện thoại `RollingLabel(line = wrapLines(...))` (`player_chapter`), web
  `h2[data-np=chapter]` (`min-h-[2lh]`), Qt `nowChapterTitle`. Lời nhắn của màn Đang nghe (hẹn giờ, sắp tắt, lỗi phát, đã nghe hết) nổi trên phần dưới bìa, ngay trên tên - không chiếm chỗ trong cột;
  chế độ Đọc theo thì ở cuối cột. Một thành phần: điện thoại `MarqueeLine`, web `MarqueeLine`, Qt `MarqueeLine.qml`.

  Chữ của APP phải giữ đúng một dòng (dòng tình trạng dưới bìa ô lưới: "Còn 2 giờ", "Đã nghe hết phần đã có · 12/30 chương") không phải tên: Qt đặt
  `OneLineFit.cutAtMin` - thu tới 0.75 rồi mới cắt "…", như web `truncate` và điện thoại `maxLines = 1`. Cuốn ở máy khác chỉ có icon máy tính, tên máy ở nhãn đọc màn hình.
- **Số và đơn vị** (%, giờ/phút/giây/ms/s, KB/MB/GB/TB, Hz/kHz, dB/dBFS, nhịp/phút): số và đơn vị nối bằng khoảng trắng không ngắt U+00A0, không bao giờ
  xuống dòng thành "97" / "%". Kho chữ chung giữ sẵn U+00A0 (một chuỗi `s_percent` cho mọi phần trăm), bộ định dạng dung lượng của cả ba nền cũng vậy;
  cột số (điểm cảm xúc) rộng theo chữ khi chữ to 130 %. Máy dò `scripts/check_unit_spacing.py` (kho chữ + chuỗi trong code web, điện thoại, Qt
  + chữ máy chủ Python đưa ra app: lỗi, tiến độ, nhật ký kỹ thuật, thông báo; không tính docstring, `print`/`logging`, chữ tiếng Anh cho lập trình viên
  và số đã đọc thành chữ cho máy đọc).
- **Vùng chạm**: tối thiểu 44×44 (điện thoại), 32×32 (máy tính, có tooltip).

## 6. Thành phần

- **Nút**: (a) chính - nền hổ phách, cao 48 / 40, chữ ≤ 3 từ; (b) phụ - icon trơn 44 / 36 kèm nhãn nhỏ dưới (điện thoại)
  hay tooltip (máy tính); (c) chữ - màu `--accent-text`. Không kiểu thứ tư (không nút viền bo tròn lẻ loi).
- **Đầu màn**: mọi màn gốc và màn con dùng `ScreenHeader` (shared/ScreenHeader.tsx) - đệm trên 12 / 32, hàng tiêu đề cao 48 / 40, tiêu đề 24 /
  32, dòng phụ ngay dưới, nút phải căn giữa hàng; chân chữ tiêu đề trùng nhau giữa các màn cùng nền tảng (gallery_inspect: RHYTHM
  `screen-title-baseline`). Màn con: một kiểu nút ← (`BackButton`), nét mũi tên thẳng mép nội dung, tiêu đề sát sau, vùng chạm 48 / 40.
- **Hàng danh sách**: trái biểu tượng/bìa nhỏ hay trạng thái, giữa tên (16) + phụ (14, `--fg-2`), phải một hành động hay "…".
  Hàng đang phát: chữ hổ phách + vạch tiến độ mảnh, không tô nền cả hàng.
- **Trạng thái nhỏ**: thanh tiến độ dưới 2 % không vẽ phần đã tô (điện thoại `ProgressFill`, web `progressFill`, Qt `Theme.progressFillMin`). Hành
  động xoá luôn màu nguy hiểm (`--danger`; `--danger-ink` là mực TRÊN nền đỏ đặc), dạng chữ; nút tô đỏ chỉ dùng trong hộp xác nhận xoá sách.
  Hàng đang chọn trong danh sách CHỌN (giọng, gộp người, câu đã chọn): chữ hổ phách + dấu tích ĐẦU dòng (`SelectionMark`, luôn giữ chỗ, mờ vào / ra; máy dò SIBLING CONSISTENCY check-mark-trailing). Chip giá trị tiêu biểu của bộ chọn giá trị: chip đang chọn chữ hổ phách đậm, không dấu tích - chip hẹp, dấu tích đè hay đẩy chữ lệch tâm.
- **Điều hướng** (thanh bên máy tính, danh sách nhóm Cài đặt hai cột): mục đang mở = nền trung tính nhạt + chữ đậm màu thường; không dấu tích, không nền hổ phách, không chữ hổ phách (máy dò rule22 NAV ACCENT).
- **Dòng menu** (menu "…", bảng Thêm tuỳ chọn): mọi dòng trọn bề ngang menu, giá trị bên phải ("Tắt", tên giọng) cùng một mép; dòng mở ra tại chỗ không co theo chữ, không bị danh sách con đẩy tràn (máy dò INK EDGE menu-row-short). Menu con nổi cách mép ngoài bảng cha 8 px, thẳng đỉnh (bảng mở xuống) hay đáy (bảng mở lên); chỉ dịch khi cần tránh mép màn. **Nhãn của lựa chọn** không bao giờ cắt "…" - xuống dòng (máy dò CLIPPED TEXT choice-label-truncated).
- **Ô chọn**: trải hết cột nội dung như ô nhập; các mảnh giờ/phút của một giá trị trong hàng lịch đêm giữ chiều rộng nội tại.
- **Chọn giá trị** (bộ chọn giá trị số - MỘT thành phần, cùng tên và cấu trúc ở ba nền: web `shared/ValuePicker.tsx`, Android
  `ui/components/ValuePicker.kt`, Qt `qml/ValuePicker.qml`; phần tính toán `valuePickerLogic.ts` / `ValuePickerLogic.kt` /
  `ValuePickerLogic.js` chạy cùng bộ ca `tests/fixtures/value_picker/cases.json`). Từ trên xuống:
  1. **giá trị hiện tại chữ lớn** ("23 phút", "1,35×") - chạm là gõ số (bàn phím số, Enter / Xong xác nhận, Esc bỏ); gõ ngoài
     biên thì kẹp vào biên và báo nhẹ "Trong khoảng a–b" (dòng mờ dưới số, tiếng `reject`); chữ không ra số thì giữ giá trị cũ;
  2. **thước kéo tự do** giữa nút −/+: kéo một tay ra MỌI giá trị trong biên theo bước mịn; vạch mảnh ở các giá trị tiêu
     biểu, kéo qua thì hút nhẹ (rộng 0,75 bước, không nuốt bước kề) + tiếng / rung `tick`; thang có thể không đều (hẹn
     giờ: phần chính của thước dành cho các mốc hay dùng; xem quy tắc ValuePicker 10-11 dưới đây). −/+ đổi đúng một bước, giữ để lặp (chờ 400 ms, rồi mỗi 80 ms). Bàn phím / TalkBack:
     mũi tên một bước, PageUp/PageDown mười bước, Home/End hai đầu;
  3. **hàng nhãn giá trị tiêu biểu** (một chạm): tâm mỗi nhãn nằm dưới đúng một vạch (sai số ≤2 px), kể cả mốc ở
     hai đầu rãnh. Số nhãn bằng số vạch; chữ ở trong vùng giữa hai nút −/+, không lấn dưới nút. Đo chữ thật ở cả
     trạng thái đậm và cỡ chữ hiện hành; không đủ chỗ thì bỏ toàn bộ vạch và chia nhãn thành hàng cân bằng trong vùng ấy.
     Chip trùng giá trị hiện tại chữ `--text` đậm (có thể thêm nền `--accent-soft`); hổ phách chỉ ở rãnh/núm; giá trị chưa phải lựa chọn
     đang áp (hẹn giờ đang "Hết chương") thì không chip nào sáng;
  4. **lựa chọn đặc biệt** ("Số chương", N 1-10) dùng chế độ `stepperOnly` của cùng ValuePicker:
     nhãn → giá trị và hai nút −/+ cách 8; giá trị dùng cùng chữ lớn / ô gõ cao 48 như phần phút phía trên.
     Không cộng thêm đệm ở chỗ gọi; không có một kiểu chữ chọn hay nhịp dọc riêng cho số chương.
  Đổi là áp ngay (thả tay, chạm chip, −/+, Enter); bảng chứa nó không tự đóng (kéo thước cần bảng đứng yên); khi kéo, chữ
  lớn và thước chạy theo tay, chỗ cần nghe ngay (núm âm thanh) áp luôn lúc kéo. Kiểu gọn `dense` cho danh sách nhiều núm
  (âm thanh, Cài đặt): tên + giá trị một hàng, thước có số ngay dưới từng vạch; không có hàng chip riêng. Miền + giá trị tiêu biểu của từng cài đặt nằm ở bảng
  `specs` của file ca chung (ba bên có test so bảng của mình với nó); lưu trữ nhận mọi số trong miền đúng lưới bước.
- **Nút chữ đầu hàng** (nút ghost đứng đầu một cột chữ, "Tải" dưới thẻ sách): bù đệm trái bằng `edge-start-action` để mực thẳng mép chữ của cột (máy dò INK EDGE leading-control-inset). **Icon cạnh khối chữ canh đầu** đứng giữa DÒNG ĐẦU: `mt-line-icon` (theo 1lh), không đặt cứng mt-0.5; hàng có nút thì dòng đầu đứng giữa chiều cao nút `--button-h` (InlineError) (máy dò INK EDGE icon-off-first-line).
- **Cột anh em**: điều khiển lặp ở mọi hàng của một danh sách (công tắc "Tự chọn", nút cùng tên) đứng cùng một cột; chữ dài ngắn khác nhau theo hàng đứng SAU nó, không trước (máy dò SIBLING CONSISTENCY sibling-column; Qt tst_list_measure sameColumn).
- **Nút chữ cuối hàng** chạm mép phải của cột như mọi nút cùng cột (bù đệm bằng `settings-edge-action`); không lặp icon đã có ở đầu hàng (máy dò INK EDGE ink-right, REPEATED LABEL row-icon-twice).
- **Xuống dòng**: không dòng cuối nào chỉ có một từ. Cụm nối bằng " · " không gãy giữa cụm. Lưới lựa chọn không có hàng cuối thiếu ô: chọn số cột
  chia hết, hoặc cuộn ngang. Ô lưới bìa luôn cao bằng nhau: tên 2 dòng (dành sẵn), phụ 1 dòng cắt "…". Mô tả của một hàng cài đặt chiếm trọn bề
  ngang dưới tên; điều khiển bên phải chỉ ngang hàng với tên.
- **Lưới bìa**: bìa 2:3, bo 12, tên dưới bìa 2 dòng dành sẵn, phụ một dòng cắt "…"; mọi ô một hàng cao bằng nhau.
  Điện thoại 2-3 cột, máy tính tự giãn 160-200 px.
- **Bìa và tên**: tên LUÔN nằm dưới bìa (2 dòng) rồi tới dòng phụ, bìa ảnh hay bìa vẽ như nhau - mọi ô một hàng đọc cùng một kiểu (chủ sách
  15-11). Bìa vẽ (không ảnh) vẫn in tên trên bìa như ảnh bìa thật in tên sách: bìa vẽ còn dùng ở trang sách, trình phát, thanh phát - nơi nó là
  nhận diện duy nhất của cuốn sách. Nhãn tập ("Tập 2") chỉ in một chỗ.
- **Bộ lọc**: hàng chữ có gạch chân hổ phách (không hộp segmented); "Xếp theo" là menu nhỏ, không select toàn chiều rộng;
  Tìm là icon mở rộng thành ô. Trong code: `FilterRow` (web shared/ui.tsx, Qt FilterRow.qml, điện thoại FilterRow của LibraryChrome.kt) - một hàng, khe 24 co tới 8 rồi mới cuộn ngang có mép mờ - mọi bộ lọc hai-ba mục trong tab (Kịch bản, Cần nghe lại, Việc cần duyệt) dùng nó, không `Segmented`. Một tab không chứa tab / bộ lọc thứ hai chỉ để đổi kiểu xem cùng một danh sách (Nhật ký: danh sách diễn biến + nút "Chi tiết kỹ thuật" mở thêm).
- **Mục đang chọn của tab và bộ lọc**: cùng một kiểu - chữ `--text` đậm màu thường + gạch chân hổ phách; hổ phách chỉ ở gạch, không ở chữ (soát 25-10: tab chữ tối, bộ lọc chữ hổ phách trông như hai app).
- **Tab trong trang**: chữ + gạch chân, số đếm nhỏ cạnh: số trơn `--text-2` 12 px thẳng đường chân chữ với tên tab (`TabLabel`), không viên thuốc, cả điện thoại lẫn máy tính, cả nút "Thêm". Nội dung tab không lặp lại tên tab làm tiêu đề. Không đặt nút cùng việc với một tab đang thấy trên cùng màn (máy tính "Đang nghe": "Chương" / "Đọc theo" chỉ là tab của bảng phải; máy dò REPEATED LABEL control-duplicates-tab).
- **Mọi vùng cuộn dọc** (danh sách trong bảng trượt / hộp, trang dưới nút ←, màn có thanh nút đáy, Thư viện / Cài đặt trên thanh phát + thanh tab): mép mờ dần 24 px chỉ ở phía còn cuộn được - mép dưới khi còn hàng chưa thấy, mép trên khi đã cuộn; hàng không bao giờ cụt cứng dưới tiêu đề, tay nắm hay thanh cố định (soát 26-10: dòng nhật ký đầu cắt ngang dưới lời "Có tên sách; khoá..."). Một thành phần mỗi nền tảng: điện thoại `Modifier.fadeEdges(state)` (ui/components/ScrollFade.kt, đặt trước `verticalScroll`), web `useFadeScroller` / `useScrollFadeOn` (shared/scrollFade.ts, `mask-image`). Máy dò: `ScrollFadeRulesTest.kt`, `scrollFadeRules.test.ts`. Khung có viền / bóng thì mặt nạ đặt ở lớp trong (mặt nạ xoá cả bóng).
- **Bảng trượt / hộp thoại**: điện thoại = bảng trượt từ đáy có tay nắm; máy tính = hộp giữa màn rộng ≤ 560. Nút chính ở
  đáy, luôn thấy (đáy dính khi nội dung cuộn).
  Lớp phủ nằm LÊN trên: màn bên dưới đứng yên, không co hay chừa chỗ theo bảng (máy kiểm: gallery/overlayStill.phone.dom.test.tsx).
- **Lớp phủ và mép cắt**: không phần tử nổi nào nằm trên chữ đọc; nút "Tới câu đang nghe" đứng trong dải đáy riêng cao 48 có nền `--bg`. Mép sheet
  và mép vùng cuộn không cắt ngang một dòng chữ: chiều cao sheet làm tròn theo hàng, phần dưới lớp mờ là nguyên hàng. Sửa ở thành phần chung
  (điện thoại `sheetSurface`, web `Sheet`), không vá từng màn.
- **Thanh phát thu nhỏ**: điện thoại = bìa · tên chương / tên sách · phát. Máy tính = trái bìa+tên; giữa lùi 15 · phát ·
  tới 15 + thanh tiến độ; phải tốc độ · âm lượng · "…" (hẹn giờ, phát trên thiết bị khác, nhạc nền, giọng...).
- **Dòng phụ nhiều cụm** (`A · B · C`): cụm giữa hai "·" không gãy, chỉ xuống dòng ngay sau dấu; cụm dài hơn cả dòng mới được gãy bên trong. Điện thoại `keepClustersTogether` (ClusterLabel), web `DotJoin`, Qt `Flow` + `FlowDetail`; máy kiểm: TextWrapRulesTest, gallery_inspect `cluster-broken`, test_qt_layout_lints.py.
- **Dòng tóm tắt của hàng** (giá trị dưới / cạnh tên hàng: "Hoài My", "Tắt", "Nhạc tự chọn", "Phiên bản 0.4.169") viết hoa chữ đầu trên cả ba nền. Dòng không có gì để nói thì không hiện (không "Đã tải 0 bài · 1 KB"). Máy kiểm: `scripts/ui_parity_rules.py` L11.
- **Thẻ nổi** ("Về chỗ vừa nghe", "Tới câu đang nghe", tấm lời báo trên bìa, khung thả file; chủ sách 22-11): nền ĐỤC - nhấn nhạt phủ trên mặt nổi
  (Android `floatingFill` / `FloatingChip`, web `bg-floating-accent` hay `bg-panel`, Qt Rectangle `Theme.panel` dưới lớp nhấn), không bao giờ `*-soft` / `/95` / `opacity 0.95`
  đứng một mình (giao diện tối: hổ phách 14 %, chữ bên dưới lộ qua). Chữ giữa thẻ theo cả hai chiều (chiều cao nằm ở khối căn giữa bọc chữ, không ở chính dòng chữ).
  Không đè bìa hay điều khiển: màn Nghe thu bìa nhường một dải trên khối tên, cửa sổ thấp mở thẻ trong dòng chảy cuối cột. Vào / ra bằng mờ + trượt.
  Máy kiểm: `scripts/ui_parity_rules.py` L13 (chữ dính đỉnh khung) + L14 (nền mờ trên lớp nổi), `NowPlayingUiTest.returnChip*`.
- **Toast**: một dòng + tối đa một hành động, tự tắt, Back đóng.
  Thông báo luôn nằm dưới mặt điều khiển của mọi bảng / hộp / menu đang mở, kể cả trong chuyển động mở, đóng và đổi vị trí; không được che nút. Web dịch toast ra khoảng trống ngoài hộp, thiếu chỗ thì mờ dần; Android giữ lời báo trong dòng chảy dưới lớp nổi; Qt đặt toast dưới Modal / Popover. Giữ chuyển động ở mọi nền tảng, kể cả khi giảm chuyển động.

## 7. Từng màn (đích)

- **Thư viện**: tiêu đề "Thư viện" + số cuốn; phải: "Thêm sách" (icon +, phụ). Hàng "Đang nghe" lớn không khung. Hàng bộ lọc
  chữ + "Xếp theo" + Tìm. Lưới bìa luôn MỞ (bộ sách nhiều tập gom thành một bìa kèm số tập, chạm mở bộ) - không kệ thu gọn
  che hết bìa. Sách máy kia có dấu nguồn nhỏ góc bìa.
- **Trang sách**: bìa + tên + tác giả · giọng · thời lượng + tiến độ mảnh; MỘT nút chính "Nghe tiếp · Chương 4" (hay
  "Nghe"); hàng phụ cùng kiểu: Đọc · Tìm · Từ đầu · Thêm(…). Tab Chương / Lịch sử / Nhân vật / Nhạc; danh sách chương chỉ chứa chương. Cuốn đang nạp:
  bìa và dòng chương đang phát mở trình phát (L3b).
- **Trình phát đầy đủ**: thanh đầu: thu nhỏ · viên chọn chế độ "Nghe / Đọc theo" (chương chưa có chữ đọc theo: chữ "Đang nghe") · "…"; bìa lớn; tên chương (20) + tên sách (nút "›" tới trang sách, L3c); thanh tiến độ + thời gian;
  hàng điều khiển 5 nút (chương trước · lùi 15 · phát tròn 72 · tới 15 · chương sau); hàng phụ 3 nút có nhãn (Tốc độ · Hẹn giờ ·
  Chương); không nút "Đọc theo" ở đáy - Đọc theo là một chế độ của chính cửa sổ, đổi bằng viên ở thanh đầu. Mọi việc khác (nhạc nền, giọng, âm lượng, quay
  lại chỗ vừa nghe, gợi ý, phát trên thiết bị khác) ở "…" của thanh đầu - "Thêm" ở thanh đầu chứ không chiếm một ô hàng phụ, để
  "Chương" (L4) còn 2 chạm. Điện thoại: chọn "Đọc theo" thu bìa về ô nhỏ cạnh tên và mở chữ của chương đang nghe tại chỗ. Máy tính: trình phát bên trái, đọc theo bên phải.
- **Đọc theo**: chữ 20/1.7, rộng ≤ 68 ký tự; đầu màn chỉ nút về + tên chương (nền đặc, không chồng lên chữ); thanh dưới mờ
  khi cuộn đọc, chạm hiện lại; câu đang đọc tô nhạt, từ đang đọc tô đậm hơn.
- **Studio (máy tính)**: danh sách dự án là bảng gọn (tên · trạng thái · tiến độ · cập nhật); dự án: tiêu đề + trạng thái +
  MỘT nút chính theo trạng thái (Bắt đầu / Tạm dừng / Tiếp tục / Nghe trong Thư viện; sách xong còn sửa chờ áp: "Áp dụng N
  thay đổi"), còn lại vào "…"; tab hiện: Chương · Việc cần duyệt · Cần nghe lại · Nhân vật · Nhạc nền, phần còn lại (Duyệt
  trước khi thu, Kịch bản, Nhật ký) vào "Thêm" - tab đang chọn nằm trong "Thêm" thì nút ấy mang tên tab.
- **Studio (điện thoại)**: tab nhúng thẳng danh sách dự án, một chạm từ Thư viện; từ hai máy trở lên có bộ chọn tên máy ở đầu. Chưa ghép = một câu + Nối máy tính; mở dự án rồi Back về đúng máy đã chọn. `Destination.Studio` chỉ dùng cho thông báo.
- **Cài đặt**: sáu nhóm phẳng trên điện thoại: Giọng đọc · Nghe · Hẹn giờ ngủ · Giao diện · Thiết bị · Nâng cao; máy tính thêm Studio trước Nâng cao, từ khổ expanded bố cục hai cột.
  Giọng đọc có giọng mặc định, Chất lượng giọng, Bộ giọng, Khoá trực tuyến gập tại chỗ. Nhạc của tôi nằm ở tab Nhạc › Đã lưu.
  Thiết bị gồm Nối máy tính và Chia sẻ thư viện gập tại chỗ, rồi Tên thiết bị; không còn Dung lượng. Nâng cao có Bộ nhớ (sách trên máy, chỗ trống và bản đọc đã làm trong cùng một khối gập), Cập nhật, Chẩn đoán, Giới thiệu.
  Mọi khối mở/khép bằng chuyển động chiều cao; không đẩy màn mới. Chọn giá trị hay nhập khoá dùng bảng trượt: Back đóng bảng trước, rồi rời trang nhóm về danh sách Cài đặt.
- **Nhạc**: tiêu đề "Nhạc"; hai tab **Đã lưu** | **Kho nhạc**.
  - *Đã lưu*: dòng "Đã tải X bài · Y MB", danh sách bài đã lưu (dòng như Kho nhạc), rồi khối gập "Nhạc của tôi" (nhập / xoá / tự chọn -
    thành phần duy nhất, không bản sao ở chỗ khác). Rỗng: một câu + nút "Kho nhạc".
  - *Kho nhạc*: ô tìm (tên bài + người sáng tác, không dấu / hoa thường đều được) + MỘT hàng chip cuộn ngang: Danh sách phát · Phong cách ·
    Cảm xúc · Nhịp (Chậm < 90 / Vừa / Nhanh > 130 nhịp/phút) · Độ dài (Dưới 2 / 2-5 / Trên 5 phút) · Đã tải. Chip có danh sách chạm mở
    menu chọn ("Tất cả" + mục); đang lọc thì chip mang tên mục và tô màu nhấn. Dưới hàng chip: "N bài" (+ "Đã tải X bài · Y MB") bên trái,
    "Bỏ lọc" và - khi lọc theo danh sách phát - "Tải cả danh sách (Z MB)" bên phải. Luật lọc / xếp một nguồn:
    tests/fixtures/music_library/cases.json (máy chủ, Android, Qt chạy cùng bảng).
  - *Dòng bài* (cao >= 64): nút nghe thử · tên (đậm, tối đa hai dòng, ellipsis) / người sáng tác · thời lượng (một dòng, chỉ người sáng tác
    ellipsis) · cột trạng thái tải cố định (mũi tên tải / vòng mảnh quanh ô vuông dừng / mũi tên xuống trong vòng đặc màu nhấn).
    Nhãn lần lượt "Tải về", "Dừng tải" (nút) và "Đã tải" (trạng thái, KHÔNG bấm được - không phải nút xoá ngầm). Vòng không có chữ;
    % ở dòng phụ dùng chữ số đều. Chưa biết tổng byte thì vòng quay quanh ô vuông dừng. Dừng bỏ phần dở ngay, không hỏi. Bản hoàn chỉnh
    chỉ xoá ở chi tiết bài ("Xoá bản tải") sau hộp "Xoá bản tải?", tên bài + dung lượng giải phóng; Huỷ mặc định bên trái, Xoá màu nguy
    hiểm bên phải. Thanh nghe của dòng bắt đầu dưới nút nghe thử (ảnh 40 + khe 8).
    Bỏ phong cách khỏi hàng trên cả ba nền tảng để giữ chỗ cho tên và cột tải; phong cách đầy đủ ở Thông tin. Đây là ngoại lệ cắt chữ
    có chủ ý theo soát musiclib2; sheet giữ nguyên tên đầy đủ. Danh sách ảo hoá (2.387 dòng).
    Mất mạng: bài chưa tải mờ nút nghe thử và nút tải; danh mục đã lưu vẫn mở được.
  - *Nghe nhạc*: nghe trọn bài từ `audibleStart` (bỏ khoảng im đầu), cùng độ to; sách đang phát thì TẠM DỪNG sách (không tự phát lại);
    một bài một lúc, rời màn là dừng. Hết bài dừng, không tự chọn bài khác. Bấm lại là tạm dừng/tiếp tục.
    Dòng đang nghe mở ra thanh tua mảnh, vị trí/tổng thời lượng mm:ss, số đều; chạm/kéo/phím để tua theo cùng ngôn ngữ thanh tua sách.
    Mở/khép dùng Reveal/Collapse, không làm nút tải đổi cột. Đang đệm hiện vòng chờ sau 180 ms; chưa ra tiếng không báo đang phát.
  - *Chi tiết bài* (sheet): ngay dưới tên + người sáng tác là một hàng hai nút cùng cao: Nghe thử (chính, icon phát/dừng) · Tải về |
    Xoá bản tải (viền, icon / tiến độ tải). Dùng biến thể chung của nút; nút viền chỉ đi cặp với nút chính (web `data-action-pair`),
    không dùng cho bộ lọc hay nút đơn. Chế độ chọn: Dùng, Không tự chọn bài này ở hàng phụ phía sau.
    "Vì sao bài này" chỉ hiện khi đoạn có cảm xúc: câu ngắn từ cảm xúc khớp nhất, không in độ khớp tổng. Ba cảm xúc khớp nhất, mỗi
    cảm xúc một hàng, hai thanh mảnh chồng (đoạn / bài), chú giải màu một lần. Thanh cảm xúc dùng kiểu tiến độ phẳng chung: rãnh màu
    vạch, không viền; đủ 13 cảm xúc 0-100 % xếp giảm dần. Khối "Thông tin" gồm hàng nhãn-giá trị: Năng lượng · Nhịp · Phong cách ·
    Độ dài · Có lời · Giấy phép · Có trong (playlist) · Ghi công đầy đủ · Mở trang nguồn.
  - *Chế độ chọn* (từ "Xem cả kho ›" cuối sheet "Đổi bài" của một đoạn): tiêu đề "Chọn bài cho đoạn" + nút ←, không tab, mỗi dòng có nút
    "Dùng"; chọn xong quay lại (Back), cùng đường lưu với chọn bài gợi ý.
  - *Bài đang phát* (chạm dòng Nhạc nền của trình phát): sheet chi tiết với tiêu đề "Bài đang phát", nút Lưu / Bỏ lưu · Xem trong kho ·
    Đổi bài. *Nhạc trong sách* (tab **Nhạc** của trang sách): danh sách bài cuốn dùng, mỗi dòng thêm "N đoạn", nút "Lưu tất cả (X MB)".
    Nhạc là nội dung nên có tab riêng; hàng **Nhạc nền** trong menu sách giữ phần điều chỉnh phát. Chỉ mở tab Nhạc mới đọc danh mục, cảnh và trạng thái tải ở nền;
    hiện "Đang tải", lỗi có "Thử lại", rỗng hiện "Chưa có nhạc". Mỗi hàng nhạc được dựng khi tới vùng nhìn, không gộp cả kho vào một mục cuộn.
    Danh sách có MỌI bài cuốn dùng, theo thứ tự nghe: bài kho nhạc không có (`local:` đóng gói kèm sách, bài danh mục kho không biết) là dòng
    *đi kèm sách* cùng cột với dòng kho (ô nghe thử mang dấu sách mờ, dòng phụ "người sáng tác · Đi kèm sách"; không có cột tải, bề rộng ấy dành cho người sáng tác), tên theo
    book.json; không nghe thử, không lưu, không tính vào "Lưu tất cả". Chạm mở sheet ở mức có dữ liệu: tên, người sáng tác, câu "đi kèm sách",
    và "Vì sao bài này" khi đoạn đầu tiên dùng bài có cảm xúc cảnh (ba cảm xúc của đoạn, thanh màu "Đoạn này"). Sách chỉ có bài đi kèm
    không chờ / không báo lỗi theo kho nhạc trực tuyến.
  - Bài người dùng lưu / tải tay là bài GHIM: bộ dọn bộ đệm nhạc không xoá. Điện thoại trên mạng tính phí: hỏi trước khi tải.

### Việc cần duyệt: vai phụ và người gọi (HITL mốc 2)

- Vai `NPC_LOCAL` có ít nhất hai câu có thẻ theo **chương + danh tính vai**, không tự nhập vai cùng nhãn ở chương khác.
  `Đặt tên` mở tên máy đề xuất (nhãn vai + chương, sửa được); bấm giới là ghi cả nhóm câu qua `/speaker`.
  `Giới / giọng` mở bộ chọn giọng hiện có, giữ giới/giọng đang dùng làm mặc định và nghe thử được.
  Câu đã quyết riêng ra khỏi nhóm đang hỏi; vai đã tách hết cho nhiều người không được mở lại thành một nhóm chưa quyết.
- Loại `caller` mang cùng nhãn **Người gọi / ngoài khung** trên web, Qt, Android. Bằng chứng là lời kể ngay cạnh câu thoại
  nhắc đầu dây, điện thoại, bộ đàm, loa hoặc giọng bên ngoài; lời thoại chỉ nhắc điện thoại không tự sinh thẻ.
  Hỏi ai nói, hiển thị ngữ cảnh; `Giữ … (máy đề xuất)` giữ người máy đã gán. Chưa có hiệu ứng điện thoại nên không mời lọc giọng.
- Các thẻ ưu tiên chương sắp thu, rồi số câu trên công duyệt ước tính; cùng mức lợi thì hỏi gợi ý ít chắc sau.
  Mỗi thẻ ghi lý do, số câu, số đã thu (hoặc chưa biết) và lúc áp theo trạng thái sách đang thấy. Số đã thu là trần thu lại,
  không phải lời hứa thu lại hết: đổi sang người cùng giọng có thể giữ bản thu. Công duyệt chưa gồm nghe và ngoại lệ.
  Quyết định trùng phạm vi/người hiện tại được gom cùng các ứng viên; việc khác có câu chồng nhau không cộng đôi khi thu lại.
  Ứng viên tên chỉ là gợi ý, không tự đổi người nói. Thẻ NPC đã có gợi ý người thật
  được bổ sung đặt tên/giọng tại chỗ, không hỏi hai lần. Thẻ gộp vai cả cuốn là một quyết định khác, không phải mặc định của thẻ chương.
- `Đặt tên`, `Người khác` trên thẻ caller và `Giới / giọng` dùng nút chữ, không thêm icon, giống nhau trên ba nền tảng.
  Badge loại việc không có icon riêng. Các lựa chọn trả lời và hoàn tác dùng điều khiển sẵn có.
- Đọc SQLite chỉ đọc; UI ghi trạng thái mong muốn. Worker áp qua recovery ở ranh giới an toàn, chỉ thu lại câu bị đổi;
  không chờ người duyệt, không sửa văn bản truyện. Hai story gallery: `desktop/studio-work-role`, `desktop/studio-work-caller`.

### Lịch sử phân vai

- Tab Nhân vật có khối **Lịch sử**, dùng Fold chung trên web, Qt và Android. Nút **Hoàn tác** là nút chữ, không icon; dùng bo góc và chuyển động của điều khiển chung.
- Mỗi hàng ghi trước → sau và số câu. Undo ghi yêu cầu mới, hiện **Chờ áp dụng** cùng câu **Giọng đọc chưa đổi; chờ thu lại.** Khi worker đã xử lý, hiện **Đã hoàn tác** và số câu/bí danh xung đột nếu có. Không ghi đè quyết định mới để đạt đủ số câu.
- Không có before-state được chứng thực thì chỉ hướng dẫn tách thủ công. Lịch sử không phụ thuộc thông báo hoàn tác ngắn hạn; đóng/mở vẫn xem và yêu cầu được. Từ tab Nhân vật, mở Lịch sử rồi Hoàn tác là hai thao tác.
- Chuỗi ở `ui_strings/vi.json`; cặp `cast-history` của máy dò web/Android không có ngoại lệ, máy dò Qt giữ nhãn chuẩn của cả ba nền.

## 8. Kiểm trước khi gộp một thay đổi giao diện

Hồ sơ UI165: xem [review theo thao tác](UI_PARITY_TRIAGE.md). Các cặp gần chữ trong bảng parity là ứng viên; chỉ so nhãn khi đã xác định cùng control, hành động và trạng thái. Không dùng nhãn thông báo thay nhãn nút, hay lỗi tải thay lỗi dừng. Máy dò Qt có luật cứng cho tạo/xoá/chuyển hồ sơ nghe và mini Qt/Android; đối chứng đổi chữ, đổi icon hoặc mất control phải đỏ. Khác biệt web trình duyệt với cửa sổ mini hệ điều hành phải có lý do khả năng nền tảng, không viện dẫn shell Tauri đã bỏ.

Đổi khổ phải kiểm trên cùng instance đang giữ focus và chỗ cuộn, qua hai phía mốc 840/1200. Với văn bản xuống dòng lại, giữ đoạn đang thấy cùng offset trong khung; không so số pixel cuộn cũ như thể chiều cao các đoạn không đổi. Ảnh fixture và test offscreen không thay nghiệm thu bản đóng gói, máy thật hoặc Lead xem trực quan. R28 chỉ đóng sau khi tái hiện đúng cử chỉ từ video gốc VID_20261026064113.
### Âm thanh khi nghe (Android / Qt / web)

- Tấm chia ba nhóm phẳng: **Giọng đọc** (Âm lượng, Âm sắc, Cao độ), **Nhạc nền** (Bật, Mức nhạc nền, Chọn nhạc), **Nghe** (Mono, Cân bằng, Bỏ khoảng lặng, Riêng sách này). Nhóm cách nhau 16, tiêu đề 12/500 mực phụ, các hàng cách 8; không khung nhóm. Nhãn hàng 14 thường mực chính, giá trị 14 mực phụ ở bên phải. Âm sắc và Chọn nhạc cùng mũi tên chevron-right 16, góc tương tác radiusControl. Mọi thanh dùng ValuePicker dense, cùng thước giữa −/+ và mốc tiêu biểu. Mức nhạc nền hiển thị dB để giữ chính xác miền/bước âm thanh; các mục phụ của nhạc nằm trong Collapse/Reveal khi bật. Không đổi lệnh lưu hay thời điểm áp dụng âm thanh.

- Trình phát `…` → `Âm thanh` (2 cấp); Back khép lớp đang mở. Dùng sheet/popover sẵn có: trượt + đổi cỡ khi vào/ra, không fade thuần. Chữ một nguồn (`ui_strings/vi.json`).
- **Âm sắc** là một dòng (tên đang dùng ở bên phải) mở trang con **Âm sắc** trong cùng bảng. Đầu trang như mọi trang con của bảng: nút ← rồi tên (tấm trượt Android / web điện thoại: "← tên trang" THAY tên tấm, không xếp chồng dưới tên tấm - mọi trang con của tấm, web qua MenuShell + `listen/sheetPages.tsx`; hộp nổi máy tính không có đầu tấm nên trang tự vẽ ← + tên). Thứ tự: **vùng chỉnh ở trên** - tên đang dùng (+ **Lưu âm sắc** khi vừa chỉnh), đường cong trong khung bo góc có vạch 0 dB đứt nét, năm thanh dọc **80 Hz · 250 Hz · 1 kHz · 4 kHz · 12 kHz** (−12…+12 dB, bước 1; vạch 0 giữa rãnh, tô từ 0 tới núm; số trên, Hz dưới), dòng phụ "Chạm đúp để về 0 dB" cỡ nhỏ cách 8 - rồi **danh sách ở dưới**: Có sẵn (Tắt · Giọng rõ · Ấm · Sáng · Bớt xì · Tai nghe nhỏ · Loa ngoài), Của tôi, **+ Tạo âm sắc** ở cuối nhóm, rồi **Dùng riêng cho sách này**. Lý do: chọn một dòng là thấy ngay đường cong và thanh đổi mà không cuộn; danh sách dài thêm bao nhiêu cũng chỉ đẩy phần dưới. Mỗi dòng: dấu chọn tròn (đầy khi đang dùng), tên, đường cong nhỏ 48 × 24 xem trước, vạch chia hàng dưới (sau hàng nút nếu đang mở); dòng Của tôi thêm nút … mở ngay dưới **Đổi tên · Nhân bản · Xoá** (xoá có Hoàn tác 7 s), giữ rồi kéo cả dòng để xếp lại (bàn phím: Alt+↑/↓). Không dùng chữ "Equalizer", "Preset", "Âm lượng", "Tăng âm".
- Mọi số hai phía của Âm thanh / Âm sắc (dB, Cân bằng, Cao độ, ngưỡng dBFS) dùng dấu trừ thật "−" (U+2212, không gạch nối), "+" khi dương, 0 trơn, phẩy thập phân: một hàm `PlayerLabels.signed` (Android, Qt) / `signedNumber` (web).
- **Về mặc định** đưa MỌI thứ trên trang về gốc (giọng 100 %, Phẳng, cao độ 0, mono/cân bằng/bỏ khoảng lặng tắt, nhạc nền về mức mặc định) và nghe ngay; tốc độ thuộc tấm Tốc độ nên giữ. Trên Android nó còn gỡ giọng đang đứng chờ (tua tại chỗ / nạp lại).
- Kéo **Cao độ**: con số đổi theo tay, giọng chỉ nhận giá trị khi thả tay hay tay dừng 1,5 s - mỗi lần đổi cao độ máy phát phải xả hết tiếng đang xử lý, kéo liên tục không được gửi hàng chục lần đổi.
- Thanh kéo: núm nằm trọn trong ô của nó ở 0 và ở tối đa (rãnh chạy từ tâm núm đầu tới tâm núm cuối) - mép mờ hay bo góc của bảng không xén nửa núm (máy dò `RangeTrackTest`).
- Mặc định dùng chung trên thiết bị (kể cả tốc độ). **Riêng sách này** sao chép bộ đang dùng vào sách; tắt quay về bộ chung và bỏ bộ riêng. Giọng đọc chỉ là đường lời; nhạc nền có mức riêng. Tốc độ giữ cao độ đã chọn. Hàng công tắc không icon; icon Âm thanh vẫn sliders-horizontal.
- **Bỏ khoảng lặng** mặc định tắt. Peak cả hai kênh trước EQ/gain, ngưỡng −80…−45 dBFS (mặc định −60), chỉ rút quãng dài hơn 2…10 s (mặc định 3 s), giữ 1,5…3 s (mặc định 1,5 s, không quá ngưỡng thời lượng), giữ hai mép. Sàn 1,5 s bảo vệ nhịp câu/đoạn/ngăn cảnh TTS. Đồng hồ/đọc theo/phụ đề luôn dùng thời gian nguồn; tua và đổi nguồn xoá bộ đệm cũ. Web chỉ tua qua khoảng đã quét PCM nguồn đầy đủ, không đo mức ra loa để đoán phần chưa nghe; live clip không quét thì giữ nguyên nghỉ.
- Đây là tuỳ chọn phát lại, không sửa WAV/MP3, preset giọng TTS, hash chất lượng hay kết quả duyệt. Không gắn nhãn giảm nhiễu cho EQ: TTS sạch chưa có lý do thêm DSP giảm nhiễu.

### Thêm tuỳ chọn (trình phát `…`)

- Dòng tiến độ cả cuốn ở đầu, rồi các dòng, MỌI dòng có icon 20 dp cách chữ 16 dp, cao tối thiểu 48 dp: **Âm thanh** (sliders-horizontal) → **Giọng đọc** (mic-vocal) → **Cỡ chữ** (captions, khi có Đọc theo) → **Phát trên** (cast) → **Trang sách** (book-open: thu trình phát rồi tới trang của cuốn; đang ở trang ấy thì không mở chồng) → **Cửa sổ mini** (picture-in-picture-2) LUÔN ở cuối. Nhạc nền không còn dòng riêng (nằm trong Âm thanh). Hàng nút chính của trình phát giữ ba ô, không có nút cửa sổ mini.
- **Tự mở cửa sổ mini** mặc định TẮT (điện thoại và máy tính). Bật thì chỉ tự thu khi sách ĐANG PHÁT lúc rời app; nút Cửa sổ mini bấm tay thì mở được cả khi đang dừng.

### Bảng trượt: cử chỉ chung

- Kéo xuống từ BẤT KỲ chỗ nào trong bảng thì bảng theo tay (danh sách đang ở đầu cũng vậy); thả quá 25 % chiều cao hay vuốt nhanh quá 1.500 px/s thì đóng, không thì trượt về. Một ngưỡng chung (`SheetClose`) cho mọi bảng.
- Chạm chỗ trống trong bảng không đóng; chỉ chạm nền tối, Back hay kéo xuống mới đóng. Thanh kéo và hàng cuộn ngang giữ cử chỉ của chúng.

### Thẻ phát ở thanh thông báo (Android)

- Lùi 15 · Phát/Dừng · Tới 15 nổi bật; ngay sau là **Đóng** (X) rồi Chương trước, Chương sau - thẻ media Android 13+ và ColorOS chỉ vẽ năm ô, nút thứ sáu không hiện. Đóng: dừng, lưu chỗ nghe, cất sách, thẻ biến mất. Đang dừng thì vuốt bỏ được.
- Icon nhỏ của mọi thông báo là hình ABook đơn sắc vector (`drawable/ic_notification`, sinh từ `scripts/make_icons.py`). Startup/splash on every platform uses the icon background, independent of the UI theme: `brand.iconBackground` in `ui_design/tokens.json` is the nominal forest color #1f4c3c, matching Android `ic_launcher_background` and the top of the launcher/desktop icon gradient (bottom #0e2a21). The launcher artwork retains its gradient. The bare book-speaker glyph (no background disc) keeps cream paper/waves and terracotta covers in both light and dark modes; Android uses a 240 dp vector with a 160 dp safe circle. System splash, post-splash window, Qt first window, shell loading page and installed web app share this token. Fade the startup surface into the first content; reduced motion still uses a short fade. AppNightMode remembers the content theme only. Web manifest icons with purpose "any" use the cream glyph on a transparent background; "maskable" launcher icons keep the forest gradient.

### Danh sách kiểm giao diện

Một thay đổi giao diện chỉ được gộp khi: (1) `design_lint` ([DESIGN_LINT.md](DESIGN_LINT.md), việc 10 của soát thiết kế 10-11)
xanh trên ảnh của cả ba nền tảng; (2) tờ ghép cạnh nhau Android | Qt | web của mỗi màn bị đụng được đính vào yêu cầu duyệt,
kèm bản tối và 130 %; (3) người duyệt ghi rõ đã so từng cặp. Cho tới khi Lead bật chặn (sau khi `dev/design1` gộp),
`design_lint` chạy ở chế độ báo cáo: thay đổi không được thêm ảnh đỏ mới so với nhánh gốc; ngoại lệ chỉ có dạng một ảnh,
một luật, một lý do trong `scripts/design_lint_exceptions.json`.

1. Ảnh `gallery:shots` trước/sau các mục bị ảnh hưởng, cả sáng và tối, điện thoại và máy tính.
2. Đếm lại số chạm các luồng ở mục 2 bị ảnh hưởng - không dài thêm.
3. Mỗi màn: đúng một nút chính; không thẻ lồng thẻ; nhãn 1-4 chữ; không thứ gì hiện/ẩn cứng; Back đóng lớp trên cùng.
4. Test DOM cho chuyển động/Back như hiện có; bản phát hành đính kèm bộ ảnh mọi màn.
5. chạy gallery_inspect, không còn phát hiện thật ở các quy tắc 1-3.


### ValuePicker: numeric labels and compact rulers (10-11)

- Chip labels contain numbers only; show the unit once with the current value or row label. Sleep timers offer six phone shortcuts: 5, 15, 30, 45, 60, 90. Drop 10 because 5 and 15 already cover nearby quick choices; 10 remains reachable by dragging, stepping or typing.
- At 360 dp and normal font size every picker has one chip row. Measure the actual text and balance any necessary wrapping (4+3 or 3+3, never 6+1). Full picker rows distribute the chips across the whole ruler width.
- Dense pickers have two rows: label and editable value, then minus/ruler/plus. Small numeric labels sit directly under their detents, with 48 dp hit regions extending into padding. There is no extra chip row; the ruler adds only 12 dp over the old 44 dp slider.
- Wide positive domains (max/min >= 8) put internal typical anchors evenly between 10% and 90% of the ruler. If the minimum is itself typical, include its anchor at 0 and share the remaining space evenly. Use the same mapping for crowded narrow domains (linear typical gaps below 12% of the range), so compact labels also have room. Both directions interpolate the same anchors; every quantized value remains reachable. At 360 dp, adjacent wide-domain detents are at least 24 dp apart. Shared cases live in tests/fixtures/value_picker/cases.json.
- Visible decimals use one formatter per platform (UiNumber / formatDecimal), always with a comma and no redundant zero in pitch. Balance reads Giữa, Trái N %, or Phải N %. The source gate rejects local decimal formatters. Sleep chapter controls show Số chương and a number; the top status owns Hết N chương.

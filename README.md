# ABook

Ứng dụng sách nói tiếng Việt: **làm** sách nói có phân vai và cảm xúc từ các chương truyện `.txt`, EPUB hay đường dẫn
sách trên Hako ngay trên máy tính Windows của bạn, rồi **nghe** trên máy tính, điện thoại Android hay trình duyệt của bất kỳ thiết bị nào trong nhà. Mỗi cuốn
làm xong là một file `.abook` (bìa, văn bản đọc theo, âm thanh, nhân vật) - gửi sang máy khác là nghe được.

Làm sách chạy hoàn toàn trên máy của bạn, không cần tài khoản: văn bản truyện và âm thanh không bị gửi lên dịch vụ nào, trừ
hai trường hợp do chính bạn bật:

- Chọn một giọng trực tuyến cho "Nghe ngay": chữ của đoạn đang đọc được gửi tới dịch vụ giọng ấy - app hỏi trước.
- Bật dịch vụ ảnh nhân vật cho một dự án Studio (tắt sẵn; xem "Ảnh nhân vật" ở mục Làm một cuốn sách nói): sau bước phân
  tích, và mỗi lần bạn bấm sinh lại ảnh, với mỗi nhân vật có tên Studio gửi tới địa chỉ HTTPS do bạn đặt tối đa bốn câu tả ngoại hình trích nguyên từ truyện,
  kèm giới tính, độ tuổi máy đoán và một câu tả kiểu vẽ cố định, để nhận về một ảnh. Không gửi chương, lời thoại hay âm thanh. Không bật thì nhân vật
  dùng hoạ tiết vẽ sẵn trên máy và không có gì rời máy.

## Tính năng chính

- **Khởi động dịu mắt**: nền xanh rừng đồng nhất với biểu tượng trên máy tính, Android và web; nội dung hiện dần khi sẵn sàng. Nhật ký chẩn đoán tự giới hạn dung lượng để tránh đầy ổ khi chạy lâu.

- **Giữ bản đã lưu**: trên Android, Lưu thay đổi xuất một file sách mới qua hộp chọn của hệ thống, giữ nguyên các file trước đó. Khi nhập một bản thu khác của cuốn đã có, app hỏi Giữ nguyên hoặc Thay bằng file này.

- **Máy tính dễ thao tác hơn**: đổi màn, đóng hộp và chuyển trình phát thu nhỏ giữ nội dung trong lúc chuyển động; chọn ảnh hoặc gửi chương không giữ giao diện chờ đọc hết file. Các nút, ô khoá giọng và vòng focus rõ hơn ở cửa sổ hẹp.

- **Nghe**: thư viện xếp theo bộ truyện, văn bản chạy theo lời đọc, chế độ đọc sách, ảnh bìa (tìm bìa trên mạng khi bạn
  bấm), hẹn giờ ngủ, lịch sử nghe, xuất MP3 có tag. Một cuốn có thể có nhiều hồ sơ nghe: mỗi người trong
  nhà một chỗ nghe riêng, hay nghe lại từ đầu mà vẫn giữ lần trước.
- **Âm thanh theo ý bạn**: equalizer năm dải với lựa chọn sẵn, tăng trầm, âm lượng app và tăng âm đến 12 dB có bảo vệ đỉnh;
  chỉnh cao độ riêng với tốc độ đọc, Mono, cân bằng trái/phải và bỏ khoảng lặng trên máy tính, điện thoại và web. Có thể lưu
  riêng cho từng sách. Chỉ đổi lúc nghe, không sửa file sách. Hẹn giờ ngủ theo số phút, hết chương hoặc lịch đêm bạn bật;
  hẹn lại có âm xác nhận theo tuỳ chọn.
- **Nghe ngay mọi cuốn sách**: bấm **"Thêm sách"** trong Thư viện (máy tính và điện thoại), chọn file EPUB, Word, PDF có chữ
  hay thư mục `.txt`, rồi bấm phát - máy đọc to từng đoạn, chữ đang đọc sáng lên như "Đọc to" của Edge, bấm vào chữ nào là đọc từ chữ ấy, tắt
  màn hình điện thoại vẫn đọc tiếp. Giọng mặc định là Hoài My của Microsoft Edge (cần mạng; app hỏi trước khi gửi chữ của đoạn
  đang đọc tới Microsoft), hay giọng của máy, giọng dùng khoá của bạn (Azure, Google, FPT.AI, Viettel), hoặc **Giọng VieNeu** và
  **Giọng Supertonic** (mười giọng nam nữ, đọc kịp trực tiếp) tải về chạy ngay trên máy, không cần mạng - cả máy tính lẫn điện
  thoại ("Làm trước" khi đang sạc cho điện thoại tầm trung). Hết sách thì app mời nghe tiếp cuốn khác; nhạc nền có thể
  là nhạc của chính bạn, thêm ngay từ menu nhạc ("Thêm nhạc của bạn"). Tên Nhật / Hàn đọc theo cách người Việt quen ("Haruto-kun" thành "Ha-ru-tô-cun"),
  viết tắt đọc bằng tên chữ cái ("HP" thành "hát pê"), tiếng kêu kéo dài thành tiếng ngân ("Aaaa" thành "a… a") - chỉ đổi
  cách đọc, không bao giờ tự sửa chữ của truyện.
- **Sách nhiều quyển**: một bộ truyện là một cuốn sách gồm nhiều quyển, mỗi quyển một bìa (như các tập trên Hako); trang
  sách liệt kê quyển kèm bìa và tiến độ, nghe hết quyển này tự sang quyển sau. Studio nhận thẳng đường dẫn sách trên Hako
  (mỗi tập một quyển, kèm bìa tập), EPUB hay TXT có mục "Tập/Quyển", hoặc nhiều thư mục chương; xuất MP3/M4B cả sách hay
  từng quyển.
- **Ảnh chân dung**: mỗi giọng có sẵn một ảnh minh hoạ ở danh sách giọng của Studio; mỗi nhân vật một hoạ tiết kèm chữ cái
  đầu, màu riêng, hoặc ảnh bạn chọn - hay ảnh sinh từ câu tả ngoại hình trong truyện nếu bạn tự bật dịch vụ ảnh.
- **Làm sách nói (Studio)**: đọc cả truyện để nhận ra lời thoại, ai đang nói và cảm xúc từng câu; mỗi nhân vật một giọng
  riêng giữ nguyên suốt cuốn, các giọng đứng cạnh nhau đều tốc độ và độ to (mỗi giọng một bộ hằng số đo sẵn, cảm xúc từng
  câu vẫn giữ); thu từng câu rồi tự nghe lại bằng nhận dạng giọng nói và thu lại câu lệch. Truyện kể ngôi
  thứ nhất: Studio hỏi "Tôi" là ai. Tạm dừng bất cứ lúc nào - kể cả giữa lúc phân tích - rồi làm tiếp đúng chỗ; máy tính
  xách tay rút sạc thì Studio tự tạm dừng và điện thoại báo "Máy tính dùng pin".
- **Bạn là người duyệt cuối**: hộp **"Việc cần duyệt"** chỉ ra những chỗ máy không chắc (ai nói câu này, hai tên là một
  người, nam hay nữ, cách đọc một tên...), xếp theo lợi trên mỗi lần bấm. Tab **Kịch bản** (nằm trong "Thêm") cho sửa người nói, loại câu,
  cảm xúc và chữ đem đọc của từng câu; tab Nhân vật cho đổi giọng và sửa cách đọc mọi tên riêng (mục "Cách đọc tên");
  tab **Cần nghe lại** cho nghe những câu máy tự kiểm
  không chắc và bấm "Cần thu lại" để thu một bản mới. Máy vẫn tự quyết và chạy tiếp - không bắt ai chờ.
- **Nhạc nền theo không khí từng đoạn**: mặc định bật, máy tự chọn bài (nhạc CC0 / CC BY, ghi công từng bài) và giữ nhạc
  luôn nằm dưới giọng đọc; tab **Nhạc nền** cho đổi bài, ghim, im lặng một đoạn hay tắt hẳn. Nhạc đi theo file sách
  `.abook`, nghe trên máy tính lẫn điện thoại.
  Thư viện nhạc nền cho duyệt, tìm, nghe thử và lưu cả danh mục ngay trong app (web, Android, máy tính).
- **Mọi máy trong nhà làm việc cùng nhau**: điện thoại nghe thẳng thư viện máy tính không cần tải (hoặc tải về nghe khi
  không có mạng); chỗ đang nghe đi hai chiều; thấy và điều khiển máy khác đang phát, **"Nghe ở đây"** chuyển
  sang máy mình đúng chương, đúng giây. Nối qua Wi-Fi, hoặc Bluetooth khi không chung Wi-Fi - điện thoại tự chọn đường.
  Máy tính nghe được thư viện của máy tính khác; điện thoại nghe được thư viện của điện thoại khác.
- **Nghe trong trình duyệt** của iPhone, iPad, TV hay máy bất kỳ: mở `https://<tên hoặc địa chỉ máy tính>:47630` (trình
  duyệt báo "không an toàn" một lần vì chứng chỉ do chính máy tính cấp - chọn tiếp tục). Ở ngoài nhà thì cho thiết bị và
  máy tính vào cùng một mạng riêng ảo (VPN) rồi dùng địa chỉ của máy tính trong mạng ấy - Cài đặt → Thiết bị ghi rõ địa
  chỉ nào dùng trong nhà, địa chỉ nào dùng khi ở ngoài.

Thay đổi của từng bản phát hành: [`_internal/docs/CHANGELOG.md`](_internal/docs/CHANGELOG.md).

## Yêu cầu máy

| để | cần |
|---|---|
| nghe trên máy tính | Windows 10 hoặc 11, 64-bit |
| làm sách (Studio) | thêm card đồ hoạ **NVIDIA** (đã thử trên RTX 5060 8 GB), ổ đĩa trống từ 30 GB, mạng để tải Studio lần đầu |
| nghe trên điện thoại | Android 7.0 trở lên |
| nghe trong trình duyệt | trình duyệt bất kỳ, cùng mạng với máy tính - hoặc cùng một mạng riêng ảo (VPN) khi ở ngoài nhà |

Không có card NVIDIA vẫn cài và nghe được bình thường; chỉ phần làm sách cần nó.

## Cài đặt

### Máy tính (Windows)

1. Tải `ABook_<phiên bản>_x64-setup.exe` ở trang [Releases](https://github.com/ntanhpro1221/ABook/releases/latest)
   và chạy. Bộ cài khoảng 30 MB, không cần quyền quản trị, không cài Python hay gì khác vào máy.
2. Mở **ABook** từ Start Menu. Bấm đúp một file `.abook` là mở cuốn sách đó; bấm đúp một file `.abookproj` (cả dự án
   Studio, tạo ở menu "…" của trang dự án > Xuất > "Cả dự án (.abookproj)") là có lại dự án ấy trong Studio.
3. Muốn làm sách nói: mở **Studio** ở thanh bên rồi bấm **"Cài Studio"** ở thẻ đầu trang. Studio tải một lần khoảng
   15-20 GB (Python, thư viện, Ollama và các model) vào một thư mục riêng, không đụng tới thứ đã cài trên máy (máy đã có
   Ollama thì Ollama ấy giữ nguyên).
   Mất mạng hay tắt máy giữa chừng thì bấm "Cài tiếp".

**Cập nhật**: app tự tìm bản mới mỗi lần mở; có bản mới thì thanh bên hiện "Có ABook <phiên bản>" - bấm vào đó rồi bấm
"Cập nhật ABook" trong **Cài đặt → Nâng cao → Cập nhật**, app tự mở lại (gói có chữ ký, sai chữ ký thì không cài). Bản mới
cần phần Studio khác thì thẻ "Cập nhật Studio" hiện ra ở trang Studio và chỉ tải lại đúng phần ấy.

**Gỡ**: gỡ ABook trong Cài đặt Windows gỡ luôn Studio. Sách đã làm, chỗ đang nghe và tuỳ chọn được giữ lại
(`%LOCALAPPDATA%\ABook`) trừ khi bạn tích ô xoá dữ liệu trong bộ gỡ.

### Điện thoại (Android)

1. Tải file `.apk` ở cùng trang Releases và cài (Android sẽ hỏi cho phép cài ứng dụng từ nguồn này).
2. Ghép với máy tính - một lần là đủ:
   - Trên máy tính: **Cài đặt → Thiết bị** → bật **"Kết nối Wi-Fi"** → mở mục **"Ghép thiết bị"** và bấm **"Ghép thiết bị
     mới"** để hiện mã 6 số.
   - Trên điện thoại: **Cài đặt → Thiết bị → Nối máy tính** → cách nối **"Tự tìm"** → chọn máy tính trong "Máy tính tìm
     thấy" → gõ mã 6 số → **"Kết nối"**.
3. Không chung Wi-Fi (ra khỏi nhà, máy tính cắm dây mạng...): ghép hai máy trong Cài đặt Bluetooth của Android, bật
   Bluetooth trên máy tính, rồi trên điện thoại vào **Cài đặt → Thiết bị → Nối máy tính**, chọn cách nối **"Bluetooth"**
   (bấm "Cho phép" khi app xin quyền "Thiết bị ở gần"), chọn máy trong "Máy tính đã ghép Bluetooth" và gõ mã 6 số như ở
   bước 2. Điện thoại đã ghép qua Wi-Fi mà máy tính có Bluetooth thì tự chuyển sang Bluetooth khi rời Wi-Fi, không phải
   ghép lại. Ở xa hơn tầm Bluetooth thì dùng một mạng riêng ảo (VPN) bất kỳ cho cả hai máy - Tailscale, ZeroTier, NetBird,
   WireGuard... đều được; app không cần cài đặt gì riêng.

Sau khi ghép, sách trên máy tính (tự làm hay thêm từ file) hiện ngay trong Thư viện điện thoại (dòng "Trên <tên máy tính>") để nghe thẳng hoặc "Tải về máy".

**Cập nhật**: từ bản 0.4.11 app điện thoại tự hỏi trang Releases mỗi ngày một lần; có bản mới thì nhắc một lần và
**Cài đặt → Nâng cao → Cập nhật** có nút **"Tải"** mở file APK mới - mở file để cài đè, sách và chỗ đang nghe giữ nguyên.

**Trên xe**: ABook có trong Android Auto - chọn cuốn, chọn chương ngay trên màn hình xe. App cài từ file APK thì trong
Android Auto bật chế độ nhà phát triển (chạm nhiều lần vào số phiên bản) rồi bật "Nguồn không xác định".

### Thiết bị khác

- **Trình duyệt** (iPhone, iPad, TV, máy tính không cài ABook): mở `https://<máy tính>:47630` rồi gõ mã 6 số như trên.
  Thiết bị chỉ nghe được sách, không thấy Studio hay thư mục trên máy tính - trừ khi bạn bật **"Điều khiển từ xa"**
  (Cài đặt → Thiết bị → "Quyền điều khiển") và cho riêng thiết bị ấy quyền **"Điều khiển sản xuất"** ở mục "Máy đã ghép".
- **Máy tính khác có ABook**: Cài đặt → Thiết bị → **"Máy tính khác"** → mở **"Ghép máy"** → "Tự tìm" → chọn máy → gõ
  "Mã 6 số" đang hiện trên máy kia → **"Kết nối"**.
- **Điện thoại khác**: trên máy có sách, Cài đặt → Thiết bị → **Chia sẻ thư viện** → bật **"Kết nối Wi-Fi"** (app báo sẽ
  giữ một thông báo nhỏ: bấm "Tiếp tục") → **"Ghép thiết bị mới"**; trên máy kia, Cài đặt → Thiết bị → **Nối máy tính**
  → "Thêm thiết bị" (khi máy đã nối với máy nào đó) → chọn máy → gõ mã → **"Ghép thiết bị"** (chưa nối máy nào thì nút là "Kết nối").

## Làm một cuốn sách nói

1. Studio → **Dự án mới**, chọn các chương `.txt` của truyện (hoặc cả thư mục), một file EPUB, hay dán đường dẫn sách trên
   Hako vào ô đường dẫn. Trong một thư mục, chương xếp theo tên file; chọn nhiều thư mục ("Tập 1", "Tập 2"...) thì mỗi thư
   mục thành một quyển theo đúng thứ tự bạn chọn. EPUB/TXT có mục "Tập/Quyển" và sách Hako cũng chia quyển sẵn.
2. Chọn giọng kể chuyện và mức chất lượng; truyện kể ngôi thứ nhất thì trả lời "Tôi" là ai? (Studio gợi ý cả những
   chương đổi người kể).
3. Bấm "Bắt đầu" (tắt "Bắt đầu tạo ngay" thì nút là "Tạo sách", rồi bạn bấm "Bắt đầu" ở trang dự án). Studio đọc cả
   truyện trước để phân vai thống nhất cho cả cuốn, rồi thu từng chương. Sách hiện trong Thư viện ngay khi chương đầu
   tiên thu xong - không cần chờ cả cuốn.
4. Trong lúc chạy, mở tab **"Việc cần duyệt"** của dự án khi rảnh: mỗi thẻ nói rõ máy đang nghi điều gì, sửa bằng một
   cú bấm; câu đã thu bị ảnh hưởng tự thu lại. Sách đã xong vẫn sửa được: trang dự án hiện nút **"Áp dụng N thay
   đổi"**, bấm là chỉ thu lại những câu bị ảnh hưởng.

Có thể đóng app hay tắt máy bất kỳ lúc nào; mở lại là làm tiếp từ chỗ dừng. Riêng giai đoạn **phân tích** (trước khi
chương đầu tiên được thu) nên để chạy liền một mạch: dừng giữa chừng rồi chạy tiếp có thể cho ra cách phân vai khác. Muốn
nghỉ giữa chừng thì bấm **"Tạm dừng"** thay vì "Dừng" (nằm trong menu "…" của trang dự án): sách đứng yên và làm tiếp
đúng chỗ, an toàn cả lúc phân tích (bộ nhớ card đồ hoạ vẫn được giữ).
Máy tính xách tay rút sạc thì Studio tự tạm dừng (chạy pin làm sách rất chậm mà hao pin) và tự làm tiếp khi cắm lại; tắt
ở Cài đặt → Studio → "Tạm dừng dùng pin".

**Ảnh nhân vật** (tuỳ chọn, tắt sẵn): Studio không kèm dịch vụ sinh ảnh nào. Muốn sinh ảnh nhân vật từ câu tả trong truyện,
đặt file `avatar_service.json` vào thư mục dự án với `{"enabled": true, "url": "https://<dịch vụ của bạn>"}` (thêm
`"tokenEnv": "<tên biến môi trường>"` nếu dịch vụ cần khoá: khoá đọc từ biến ấy, không lưu trong dự án hay file sách).
Dịch vụ nhận `{"prompt", "seed"}` và trả `{"image": <ảnh base64>}`; những gì được gửi đi ghi ở đầu README. Ảnh bạn tự chọn
cho từng nhân vật trong Studio không cần dịch vụ này.

**Truyện dài, làm nhiều đợt**: khi thư mục truyện có chương mới (truyện còn ra tiếp, hay lần đầu chỉ làm vài chục chương),
menu "…" của trang dự án có mục **"Làm tiếp cuốn này"** (và "Thêm N chương" khi app thấy chương mới). Phần mới
("Tên · Phần 2") giữ nguyên giọng của mọi nhân vật đã gặp, cách đọc tên và những gì đã sửa ở "Việc cần duyệt"; trong Thư viện các phần đứng chung một bộ và nghe hết phần này thì được
mời nghe tiếp phần sau.

## Trạng thái

ABook đang ở giai đoạn alpha: dùng hằng ngày được, nhưng còn thay đổi nhiều giữa các bản. Model phân tích của Studio
(`abook-analyzer`, tự huấn luyện trên nền Qwen3) đoán đúng người nói khoảng 70% số câu thoại ở truyện mạng và
light novel khó - đó là lý do có "Việc cần duyệt" và tab Kịch bản.

## Dành cho người phát triển

Mã nguồn, test và tài liệu kỹ thuật nằm trong `_internal/`:

- [`_internal/docs/PIPELINE_OVERVIEW.md`](_internal/docs/PIPELINE_OVERVIEW.md) - dây chuyền làm sách: phân tích, phân vai,
  thu âm, kiểm tra bằng nhận dạng giọng nói, an toàn và phục hồi.
- [`_internal/docs/PACKAGING.md`](_internal/docs/PACKAGING.md) - app Windows, Studio, tự cập nhật; bản Qt: [`QT_INSTALLER.md`](_internal/docs/QT_INSTALLER.md).
- [`_internal/docs/RELEASING.md`](_internal/docs/RELEASING.md) - quy trình phát hành.
- [`_internal/docs/LLM_EVAL.md`](_internal/docs/LLM_EVAL.md) - đo và huấn luyện model phân tích.
- `AGENTS.md` - quy tắc làm việc trên mã nguồn (file bị khoá, không dừng giữa pha phân tích).

Dây chuyền cũng chạy không cần giao diện, từ thư mục `_internal` có môi trường Studio:

```powershell
.\runtime\.venv\Scripts\python.exe -m abook.cli create `
  --source-dir "D:\Books\Truyen" --range 000..099 `
  --output-root "D:\Audiobooks" --title "Tên sách" `
  --profile high_quality --start --json

.\runtime\.venv\Scripts\python.exe -m abook.cli status "<project-root>" --json
.\runtime\.venv\Scripts\python.exe -m abook.cli stop "<project-root>" --timeout 60 --json
.\runtime\.venv\Scripts\python.exe -m abook.cli run "<project-root>" --json
```

Thêm `--dry-run` vào `create` để xem trước số file, file đầu/cuối và đường dẫn project mà không ghi gì. `status`, `report`,
`log` và `create --dry-run` chỉ đọc.

## Giấy phép

ABook phát hành theo giấy phép MIT - xem [`_internal/LICENSE`](_internal/LICENSE). Thành phần bên thứ ba (thư viện,
font, model) giữ giấy phép riêng, liệt kê ở [`_internal/docs/THIRD_PARTY.md`](_internal/docs/THIRD_PARTY.md).

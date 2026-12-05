# Nhật ký thay đổi

Những gì NGƯỜI DÙNG thấy thay đổi ở mỗi bản phát hành (máy tính và điện thoại cùng một số phiên bản). Lý do kỹ thuật và
bằng chứng đo đạc của từng thay đổi dây chuyền nằm ở `VERSIONS.md`; quy trình phát hành ở `RELEASING.md`.

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/); số phiên bản theo `major.minor.patch`.

## [Chưa phát hành]

## [0.4.181] - 2026-12-05

### Cải thiện

- Gỡ giọng đọc trên máy thử lại khi file đang được đọc; nếu chưa gỡ được thì báo lỗi và giữ dấu của model để bạn thử lại.
- Hộp Sửa sách trên máy tính chỉ chuẩn bị bộ chọn ảnh khi bạn bấm chọn; Studio giữ đúng chương và câu đã nhớ khi mở lại.
- Điều khiển riêng từng máy phát trong Thiết bị, kể cả khi đang dừng: chuyển nơi phát, tìm lại, đổi chương, hẹn giờ ngủ và chỉnh âm lượng khi loa hỗ trợ. Chuyển phát giữ đúng hồ sơ nghe; điện thoại nhận lệnh thành công rồi mới đóng phiên trên máy này.
- Khi nhập một bản thu khác của sách đã có, chọn rõ Giữ nguyên hoặc Thay bằng file này. Xuất MP3 phần thay đổi kiểm lại cả nội dung file đích trước khi bỏ qua chương đã xuất.
- Studio trên Android có mẫu thiết lập tạo sách. Áp mẫu vẫn chọn đúng model mặc định sau khi đã dùng model khác.
- Sách chữ trên máy tính Qt cho bấm chuột phải hoặc giữ một từ để sửa cách đọc riêng của sách; chữ và audio của sách được giữ nguyên. Chương đang nghe mở ra sau một lần bấm, kể cả phần đang gấp.
- Nút và tên chương trên màn Đang nghe giữ khoảng cách ở cỡ chữ lớn; huỷ thao tác Back trên Android trả trình phát về trạng thái mở đầy đủ.
- Máy tính Qt giữ hình và nội dung khi đổi màn, đóng hộp hoặc chuyển trình phát thu nhỏ; hàng thư viện và dự án giữ chỗ khi cập nhật. Chọn ảnh và gửi chương xử lý đọc file ở nền.
- Củng cố việc mở hộp thoại và thoát từ khay trên máy tính, kể cả khi nội dung màn hình còn đang nạp.
- Hàng tab dự án và lựa chọn trong Cài đặt luôn hiện rõ mục đang chọn, kể cả khi màn hình đang nạp.
- Sửa ô khoá giọng, viền ô nhập, vòng focus, vùng bấm nhỏ và thanh nghe thử tên dài trên máy tính; ô chọn giọng/đầu ra không có điểm neo vẫn mở và dùng được.

### Lưu ý khi nâng cấp

- Trên Android, Lưu thay đổi tạo một file sách mới mỗi lần; chọn tên và nơi lưu trong hộp của hệ thống. File đã lưu trước đó được giữ nguyên.
- Bản này đổi logic chất lượng của Studio. Sách đang làm dở cần tiếp tục bằng đúng phiên bản đã bắt đầu; dùng bản mới cho dự án mới. Model phân tích mặc định vẫn là v5; các thử nghiệm model và nhạc offline chưa được bật.

## [0.4.180] - 2026-12-02

### Sửa lỗi

- Nhật ký chẩn đoán tự giới hạn dung lượng và giữ một bản cũ, tránh đầy ổ khi Studio hoặc tiến trình hỗ trợ chạy lâu. Nhật ký tiến độ làm sách vẫn được giữ riêng.
- Màn hình khởi động trên máy tính, điện thoại và web dùng cùng nền xanh rừng của biểu tượng; nội dung hiện dần khi sẵn sàng, kể cả chế độ tối.
- Củng cố việc nạp kịch bản và lưu trạng thái trên Android khi nhiều thao tác diễn ra gần nhau; thêm kiểm tra chặn lỗi chập chờn về nhạc nền, hẹn giờ ngủ và chọn giọng.

- Giảm công tính cho phép đo chẩn đoán tín hiệu khi kiểm bản thu dài; giữ nguyên cửa sổ đo và các ngưỡng kiểm âm thanh.

### Kiểm chứng

- Kiểm tra dữ liệu kiểm thử riêng ngay trước khi chạy bộ phát hành, báo rõ đường dữ liệu thiếu để tránh mất thời gian dựng rồi mới phát hiện.


## [0.4.179] - 2026-11-28

### Studio

- Làm sách nhanh hơn: phân tích tốn ít hơn khoảng 55% thời gian trong phép đo cut3; giữ bộ đọc TTS trong bộ nhớ giữa các lần sửa và ghép chương song song với việc đọc chương tiếp theo.
- Duyệt lại bằng Director trở thành tuỳ chọn, mặc định tắt; các bước kiểm tra đầu ra vẫn giữ nguyên.
- Khi RAM trống giảm, ứng dụng giảm số tiến trình đọc và tạm chờ để tránh hết bộ nhớ.

### Phụ thuộc

- Cập nhật các thư viện; giữ bộ mã hoá FFmpeg 7.1 đã kiểm tra.

## [0.4.178] - 2026-11-27

### Studio

- Cài Studio mới không còn dừng ở bước cài thư viện.
- Làm sách nhanh hơn khi có đoạn không sửa được: Studio không thử lại một đoạn đã hết cách đọc khác, và không ghép lại chương mà âm thanh không đổi.

### Giọng đọc

- Giọng VieNeu không còn treo hay đứng im ở đoạn rất dài mà không có dấu cách, hoặc lặp một chữ hàng nghìn lần (như "ồồồồ..."): đoạn ấy được đọc gọn lại, chữ trong sách giữ nguyên. Áp cho cả làm sách lẫn nghe ngay trên máy tính và điện thoại.

### Nhạc nền

- Danh mục nhạc nền không lời cho sách nghe riêng có thêm bài, gồm bản phối Evangelion, nhạc piano NieR, Macross Frontier, Gintama, Dragon Quest và nhạc phim Ghibli "When Marnie Was There".

## [0.4.177] - 2026-11-26

### Nhạc nền

- Danh mục tra cứu nhạc nền anime, visual novel và game (không lời) cho sách nghe riêng có thêm nhiều bài, gồm "Forever Rachel" và nhạc NieR, mỗi bài vẫn ghi số bảng xếp hạng bên ngoài có nhắc tới nó.

### Giao diện

- Nút và thao tác phải chờ máy làm xong (lưu, gửi, tải, thử lại, thả tim, đánh dấu đã nghe xong, tăng tốc giọng...) giờ hiện vòng chờ ngay trên chính nút đó, giống nhau trên web, máy tính và điện thoại, thay vì đứng im như chưa nhận lần bấm.
- Chỗ bấm được trông bấm được: hàng nhạc trên máy tính có mũi tên mở như web và điện thoại; tab chuyển chế độ ở màn Đang nghe trên điện thoại có vùng chạm cao bằng cả thanh.

## [0.4.176] - 2026-11-24

### Thư viện

- Thả tim cho cuốn bạn thích: chạm hình tim ở trang sách hay màn Đang nghe (điện thoại, máy tính, web); sách đã thả tim có dấu tim nhỏ dưới bìa và nằm trong bộ lọc "Yêu thích" của Thư viện. Tim đi theo hồ sơ nghe nên đồng bộ giữa các máy đã ghép như chỗ nghe.

### Nhạc nền

- Tab "Nhạc" của trang sách liệt kê mọi bài cuốn sách dùng, theo thứ tự nghe - kể cả nhạc riêng người làm sách đóng gói kèm sách (trước đây những cuốn chỉ có nhạc như vậy ghi "Chưa có nhạc" dù vẫn đang phát nhạc). Bài đi kèm sách ghi "Đi kèm sách", không lưu riêng được; chạm để xem tên, người sáng tác và cảm xúc của đoạn nhạc.
- Danh mục tra cứu nhạc nền anime, visual novel và game (không lời) cho sách nghe riêng có thêm nhiều bài (gồm Elfen Lied), mỗi bài ghi số bảng xếp hạng bên ngoài có nhắc tới nó.

### Đọc

- Chữ nói lắp đọc lặp lại âm tiết đầu của từ: "Kh-khoan" đọc "khoan… khoan", "H-Hinohara" đọc "hi… Hi-no-ha-ra" (trước đây đọc "kho… khoan" hoặc nhận nhầm thành tên riêng); từ ghép thật như "X-quang", "e-mail" và tiếng cười "Ha-ha" vẫn đọc như cũ. Trên máy tính và điện thoại.
- Giọng VieNeu: tên phương Tây (như Elizabeth, William) để nguyên chữ cho giọng đọc tự nói, không phiên âm từng âm tiết nữa; tên Nhật, Hàn vẫn phiên âm như trước.

### Sửa lỗi

- Máy tính: menu ở khay hệ thống làm việc trở lại - "Thoát ABook" tắt hẳn app (cả máy chủ nền) dù cửa sổ đang hiện, đang ẩn ở khay, thu nhỏ, ở cửa sổ mini hay đang mở hộp thoại; "Mở ABook", bấm icon khay, Phát/Tạm dừng, Lùi/Tới, Chương trước/sau và Cửa sổ mini từ khay cũng chạy (trước đây mọi mục của menu khay không làm gì).

## [0.4.175] - 2026-11-23

### Giao diện

- Điện thoại: thẻ "Về chỗ vừa nghe" có chữ nằm giữa thẻ, nền đục không lộ chữ truyện bên dưới, và không bao giờ đè lên bìa - ở màn Nghe bìa nhường chỗ cho thẻ giữa bìa và tên chương; cửa sổ thấp thì thẻ nằm cuối cột, không che tên, thanh tua hay nút phát. Viên "Tới câu đang nghe" ở màn Đọc theo cũng đục và chữ giữa. Các lớp nổi khác (lời báo trên bìa, đầu Kịch bản, hộp thả file) trên web và máy tính cũng nền đục.

### Đọc

- Kính ngữ Nhật đọc theo cách người Việt quen nói: -kun "cun", -san "san", -sama "sa-ma", -senpai "xen-pai", -sensei "xen-xây" (ví dụ "Haruto-kun" đọc "Ha-ru-tô-cun", "Tanaka-senpai" đọc "Ta-na-ca-xen-pai"), trên máy tính và điện thoại.

## [0.4.174] - 2026-11-22

### Mới

- Điện thoại: nhập file sách chạy ngầm - rời app hay đóng màn Thêm sách giữa lúc chép/kiểm vẫn nhập tới xong, tiến độ và kết quả ở thông báo (bấm mở sách, lỗi thì Thử lại); người phát triển nhập qua adb mà app không nhảy lên màn hình.
- Máy tính và web: thêm sách là việc nền của máy chủ - đóng hộp Thêm sách giữa chừng vẫn thêm tới xong, thanh bên hiện "Đang thêm sách" và thư viện tự làm mới khi xong; app đóng giữa lượt thì mở lại thấy lượt dở kèm Thử lại, không bao giờ có nửa cuốn trong thư viện.
- Tab Nhân vật: vai chính và vai phụ chia đúng theo số câu, người nói nhiều qua nhiều chương luôn là vai chính, giới tính điền đủ; "Người kể chuyện" thành danh sách, mỗi giọng một hàng ghi rõ chương nó đọc, trên điện thoại, web và máy tính.
- Tab Nhân vật: ô giới không còn trống - nhóm người ghi "Nhóm", trẻ em chưa rõ giới ghi "Trẻ em", còn lại "Chưa rõ"; không bao giờ đoán giới. Vai phụ không tên ("NPC bà cụ") và nhân vật cùng tên ("Bà cụ") là hai người, tên hiện ra không còn chữ "NPC".
- Studio trên điện thoại: tab Nhân vật ghi "Người kể chuyện · N giọng" như máy tính, mỗi giọng kể một hàng có chương nó đọc, số câu dẫn truyện, thời lượng và nút nghe thử; mỗi người có ô giới ("Nhóm", "Trẻ em", "Chưa rõ" khi chưa biết).
- Tên chương nhận theo mẫu lặp lại trong cả cuốn ("Lần gặp thứ N - …"), kể cả tiêu đề dài; một cuốn không bao giờ lẫn tên thật với "Chương N", và đoạn văn thường không bị nhận nhầm thành tên chương.
- Thông tin sách: tác giả, thể loại và đoạn giới thiệu đi cùng sách - lấy sẵn từ file khi nhập nếu có, sửa trong Sửa sách bằng một biểu mẫu với một nút "Lưu thông tin"; trang sách hiện đoạn giới thiệu thu gọn. Có ở điện thoại, web và máy tính.
- Điện thoại: sách đã đóng gói có nhạc theo cảm xúc từng cảnh cũng mở được mục "Vì sao bài này" như máy tính và web.
- Hẹn giờ ngủ mở ra đúng lựa chọn bạn đặt lần trước, trên điện thoại, web và máy tính.

### Giao diện

- Đang nghe (điện thoại, web, máy tính): tên chương dài xuống dòng trọn vẹn trong ô cao ít nhất hai dòng, không chạy chữ hay cắt bằng "…"; tên dài một hay hai dòng thì bìa, thanh tua và nút phát vẫn đứng yên.
- Tên sách, tên tác giả và chữ bạn tự đặt không bao giờ bị cắt bằng "…" trên điện thoại, web và máy tính: chữ thu nhỏ vừa chỗ hoặc xuống dòng. Bìa nhỏ bo góc 12 như thiết kế; biểu tượng của nút chính đứng ngang dòng chữ đầu khi nhãn xuống dòng.
- Điện thoại, web và máy tính: tên giọng (và tên nhân vật khi gộp người) quá dài không còn bị cắt bằng "…" - chữ thu nhỏ vừa một dòng, dài quá nữa thì xuống dòng để luôn đọc trọn tên.
- Dòng giọng đọc giữ tên trên một dòng, đánh dấu bằng biểu tượng chọn và chừa khoảng cách rõ với nút Nghe thử trên điện thoại, web và máy tính; nút quay lại chỗ vừa nghe không che tên chương.
- Giọng đọc của thiết bị ghi tên bộ đọc và ngoại tuyến hay cần mạng, thay số tiếng Việt khó phân biệt; ưu tiên giọng ngoại tuyến có chất lượng cao và giữ nút nghe thử.
- Điện thoại: bỏ dải trống cố định dưới đáy màn Thêm sách, Xem trước, Sửa sách, Xuất, bảng trượt và Đang nghe - nút cuối đứng ngay trên vạch cử chỉ (khoảng thở gộp với khoảng tránh vạch, không cộng thêm); khi nhập sách, thanh tiến độ chạy theo đúng bước mà dòng chữ đang nói ("Đang chép · 1,3 GB / 1,4 GB" là thanh gần đầy).
- Máy tính: hàng quyển trong trang sách giống web và điện thoại (bìa chữ cái, tên quyển, thanh đã nghe).
- Máy tính: tên có chữ Trung, Nhật, Hàn hiện đúng chữ thay vì ô vuông.
- Màn khởi động theo giao diện sáng hay tối bạn chọn trong app (không chỉ theo máy), biểu tượng sách-loa đứng riêng trên nền app.
- Chạm ra ngoài một bảng nổi, menu hay hộp thoại chỉ đóng nó, không bấm nhầm vào nút nằm phía dưới, trên cả ba nền.
- Con số không bao giờ bị tách khỏi đơn vị khi xuống dòng ("20 phút", "1,3 GB"), trên điện thoại, web và máy tính.
- Điện thoại: kéo thanh tua hay cuộn mượt hơn khi hẹn giờ ngủ đang chạy.
- Giảm khựng khi cuộn kho nhạc và nhạc trong sách trên máy tính; giữ nguyên hình bài nhạc.
- Mở giao diện nhanh hơn, bớt RAM cho các biểu tượng đang ẩn trên máy tính.

### Sửa lỗi

- Điện thoại: bấm Thử lại ở một sách nhập lỗi vì đã mất quyền đọc file sẽ mở lại hộp chọn file để bạn chọn lại; mọi lỗi hiện bằng câu tiếng Việt dễ hiểu, không còn chữ lỗi kỹ thuật tiếng Anh (như "Permission Denial").
- Máy tính: luồng phát và giải mã âm thanh được Windows ưu tiên (MMCSS), nên khi máy đang tải nặng giọng đọc và nhạc nền không bị hụt tiếng hay vào trễ.
- Thêm sách: lỗi của file trước (ví dụ file .abook hỏng) không còn dính sang file sau - mỗi lượt có bản tạm, kiểu file và lời lỗi riêng.
- Điện thoại: sửa metadata khi app tự đóng gói TXT và khi lưu sách/dự án, để file vừa tạo vẫn nhập lại được thay vì báo sai kiểu file.
- Mở lại sách giữ nguyên bản thu đã chấp nhận kèm cảnh báo ở mép; kiểm tra bằng đúng lời đọc để không thu lại oan câu kéo dài. Bản thu mất, hỏng hoặc sai băm vẫn bị phát hiện.
- Khắc phục lỗi ứng dụng thoát đột ngột khi dữ liệu trang sách về muộn.
- Tên chương và thông tin sách không bao giờ mang dấu kiểm tra nội bộ (như "Cần nghe lại"); file sách có dấu ấy bị từ chối khi đóng gói.
- Lưu sách thành file trên điện thoại từ chối sách còn dấu kiểm tra nội bộ hay trạng thái kiểm tra, đúng như máy tính.
- Hai chương không còn trùng tên "Chương 1": phần "Mở đầu" không chiếm số chương, và tên theo số không trùng tên một chương khác.
- File sách nghe (.abook) không còn mang trạng thái kiểm tra (chương đạt hay chưa, dòng lỗi, báo cáo mức âm): những thứ ấy chỉ ở dự án; file còn trường ấy bị từ chối khi đóng gói. File sách đã xuất trước đây còn mang dấu ấy (như Hello, Hello and Hello) được đóng lại sạch từ dự án ở lần chạy kế tiếp.
- Tab Nhân vật: dữ liệu nhân vật hỏng hiện một thông báo lỗi rõ ràng, giống nhau trên điện thoại, web và máy tính, thay vì trang trống.
- Xuất sách nhiều phần thành một file: người kể của mọi phần đều có mặt với đúng chương của mình (trước đây chỉ lấy người kể phần 1).
- Phân vai: lời trích dẫn lồng trong một câu thoại vẫn thuộc người đang nói, không bị tách thành người nói khác.
- Mở lại sách đang làm dở không còn hỏng vì một câu không suy ra được lời đọc.
- Sửa: "Nhạc của tôi" trên máy tính không nhận file .ogg chứa Speex nữa (trình phát của Windows và điện thoại đều không phát được); điện thoại vốn đã không nhận, nay hai bên báo cùng một lý do.

### Bảo mật và kỹ thuật

- Bảo mật: bộ cài Studio dùng certifi 2026.10.23 (bỏ gốc emSign bị lộ khoá trung gian) và urllib3 2.8.0 (vá TLS qua proxy HTTPS và cỡ khối).
- Bảo mật: nhập PDF dùng pypdf 6.21.4 (vá 26 lỗi PDF độc làm treo hay ăn hết RAM); chữ trích ra từ PDF không đổi.
- Bảo mật: máy tính giải mã MP3 bằng minimp3 mới (vá đọc tràn bộ nhớ ở thẻ VBR, tua và khung lỗi); âm thanh giải ra không đổi.
- Bảo mật: app Windows mang Python 3.14.10 (chặn khoá CA emSign đã lộ trong kết nối mã hoá, vá giải nén tar).
- Bảo mật: bộ đọc nhạc tải thêm (ffmpeg) lên bản n8.1.3-27-g8dca1586f4 dựng sẵn của FFmpeg-Builds (8.1.3 cùng 27 bản sửa sau đó của nhánh 8.1), có các bản vá kiểm biên khi đọc file nhạc; tải về ~64 MB thay vì ~36 MB, máy đã có bản cũ được mời tải bản mới khi mở Xuất hay Phân tích nhạc, bản cũ được dọn sau khi tải xong.
- Kỹ thuật: Gradle wrapper 8.14.7 (vá bảo mật daemon của máy dựng Android).
- Kỹ thuật: kiểm phát hành chỉ chạy từng bước (kể cả `npm ci` của UI) khi máy cắm sạc. Chạy pin thì chờ, ghi trạng thái chờ vào `power-wait.json` của lượt kiểm; thời gian chờ không tính vào hạn giờ hay số giây của bước. Chờ quá `ABOOK_GATE_BATTERY_WAIT_MAX` (mặc định 12 giờ) thì các bước còn lại ghi NOT_RUN. Bước hết giờ trong lúc có chạy pin được chạy lại một lần khi có sạc; bước nào có lúc chạy pin đều ghi các lần chạy vào báo cáo. `ABOOK_GATE_ALLOW_BATTERY=1` bỏ chờ.

## [0.4.173] - 2026-11-17

### Mới

- Sách có thể gồm nhiều quyển, mỗi quyển có bìa riêng (như các tập trên Hako). Trang sách nhiều quyển hiện danh sách quyển kèm bìa và tiến độ; bấm vào một quyển để xem chương. Sách một quyển hiện như trước. Có ở web, máy tính và Android.
- Nghe liền mạch qua các quyển: hết quyển tự sang chương đầu quyển sau; thứ tự chương, phân tích, giọng và seed của sách không đổi khi chia hay gộp quyển.
- Studio: chia sách nhiều tập giờ tạo một sách nhiều quyển (không còn tạo các phần nối tiếp riêng); sửa tên, số, ranh giới và bìa từng quyển trong trang sách.
- Dán đường dẫn sách Hako vào ô đường dẫn của Studio để nhập đủ các tập (mỗi tập một quyển, kèm bìa tập). EPUB và TXT có mục "Tập/Quyển" cũng được chia quyển khi nhập.
- Xuất MP3/M4B cả sách hoặc một quyển. File `.abook` mang cây quyển (bìa từng quyển nằm trong file), kể cả sách một quyển - xem "Lưu ý khi nâng cấp".
- Mỗi giọng có sẵn có ảnh chân dung minh hoạ riêng (app tự chọn theo giới tính, tuổi, chất giọng), hiện ở danh sách giọng của Studio.
- Nhân vật trong sách có ảnh đại diện: mặc định là hoạ tiết kèm chữ cái đầu, màu riêng cho từng người, giống nhau trên cả ba nền. Dịch vụ sinh ảnh nhân vật tắt sẵn; khi bạn tự bật một dịch vụ ảnh cho dự án, sau bước phân tích app gửi tới dịch vụ ấy câu tả ngoại hình trích từ truyện để sinh ảnh cho từng nhân vật có tên (README, mục quyền riêng tư); dừng và làm tiếp an toàn, không đổi phân tích, giọng hay bản thu.
- Studio cho chọn ảnh riêng, sinh lại ảnh hoặc quay về hoạ tiết cho từng nhân vật; ảnh bạn chọn không bị thay lại.
- Ảnh nhân vật đi cùng danh sách nhân vật, kịch bản, chọn người nói, Đọc theo và trang sách; file `.abook` mang ảnh và điện thoại tải ảnh khi đồng bộ.
- Nhạc của sách nằm ở tab Nhạc trên điện thoại, web và máy tính; tải nền và dựng từng hàng để cuộn cuối danh sách chương không bị khựng vì nhạc.
- Các bài trong thư viện Nhạc có bìa nguồn hoặc hình trừu tượng theo cảm xúc, dùng được cả khi mất mạng.
- Bố cục ngang: tách điều khiển và chữ, tận dụng hai cột cho sách, cài đặt, Studio và kho nhạc; tấm mở gọn trong cửa sổ thấp.
- Kịch bản cho tách vai theo cảnh hoặc quãng tự chọn, xem trước từng câu và giữ các quyết định riêng trên web, máy tính và Android.
- Duyệt quãng người nói từ xa và tiếng tập thể, chọn từng câu và giữ riêng ngoại lệ trên web, máy tính và Android.
- Sửa người nói, cách đọc và yêu cầu thu lại ngay trên câu đang nghe ở máy tính và Android; giữ nguyên chỗ nghe khi đóng bảng.
- Studio trên Android thêm tạo người, sửa cách đọc câu, chọn nhóm cảm ứng và menu đổi tên, giới tính, gộp hoặc bỏ gộp đang chờ.
- Lưu lịch sử gộp, tách và hoàn tác có kiểm tra xung đột trên cả ba giao diện.
- Việc duyệt ưu tiên chương sắp thu, nêu công duyệt, số đã thu và lúc áp trên cả ba giao diện.
- Studio gợi ý chọn ảnh khi sách chưa có bìa; xuất file sách thiếu bìa có cảnh báo rõ.

### Giao diện

- Nút tải nhạc rõ trạng thái dừng/đã tải, xoá có xác nhận; báo đang chờ và đang đệm, nghe trọn bài kèm thanh tua trên cả ba giao diện.
- Làm rõ nút Thêm giọng, hàng hành động, liên kết và lựa chọn trên điện thoại, web và máy tính.
- Bóng và viền cửa sổ đi cùng bảng khi mở, đóng và kéo; bỏ dải tối đứng yên, đồng bộ ba nền.
- Mở và đóng sách liền mạch, bìa trở về đúng ô Thư viện; đồng bộ chuyển cảnh trên điện thoại và máy tính.
- Điện thoại: giảm khựng khi mở/đóng sách; nội dung ổn định trước khi bìa đáp.
- Thư viện (điện thoại, web, máy tính): ô sách có bìa vẽ (sách chưa có ảnh bìa) giờ cũng hiện tên dưới bìa như ô có ảnh; trình đọc màn hình đọc được tên.
- Nhóm nhân vật, lịch sử nghe và các danh sách con dài chỉ dựng hàng gần màn hình khi mở; giữ trạng thái gập và chuyển động trên Android, web và máy tính.
- Ô từ đang đọc trượt và co giãn theo chữ, bỏ dấu câu; nút quay lại nổi trong vùng chữ, cuộn mượt và không chừa dải trống.
- Tấm Âm thanh gọn theo ba nhóm, đồng nhất hàng và thanh trượt trên điện thoại, web và máy tính.
- Menu cuộn để giữ đủ chữ trên màn thấp hoặc khi phóng to; chuyển bộ lọc Thư viện bớt khựng.
- Android: nút quay về "Các quyển" là nút thật như web và máy tính; mỗi quyển trong danh sách quyển có thanh "Đã nghe" như trên web. Máy tính: ảnh nhạc cắt cho đầy khung như Android và web.
- Android: với chữ hệ thống cỡ lớn, nút chọn "Nghe / Đọc theo" của trình phát giữ mỗi nhãn trên một dòng, không còn tràn khỏi viên.

### Sửa lỗi

- Studio: chia sách thành nhiều quyển từ nhiều thư mục có tên file trùng nhau (Tập 1/001.txt, Tập 2/001.txt…) giữ đúng thứ tự đã chọn, mỗi quyển trọn chương của mình; thứ tự mơ hồ (file trùng, thư mục, file không còn) bị từ chối trước khi tạo gì. Nhập nhiều EPUB một lần cũng giữ đúng thứ tự.
- Tên quyển dài quá 240 ký tự hay danh sách tên quyển sai bị từ chối trước khi tạo sách; tạo sách, chia quyển và dựng xưởng hỏng giữa chừng không còn để lại sách hay dự án dở.
- Sách mở từ file .abook sắp xếp lại quyển được; máy không bao giờ báo đã lưu mà quyển vẫn như cũ.
- Web: sách một quyển chia nhiều phần mở được "Sắp xếp quyển"; quyển mới không còn thừa hưởng bìa của quyển vừa xoá (cả ba nền) và không thêm được quyển trùng chương đầu.
- Giữ đúng quyển khi nhận tên chương từ nội dung; đóng phiên loa/TV đồng bộ với lượt hỏi trạng thái đang chạy.
- Bìa quyển hiện trên máy ghép từ xa.
- Ảnh nhân vật tải lên theo tên hiện hay tên gốc đều được lưu và hiện đúng; thư mục sách có `#`, `%` hay dấu cách không còn làm hỏng danh sách nhân vật.
- Tab Nhân vật xếp Vai chính / Vai phụ theo vai thật: nhân vật chính không còn rơi xuống Vai phụ và mất giới tính, tuổi; NPC và người chỉ có một cảnh luôn là Vai phụ.
- Một nhân vật có tên viết theo hai thứ tự họ-tên (họ trước rồi tên, hay tên trước rồi họ), gọi bằng một phần tên, hay mang vài cách tả gần nhau ("người phụ nữ bí ẩn qua/trên điện thoại") không còn bị tách làm hai người hai giọng.
- Người chưa rõ giới lấy giới từ chính tên gọi ("người phụ nữ…", "nam sinh…") và không còn mặc định giọng nam.
- Tự phân vai chỉ dùng giọng đạt (chủ sách xếp hạng hoặc máy chấm cho qua); hết giọng đạt thì dùng chung giọng giữa những vai không bao giờ gặp nhau, không còn rơi xuống Adam bựa, Ngọc Huyền, Trúc Ly.
- Dựng từ đáp án giữ đúng người nói qua mọi bước sửa nhãn; bìa JPEG đã đạt chuẩn giữ nguyên byte khi lưu trên máy tính và điện thoại.
- Nhận đúng tên chương như “Đoạn kết”, “Lời bạt” và tiêu đề không số; tên dự phòng theo thứ tự trong sách.
- Sửa đọc giờ, khoảng số, điện thoại, đơn vị và viết tắt khi nghe truyện.
- Hẹn giờ ngủ trên Android nhớ theo từng sách như máy tính và web: đổi sách rồi quay lại không còn tắt hẹn giờ hay khoá lịch đêm. Dòng "Hẹn giờ đã tắt tiếng lúc…" hiện trên cả ba nền sau khi tự dừng; nút "Bật lại" chỉ khi đã tắt hẳn.
- Hẹn giờ ngủ giữ nguyên sau khi tự dừng; lần phát sau tự đếm lại.
- Tắt "Thao tác hẹn lại": thao tác lúc tiếng đang nhỏ dần vẫn hẹn lại trên máy tính và web, như lắc máy trên điện thoại. Nút "Nghe tiếp" của lịch đêm trên web phát tiếp khi đang tạm dừng.
- Sửa câu trong trình phát: Android và máy tính có hàng "Sửa cách đọc một từ" như web; "Nghe thử" trên máy tính chỉ cần câu có audio.
- Nghe thử nhạc có báo đang tải, thử bản sao khi nguồn lỗi và báo khi không phát được.
- Android: sửa văng khi xoay ngang màn Đọc theo hoặc thu nhỏ cửa sổ.
- Máy tính: nút và khối không còn có thể kẹt nửa mờ hay mất sau một lượt dọn bộ nhớ; cuộn bánh xe giữ quán tính và các phần màn tự cập nhật không ngừng theo dõi.
- Máy tính: app dùng Qt 6.11.3, bản có sửa một lỗi của Qt làm app có thể đóng đột ngột.

### Lưu ý khi nâng cấp

- File `.abook` và `.abookproj` làm bằng bản trước 0.4.173 không còn mở được ở bản này, trên máy tính, web lẫn điện thoại: app báo "File sách không dùng cấu trúc quyển hiện hành. Hãy dựng lại từ nguồn." App không chuyển đổi file cũ. Muốn có lại file: trên máy tính còn giữ sách hay dự án ấy, xuất lại file bằng bản này; sách thêm từ EPUB, Word, PDF hay TXT thì bấm "Thêm sách" và chọn lại file gốc. Sách đang nằm trong Thư viện (kể cả sách đã tải về điện thoại) vẫn nghe bình thường.
- Ngược lại, app bản 0.4.172 trở về trước không mở được file `.abook` làm bằng bản này ("Sách này được làm bằng bản app mới hơn"). Cập nhật cả máy tính lẫn điện thoại lên 0.4.173 trước khi gửi file sách qua lại.
- Dự án Studio đang làm dở không làm tiếp được với bản này (cách phân tích và phân vai đã đổi, nên tiếp tục sẽ ra một cuốn khác). Tạo dự án mới từ cùng nguồn rồi bắt đầu lại; sách đã làm xong vẫn nằm trong Thư viện và nghe bình thường.

## [0.4.172] - 2026-11-15

- Đọc đúng hơn số dài, tiền và ký hiệu như sao, trừ, chia; giữ cách đọc mã số và số điện thoại.
- Sửa cách đọc URL/email, tên Nhật có ou/ei, viết tắt tiếng Anh và thán từ kéo dài; đồng bộ máy tính và điện thoại.
- Thêm bộ đo chuẩn hoá chữ 485 ca; khớp âm vị sau G2P khoảng 89 % ở cả Nghe ngay và Studio.

## [0.4.171] - 2026-11-14

- Máy quét mã nguồn công khai nhớ chỉ mục Corpus; lượt kiểm với bộ đệm đã có giảm từ khoảng 30 phút xuống khoảng 1–2 phút.
- Cổng phát hành chặn tệp tạm của thợ bị ignore nhưng vẫn nằm trong commit, kể cả tệp đã bị xoá ở commit sau.

## [0.4.170] - 2026-11-14

- Gỡ các ví dụ và dữ liệu kiểm thử chép chữ truyện khỏi mã nguồn công khai, thay bằng câu tự viết và giữ nguyên mục đích kiểm thử.
- Máy quét mã nguồn công khai chỉ đối chiếu phần lời truyện thật, lọc các cụm phổ biến theo số truyện khác nhau và khóa từng cụm trùng đã được duyệt vào đúng nội dung tệp.

## [0.4.169] - 2026-11-14

- Studio repairs VieNeu lines where the speech check hears the same phrase twice: the line is recorded again in parts split at its own punctuation, keeping the text and chosen readings unchanged. Takes with repeated content are no longer accepted as exceptions.
- Row summaries start with a capital letter on Android, desktop and web, for example "Nhạc tự chọn" under Listening settings and "Chưa có bài nào" in the music picker.
- The Saved part of Music no longer shows "Đã tải 0 bài · 1 KB" before any song is downloaded.
- Undo after changing the same line twice in quick succession now removes only the change it belongs to.
- Release builds keep the private Android crash-decoding map of each version automatically.

## [0.4.168] - 2026-11-13

- Names follow the book's chosen language and pronunciation more consistently in Studio and on the phone, including shouted names and Vietnamese syllables inside foreign names.
- Improve readings of decimals, large numbers, model codes, letter names, stutters and familiar loanwords. Text pasted with decomposed Vietnamese accents now follows the same reading rules.
- Improve speech checks for repeated short phrases and keep rejected takes available for the correct recovery path.
- Continuing a book asks you to choose its source files again. Pairing a new computer checks its certificate before sending a manual pairing code.
- Make menus, expanding sections and changing content move consistently across desktop, web and Android, including reduced motion. Keep shorter labels and clearer sleep timer choices.
- Record the runtime versions actually used to make books and detect changes to the installed speech recognition packages.
- Preserve dotted dates, times and fractional zeros, and keep chosen name readings beside numbers and units. Improve attribution of speakers described by appearance.
- Keep Android playback shutdown responsive while saving the final listening position. Fix overlapping expanding panels and match the reading dock to the page background.

## [0.4.167] - 2026-11-12

- Nghe thử giọng và thu trong Studio không còn báo lỗi 422 khi sách có danh sách nhân vật; tên nhân vật được đọc theo đúng cách sách đã chọn ở cả bản nghe thử lẫn các tiến trình thu.
- Tên Nhật tự nhận trong sách đọc từng âm tiết một; tên Hàn và tên Tây trong danh sách nhân vật đọc theo gốc của từng tên. Tên viết hoa cả chữ (hét tên) đọc như tên, không như tiếng kêu; mã và chữ viết tắt toàn chữ hoa không còn bị đọc thành tiếng kêu.
- Từ mượn đã quen đọc theo kiểu Việt cho mọi giọng; từ dùng chung Việt/Anh chọn cách đọc theo ngữ cảnh câu, tên "Nick" và các tiêu đề giữ chữ Anh. Các âm cuối hiếm của tên phiên âm và "ưm" được đọc đúng như viết.
- Lặp từ, tiếng kêu và nói lắp, cùng tên Nhật, đọc thống nhất giữa máy tính và Nghe ngay trên Android; tách đúng chỗ đọc khi chữ nguồn dính dấu câu, mở rộng chức danh có dấu chấm, giữ ngoặc mở. Giữ nguyên chữ hiển thị.
- Trẻ em dùng giọng nữ nguyên bản; tên Nhật dùng cho cả nam lẫn nữ được nhận giới theo lời văn.
- Tự thu lại một lần khi phát hiện ngắt giữa âm tiết cùng từ, và bản thu không đổi sau khi tắt máy, thiếu bộ nhớ hay lỗi đĩa; câu bị lặp tiếng bị từ chối, giữ nguyên vị trí nghe dở khi tiếp tục. Giọng trẻ em nữ nguyên bản qua cổng xuất.
- Thư viện nhạc nền: duyệt, tìm, nghe thử và lưu cả danh mục trên web, Android và máy tính; chuyển chương và chế độ nhạc nền hoạt động giống nhau trên ba máy nghe.
- Mọi cài đặt số dùng chung một bộ chọn giá trị (chip số, thước, dấu thập phân tiếng Việt) trên web, Android và Qt; thêm các mẫu chỉnh âm có sẵn và quản lý mẫu riêng.
- Đọc theo trên điện thoại, web và máy tính: tô sáng bo tròn liền một khối, theo dòng của chữ đang nói, mở đúng chỗ và đặt lại ngay khi vùng chữ đổi cỡ; có thanh nhảy về chỗ đang đọc.
- Trang sách và trình phát nối với nhau chỉ một lần bấm; mở trang sách từ "Thêm tuỳ chọn"; bìa bay mượt kể cả trên điện thoại chậm; các trang con của bảng cài đặt gộp vào trang nhóm.
- Android: sửa lỗi dừng tiếng khi đổi cao độ, bảng Âm thanh và Thêm được thiết kế lại, có nút đóng trên thông báo; tên chương hiện trên thẻ media; bớt khoảng trống ở đáy với điện thoại giấu vạch cử chỉ.
- Thanh tiến trình theo công việc thật (byte đã chép, mục đã xong); tổng chưa biết thì chạy liên tục. Ẩn phần tô dưới 2 %, nút xoá dùng màu cảnh báo, chữ số tỉ lệ trong văn bản, lưới bìa có khung chữ đều nhau, mép bảng mờ vào lớp phủ; thông báo Studio ẩn cho đến khi ghép máy tính.
- Điện thoại mở nhanh hơn, ít RAM hơn (ảnh bìa nhỏ hơn, nhịp phát không cấp phát, hình học đọc theo rẻ hơn); lưu vị trí và nạp sách không còn làm chậm luồng chính.
- Điện thoại dùng cử chỉ giấu vạch (như OPPO): thanh tab và thanh phát nhỏ nằm thấp hơn, bớt khoảng trống ở đáy mà vẫn bấm trúng.
- Tách đúng chỗ đọc khi chữ nguồn thiếu khoảng cách sau dấu câu; giữ nguyên chữ trong sách, số, địa chỉ mạng và chữ viết tắt.
- Đọc đủ chức danh và đơn vị hành chính có dấu chấm trước tên (như `PGS.TS. Lê`, `TS.Nguyễn`, `TP. Hồ Chí Minh`, `Q.1`), cả khi chữ dính liền. Giữ cách đọc cũ khi chữ cái đầu và tên địa phương còn mơ hồ.
- Giữ ngoặc thẳng mở sau dấu hai chấm, phẩy, chấm phẩy; sửa tách nhầm tên miền, chuỗi chữ cái đầu sau dấu chấm và các trường hợp khoảng trắng Unicode để máy tính và Nghe ngay trên Android đọc giống nhau.
- Tự sinh lại tối đa một lần khi phát hiện ngắt giữa các âm tiết cùng từ ở giọng đã hiệu chỉnh, giữ nguyên chữ và cách đọc. Tắt máy giữa chừng hay thiếu bộ nhớ không làm sách đọc khác đi, và bản sinh lại chỉ được dùng khi tốt hơn bản đầu.
- Trẻ con, cả bé trai, lại đọc bằng giọng nữ nguyên bản, không bóp giọng; nhân vật mang tên Nhật dùng cho cả nam lẫn nữ (như Mizuho, Chihiro) được nhận giới theo lời văn thay vì theo tên.
- Thay đổi chuỗi nói làm dự án đang dở phải thu lại những đoạn đổi chuỗi khi resume: WAV, kết quả QA audio và phán quyết nghe gắn với bản thu cũ không còn hiệu lực trên các đoạn đó. Chỉ tích hợp sau khi hết run, áp cho dự án mới hoặc đã hoàn tất; sách đã đóng không bị ảnh hưởng nếu không chạy lại. Không chuyển đổi dữ liệu hay thêm mã tương thích.
- Kiểm thử ổn định hơn: không phụ thuộc đồng hồ thật, TLS hay dung lượng đĩa của máy.

### Lưu ý khi nâng cấp

- Thay đổi chuỗi nói làm dự án Studio đang dở phải thu lại những đoạn đổi chuỗi khi resume; WAV, kết quả QA audio và phán quyết nghe gắn với bản thu cũ không còn hiệu lực trên các đoạn đó. Sách đã đóng và file `.abook` đã xuất không bị ảnh hưởng; không có chuyển đổi dữ liệu.

## [0.4.166] - 2026-11-09

- Đổi âm lượng, tốc độ hoặc tua khi đang nghe trên máy tính tránh khoảng hụt tiếng khi bộ trộn chuẩn bị âm thanh sát nhịp thiết bị.
- Huỷ xuất sách trước khi bắt đầu không còn phải chờ phần âm thanh chuẩn bị xong.
- Lắc, bấm hoặc dùng phím để hẹn lại có âm xác nhận theo tuỳ chọn âm/rung; hết hẹn vẫn im lặng.
- Mục Âm thanh thêm Mono, cân bằng trái/phải, bỏ khoảng lặng dài và lưu chỉnh riêng cho từng sách.
- Các công tắc Âm thanh trên web cảm ứng không che vùng bấm của mục khác trong bảng.
- Chữ hoa tiếng Anh và tên Nhật được đọc liền, đúng cách hơn; không tự chọn giọng dẫn bạn đã loại.
- Nhãn và kiểu hiển thị thống nhất hơn trên điện thoại, máy tính và web.
- Trang sách trên cửa sổ hẹp: bấm "Thêm tuỳ chọn" rồi nhả chuột chậm không còn vô tình chọn mục đầu tiên của menu vừa trượt lên.
- Kiểm từng câu đã thu nhanh hơn nhờ dùng lại số đo của bản thu không đổi: lượt đo 500 bản thu giảm từ 43,9 xuống 3,9 giây.
- Bỏ khoảng lặng trên web không còn nạp cả chương vào bộ nhớ; chương không quét được thì app báo, sách vẫn phát đủ.
- Bỏ khoảng lặng trên máy tính không còn báo đang tải ở mỗi khoảng lặng dài, hẹn giờ ngủ đếm tiếp.
- Đổi tốc độ trên web vẫn có tác dụng khi trình duyệt chặn lưu dữ liệu trang (chỉ báo là chưa lưu được).
- Hộp chọn giọng nhân vật không còn có giọng miền Trung, và mở đầu bằng giọng bạn chấm tốt nhất.
- Giao diện máy tính không còn khựng khi nhạc nền chuyển bài hay hẹn giờ ngủ đang giảm dần âm lượng trong lúc đang nghe.
- Sách mới dùng thứ hạng giọng dẫn nữ mới: Ngọc Linh và Kim Thanh ở bậc đầu.
- Đọc tiếng kéo dài, tiếng cười và nói lắp thành âm phù hợp; bỏ dấu ghi chú dạng `[note27]` khỏi lời đọc, giữ nguyên chữ hiển thị.

### Lưu ý khi nâng cấp

- Sách Studio đang làm dở phải kiểm và thu lại với bản này; file `.abook` đã xuất vẫn nghe bình thường.

## [0.4.165] - 2026-11-08

- Bỏ tự hẹn giờ và tự dừng khi lâu không tương tác. Chỉ dừng theo số phút, hết chương hoặc lịch đêm bạn đã bật; sửa thao tác hẹn lại và huỷ hẹn giờ trên điện thoại, máy tính và web.
- Mục Âm thanh có equalizer năm dải và năm lựa chọn sẵn, tăng trầm, âm lượng riêng của app, tăng âm đến 12 dB có bảo vệ đỉnh và chỉnh cao độ độc lập với tốc độ đọc. Các chỉnh sửa chỉ áp khi nghe, không đổi file sách.
- Lời nhân vật chen giữa câu dẫn không còn bị đọc bằng giọng dẫn; chương do một nhân vật khác giới với giọng dẫn kể (như người kể nữ trong sách giọng dẫn nam) đọc mọi câu dẫn bằng giọng của người kể ấy, không lẫn từ nào sang giọng dẫn kia.
- Studio kiểm giọng cả cuốn trước khi đóng gói: câu dẫn sai giọng người kể của chương hay nhân vật sai giọng được báo ra, không lọt vào sách.
- Phân tích người nói ít ghi đè nhầm những nhãn người nói và loại câu đã đúng.
- Từ tiếng Anh và tên Tây được đọc như chữ gốc thay vì phiên ra âm Việt; viết tắt tiếng Anh như GPS, DNA đọc từng chữ cái tiếng Anh. Từ tiếng Việt viết không dấu trùng chữ Anh vẫn đọc tiếng Việt.
- Mở sách trên điện thoại có bìa bay từ thư viện vào trang sách; thanh bên và màn Đang nghe trên máy tính chuyển cảnh mượt, không lệch bố cục khi đổi khổ cửa sổ.
- Đổi khổ cửa sổ máy tính giữ chỗ cuộn trong thư viện và đoạn đang đọc; nút tạo hồ sơ nghe ghi rõ “Tạo và nghe”.
- Sửa nhật ký thu bị lỗi chữ liên tục trên vài máy (đọc trạng thái GPU in ký tự lạ).

### Lưu ý khi nâng cấp

- Dự án Studio phải dùng đúng cấu trúc dữ liệu hiện hành; app báo lỗi khi mở dự án khác cấu trúc. Tạo dự án mới để thu với bản này. File sách `.abook` đã xuất vẫn dùng để nghe.

## [0.4.164] - 2026-11-07

- App máy tính mở thư viện nhanh hơn (khoảng 1,0 thay vì 1,25 giây) và tốn ít RAM hơn khi nghe; khung hình đầu hiện sớm hơn.
- App điện thoại mở nhanh hơn khoảng 0,5 giây và dùng ít RAM hơn ở thư viện.
- Mở lại hoặc chạy tiếp sách đã thu nhanh hơn, không đo lại tín hiệu của những câu có audio không đổi.
- Thu lại hoặc sửa câu trong chương “Cần nghe lại” vẫn giữ mốc đọc theo và xuất được MP3 đang nghe, đồng thời hiện đúng trạng thái chờ thu lại.
- Hoàn tác người kể của một đoạn hoặc chọn lại người kể cùng giới giọng dẫn sẽ trả các câu về đúng giọng, giữ nguyên chỉnh sửa từng câu của bạn.
- Đổi mức nhạc rồi bấm “Về mặc định” hoặc kéo về mức cũ trong lúc đang lưu trên giao diện web sẽ giữ đúng lựa chọn cuối.
- Đọc “v.v.” thành “vân vân” và nhận gạch Unicode nối kính ngữ Nhật như “Himuro–kun” trên Studio, điện thoại và Nghe ngay; không đổi chữ hiển thị. Giữ Chap/Vol khi số phức hợp có nhiều dấu chấm.
- Đọc nhãn Chap/Vol đi với số thành “chương”/“tập” trên Studio và Nghe ngay, cả điện thoại lẫn máy tính; giữ nguyên chữ hiển thị.
- Thanh tiến độ và nhãn trên bìa trong thư viện điện thoại nằm gọn theo góc bo của bìa.
- Đọc số lượng nguyên từ 7 chữ số liền thành số đầy đủ khi có ngữ cảnh đếm, giữ nguyên mã và số điện thoại.
- Hộp "Việc cần anh" hỏi thêm vai phụ không tên nói nhiều câu trong chương (đặt tên, chọn giới và giọng cho cả nhóm) và câu của người gọi qua điện thoại hay giọng ngoài khung; câu đã quyết riêng không bị mở lại.

## [0.4.163] - 2026-11-06

- Thông báo không còn che nút trong bảng, hộp thoại hay menu đang mở, kể cả lúc chuyển động trên máy tính và điện thoại.
- Mở lại file cùng sách có bìa, thông tin, kịch bản hoặc nhạc nền mới sẽ cập nhật sách, giữ nguyên chỗ nghe, tiến độ và chỉnh sửa của bạn trên điện thoại và máy tính.

### Âm thanh

- Các giọng và các chương nghe to đều nhau: mỗi giọng có một hằng số tốc độ và độ to đo sẵn, mọi chương cùng một mức master. Đo trên hai cuốn: giọng lệch nhau dưới 0,9 phon, chương dưới 0,9 phon.
- Nhãn nhịp chậm/nhanh chỉ còn trong phân tích; mọi câu dùng chung dải kiểm nhịp bình thường, bỏ tham số nghỉ và lượt thu lại riêng theo nhãn.
- Master mọi chương dùng cùng +5 dB từ hiệu chuẩn và limiter chỉ hạ đỉnh; gỡ vòng bù mức sách sau kiểm định hai sách đạt, lưu số đo và chỉ cảnh báo.
- Giữ nguyên giọng preset, bỏ chỉnh cao độ, âm sắc, độ to và khoảng nghỉ theo cảm xúc; cân bằng tốc độ và độ to bằng hằng số từng giọng, chỉ giữ khoảng nghỉ cấu trúc.
- Giữ bản thu tốt nhất khi một câu hết lượt thử; lỗi tốc độ hay đọc lặp không còn làm mất audio đã có.
- Chương đủ lời đọc vẫn được ghép khi còn câu lỗi và ghi rõ cần nghe lại; thiếu audio thật thì báo đúng dòng bị thiếu.
- File sách đối chiếu đủ chương, mã băm và phụ đề trước khi xuất và khi kiểm tra. Xuất một phần phải chọn rõ, kèm số chương và tên chương thiếu.
- Chia câu dùng lời đọc đã chuẩn bị một lần, không áp lại cách phát âm lên tên đã thay.

### Nhạc nền

- Kéo mức nhạc nền tự do từ −40 đến −6 dB thay cho năm mốc, thấy tên mức và số dB, dễ về mặc định trên máy tính và điện thoại.

### Giọng đọc

- Giọng kể chuyện nữ mặc định là Đoan Trang; nhân vật nữ ưu tiên Ngọc Linh rồi Đoan Trang. Mai Anh giữ preset tin tức, không chọn để kể chuyện hay phân vai.
- Chương có người kể “tôi” khác giới giọng dẫn dùng giọng nhân vật ấy cho lời kể và nội tâm của chính họ.
- Giọng nhân vật đã ghim hoặc mang từ phần trước không được trùng người kể; đổi người kể sẽ cấp lại giọng nhân vật bị trùng.
- Phân vai theo bảng xếp hạng giọng của người nghe, chia theo vai (kể chuyện / nhân vật) và theo bậc, thay cho thứ tự tên giọng. Giọng kể chuyện nam mặc định là Đức Trí.
- Trẻ con (trai hay gái) đọc bằng giọng nữ nguyên bản, không còn bóp cao độ hay âm sắc.
- Ngập ngừng giữa câu ("Tôi... tôi không biết") và tiếng kéo dài ("Hmm~ để xem") nay ngừng một nhịp rồi đọc tiếp, không còn nghe như hết câu hay dính liền; "..." mở đầu lời thoại không còn tạo khoảng lặng thừa; "Chương XLV", "tầng LX" đọc thành số; "x1.5" đọc "nhân một phẩy năm"; số ngăn nghìn mơ hồ giữ nguyên. Cả Studio, Nghe ngay trên máy tính và điện thoại.
- Một người phụ không tên nói nhiều đoạn trong cùng một chương nay luôn giữ một giọng, không còn đổi giọng giữa cảnh khi lời của họ rơi vào hai lượt phân tích khác nhau.
- Mục "Giọng theo máy" trên máy tính và điện thoại thử các bộ giọng đã tải bằng cùng vài câu, hiện tốc độ và RAM đỉnh (thêm độ rõ, tự nhiên khi có bộ chấm), chọn mặc định theo số đo và cho bạn chọn tay; VieNeu, Supertonic và ZeroTTS dùng chung khung trên máy tính, không tải runtime khi chưa bấm cài.

### Studio

- Thẻ "Gọi hay nói" bắt thêm những câu gán nhầm cho chính người được gọi: gọi kèm danh xưng ("Đừng lo, anh Minh."), gọi tên giữa lời thoại, và câu đáp lại nhắc đúng người vừa được gọi. Thẻ đề xuất ba người đang nói chuyện với người ấy, cạnh mỗi người có nút nghe giọng; thẻ "Ai nói câu này" cũng có nút nghe ấy.

### Điện thoại

- Bản ABook .dev dùng cổng và dịch vụ Bluetooth riêng, tìm và ghép được đồng thời với bản phát hành. Máy tính chỉ hiện lựa chọn “bản thử” khi điện thoại đang quảng bá dịch vụ ấy.
- Bản cài thử không còn chiếm chỗ app thật. Nếu máy đang cài bản thử, mục Cập nhật nói rõ "Bản cài thử" thay vì tải một bản không cài được.
- Hẹn giờ ngủ: "nghe thêm" (lắc máy hay nút trên thông báo) đưa đồng hồ về lại đúng số phút bạn đã hẹn, không cộng dồn thêm mỗi lần lắc. Nút đổi thành "Hẹn lại N phút"; hẹn theo chương hay vừa tự dừng thì về mức "Mỗi lần nghe thêm". Bỏ mục "Khi lắc" khỏi Cài đặt.
- Thay bằng file mới: trình phát và danh sách chương hiện ngay độ dài mới, giữ nguyên chương và chỗ đang nghe, không phải tắt mở lại app.
- Nút sát đáy ("Thay bằng file này", nhãn các tab) nằm trên vạch cử chỉ nên bấm được ở máy ẩn vạch; ô nhập tên sách và nút phát nhỏ cũng bấm trúng cả vùng vẽ.

### Máy tính

- Bản chỉ nghe khởi động, mở và kiểm tra file sách bình thường, không cần tải thêm bộ thư viện Studio.
- Mở file sách để cập nhật một cuốn đã có thì thông báo nói tên cuốn ấy, như trên điện thoại.
- Chặn phát hành khi thiếu bằng chứng kiểm tra: một lệnh chạy toàn bộ cổng phát hành, ghi số bài thử thật và báo rõ mục còn cần duyệt tay.
- Hẹn giờ ngủ: khi sắp tắt, chạm phím hay chuột (hay nút "Hẹn lại N phút") đưa đồng hồ về lại đúng số phút bạn đã hẹn, không cộng dồn thêm.

## [0.4.162] - 2026-11-02

### Nhạc nền

- Trên đường tải đều (cáp, wifi ổn định), bài đang tải dở vào sớm hơn: app đo xem tốc độ tải có giữ đúng như dự báo không, và chỉ chừa phần dự phòng bằng mức sai lệch đã thấy. Trên mạng di động chập chờn, phần dự phòng giữ như cũ.

### Web

- Màn "Đang nghe" ở cửa sổ hẹp có hai chế độ ở thanh trên, "Nghe" và "Đọc theo", như trên điện thoại. "Đọc theo" không còn mở sang một màn khác: chữ hiện ngay trong màn đang nghe, thanh tua và các nút phát đứng yên đúng chỗ, và nút Back (hay phím Esc) về "Nghe" trước khi thu nhỏ màn. Bìa thu về ô nhỏ cạnh tên chương, chạm vào là về "Nghe". Chương chưa tải được chữ thì nói rõ thay vì để trống.
- Trang sách ở cửa sổ rộng chia hai cột: bìa, thông tin và nút nghe bên trái, danh sách chương bên phải, mỗi bên cuộn riêng. Cửa sổ tính theo chỗ nội dung còn lại sau thanh bên: từ 840 px trở lên chia hai cột, hẹp hơn giữ một cột như cũ.

### Máy tính

- Công tắc ở màn "Đang nghe" cửa sổ hẹp ghi "Nghe" / "Đọc theo" (trước là "Bìa"), cùng chữ với điện thoại và web.

### Điện thoại

- Máy ngang, máy tính bảng và cửa sổ chia màn hình giờ dùng chỗ rộng như trên máy tính. Trang sách từ 840 dp bề ngang chia hai cột: bìa lớn, thông tin và nút nghe bên trái, thanh Chương / Lịch sử / Nhân vật cùng danh sách chương bên phải, mỗi bên cuộn riêng. Xoay máy hay kéo cửa sổ qua mốc này giữa chừng thì chương đang xem và mục đang mở đứng yên, không nhảy về đầu.
- Màn "Đang nghe" từ 1200 dp bề ngang, khi sách có chữ: điều khiển ở bên trái, chữ đọc theo luôn mở bên phải (rộng tối đa 640 dp), không phải bấm đổi giữa Nghe và Đọc theo.
- Cài đặt từ 840 dp bề ngang: danh sách nhóm bên trái, nội dung nhóm đang chọn bên phải (tối đa 1180 dp); chọn nhóm khác không đẩy thêm màn nào, nút Back vẫn chỉ rời tab Cài đặt.
- Đổi bố cục khi xoay máy hay đổi cỡ cửa sổ có chuyển động trượt ngắn, không đổi cái rụp.

## [0.4.161] - 2026-11-02

### Nhạc nền

- Nhạc không còn tắt phụt rồi bật phụt khi nguồn nhạc tải chậm hơn tốc độ bài. Bài đang tải dở được vào khi phần đã tải cùng tốc độ tải đo được đủ để phát không hụt tới chỗ bài thôi kêu (hết đoạn truyện dùng bài ấy, không phải hết cả bài): nguồn chậm hơn bài thì bài vào muộn hơn chứ không phải đợi tải xong, bài dài mà đoạn chỉ dùng một phần thì không phải chờ tải gần hết bài, và trong lúc chờ bài cũ vẫn kêu. Nếu mạng tụt giữa bài, nhạc mờ dần ra, chờ đủ dữ liệu rồi mờ dần vào lại. Khi tua, hay khi bài nhảy tới đúng chỗ giọng đang đọc, app không còn tưởng mạng nhanh hơn thật mà cho bài vào sớm rồi hụt. Đổi chương hay tua thì chỗ bài thôi kêu được tính lại ngay. Trước đây, khi nguồn chậm (khoảng 11-30 KB/s), một chương có thể bị cắt nhạc đột ngột hơn chục lần. Máy tính, bản web, và điện thoại khi nghe nhạc của sách thẳng từ máy tính.
- Trên Chrome, Edge và Firefox, bài nhạc mp3 đang tải dở cũng được vào theo cách trên (đủ để phát không hụt là vào), không còn phải đợi tải trọn cả file: với nguồn chậm, trước đây cảnh có thể im hàng phút chờ một bài 6 MB. Bản web.
- Khi bài của cảnh mới chưa tải xong, bài đang phát tiếp tục giữ chỗ thay vì mờ đi để cả cảnh im lặng. Bài mới vào ngay khi tải xong. Nếu chính bài đang giữ chỗ cũng tải dở và sắp hết phần đã tải, nó mờ dần ra thay vì tắt phụt. Máy tính, bản web và điện thoại.
- Bài đang tải dở không còn chớp lên một tiếng rồi tắt khi chỉ còn vài giây tới chỗ bài thôi kêu: còn ít hơn phần cần đệm trước, cộng ngưỡng hụt và một lần mờ vào, mờ ra, thì bài giữ im. Trên máy tính, phép xét tải có kịp không giờ làm ở chỗ bài sẽ thực sự phát (sau khi bài nhảy tới đúng chỗ giọng đang đọc, thường là giữa bài), không phải ở đầu bài: trước đây bài có thể vào ngay mép phần đã tải rồi hụt, hay chờ hàng trăm giây rồi bị nhảy quá phần đã tải. Máy tính, bản web và điện thoại.
- Bài nhạc có ảnh bìa lớn gắn trong file (vài trăm KB tới hơn 1 MB trước phần nhạc) không còn làm app tưởng đã tải được nhiều nhạc hơn thật: trên máy tính bài ấy từng được vào sớm rồi đứng lắp bắp từng nửa giây khi nguồn chậm; trên bản web (Chrome, Edge, Firefox), ảnh bìa trên 1 MB làm app đợi tải trọn bài mới phát. Máy tính và bản web.

### Điện thoại

- Sách mới → Dán chữ: khi bàn phím mở và chữ dán dài nhiều dòng, nút "Thêm chữ này" không còn bị chân trang (Tiếp) che; màn tự cuộn để nút luôn thấy và bấm được.
- Chế độ tối: ô nhập, thẻ câu ở Studio từ xa và nút phụ có viền rõ, không còn chìm vào nền.
- Không còn khung chờ quay mãi: chỗ nào đang tải mà không có dữ liệu thì hiện chữ "chưa có" hay báo lỗi. Trang sách ở bản thử có đủ danh sách chương.
- Chữ gọn hơn ở Studio từ xa: tab Nhạc nền ghi rõ số đoạn thay vì một con số trơ; ô tìm ở Cách đọc tên có gợi ý ngắn; bước cuối của Duyệt trước khi thu không lặp chữ "Xong"; dấu "·" không còn rơi mất ở chỗ xuống dòng; hàng người kể ở Kịch bản thoáng như hàng thoại. Các chữ này giống hệt trên bản web.
- Dải mờ ở mép trên các màn cuộn nhẹ hơn, và app nạp sẵn thêm phần mã của hàng lọc và trang sách: khởi động với thư viện 60 cuốn nhanh hơn khoảng 4 % và dùng ít bộ nhớ hơn khoảng 6 % so với 0.4.155 (đo trên máy thật).
- Cửa sổ mini (cửa sổ nhỏ khi rời app) giờ ghi tên sách và tên chương ở đáy bìa, giống cửa sổ mini trên máy tính; cửa sổ rất nhỏ, hay sách không có ảnh bìa (bìa tự vẽ đã in tên sách), chỉ còn tên chương.

## [0.4.160] - 2026-11-02

### Nhạc nền

- Bài nhạc tải đứt giữa chừng (mạng chậm hay chập chờn) không phải tải lại từ đầu: phần đã tải được giữ, lần sau app tải tiếp từ đúng chỗ đứt. Trước đây một bài 13 MB đứt gần cuối là mất trắng, chương sau tải lại từ 0 và cả chương không có nhạc. Đứt sau khi đã nhận được dữ liệu cũng không còn bị coi là mất mạng, nên nguồn nhạc không bị bỏ qua 5 phút và bài vẫn nằm trong hàng tải sẵn. Máy tính, bản web và điện thoại.

### Điện thoại

- Gửi file truyện từ điện thoại lên máy tính (Studio → Sách mới) chạy lại: trước đây mọi file đều bị từ chối "không phải TXT, EPUB, DOCX hay PDF" dù đúng đuôi .txt.
- Hàng thẻ của dự án Studio không còn xuống hai dòng trên màn hẹp, giờ cuộn ngang; hàng lọc thư viện có dòng riêng nên chữ "Xong" không còn bị cắt.
- Bàn phím mở không còn che chữ phía trên nút Tiếp; nội dung cuộn mờ dần dưới thanh trạng thái thay vì chạy dưới đồng hồ; nhãn "Giãn dòng" thoáng hơn.

### Kết nối giữa các máy

- Máy tính nhận yêu cầu gửi theo kiểu không báo trước độ dài (Studio từ xa, đồng bộ, giao diện trên máy) giờ trả lời rõ là thiếu độ dài rồi đóng kết nối. Trước đây nó đọc thành yêu cầu rỗng, báo một lỗi không liên quan, và phần dữ liệu còn sót lại có thể làm hỏng yêu cầu kế tiếp trên cùng kết nối.

## [0.4.159] - 2026-11-02

### Nhạc nền

- Bài nhạc mở đầu chương kế được tải sẵn ngay khi bạn bắt đầu nghe một chương, không đợi tới hai phút cuối, nên chương mới vào nhạc ngay cả khi nguồn nhạc chậm: trước đây bài 6 MB tải mất hơn ba phút thì đầu chương kế im chờ nhạc. Giọng đọc luôn được ưu tiên: app chỉ tải sẵn khi giọng đã đọc trước đủ 20 giây, và trên điện thoại lượt tải sẵn tạm dừng mỗi khi giọng tụt dưới mức ấy. Hai phút cuối chương, nếu bài vẫn chưa có thì app thử lại mỗi 15 giây. Điện thoại giờ cũng làm việc này như máy tính và bản web, nhưng không tải sẵn khi đang dùng dữ liệu di động tính phí.
- Sang chương mới, nhạc vào ngay từ câu đầu: app đã biết sẵn nhạc của chương kế từ lúc bạn nghe chương trước, không chờ hỏi lại lúc sang chương. Trước đây, trên điện thoại, khi bạn nghe liền vài phút thì câu đầu chương mới (có khi dài hơn 10 giây) thường không có nhạc. Máy tính, bản web và điện thoại.

## [0.4.158] - 2026-11-01

### Nhạc nền

- Điện thoại: nhạc theo cảnh của chương kế được tải sẵn khi chương đang nghe còn hai phút, nên chương mới vào nhạc ngay thay vì đọc một quãng không nhạc chờ bài tải xong (máy tính và bản web đã làm vậy từ trước).
- Nhạc của chương vừa mở vào sớm hơn tới 1,5 giây khi máy còn đang chọn bài: app hỏi lại sau 0,2 giây thay vì 1,5 giây. Máy tính, bản web và điện thoại.

## [0.4.157] - 2026-11-01

### Sửa lỗi

- Giọng đọc trực tuyến không còn đứng chờ trước một đoạn dài: luôn đọc sẵn đủ 20 giây phía trước thay vì một số đoạn cố định, nên mấy dòng thoại ngắn đứng trước một đoạn kể dài không còn làm đoạn dài được xin quá muộn (soát nghe "Tắt đèn": giọng im 3,45 giây chờ một clip 22 giây). Máy tính trước đây chỉ đọc trước đúng một đoạn. Cả máy tính, điện thoại và bản web.

## [0.4.156] - 2026-11-01

### Sửa lỗi

- Nhạc nền đầu chương không còn vấp: bài đã kêu trong lúc chờ câu đầu thì chạy tiếp, trước đây bị kéo về đầu bài nên nửa giây đầu nghe hai lần. Máy tính.

## [0.4.155] - 2026-11-01

### Giao diện

- Bản web: nút "Thêm nhạc của bạn" (Cài đặt) và các nút cuối hàng bài nhạc (tab Nhạc nền của Studio) thẳng mép chữ của cột như mọi nút đầu / cuối hàng khác.
- Dấu "·" không còn treo cuối dòng hay mở đầu dòng ở bất cứ đâu, kể cả dấu có sẵn trong tên sách: thanh bên trước đây để "Thành Phố Sương Mù ·" ở dòng trên và "Tập 2" ở dòng dưới. Máy tính và bản web; điện thoại đã đúng từ trước.
- Nhạc của tôi: nhãn sau công tắc đọc "Tự chọn · Có lời" thay vì "Tự chọn  Có lời" dính thành một cụm. Máy tính và bản web.

## [0.4.154] - 2026-11-01

### Giao diện

- Nhạc của tôi: công tắc "Tự chọn" đứng đầu dòng dưới tên bài, nhãn "Có lời" / "Chưa phân tích" theo sau - công tắc mọi bài thẳng một cột thay vì xô theo độ dài nhãn. Máy tính và bản web.

### Sửa lỗi

- Điện thoại: nghe chương phát qua mạng từ máy khác, mỗi lần giọng khựng lại chờ tải thì nhạc theo cảnh không còn tắt phụt rồi vào lại - nhạc chạy tiếp như trên máy tính; chờ quá lâu mà vẫn không có tiếng thì nhạc mới dừng.
- Mạng hỏng hẳn, giọng đứng chờ mà nhạc nền không còn kêu một mình tới gần bốn phút: giọng khựng quá 10 giây thì nhạc mờ xuống, giọng có tiếng lại thì nhạc lên lại đúng chỗ. Khe nối bình thường (dài nhất đo được 8,8 giây) không bị mờ. Cả máy tính, điện thoại và bản web.

## [0.4.153] - 2026-11-01

### Nhạc nền

- Nhạc của tôi: mỗi bài có công tắc "Tự chọn" (máy được tự chọn bài này cho các đoạn hay không) thay cho nút đổi chữ; dưới tên bài chỉ còn "Có lời" hay "Chưa phân tích" khi cần biết - trên máy tính (điện thoại không tự chọn nhạc riêng nên chỉ đổi chữ ghi chú). Cỡ tải Phân tích nhạc chỉ ghi một lần, trên nút, ở cả máy tính và điện thoại.
- Nhạc nền của cuốn: công tắc ghi "Bật" / "Tắt"; đoạn bạn cho im lặng ghi "Im lặng (bạn chọn)" thay vì gạch ngang tên bài; nút "Đổi bài" đứng thẳng một cột. "Mức nhạc nền" và "rõ lời" thay cho chữ dài cũ.

### Giao diện

- Hàng mở ra tại chỗ (Tìm hiểu thêm, các khối gập của Cài đặt) mang mũi tên xuống, lật lên khi mở; mũi tên ">" ở mép phải chỉ còn cho hàng đi tới trang khác. Máy tính và điện thoại.
- App máy tính: danh sách trong Cài đặt (như Nhạc của tôi) chạy hết bề ngang cột, thẳng mép với các hàng quanh nó.

### Sửa lỗi

- Nhạc nền không còn tắt phụt khi hết chương: tự sang chương sau thì nhạc chương cũ mờ dần trong lúc nhạc chương mới vào, hết sách thì nhạc mờ tắt. Bấm dừng vẫn dừng ngay như cũ. Máy tính và bản web; trên điện thoại lỗi chỉ gặp lúc hết sách, nay cũng mờ tắt.

## [0.4.152] - 2026-11-01

### Máy tính

- Bộ cài nhẹ hơn khoảng 2 MB: icon ở khay hệ thống nay viết thẳng cho Windows, không còn kéo theo thư viện giao diện Qt Widgets.

## [0.4.151] - 2026-10-31

### Máy tính

- App máy tính viết lại native bằng Qt Quick, không còn WebView: lúc nghỉ dùng ít RAM hơn khoảng một phần tư (giao diện 76 MB thay vì 113-119 MB), mở lại nhanh hơn. Bộ cài nặng hơn (khoảng 34 MB thay vì 20 MB) vì app mang thư viện của mình thay vì mượn WebView2 của Windows.
- App máy tính: nhạc nền tốn ít CPU hơn khi thu nhỏ.
- App máy tính: giọng đọc giữ đúng nhịp khi nghe trong khay và nhạc nền lặp lại.
- App máy tính hiện trong khung điều khiển nhạc của Windows (tên chương, bìa, phát/dừng, chương trước/sau, tua).
- App máy tính: đóng app không còn để lại tiến trình chạy ngầm sau khi đã phát nhạc nền WAV, FLAC, M4A hay Ogg.
- App máy tính: nhạc nền nối vào đúng chỗ của lời đọc khi bắt đầu và mỗi lần lặp lại, không còn trễ vài chục mili giây.
- App máy tính chỉ chạy một bản: mở app lần nữa (lối tắt, hay bấm đúp file khi app đang mở) đưa cửa sổ đang mở lên, không mở thêm bản thứ hai.
- App máy tính: bấm đúp file `.abook` mở thẳng trang sách, file `.abookproj` mở dự án trong Studio, cả khi app chưa mở lẫn đang mở.
- App máy tính tự kiểm bản mới khi mở; bấm "Cập nhật" thì tải, kiểm chữ ký của ABook, rồi cài và mở lại app. Gói không đúng chữ ký hay tên lạ thì không cài.
- Bộ cài: gỡ app có ô "Xoá cả dữ liệu" (thư viện ở chỗ khác vẫn giữ); file `.abook` / `.abookproj` mở bằng ABook, gỡ app thì trả lại app cũ đã mở chúng.

## [0.4.150] - 2026-10-31

### Máy tính

- Gỡ cài đặt có "Xoá dữ liệu" không còn đi theo liên kết thư mục (junction) bên trong thư mục dữ liệu: có liên kết thì giữ lại dữ liệu, không làm rỗng thư mục ở chỗ khác.

### Điện thoại

- Thêm các lời giải thích gập sau "?" như bản máy tính: Nhạc của tôi, Studio tạm dừng khi máy chạy pin, bảng chọn giọng, gợi ý người kể "tôi", chương chờ thu lại, khoá giọng trực tuyến.

## [0.4.149] - 2026-10-31

### Sửa lỗi

- App máy tính không còn chờ im lặng mãi khi máy không trả lời: việc nặng (giọng đọc, nghe thử giọng hay cách đọc, quét và tách nguồn, kể ngôi "tôi", tạo sách, dựng lại nhạc) im quá 100 giây, việc khác im quá 30 giây thì app gửi lại một lần rồi báo lỗi (giọng đọc báo "Giọng đang chọn đang không dùng được."); đoạn đang về chậm thì không bị cắt. Trình phát chờ âm thanh quá 215 giây cũng báo lỗi kèm "Thử lại"; app mở quá 60 giây chưa xong thì hiện lỗi kèm "Thử lại" thay vì đứng mãi ở màn mở.
- Giọng Edge và các lần tải (model giọng, nhạc, bìa, kết nối giữa hai máy) không còn treo khi mạng nhà có IPv6 mà IPv6 không ra được Internet (hay gặp sau khi mất điện, router lên lại): app thử IPv6 và IPv4 song song, dùng đường nào nối được trước, thay vì chờ hết hạn từng đường IPv6 rồi mới tới IPv4.
- Giọng trực tuyến (Edge, Azure, giọng dùng khoá riêng) không trả lời kịp thì app báo "Giọng … đang không dùng được." và thử lại sau, thay vì báo nhầm là mất mạng khi máy vẫn có mạng.

### Máy tính

- App máy tính: đồng hồ và các con số đếm đổi tại chỗ, chữ bên cạnh không còn xô lệch.

### Điện thoại

- Giao diện điện thoại viết lại hoàn toàn bằng Kotlin/Compose native, không còn WebView: mở nhanh hơn, nhẹ hơn, ít RAM hơn.
- Chữ trên điện thoại và máy tính giống nhau cho cùng một việc (vd "Chưa thấy thiết bị", "Huỷ tải", "Xoá khỏi thư viện", "Xuất sách nói",
  hẹn giờ "5 phút"); máy dò tự báo khi hai bên lệch chữ.
- Nút lùi / tới 15 giây trên widget màn hình chính cùng hình với trình phát: cung nông, số 15 nằm dưới, không chạm nét.
- Giọng có sẵn của điện thoại hiện tên "Tiếng Việt" (máy có nhiều giọng thì đánh số), không còn mã như "vi-vn-x-gft-local".
- Mạng nhà có IPv6 mà không ra được Internet (hay gặp khi mạng vừa có điện lại) không còn làm tải bìa, nhạc nền, gói tải thêm, giọng Edge, kiểm bản mới hay nối với máy khác đứng chờ hàng chục giây: điện thoại thử các địa chỉ song song và dùng địa chỉ nối được trước, thay vì chờ từng cái hết giờ.
- Điện thoại không còn chờ im lặng mãi khi máy tính đã ghép không trả lời: việc nặng (nghe thử giọng, quét nguồn, tạo sách, dựng nhạc) im quá 100 giây, việc khác (Studio từ xa, đồng bộ, tải sách) im quá 30 giây thì gửi lại một lần rồi báo "Máy chưa trả lời kịp."; lần tải đang về chậm thì không bị cắt. Trình phát chờ âm thanh quá 215 giây cũng báo lỗi kèm "Thử lại".

## [0.4.148] - 2026-10-28

### Làm sách

- Model xác định người nói từng câu lên bản mới (`abook-speaker:v2`): đúng người nói hơn khoảng 2,3 điểm trên 56 chương đo
  (81,4 so với 79,1), cùng tốc độ. Studio tự tải khi cập nhật.

### Điện thoại

- Nhạc nền chuyển sang chỗ nối vòng dựng sẵn đúng lúc cả trên máy thật chậm. Đo trên OPPO: 10/10 bài đổi tiếng liền mạch, lệch dưới 1 ms. Khi chỗ nối chưa dựng kịp, nhạc quay về cách lặp thường sớm ít nhất 2 giây nên không hụt tiếng hay im.
- Máy thiếu tài nguyên thu hồi bộ giải mã đúng lúc dựng chỗ nối vòng: nhạc nền thử dựng lại một lần thay vì bỏ chỗ nối.

## [0.4.147] - 2026-10-26

### Điện thoại

- Mở bảng tốc độ, hẹn giờ hay thêm tuỳ chọn trên màn Đang nghe không còn làm bìa co lại và cả màn nhảy lên; bảng chỉ trượt lên phủ trên.
- Màn Đang nghe nở ra từ chính thanh phát nhỏ (thu nhỏ thì thu về đúng chỗ ấy); bìa, tên chương, tên sách và nút phát bay từ chỗ cũ sang chỗ mới, đổi cỡ và đổi màu dần.
- Lướt sang tab khác: nội dung đang trượt không còn tràn đè thanh phát và thanh tab.

### Giao diện

- Bìa căn giữa theo chiều dọc ở mọi hàng (thanh phát, thư viện, thiết bị, thanh bên).
- Bấm Nghe tiếp / Tạm dừng không còn hiện khối đen trong nút khi chữ đổi.
- Nhãn nút, mục menu và lựa chọn gọn còn tối đa bốn chữ (như "Bỏ qua gợi ý", "Mở cài đặt", "Xuất lại M4B"); máy kiểm tự chặn nhãn dài quay lại.

## [0.4.146] - 2026-10-26

### Điện thoại

- Mở, thu nhỏ màn Đang nghe, xếp sách và mở trang đọc ít khựng hơn; giữ nguyên các chuyển động.

### Giao diện

- Thêm sách và Dự án mới mở thẳng hộp chọn file, bớt một chạm; huỷ hộp chọn thì vẫn còn chọn thư mục, dán đường dẫn hay kéo thả.

## [0.4.145] - 2026-10-26

### Điện thoại

- Mở danh sách con trong bảng của trình phát (như Giọng đọc) mượt hơn: màn Đang nghe chỉ co lại một lần khi bảng đã đứng, không đổi cỡ theo từng khung hình.
- Mở thư viện trên điện thoại không còn chờ ảnh ở xa dưới vùng cuộn hay hiệu ứng khung chờ đang khép.

### Giao diện

- Ô chọn trải hết cột như ô nhập; menu con thẳng mép menu cha; tiêu đề màn con hiện đủ chữ, bộ sách bỏ dải trống phía trên bìa.
- Sách đang tải chỉ hiện tiến độ một chỗ, trên bìa; dưới tên sách là nút Huỷ ngay chỗ nút Tải.

## [0.4.144] - 2026-10-26

### Điện thoại

- Mở app nhanh hơn khoảng 2 giây: màn chờ không còn đợi những hiệu ứng hiện dần mà nó đang che (đo trên máy thật: 4,2-4,9 s còn khoảng 2,2 s).
- Nút Nhạc nền của trình phát không còn thoáng hiện "Tắt" lúc vừa mở khi cuốn đang có nhạc.

### Giao diện

- Menu xếp sách của Thư viện và menu chọn chương của Kịch bản đánh dấu mục đang chọn bằng dấu tích đầu dòng như mọi danh sách chọn, thay vì chỉ đổi màu chữ.
- Tiêu đề các phần và mục gập mở thống nhất; hẹn giờ dùng lựa chọn chữ gọn, thanh đọc và kịch bản dùng cùng biểu tượng chuyển chương.
- Thông báo gọn với tối đa một nút; phần giải thích dài mở trong Chi tiết, chuyển chỗ nghe có nút Quay lại, lời báo lỗi xuống dòng cân đối hơn trên điện thoại.

## [0.4.143] - 2026-10-26

### Giao diện

- Bảng Thêm tuỳ chọn của trình phát: Nhạc nền và Giọng đọc trải hết bề ngang, giá trị bên phải ("Tắt", tên giọng) cùng một mép với các dòng khác; trên máy tính dòng Giọng đọc không còn tràn ra ngoài menu.
- Tên trong mọi danh sách chọn (giọng, hồ sơ người nghe, thiết bị Bluetooth) hiện đủ, xuống dòng thay vì bị cắt "…"; dấu tích luôn đứng đầu dòng; menu "…" của trình phát máy tính rộng hơn để "Nhạc của tôi" và tên giọng không gãy dòng.
- Màn Đang nghe trên máy tính: bỏ nút "Chương" và "Đọc theo" ở cột trái vì đã là hai tab của bảng bên phải.
- Icon cảnh báo của mọi dòng lỗi "Thử lại" và icon đầu các dòng có chú thích (xuất sách, Studio, sửa sách) đứng giữa dòng chữ đầu; nút "Tải" dưới thẻ sách của máy khác thẳng mép với tên sách và cùng dòng với "Đã tải".
- Thư viện, Studio và Cài đặt gọn hơn với các mục phẳng, vạch chia thẳng lề; nút nghe tiếp nằm đúng mép trang và thông tin chung không lặp trên từng hàng.
- Thiết bị trên điện thoại đưa việc kết nối lên trước, gập hướng dẫn và phần cài trên máy tính; các lựa chọn phân tích dùng tên dễ hiểu.

## [0.4.142] - 2026-10-25

### Giao diện

- Biểu tượng nốt nhạc có nét bo tròn hơn; trình đọc màn hình nhận đúng trạng thái mở/đóng của bảng tuỳ chọn trình phát.
- Cài đặt trên máy tính: nhóm đang mở sáng nền nhẹ, chữ đậm như thanh bên; nút "Đổi thư mục" thẳng mép với các nút khác.
- Căn mép đồng loạt: nút cuối hàng (Ghép thiết bị, nút chép, nút nghe thử ở Nhân vật) chạm đúng mép cột; nút Chọn ảnh bìa / Tìm bìa chung một mép; liên kết Dùng Bluetooth và Nhập địa chỉ máy tính thẳng hàng.

## [0.4.141] - 2026-10-25

### Giao diện

- Bỏ tính năng dấu trang (nút Đánh dấu, tab Dấu trang ở trang sách và màn Đang nghe, mục trong menu câu, phím B).
- Ô chọn cùng kích thước trên máy tính và điện thoại; hàng đang chọn dùng chữ nhấn và dấu tích, hàng đang phát giữ vạch tiến độ mảnh.
- Bảng điện thoại thống nhất tay nắm đóng và nút ở chân bảng luôn thấy; các quyết định duyệt nổi rõ hơn liên kết mở ngữ cảnh.

## [0.4.140] - 2026-10-25

### Giao diện
- Cài đặt dùng hàng mở rộng thống nhất, lựa chọn chữ gạch chân và nút chữ gọn; các cột thẳng mép trên máy tính.
- Thiết bị dùng danh sách phẳng, hướng dẫn ghép ngắn hơn và liên kết tải dễ mở hoặc chép; nút phụ bỏ viền trên cả điện thoại, máy tính và Studio.
- Hàng nút dưới tên sách và dưới Đang nghe: biểu tượng luôn nằm ngay giữa trên nhãn của nó, nút đầu và cuối hàng không còn lệch ra mép.
- Vạch chia giữa các dòng (bảng dự án Studio, kết quả Tìm trong sách) thụt theo chữ, không còn thò ra ngoài khung hai bên.
- Dấu "·" giữa các mẩu thông tin (tác giả · giọng · số chương · thời lượng) không còn treo cuối dòng hay đứng đầu dòng; dòng dài xuống hàng giữa hai mẩu. Tên sách có sẵn dấu "·" trong tiêu đề hộp thoại cũng không bị ngắt ngay ở dấu.
- Thư viện: sách ở máy khác hiện dấu máy tính nhỏ đầu dòng trạng thái, không còn nhãn đè lên tên sách trên bìa.
- Tab Nhân vật (trang sách và Studio): nhóm người có lời thoại đổi tên thành "Vai chính", đi cặp với "Vai phụ", không lặp lại tên tab.
- Sửa sách: "Tìm bìa…" giờ là một bước ngay trong hộp, có nút quay về "Sửa sách" (Back cũng về), không mở hộp thứ hai chồng lên.
- Máy tính: mọi hộp thoại rộng tối đa 560 px như chuẩn thiết kế (chọn giọng, tìm trong sách, xuất sách nói, thành phần sử dụng...).
- Màn đọc trên điện thoại: thanh điều khiển dưới trải thẳng lề chữ, chữ phía trên mờ hẳn trước khi chạm thanh, không còn lộ qua hai góc.
- Hẹn giờ tắt: một cách chọn duy nhất - bấm một mức (5, 10, 15, 30, 45 hay 60 phút) hay "Hết chương này" là đặt, mức đang hẹn sáng lên; bỏ bộ −/+ và nút "Đặt … phút" riêng. Bảng thấp hơn nên trên điện thoại vẫn thấy hàng tốc độ và hẹn giờ phía sau.
- Trình phát: chọn Nhạc nền hay Giọng đọc trong "Thêm tuỳ chọn" mở ngay tại chỗ trong bảng ấy (trượt xuống), không còn bảng thứ hai chồng lên; Back khép mục con trước rồi mới khép bảng.
- Thông báo ngắn lại: một dòng và tối đa một nút ("Hoàn tác" hay "Mở"), không còn dòng phụ lặp ý hay ba hàng cao gần nửa màn; thông báo lỗi vẫn giữ một dòng nói rõ lý do. Trên điện thoại thông báo nằm dưới thanh trạng thái, không che đầu tên sách.
- Menu "…" của trình phát: mỗi dòng chỉ một biểu tượng (Âm lượng, Thiết bị phát không còn hai loa / hai nút cast), việc khác nhau dùng biểu tượng khác nhau ("Đổi tên hồ sơ…" không còn trùng bút chì với "Sửa thông tin"); mục con trên máy tính mở thẳng mép với menu cha thay vì đè lệch lên.
- Chữ trong màn đọc và "Đọc theo" không còn dài gần 90 ký tự mỗi dòng: cột chữ giữ khoảng 66 ký tự ở mọi cỡ chữ, dễ đọc hơn trên màn rộng.
- Nhãn chữ hoa chỉ còn tên nhóm ngắn ("Edge", "Giọng của máy", "Tối qua"); phần mô tả ("trực tuyến, miễn phí", "không cần mạng", tên sách) xuống chữ thường nhỏ. Dòng dung lượng bản đọc không còn rớt "141 MB)." xuống dòng riêng.
- Đầu màn thống nhất: đổi tab Thư viện · Studio · Cài đặt thì tiêu đề không còn nhảy; mọi màn con có cùng một nút ← thẳng mép nội dung, tiêu đề sát sau; dải mất mạng, màn lỗi và Studio trống thẳng lề, không còn lặp "Chưa có dự án".
- Studio, đầu trang dự án: tên đứng đúng một chỗ ở mọi trạng thái, một dòng thông tin (trạng thái · số chương · độ dài) và thanh tiến độ mảnh; chi tiết như giọng kể, chất lượng, ngày tạo nằm trong "Chi tiết" ở menu "…". Hàng chương chỉ có dấu khi cần chú ý (hết "Đã xong" ở từng hàng), hàng chờ nói "Còn 5 việc trước".
- Studio: Nhạc nền và công tắc "Nhân vật tự kể", "Duyệt trước khi thu" là các hàng cài đặt với công tắc bên phải (không còn thẻ viền); Nhật ký là một danh sách với nút "Chi tiết kỹ thuật" thay tab lồng; tab và bộ lọc cùng một kiểu chọn. Hàng "Cần nghe lại" đặt câu lên trước, "Máy nghe ra" chỉ hiện khi khác câu, Ổn / Cần thu lại là hai nút chính. Chữ giống nhau ở mọi hàng (giọng đọc ở từng chương, "N câu nói", tên model phân tích) chỉ còn nói một lần hoặc không nói.

## [0.4.139] - 2026-10-25

### Mới
- Màu ấm như giấy cho cả app; chọn nền đọc Giấy, Ngà hay Đêm; tiếng chạm khẽ (tự im khi đang nghe) và rung nhẹ trên điện thoại, tắt được ở Cài đặt › Giao diện.

### Giao diện
- Đổi trang mượt hơn: trang cũ mờ đi ngay khi bấm, trang mới hiện vào theo hướng; không còn khựng một nhịp rồi mới chuyển, quay lại Thư viện không còn trang cao dần và nhảy chỗ cuộn. Đổi tab trong trang sách không còn mờ cả màn hình. Mở app: giao diện hiện dần, màn chờ điện thoại mờ đi thay vì biến mất.
- Lúc mở app hay vừa có dữ liệu, các phần của trang hiện ngay tại chỗ, không còn mọc cao dần đẩy lưới bìa xuống (nút "Thêm sách", thẻ Nghe tiếp, dòng danh sách). Quay lại tab Studio trên điện thoại không còn nháy khung chờ.
- Khung chờ chỉ hiện khi phải chờ quá 0,2 giây, ở mọi trang và cả lúc đổi trang; dữ liệu tới nhanh thì hiện thẳng nội dung, không còn chớp khung xám.
- Trên điện thoại, nội dung và Đang nghe không còn nằm dưới tai thỏ hay thanh điều hướng của hệ thống.
- Menu "…" của sách trên điện thoại: "Nhạc nền" mở ngay trong bảng, trượt sang một bước có nút "Quay lại"; Back lần đầu chỉ quay về danh sách.
- Thêm một lượt "không bật tắt cứng" khắp app: lỗi, danh sách trống, dữ liệu tới muộn, hàng thêm/bớt trong Studio, danh sách thiết bị và dấu chọn đều mờ hay mở ra tại chỗ; đổi bộ lọc thì nội dung cũ đứng yên tới khi có nội dung mới thay vì biến mất; nút phát / dừng đổi biểu tượng không còn nảy.
- Các bảng trên điện thoại thẳng một cột: mức nhạc, danh sách nhạc nền (mô tả dài ngắn cao bằng nhau), nút chân bảng Giọng đọc, lưới tốc độ và hẹn giờ; hàng Tốc độ · Hẹn giờ · Dấu trang · Chương và hàng Đọc · Tìm · Từ đầu · Thêm thẳng mép bìa; dấu › cuối dòng thẳng mép phải; màn đọc và chữ đọc theo mờ dần ở cả hai đầu khi cuộn.
- Mở và đóng Đang nghe trên điện thoại mượt hơn, không còn hiện lại Thư viện một khung rồi mờ vào lần hai.
- Hàng lọc Thư viện trên điện thoại (Tất cả · Nghe dở · Chưa nghe · Xong) cách đều nhau; chữ ngắn vẫn dễ chạm mà không đẩy khoảng trống lệch.
- Tab trang sách trên điện thoại chia đều bề ngang, chữ căn giữa; hàng lọc thiếu vài px thì tự co khoảng cách thay vì phải cuộn ("Xong" không còn bị che); thanh tiến độ trên bìa bo đúng theo góc bìa.
- Đổi tab, bộ lọc hay lựa chọn: gạch chân / ô sáng lướt từ mục cũ sang mục mới, nội dung trượt sang theo hướng mục vừa chọn (Thư viện, trang sách, Đang nghe, Studio, Cài đặt, màn đọc). Nút chọn giờ tự tắt thấp gọn hơn; các mục gập trong Cài đặt nối liền như một danh sách; hàng lọc Thư viện không còn cắt chữ "Xong" khi chữ hệ thống to.
- Studio căn thẳng chân chữ trong bảng chương; ô nhập và nút bên cạnh cao đều, mũi tên cuối hàng thẳng mép, nhãn người nói và các thẻ nhỏ có khoảng đệm đều hơn.
- Căn đều nét biểu tượng với chữ trong menu sách, thẻ buổi sáng; nút Bluetooth và nút quay lại Cài đặt thẳng mép nội dung, vẫn dễ chạm.
- Các bảng Giọng đọc, Nhạc nền, Dấu trang, bộ sách trên điện thoại thẳng mép với tiêu đề; nền của lựa chọn đang dùng phủ cả hàng, không dính sát chữ; dòng ghi chú không lặp tên bảng. Nút đóng ✕, mũi tên quay lại và số chương trong Studio thẳng mép chữ; số chương 10 trở lên không lấn ra ngoài cột.
- Menu "…" và các hộp Tốc độ, Hẹn giờ, Nhạc nền, Giọng đọc của thanh phát trên máy tính: mọi dòng cao bằng nhau, chữ, dấu ✓, nút −/+ và icon "Thiết bị phát" thẳng một mép.
- Màn Đang nghe: nút thu nhỏ, "…", chương trước / sau và hàng Tốc độ · Hẹn giờ · Dấu trang · Chương chạm đúng mép bìa; chữ đọc theo cuộn lên mờ dần dưới thanh tab, không còn chân chữ bị cắt. Ba tab Đọc theo, Chương, Dấu trang chung một mép chữ với nhau và với thanh tab.
- Thanh bên máy tính: icon Thư viện, Studio, Cài đặt thẳng mép logo.
- Menu và bảng "…": biểu tượng đầu dòng cách chữ đều nhau ở mọi dòng; "…" cuối hàng chương, mũi tên quay lại, nút đặt bìa, nút xoá dấu trang, mũi tên sang chương sau, biểu tượng báo lỗi và dấu "Đã tải" thẳng mép nội dung.
- Trình phát và dấu trang dễ đọc hơn, chỉ nhắc tên khi đổi người nói; thẻ buổi sáng, menu sách và hẹn giờ căn thẳng hàng, các nút trên điện thoại dễ chạm hơn.
- Tên sách không còn ngắt dòng ngay ở dấu "·"; ở trang sách thanh đáy điện thoại vẫn tô Thư viện; màn Thiết bị trên điện thoại dựng hai khối giống nhau, liên kết chữ cùng một kiểu và dễ chạm hơn.
- Menu sách, thêm sách và các bảng chọn của trình phát trượt từ đáy điện thoại, vuốt xuống để đóng; tốc độ đang dùng luôn được chọn, nút hẹn giờ dễ chạm; bảng tốc độ và hẹn giờ không che nút phát.
- Cài đặt trên điện thoại và máy tính chia nhóm bằng khoảng trắng, các hàng và nút căn thẳng mép; lựa chọn đang dùng rõ hơn, núm công tắc nằm gọn trong rãnh ở cả giao diện sáng và tối.
- Thanh bên gọn còn Thư viện, Studio và Cài đặt; dự án đang chạy/chờ có tiến độ, vùng tải dùng khung chờ, lỗi có thử lại và mất mạng hiện dải nhỏ.
- Thư viện mở lưới bìa và gom bộ sách; điện thoại có tab Studio, sách máy kia ở Thư viện và ghép máy trong Cài đặt › Thiết bị.
- Trang sách gọn lại: một nút chính “Nghe tiếp · Chương N” (hay “Nghe”), dưới là một hàng Đọc · Tìm · Từ đầu · Thêm; mọi việc khác nằm trong “Thêm”.
- Danh sách chương, nhân vật phẳng, không còn khung lồng khung; sách không chia phần thì chương hiện thẳng dưới tab.
- Màn Đang nghe: bìa lớn, nền nhuốm màu bìa, nút phát tròn màu nhấn giữa 5 nút; hàng Tốc độ · Hẹn giờ · Dấu trang · Chương; “Đọc theo” ở đáy.
- Nhạc nền, giọng đọc, âm lượng, danh sách dấu trang, quay lại chỗ vừa nghe và phát trên thiết bị khác vào menu “…”.
- Chữ, biểu tượng và viền đều đủ rõ (chuẩn AA) ở giao diện sáng, tối và cả ba nền đọc; ghi chú thông tin hết xanh dương, chỉ còn tông ấm; màn chờ, thanh trạng thái và thanh điều hướng trên điện thoại cùng màu nền với app.
- Thanh phát máy tính còn tối đa 6 nút: lùi · phát · tới, tốc độ, âm lượng, “…”.
- Màn đọc: chữ 20 px, giãn dòng 1,7; thanh đầu chỉ còn nút về và tên chương, không đè lên chữ; thanh điều khiển dưới mờ đi khi bạn cuộn đọc, chạm là hiện lại.
- Trang sách và màn Đang nghe căn thẳng hàng: các nút cách đều nhau, biểu tượng ở hai đầu thẳng mép với chữ, bìa lớn bằng bề ngang màn; tab Nhân vật, Lịch sử không còn khung lồng khung; dòng thông tin không rớt một chữ xuống dòng.
- Không còn chữ rớt một mình xuống dòng ở bất cứ đâu (tên sách trên bìa, mô tả trong Cài đặt, bộ chọn giọng).
- Thông báo gọn hơn: chữ trải đủ bề ngang, nút Hoàn tác / Ghi chú xuống hàng riêng, nút đóng nằm trong góc.
- Thẻ "Tối qua" buổi sáng phẳng: các mốc là hàng đơn giản, mốc gợi ý tô màu nhấn thay vì khung lồng khung.
- Tìm sách: dòng đếm nói số cuốn khớp ("1 trong 11 cuốn"); cuốn đang làm ở máy khác cũng được lọc theo ô tìm.
- Studio: danh sách dự án thành bảng gọn (tên · trạng thái · tiến độ · cập nhật), không còn khung lồng khung; "Mở dự án có sẵn", "Mở thư mục" và việc hiếm khác vào menu "…".
- Trang dự án: đúng một nút chính theo trạng thái (Bắt đầu / Tạm dừng / Tiếp tục / Nghe trong Thư viện…), mọi việc khác vào "…"; năm tab hay dùng, Kịch bản, Nhật ký và Duyệt trước khi thu vào "Thêm".
- Tạo sách nói một trang: chọn file rồi bấm "Bắt đầu"; giọng kể, chất lượng và cách bắt đầu gập dưới "Tuỳ chọn".
- Studio căn thẳng hàng: nút đầu trang cùng hàng với tiêu đề, bảng dự án và bảng chương thẳng mép hai bên, "…" hiện đúng chỗ cột Cập nhật khi rê chuột; thời gian còn lại không còn bị cắt; danh sách chương và các bước không còn khung lồng khung.
- Studio máy tính: Kịch bản đọc như một bản kịch (người nói · nút nghe · chữ sát nhau, hàng cao theo nội dung), chọn chương bằng menu của app và bộ lọc là chữ gạch chân; Cần nghe lại chỉ một kiểu nút và dấu chấm giữa đều nhau; chấm trên Nhật ký nằm đúng vạch; số đếm cạnh tên tab là số trơn thẳng chân chữ (cả điện thoại); danh sách chương khi thêm sách mờ dần ở mép dưới để biết còn chương cuộn tiếp.

### Sửa lỗi
- Back đóng mọi thông báo đang hiện (kể cả lời mời bật thông báo) rồi mới về trang trước; menu đang khép không chặn chạm bên dưới; đóng nhóm Cài đặt quay đúng một bước.
- Nội dung đổi trong hộp không còn hai lớp chữ chồng nhau; phần trống mờ dần thay vì biến mất; danh sách dấu trang trống hiện mượt; viền chọn ở đầu Thư viện không bị cắt.
- Lịch đêm đang lưu vẫn đọc được bằng trình đọc màn hình.
- Trình phát, đọc theo, bìa sách, tab và Cài đặt không còn đổi chữ hay hiện / ẩn cứng: tên chương, bìa, nút menu, câu và chữ đang đọc, thẻ Đang nghe dở, lời báo đều mờ chéo hoặc trượt mượt.
- Studio và các hộp trên máy tính không còn hiện / ẩn cứng: biểu mẫu mở tại chỗ trượt ra, trạng thái tải, menu và lỗi chương mờ dần; nhãn và mô tả gọn hơn; công tắc nối máy đổi tên thành "Kết nối Wi-Fi".
- Thêm sách trên điện thoại: nút cuối hộp luôn trong tầm, bàn phím không tự bật lên; gập nhóm trong Thư viện không làm nhảy chỗ cuộn.
- Nút lùi / tới 15 giây vẽ lại: số 15 nằm gọn trong vòng mũi tên, không còn đè lên nét.
- Thêm sách: "Thử lại" đọc lại đúng file vừa chọn; huỷ hay xoá lựa chọn thì lần sau không còn dùng nhầm file cũ.
- Màn đọc với chữ hệ thống to: nút Nghe co lại thay vì đẩy các nút khác ra ngoài; cuộn hay gõ phím trong menu không làm thanh điều khiển ẩn đi.
- Đồng bộ cài đặt giữa hai máy bền hơn: mục không rõ phiên bản bị bỏ qua thay vì ghi đè; nền đọc, tiếng chạm và rung cũng được kiểm giới hạn khi đồng bộ.

### Nhạc nền
- Studio đổi nhạc đúng chỗ cảnh đổi hơn: dùng chung cách chia cảnh với Nghe ngay (ít đoạn nhạc lệch không khí hơn, vẫn dưới 22 lần đổi bài mỗi giờ).

## [0.4.138] - 2026-10-24

### Sửa lỗi
- Giữ đúng phần chương đang xem khi sang file kế; Thư viện đổi số đếm, thông báo và kết quả mượt, giữ chỗ đang chọn; bước Thêm sách chỉ nhận thao tác khi đã hiện.
- Điện thoại: chia sẻ chẩn đoán chỉ đọc, không còn ghi đè hay sửa file chia sẻ; app mở lạnh nhiều lần liền không khởi tạo dữ liệu hai lần.

## [0.4.137] - 2026-10-24

### Sửa lỗi
- Nội dung và tiêu đề cũ chuyển mượt đúng vị trí khi thêm nhiều file sách, kể cả trong hộp và bảng đang cuộn.

## [0.4.136] - 2026-10-24

### Giao diện
- Tiêu đề hộp đổi mượt; Back đóng chú thích trước, giữ hộp bên dưới.
- Nhớ chỗ bạn vừa cuộn khi rời trang; lời nhắc “Sửa câu này” rõ việc hơn.
- Hiệu năng, Bộ nhớ và lời nhắc màn đọc gọn hơn; chi tiết lỗi chẩn đoán có phần mở rộng riêng.
- Biểu tượng, số đếm và nhãn nút đổi mượt hơn; thông báo nhập PDF ngắn và đồng nhất trên máy tính, điện thoại.
- Gấp bộ sách, nhóm chương/nhân vật, các bước Studio và chi tiết tạo sách để trang gọn hơn.

### Sửa lỗi
- Đóng Thêm sách giữ nền đúng lớp; chẩn đoán Android đọc được máy đã ghép và không báo lỗi khi trình phát bình thường.

## [0.4.135] - 2026-10-24

### Sửa lỗi
- Máy tính và điện thoại: nút trong hộp thoại và bảng trượt bấm/chạm được trở lại (ở 0.4.134, chạm vào nút làm hộp đóng luôn, ví dụ không chọn được file sách).

## [0.4.134] - 2026-10-24

### Kết nối
- Máy đã ghép nhớ tối đa 8 địa chỉ tới nhau (Wi-Fi nhà, Tailscale...) và tự chọn đường đang thông.

### Giao diện
- Máy tính và điện thoại: thông báo ngắn hơn, giữ cùng lời cho cùng lỗi.
- Phán quyết nghe gắn đúng câu khi duyệt nhanh; Back đóng từng bước đang mở. Nhóm giọng, màn tạo sách và thư viện gọn hơn, cập nhật trạng thái có chuyển cảnh mượt.
- Cài đặt gọn lại thành 7 nhóm (Giọng đọc, Nghe, Hẹn giờ ngủ, Giao diện, Thiết bị, Studio, Nâng cao), mỗi nhóm một màn riêng có dòng tóm tắt giá trị hiện tại; điện thoại có 5 nhóm, máy tính màn rộng hiện hai cột. Mục hiếm dùng và kỹ thuật chuyển vào Nâng cao.
- Điện thoại: nút Back đóng hộp, bảng hay màn đang mở trước, rồi về màn cha; chỉ thu nhỏ app khi đang ở Thư viện.
- Chữ trên các màn ngắn lại (khoảng 130 chỗ); giải thích dài về quyền riêng tư và an toàn dữ liệu gập sau nút “Tìm hiểu thêm”.
- Chuyển màn, mở/đóng hộp, bảng và mục gấp mượt hơn trên máy tính và điện thoại.

### Bảo mật
- Máy tính và điện thoại: cập nhật Tauri và thư viện Rust của bộ chuyển chữ thành âm vị để vá lỗi bảo mật.
- Điện thoại: cập nhật thư viện Android (giao diện, WebView, kiểm chữ ký).
- Máy tính: bộ FFmpeg và Git tải khi bạn cần đã lên bản vá lỗi bảo mật; FFmpeg chỉ tải đúng phần cần dùng (khoảng 36 MB).
- Máy tính: khi bạn đặt bìa hoặc xuất sách, app chỉ nhận ảnh JPEG, PNG, WebP, GIF hoặc BMP.
- Máy tính: cập nhật chứng chỉ gốc và thư viện ảnh/TLS để bạn tải và dùng bìa an toàn hơn.

## [0.4.133] - 2026-10-23

### Dữ liệu của bạn
- Hồ sơ nghe hỏng một phần trên máy tính hoặc điện thoại: app giữ nguyên bản gốc, báo rõ nơi giữ và tiếp tục dùng phần còn đọc được; sách không biến mất chỉ vì hồ sơ sai định dạng. File thông báo hỏng trên điện thoại cũng được giữ riêng, không chặn thư viện hay việc lưu dữ liệu đã giữ an toàn; máy tính sửa hồ sơ dưới cùng khoá với các lượt lưu khác.
- Máy tính: nhật ký chỗ nghe tạm bị chương trình khác giữ sẽ được đọc lại trước khi lưu, tránh mất chỗ nghe mới nhất khi bạn đặt dấu trang.
- Máy tính: nếu cửa sổ khác đang lưu dữ liệu quá lâu, app báo bạn thử lại thay vì ghi đè thay đổi của nhau.
- Chỗ đọc, chỗ nghe, chương đã nghe, tốc độ, giọng và dấu trang được gộp theo thứ tự thay đổi, tránh quay về bản cũ khi bạn chỉnh đồng hồ lùi; lượt lưu chỗ đọc đến muộn được báo rõ. Bản đồng bộ có phiên bản nhảy bất thường không đẩy hồ sơ của bạn tới mức kẹt lưu; danh tính máy không đi theo bản sao thư viện, và chỗ đọc lưu tạm có phiên bản hỏng vẫn giữ được vị trí hợp lệ.
- Máy mới hay vừa cài lại nhận đủ hồ sơ nghe dùng lâu năm; tên hồ sơ, hồ sơ đang chọn và lần chuyển hồ sơ không còn bị đảo khi đồng hồ một máy chạy chậm; dấu trang vừa hoàn tác xoá giữ nguyên trên cả hai máy; hồ sơ thiếu mốc giờ hay vừa dựng lại từ file hỏng vẫn đồng bộ bình thường.
- Máy tính: chuyển thư viện bị ngắt giữa chừng sẽ được hoàn tất khi mở lại, để hồ sơ và dấu trang đi theo sách. Nhật ký chuyển hỏng không chặn mở app: bạn có thể chọn hoàn tất, quay lui hoặc bỏ qua sau khi kiểm tra thư mục; nhật ký gốc vẫn được giữ lại.
- Điện thoại: trước khi ghi đè file sách, app giữ bền bản trước; nếu lần lưu bị hệ thống dừng, mở lại bạn tìm thấy bản trước trong Cài đặt → Bản lưu cũ. Chỗ lưu đã mất truy cập sẽ mời bạn chọn nơi khác, trước khi ghi vào URI cũ.

### Chẩn đoán
- Gói nhật ký có thêm tóm tắt cảnh báo phục hồi dữ liệu và tình trạng chặn lưu, không kèm nội dung hồ sơ hỏng.
- Nhật ký che thêm đường dẫn trên mọi ổ Windows, đường dẫn thư mục dùng chung và đường có khoảng trắng; vẫn giữ tên file mã nguồn và số dòng để tìm lỗi.
- Điện thoại: app ghi lại nhật ký những gì nó đã làm (phát, tải, xuất, chia sẻ, lỗi) vào một file bền, không mất khi app bị tắt hay điện thoại khởi động lại; lần app bị văng và lý do hệ thống tắt app gần nhất cũng được giữ lại.
- Điện thoại: Cài đặt có mục “Chẩn đoán” với “Xem nhật ký”, “Gửi nhật ký” (mở bảng chia sẻ để bạn chọn gửi cho ai, app không tự gửi đi đâu) và “Xoá nhật ký”. Nhật ký có tên cuốn đang nghe; app che các dạng khóa, mã ghép, đường dẫn riêng và địa chỉ IP nhận diện được. Bạn nên xem lại trước khi gửi.
- Máy tính: trang Máy tính khác có nút “Chẩn đoán” cho từng điện thoại đã ghép, hiện tình trạng (bản app, pin, mạng, việc nền, lần tắt gần nhất) và nhật ký, có nút “Lưu nhật ký”; đi được cả khi điện thoại ở mạng khác.
- Máy tính: Cài đặt có “Gửi nhật ký” - gói .zip nhật ký và thông tin máy tính để bạn tự gửi cho người sửa lỗi; bộ che áp dụng cả thông tin lỗi và thông tin máy.
- Điện thoại: nhật ký hệ thống chỉ giữ các nguồn media/hệ thống được chọn; bỏ log plugin và WebView. Báo cáo kẹp độ dài từng trường, số mục và tổng kích thước, kể cả khi thông tin sách bị hỏng.
- Điện thoại: chẩn đoán hiện tiến độ tải/xuất từ sự kiện việc nền đang chạy, giữ cả số mức quan trọng lúc bị tắt và dịch đúng TOP_SLEEPING/CANT_SAVE_STATE. Ghi nhật ký thường dùng luồng riêng, xoay file trong trần; báo cáo văng vẫn ghi ngay trước khi chuyển cho hệ thống.

### Điện thoại và hệ thống
- Điện thoại: Android dừng việc xuất hay việc tải sách sau 6 giờ thì việc đó kết thúc hẳn, không tự chạy lại ngay sau khi app đã dọn file dở; bạn chỉ cần bấm Xuất lại hay Tải để làm tiếp.
- Điện thoại: tải sách đã xong hay bị lỗi thì cuốn đó không còn bị coi là "đang tải" - bạn xoá được cuốn ấy và thông tin của nó vẫn được làm mới.
- Điện thoại: mở lại app đúng lúc việc xuất MP3, M4B hay sách nói vừa xong thì không còn hiện lại thanh tiến độ hay nút Dừng cho việc đã xong.

### Bảo mật
- Máy tính và điện thoại: sách do người khác gửi không còn làm máy bạn tự gọi một địa chỉ lạ chỉ vì hiện bìa trong thư viện; màu bìa không hợp lệ được thay bằng màu nền mặc định, ảnh bìa vẫn hiển thị.
- Máy tính: thư mục trong "Nguồn tải lên" là một liên kết trỏ ra ngoài thư viện thì thiết bị gửi sách từ xa không còn đọc hay ghi qua nó được, kể cả khi tách chương; app báo "Thư mục nguồn trỏ ra ngoài thư viện của bạn" và bạn chép file vào thư viện trên máy tính rồi gửi lại.
- Máy tính và điện thoại: khi bạn phát lên loa hay TV, cổng phát giới hạn số kết nối cả cổng và mỗi địa chỉ; kết nối gửi phần đầu quá chậm bị đóng. Sau khi mã truy cập hợp lệ, kết nối không ghi thêm được dữ liệu trong khoảng 5 phút trên máy tính hoặc 2 phút trên điện thoại sẽ bị đóng; chương dài vẫn tiếp tục khi thiết bị còn nhận dữ liệu.

## [0.4.132] - 2026-10-23

### Nghe ngay
- Máy tính: đổi giọng đọc khi các đoạn sau còn đang được đọc sẵn bằng giọng cũ thì đoạn nào về muộn bằng giọng cũ cũng bị bỏ, không còn nghe lẫn giọng cũ giữa lúc đã chọn giọng mới.
- Máy tính: "Làm trước" giữ chắc những đoạn đã làm sẵn cho đến khi bạn nghe tới chúng - nghe trực tiếp nhiều không đẩy chúng ra khỏi bộ nhớ đệm như trước; đoạn nào bạn đã nghe tới thì trở lại như đoạn thường, và phần giữ sẵn có trần để không chiếm hết chỗ.
- Máy tính: tua trước khi chương nạp xong thì nạp xong bạn đứng đúng chỗ đã tua, không về chỗ cũ.
- Máy tính và điện thoại: bấm "Thử giọng" cho giọng khác khi giọng trước còn đang chuẩn bị thì chỉ giọng bấm sau cùng được nghe, không còn hai giọng nói chồng lên nhau; bấm "Dừng" lúc còn đang chuẩn bị thì giọng ấy không tự vang lên sau đó.
- Máy tính: tải giọng trên máy mà đường truyền mã hoá bị đứt giữa chừng thì app thử lại và tải tiếp phần còn lại, rồi nói là mất kết nối thay vì báo "không ghi được vào ổ đĩa".
- Máy tính: tải giọng trên máy báo ngay nếu ổ đĩa không đủ chỗ cho phần còn phải tải (chừa lại một ít cho Windows), thay vì tải gần xong rồi mới hỏng.
- Máy tính: giọng VieNeu trong Cài đặt có nút "Gỡ" cho từng giọng (VieNeu, VieNeu Nano, bản tăng tốc) để lấy lại chỗ; bộ căn chữ dùng chung với phần tô chữ nên ở lại.

### Điện thoại và hệ thống
- Điện thoại: đang xuất MP3, M4B hay sách nói mà app bị đóng hoặc nạp lại, mở lại thì thanh tiến độ và nút "Dừng" vẫn còn, không phải đoán việc xuất đã chạy tới đâu.
- Điện thoại: xuất MP3 bị hệ thống dừng giữa chừng rồi làm tiếp thì ghi tiếp vào đúng thư mục đang dở, không tạo thêm "Tên (2)" bên cạnh.
- Điện thoại: bạn dừng việc xuất ở trình quản lý tác vụ của Android thì việc dừng hẳn, không tự chạy lại; Android 15 dừng việc xuất sau 6 giờ thì app báo rõ để bạn bấm "Xuất lại" làm tiếp.
- Điện thoại: tải sách về máy chạy nền như việc xuất sách - có thông báo tiến độ, nút "Dừng", tắt màn hình hay đóng app vẫn tải tiếp và mở lại thấy đúng tiến độ.
- Điện thoại: đổi cỡ chữ, chế độ tối hay xoay màn hình ở màn Studio không còn làm màn hình mở lại từ đầu.
- Điện thoại: chuyển sang máy mới hay khôi phục từ bản sao lưu không mang theo mã ghép nối và danh sách máy được chia sẻ; sách và chỗ nghe dở vẫn đi theo.
- Điện thoại: gói cài chỉ giữ tiếng Việt cho các chuỗi của hệ thống, nhẹ hơn.
- Điện thoại: trang chia sẻ thư viện chỉ nhắc cho ABook chạy nền khi máy thật sự chưa cho, và nói rõ vì sao.
- Điện thoại: biểu tượng thông báo của chia sẻ và phát lên loa dùng biểu tượng đơn sắc của ABook, và thông báo "Làm trước" bị kẹt lại sau khi app bị tắt giữa chừng được dọn đi, vuốt bỏ được.

### Đọc và nghe trên điện thoại
- Điện thoại: chữ đang đọc và hẹn giờ giữ đúng vị trí khi giọng đọc đang chờ hoặc tải đoạn tiếp theo.
- Điện thoại: “Nghe từ đây” và “Nghe từ câu này” vào đúng câu bạn chọn, kể cả khi cuốn sách dùng giọng khác.
- Điện thoại: dấu trang sách chữ giữ câu đang nghe cả khi bạn chưa mở văn bản hoặc đặt dấu từ màn hình khoá; vị trí chữ được giữ khi đồng bộ và hoàn tác xoá.
- Điện thoại: widget cỡ vừa có đủ nút lùi, phát/dừng, tới và hẹn giờ, kèm tên sách/chương; thu nhỏ vẫn giữ nút phát/dừng trọn vẹn, nới rộng có thêm bìa lớn.

## [0.4.131] - 2026-10-23

### Hồ sơ người nghe
- Hai máy tính ghép với nhau: chỗ nghe, dấu trang và ghi chú của bạn đi đúng hồ sơ của bạn ở máy giữ sách, không đè lên hồ sơ của người khác đang chọn ở đó; đổi tên hay xoá hồ sơ ở một máy cũng sang máy kia.
- Điện thoại làm máy giữ sách: máy khác đã ghép (máy tính hay điện thoại) đẩy chỗ nghe, dấu trang, tên và việc xoá hồ sơ của bạn lên đúng hồ sơ của bạn, không còn trộn vào hồ sơ người khác đang chọn trên điện thoại.
- Điện thoại ghép thêm máy tính (hay điện thoại khác) từ danh sách thiết bị: sau mỗi lần đẩy chỗ nghe, hồ sơ nghe vẫn ở đúng cuốn bạn đang mở, không còn tách sang một cuốn trùng mã hay sinh hồ sơ Mặc định mới.
- Điện thoại đang phát một hồ sơ mà máy khác xoá hồ sơ ấy: phát dừng và nạp lại ở hồ sơ còn lại, chỗ nghe cuối của hồ sơ đã xoá không bị ghi sang người còn lại hay đẻ hồ sơ mới; chỗ nghe, tốc độ, dấu trang, phiên nghe luôn ghi vào hồ sơ bạn đã mở lúc bắt đầu phát, kể cả khi bạn đổi hồ sơ ở màn khác.
- Điện thoại thấy đủ mọi hồ sơ nghe của cuốn mà máy tính đã tạo (không chỉ hồ sơ vừa đồng bộ và hồ sơ đang chọn); chọn một hồ sơ chưa từng tải thì điện thoại lấy chỗ nghe của hồ sơ ấy từ máy tính rồi mới nghe.
- Đổi tốc độ hay giọng đọc riêng khi đang nghe một hồ sơ: lưu đúng vào hồ sơ đang nghe (máy tính và điện thoại), không rơi sang hồ sơ người khác vừa chọn; hồ sơ đã xoá hay chuyển sang sách khác báo rõ thay vì ghi nhầm.
- Giọng đọc riêng của mỗi hồ sơ nhớ riêng trên cả máy tính lẫn điện thoại: hai người cùng nghe một cuốn không đè giọng của nhau, hồ sơ mới chưa chọn giọng đọc bằng giọng mặc định chứ không kế thừa giọng hồ sơ trước.
- Nhật ký đêm ("Tối qua bạn nghe tới đâu?") thuộc về từng hồ sơ: hẹn giờ ngủ của người khác trong cùng cuốn là một đêm mới, thẻ buổi sáng chỉ hiện đêm của hồ sơ bạn đang dùng, và lần lưu muộn không rơi vào hồ sơ khác (máy tính và điện thoại).
- Cuốn chỉ có một hồ sơ nghe: menu "Tuỳ chọn khác" có thêm "Đổi tên hồ sơ…" và "Xoá hồ sơ…" (trước đây phải tạo hồ sơ thứ hai mới đổi tên hay xoá được).
- Đánh dấu chương đã nghe, đánh dấu cả cuốn, thêm / sửa ghi chú / xoá dấu trang: ghi vào đúng hồ sơ đang hiện trên màn bạn bấm, kể cả khi cửa sổ khác hay máy kia vừa đổi hồ sơ; hồ sơ đã xoá hay chuyển sang cuốn khác thì báo “Hồ sơ nghe này đã bị xoá hoặc chuyển sang cuốn khác. Bạn hãy nạp lại sách.” thay vì ghi nhầm vào người khác (máy tính và điện thoại).
- Điện thoại: Cài đặt có mục “Bản lưu cũ” khi lần lưu sách bị hỏng giữa chừng và app phải giữ bản lưu trước hộ bạn; mỗi bản có “Lưu ra…” (chọn chỗ lưu) và “Xoá…” (hỏi lại, nói rõ không lấy lại được), Thư viện báo một lần khi có bản mới. Không có bản nào thì không hiện mục.

## [0.4.130] - 2026-10-23

### Hiệu năng

- Điện thoại ghép với máy tính có hàng trăm cuốn: danh sách thư viện từ máy tính mất chừng 10 giây mỗi lần (quá hạn chờ của điện thoại nên sách biến mất khỏi Thư viện) nay chỉ tính lại cuốn nào vừa đổi, lần hỏi sau gần như tức thì; máy tính dựng sẵn danh sách khi mở app nếu đã ghép điện thoại.
- Điện thoại: sách đã tải hiện ngay khi mở Thư viện, không chờ máy tính trả lời; sách nghe thẳng từ máy tính tự vào danh sách khi máy tính trả lời. Gói sách nghe thẳng lấy song song và có hạn chờ chung, không nối đuôi nhau.
- Điện thoại: “Tìm trong sách” đọc cả lô chương một lượt như máy tính (sách 2000 chương không còn hàng trăm lượt), cỡ sách trong Thư viện được nhớ thay vì đo lại cả thư mục mỗi lần, và mở Thư viện không làm lưu chỗ nghe chờ.
- Nghe lâu năm (hồ sơ nghe vài MB): lưu chỗ nghe mỗi 10 giây không còn ghi lại cả hồ sơ (hết ~0,3-0,7 giây CPU và ghi đĩa mỗi lần); tắt máy giữa chừng vẫn mở lại đúng chỗ nghe mới nhất.
- Sách rất dày (hàng nghìn chương): trang sách không còn tính lại tóm tắt, danh sách chương và dàn nhân vật mỗi vài giây khi sách không đổi.

### Nhạc nền

- Bấm Tạm dừng thì nhạc nền dừng theo ngay, kể cả khi bài nhạc vừa tải xong sau lúc bạn dừng giọng; đổi bài hay tua lúc đang dừng cũng không làm nhạc tự phát lại.
- Bài nhạc tải về cụt hay sai so với danh mục (từ nguồn gốc cũng như bản sao) không còn được giữ làm bài nghe; bài đã lưu sẵn mà sai kích thước hay nội dung thì tự bị bỏ và tải lại.
- Máy tính: nút Nhạc nền (bật/tắt và độ to) cũng có ở chương của dự án Studio ngay trong trình nghe, đổi ở đây là đổi luôn trong Studio.
- Máy tính: danh sách nhạc nền bị lỗi mạng không còn kẹt đến khi mở lại sách; app tự hỏi lại sau một lúc, ngay khi mạng về và khi sang chương khác, và báo “nhạc chưa tải được” trong lúc chờ.
- Điện thoại: hẹn giờ ngủ làm nhỏ dần cả nhạc nền cùng giọng đọc; huỷ hay gia hạn hẹn giờ thì nhạc về mức cũ.

### Xuất và chia sẻ

- “Lưu” hay “Chia sẻ” file .abook khi đã chọn “Nhạc của tôi”: sách mang theo đúng các bài bạn đã chọn (đủ file, đúng thứ tự, kèm tên bài và tác giả), máy mở sách nghe đúng các bài ấy dù kho nhạc của nó khác; chọn danh sách khác thì các bài ấy không đi theo.
- Điện thoại: “Lưu” không giữ được bản cũ để phòng hỏng thì dừng trước khi ghi, file đang lưu không bị thay; thiếu chỗ trống thì báo sớm kèm số MB cần; nếu lưu hỏng và bản cũ cũng chưa trả lại được thì bản cũ được giữ trong bộ nhớ của app và lời báo nói rõ nó nằm đâu.
- Phát ra loa, TV: chỗ nghe luôn ghi vào hồ sơ bạn đang nghe lúc bấm “Phát trên…”, kể cả khi sang chương khác hay ai đó đổi hồ sơ của cuốn trong lúc loa vẫn phát (máy tính và điện thoại).
- Bấm “Chương sau” liên tiếp khi loa, TV còn đang tải chương: mỗi lần bấm đi tới một chương, không còn nạp lại cùng một chương.
- “Nghe trên máy này” / “Nghe ở đây” chờ loa, TV dừng xong mới phát tiếng ở máy bạn (nút quay tròn trong lúc chờ); loa, TV không dừng được thì báo và giữ nguyên chỗ đang phát, không để hai nơi cùng ra tiếng.
- Cuốn có nhạc nền riêng đang bật: trước khi phát ra loa, TV có dòng báo “Loa, TV chỉ phát giọng đọc”, vì nhạc nền chưa phát được ở đó.
- Điện thoại phát ra loa, TV: bìa của cuốn hiện trên TV và trên khung điều khiển ở màn hình khoá; Tạm dừng một loa không làm khung điều khiển nhảy sang loa khác đang phát.

### Cài đặt và trợ năng

- Trang Cài đặt ở chữ rất to trên màn hẹp không còn tràn ngang: nút “Nhập nhạc của tôi…”, “Đổi thư mục”, “Thành phần bên thứ ba” và địa chỉ github xuống dòng gọn trong khung.
- Điện thoại: lõi nghe tự kiểm các lựa chọn hẹn giờ ngủ, lắc máy, tự lùi và lịch đêm — giá trị lạ (file hỏng, bản app khác ghi) về mặc định của riêng lựa chọn ấy, kể cả khi app được đánh thức từ tai nghe hay widget mà chưa mở giao diện.
- Điện thoại: giao diện sáng/tối cũng được máy nhớ riêng; bộ nhớ của app bị xoá hay hỏng thì lần mở sau vẫn giữ đúng màu bạn đã chọn.
- Máy tính: kéo thanh tua khi đang tạm dừng thì thanh tiến độ của điều khiển media Windows cũng nhảy đúng chỗ mới, không đứng ở chỗ cũ.
- Điện thoại phát ra loa, TV: nút Sau / Trước của tai nghe, đồng hồ, xe hơi tuân theo cài đặt “Nút tai nghe lùi/tới” (tới / lùi 15 giây) như khi nghe trên điện thoại; chọn hẳn một chương trong danh sách vẫn nhảy chương.

## [0.4.129] - 2026-10-23

### Nhập sách

- Tạo sách từ EPUB hay Word: bìa, trang bản quyền, mục lục và trang tên sách không còn được tích sẵn thành chương như một đoạn truyện; chúng hiện trong khung “trang phụ chưa chọn”, tích trang nào bạn muốn nghe (giống Nghe ngay).
- Một file TXT hỏng chữ (tải dở, lưu sai bảng mã) chỉ bị bỏ riêng nó, kèm tên file và cách sửa; các chương còn lại vẫn đọc bình thường thay vì cả thư mục báo lỗi tiếng Anh.
- EPUB hay Word hỏng giữa chừng (tải dở, lỗi đĩa) báo “không phải file thật hoặc bị hỏng, thử tải lại” và không kéo các file khác trong cùng lô chết theo.
- PDF: dòng tiêu đề chạy ở đầu/chân trang và số trang lặp lại không còn lẫn vào chữ chương (giống Nghe ngay đã tích sẵn bỏ); ghi chú về PDF gộp lại tối đa 6 dòng, không còn mỗi chương một dòng.
- File TXT cả truyện: đoạn văn mở bằng “Hồi…”, “Phần…” và kết bằng nháy cong (.” ?” …”) không còn bị nhận nhầm là tiêu đề chương (máy tính và điện thoại); “Chương cuối”, “Chương 5a” được nhận là tiêu đề.
- Hết chỗ trên ổ đĩa giữa lúc tách EPUB báo bằng tiếng Việt kèm cách xử lý, không để lại nửa cuốn; thiết bị ở xa không còn thấy đường dẫn trên máy tính trong các lời báo.
- File TXT dài hơn 4 MB: số chữ, ký tự và độ dài audio hiện dấu “~” (ước tính từ phần đầu) thay vì chỉ đếm 4 MB đầu mà không nói.
- Trang tạo sách trong cửa sổ app nhận file và thư mục kéo thả vào khung nét đứt, như Thư viện.
- Gửi từ thiết bị khác hay kéo vào trình duyệt nhận file tới 40 MB; file lớn hơn thì lời báo chỉ cách tách nhỏ hoặc mở ngay trên máy tính.
- TXT mã hoá tiếng Việt cũ (TCVN3, VNI) được nhận ra và báo (chữ đang vỡ, cách chuyển sang UTF-8); ABook không tự đổi chữ.

### Xuất và chia sẻ

- “Lưu thành…” không bao giờ ghi đè lặng lẽ lên một file có sẵn: tên đã có thì sách lưu vào tên trống kế tiếp (ví dụ “Tên (2).abook”) và app nói rõ.
- Điện thoại: “Lưu” vào file đã nhớ giờ dựng và kiểm gói trước, rồi mới ghi; lỗi giữa chừng (đầy ổ, mất kết nối) thì bản lưu trước vẫn còn nguyên thay vì file rỗng.
- Lưu dự án (.abookproj) mà nguồn đổi giữa chừng thì báo bằng tiếng Việt và giữ file xuất cũ, như khi lưu .abook.
- Mở lại cùng một file .abook đã có lớp sửa không còn bị báo “file hỏng” hay đòi thêm chỗ đĩa; cuốn có sẵn được mở lại luôn.
- Điện thoại: “Xuất MP3” có ô “Kèm nhạc nền” như “Xuất M4B”, cùng mức nhạc và ghi công; điện thoại không ghi được MP3 có trộn nhạc nên mỗi chương ra file .m4a (hộp nói trước), kèm bìa, danh sách phát và file “Ghi công nhạc nền”.
- Máy tính: sách nhận từ file .abook cũng có “Xuất MP3” và “Xuất M4B” như trên điện thoại.
- Dự án chỉ có chữ: lưu .abook không còn bị khoá, và hộp nói rõ gói sẽ mang những gì.
- Điện thoại: mở file .abook từ app khác qua “Chia sẻ” (kể cả khi file được gửi như tệp nhị phân hay zip); file không phải .abook thì báo rõ thay vì nhập hỏng.
- Ước cỡ file .abook tính cả câu mẫu giọng, bìa, kịch bản và dàn nhân vật; cảnh báo ổ FAT32 dùng đúng con số ấy.

### Cài đặt và trợ năng

- Giọng đọc: dùng phím mũi tên đổi “Tốc độ giọng trên máy” hay các thẻ tải giọng không còn làm giọng mặc định đang chọn bị đổi bậy; mũi tên chỉ đổi lựa chọn của đúng nhóm đang đứng.
- Lịch đêm, nhỏ dần, nghe thêm và dừng an toàn: file cài đặt bị sửa tay hay ghi dở (lịch thiếu giờ, số âm…) không còn làm lúc bấm nghe báo lỗi hay màn Cài đặt trên điện thoại không mở được; riêng cài đặt hỏng quay về mặc định và các cài đặt khác giữ nguyên, bản hỏng được giữ lại và báo (máy tính và điện thoại).
- Máy tính: “Đã đổi thư mục thư viện” chỉ hiện khi máy thật sự nhận thư mục mới; thư mục bị từ chối hay cài đặt không ghi được thì có lời báo lỗi bằng tiếng Việt kèm lý do.
- “Dọn bản đọc đã làm” hỏi trong hộp thoại: bàn phím vào được hộp, Esc là “Giữ lại”, đóng xong con trỏ về lại chỗ cũ.
- Chữ hệ thống to hay màn hẹp: các nhóm lựa chọn (Nhỏ dần, Mỗi lần nghe thêm, Tự tắt khi ngủ quên, Màu…) xuống hàng thay vì tràn ngang bắt phải cuộn.
- Máy tính: thêm công tắc “Tự lùi khi nghe lại” như điện thoại (theo từng máy); mô tả cũ ghi sai số giây lùi, nay đúng với cách app lùi.
- Điện thoại: ba ô chọn giờ của Lịch đêm đủ lớn để chạm (48 dp).
- Điện thoại: không lưu được thay đổi cài đặt thì báo ngay; lúc mở app, cài đặt ghi gần nhất ở phần nghe của app được ưu tiên hơn bản cũ trong WebView, nên một lần lưu hỏng không làm tuỳ chọn quay lại giá trị cũ.

## [0.4.128] - 2026-10-23

### Thư viện

- Đổi sang một thư mục thư viện khác không còn kéo chỗ nghe và dấu trang của sách này sang sách khác chỉ vì trùng tên thư mục; chỉ khi thư viện cũ thật sự đã dời đi mới đi theo.
- Thư viện mặc định đã từng có mà biến mất khỏi ổ giờ cũng được báo “Không thấy thư mục thư viện”, không tự tạo lại thư viện rỗng ở chỗ cũ.
- Xoá một cuốn đúng lúc có máy khác bấm Bắt đầu cuốn ấy không làm mất cuốn đang khởi động: lệnh đến sau bị từ chối.
- Đổi riêng tên, tác giả, người đọc hay tên chương của sách ở máy tính thì sách đã tải về điện thoại tự nhận tên mới, giữ nguyên bản thu; chưa nhận kịp thì hàng sách ở Tải sách có nút “Cập nhật tên”.
- Phần nối tiếp của một cuốn vẫn nằm đúng bộ khi bạn đổi tên nó, ở cả điện thoại và máy tính nhận sách từ máy khác; hết phần trước vẫn tự nghe nối sang phần sau.
- Tải sách trên điện thoại liệt kê cả phần tải dở và gói nghe thẳng đang chiếm chỗ, mỗi phần có nút “Xoá phần đã tải” (hỏi lại và Hoàn tác như xoá thường; đang tải thì chưa xoá được).
- “Nghe gần đây” trên điện thoại xếp theo lần nghe cuối, kể cả cuốn nghe thẳng từ máy tính.
- Hai ảnh bìa đặt liền nhau trong cùng một giây không còn hiện nhầm ảnh cũ; địa chỉ ảnh bìa đổi theo nội dung ảnh.

### Sửa lỗi

- Làm sách bằng nhiều tiến trình thu âm: nếu một tiến trình bị hệ thống tắt giữa chừng, lô đang thu không còn đứng chờ mãi - máy bỏ nhóm tiến trình ấy và thu lại các câu còn thiếu từng câu một, đúng giọng và đúng cách đọc đã định.
- Studio báo “đã cài” dù model Whisper, model phân tích truyện, bộ đếm token hay model căn chữ đã bị xoá: nay trang Studio nói đúng phần nào mất, và “Sửa Studio” bật Ollama của Studio lên, kiểm thật rồi chỉ tải lại đúng phần ấy. Lỗi “model phân tích không sẵn sàng” phân biệt Ollama chưa chạy với Studio đã mất model.
- Giọng ZeroTTS, Supertonic, VieNeu và model nghe nhạc đã tải nhưng một file bị cắt cụt hay hỏng không còn hiện “sẵn sàng”: nút ghi “Sửa giọng” và chỉ tải lại đúng file hỏng.
- Xuất MP3 / M4B mà ổ đích hết chỗ hoặc không ghi được thì báo đúng ổ cần dọn hay đổi thư mục, thay vì bảo file âm thanh hay ảnh bìa hỏng; lời báo kỹ thuật của FFmpeg giữ trong Chi tiết.
- Nhật ký phụ của lượt làm sách (events.jsonl, supervisor.log) bị phần mềm diệt virus giữ hay đĩa đầy không còn làm dừng cả lượt thu âm: máy thử lại, bỏ dòng nhật ký không ghi được, và trang sách báo bằng một dòng cảnh báo.
- Lỗi “database or disk is full” và “disk free … GB” được nhận là thiếu chỗ trên ổ đĩa: trang sách nói ổ chứa thư viện còn bao nhiêu GB và cần giải phóng thêm.
- Mở lại app rồi vào Studio không còn phải chờ máy kiểm lại từng file model giọng đã tải (gần 1 GB với ZeroTTS): kết quả kiểm được nhớ qua các lần mở, chỉ file đổi mới kiểm lại.

## [0.4.127] - 2026-10-23

### Sửa lỗi

- Hộp “Đổi giọng” chọn và nghe thử được mọi giọng ZeroTTS và Supertonic (trước đây bấm vào là báo lỗi, nút nghe mẫu không phát). Giọng lạ gửi tới sách mở từ file `.abook` bị từ chối ngay kèm lý do, không còn được ghi nhận rồi lặng lẽ bỏ khi áp.
- Tên giọng ZeroTTS và Supertonic hiện đúng tên (“Bảo Trang”, “Supertonic F1”) ở tab Nhân vật, dòng “Chờ áp dụng”, hộp “Áp dụng thay đổi” và hộp Gộp, thay vì mã nội bộ (“baotrang”, “F1”).
- “Gỡ” một giọng đã tải (Supertonic) giờ hỏi trước: nói bao nhiêu cuốn trong thư viện đang dùng giọng ấy, tên vài cuốn, và bao nhiêu câu chưa thu sẽ không đọc được tới khi bạn tải lại hay đổi giọng. Bạn vẫn quyết gỡ hay giữ.
- Điện thoại cũng hiện tên giọng ZeroTTS và Supertonic (“Bảo Trang”, “Supertonic F1”) ở tab Nhân vật và dòng “Chờ áp dụng” của sách mở từ file `.abook`, thay vì “baotrang”, “F1”.

### Đọc và nghe

- Chương vừa thu xong vào ngay hàng đợi; kịch bản làm mới khi bản thu hoặc mốc chữ đổi, giữ chỗ bạn đang nghe.
- Đổi gợi ý bỏ dòng khi đang nghe giữ chữ và tiếng khớp nhau đến lần nạp chương sau.
- “Tìm đúng câu” trên thẻ buổi sáng hiển thị đủ khoảng đã nghe qua nhiều chương và mở đúng chương bạn chọn.
- Chỗ đọc của bạn được lưu theo hồ sơ và đồng bộ giữa máy tính với điện thoại.
- Rời màn đọc hoặc ẩn app vẫn giữ ngay vị trí bạn vừa cuộn tới.
- Chỗ đọc mới hơn được ưu tiên; app báo và thử lại nếu chưa lưu được vào hồ sơ.
- Dấu trang và chỗ đọc tìm lại đúng đoạn sau khi bạn chọn bỏ dòng ghi công.
- Thêm hoặc xoá Nhạc của tôi cập nhật ngay hàng nhạc nền đang dùng.
- Các nút cỡ chữ có nhãn số rõ ràng cho trình đọc màn hình.

## [0.4.126] - 2026-10-23

### Đồng bộ và xuất

- Sách bạn đã tải trên điện thoại nhận được bản thu sửa, kể cả khi file mới cùng dung lượng; chỉ chương đổi cần tải lại. Nhập lại file `.abook` cập nhật bản thu và giữ chỉnh sửa, chỗ nghe của bạn; file cũ hơn sẽ hỏi trước khi thay.
- Sau khi bạn sửa và thu lại, mục Xuất nhắc những bản MP3, M4B hay `.abook` đã cũ để bạn thay bản đã chép hoặc gửi. Bạn có thể chỉ xuất lại các chương MP3 đã đổi; M4B cần dựng lại cả file.

### Liên kết hai máy

- Thư viện lớn (hàng nghìn chương) mở nhanh ở máy kia: app nhớ dấu của từng file âm thanh qua cả lần khởi động lại, không còn đọc lại cả thư viện mỗi lần điện thoại hay máy tính khác làm mới danh sách.
- Ghép lại cùng một máy sau khi đổi mạng (IP, tên `.local`, Tailscale) không còn tạo thêm một “máy khác” và mỗi cuốn hai lần: máy được nhận ra, chỗ nghe và sách đã tải giữ nguyên.
- Cuốn máy kia đã xoá hoặc bỏ khỏi kệ biến mất khỏi “Trên máy khác” nếu bạn chưa tải gì của nó; cuốn đã tải thì giữ.
- Một cuốn bị lỗi trên máy kia không còn làm cả thư viện của máy ấy “không trả lời”: cuốn hỏng bị bỏ qua, các cuốn còn lại vẫn hiện.
- Nghe thẳng một cuốn đang được làm: khi máy tính thêm chương mới, chữ “Đọc theo” của các chương bạn đã nghe được giữ lại, chỉ chương nào được thu lại mới tải lại.

### Sửa lỗi

- Câu mà máy nghe lại không kiểm được (quá ngắn, hay máy nghe ra một câu không thể có thật) giờ hiện ở nhóm “Chưa kiểm được” ngay trong “Cần nghe lại”, kèm lời nhờ bạn nghe bằng tai, và không còn hiện một đoạn “máy nghe được” bịa ra.
- Một câu chỉ còn một thẻ trong “Việc cần bạn”: khi máy vừa nghi người nói của câu ấy vừa nghi nó nói với chính mình, các lý do được gộp vào cùng một thẻ thay vì hiện hai thẻ cho cùng một câu.
- Hoàn tác một lựa chọn sau khi nó đã được gửi sang máy giữ sách (điện thoại hay máy tính khác tự gửi sau vài giây) không còn báo “đã được thay bằng một lựa chọn sau”: máy bạn nhờ máy giữ sách rút đúng lựa chọn ấy, và thông báo nói thật điều đó - nếu máy ấy đã đưa vào sách rồi thì bạn được báo là cần chọn lại ở máy đó.
- “Việc cần duyệt” và “Cần nghe lại” tự làm mới (mỗi 15 giây) khi sách đang chạy, cả con số trên nhãn tab: việc mới hiện ra mà không phải tải lại trang, và chỗ bạn đang đứng không bị xô.
- Thêm hay bớt file nguồn rồi bấm tạo ngay khi máy còn đang đọc lại nguồn không còn tạo ra cuốn thiếu chương vừa chọn: nút tạo hiện “Đang đọc nguồn…” và chờ máy đọc xong, trong lúc đó bạn vẫn chỉnh được các thiết lập khác.
- Đóng ABook khi đang cài Studio giờ dừng hẳn việc cài (không còn để tiến trình cài chạy ngầm không ai trông). Lần mở sau, nếu còn một lượt cài cũ chạy ngầm hay một cửa sổ ABook khác đang cài, bạn được báo rõ và chọn chờ hoặc “Dừng lượt cũ” thay vì cài chồng lên nhau.
- Cài Studio bị ngắt giữa lúc tải Whisper (mất mạng, bấm Dừng) thì “Cài tiếp” tải nối phần đã có, không còn tải lại cả file từ đầu.
- Gửi chương từ điện thoại hay trình duyệt có nút “Huỷ gửi”; rời trang cũng dừng gửi. Các file đã gửi được giữ lại và máy nói rõ đã gửi bao nhiêu trên tổng số.
- Xem trước nguồn đọc đúng file TXT lưu bằng Unicode (UTF-16) hay bảng mã cũ CP1258: tên dòng đầu, số chữ, số ký tự và dòng ghi công không còn ra chữ rác hay sai số.
- Thời gian làm sách ghi rõ là số tham khảo đo trên một máy khác; máy hay bộ phân tích khác thì chỉ cho khoảng rộng, không còn nhãn “Trên máy này” cho số không phải đo trên máy bạn.

### Nhạc nền

- Điện thoại: thêm tuỳ chọn thử nghiệm (mặc định tắt) cho nhạc nền lặp liền mạch hơn: chỗ nhạc quay lại đầu đoạn được nối chính xác từng mẫu thay vì mở thêm một trình phát; nhạc vẫn vào ngay như thường, chỗ nào chưa nối kịp thì tự dùng cách cũ.

## [0.4.125] - 2026-10-22

### Sửa lỗi

- Chấm cả nhóm câu “Cần thu lại” nhanh hơn nhiều với sách lớn (trước đây mỗi câu đọc lại cả sổ), và mở danh sách “Cần nghe lại” không còn âm thầm ghi vào sổ chấm.
- Mở file dự án của cùng một cuốn từ máy khác, hay áp từ điển cách đọc dùng chung, không còn có thể đè lên chỗ bạn đang sửa; việc bạn đã rút (đã huỷ “Thu lại”, đã hoàn tác một sửa) không sống lại khi gộp với bản của máy khác.
- Bảng “Cách đọc câu này”: đổi lời kể thành lời thoại thì chọn người nói bằng đủ cách như “Ai nói câu này” (tìm, người của chương, người khác, “Người mới…”); sửa cách đọc một câu có nút “Hoàn tác” như các lựa chọn khác, trên máy tính lẫn điện thoại.
- Yêu cầu máy không làm được (vd đổi người nói cho câu đang chờ thành lời kể) hiện thành thẻ “Yêu cầu bị từ chối” trong “Việc cần bạn” kèm lý do và nút bỏ; những yêu cầu chắc chắn bị từ chối giờ bị báo ngay lúc gửi.
- Tên và cách đọc bạn gõ được kiểm kỹ hơn: bỏ ký tự vô hình, quá dài thì báo thay vì cắt lặng lẽ, từ chối tên trùng người khác hay tên máy dùng (“Người kể”), và báo khi chữ cần đổi cách đọc chưa có câu nào trong sách; máy tính và điện thoại kiểm giống nhau.
- Bỏ một thay đổi đang chờ áp được bất cứ lúc nào, kể cả khi sách đang chạy (việc máy đã áp rồi thì được báo rõ), không còn bắt bấm Tạm dừng trước.
- Hộp thư thay đổi từ điện thoại: “Bỏ qua tất cả” hỏi lại trước khi bỏ, việc đã bỏ nằm ở mục “Đã bỏ qua” để khôi phục, và “Áp dụng” nói rõ việc nào không áp được.
- Tab Kịch bản tự làm mới khi máy vừa áp xong một yêu cầu của bạn, thẻ “đang chờ” không còn nằm lại; nút “Giữ của tôi” đổi thành “Giữ bản của bạn”.
- Khi bạn bấm Dừng, sách hiện “Đang dừng…” và khoá nút Tạm dừng lẫn Dừng cho tới khi dừng hẳn; bấm Tạm dừng lúc ấy được báo đúng là sách đang dừng, không còn nói “không đang chạy”.
- Khi tiến trình làm sách bị tắt đột ngột, trang sách hết báo “đang chạy” ngay (không đợi thêm hai phút), bấm Dừng trả lời “Sách đã không còn chạy” thay vì báo lỗi lạ, và nói rõ nguyên nhân khi máy sập; điện thoại phân biệt “bạn đã bấm Dừng” với “máy tính gặp sự cố”.
- Khi bạn bấm “Làm lại phân tích từ đầu” mà cuốn mới không tạo được (vd model phân tích không còn trong Ollama), bản dở vẫn nằm nguyên trong Studio; chỉ khi cuốn mới đã tạo xong bản dở mới đi vào Thùng rác.
- Khi máy chạy pin, bấm “Tiếp tục” hai lần hay bấm “Tiếp tục” lúc sách đang tạm dừng tay không còn làm sách dừng lại ngay; thông báo “Đang làm tiếp” luôn khớp với điều xảy ra, và nói rõ khi sách làm tiếp trên pin.
- Nút Tạm dừng, Tiếp tục và Dừng đổi trạng thái ngay khi bấm, không còn trễ vài giây; nếu lệnh không thành, trang tự làm mới.
- Điện thoại báo “Máy tính đang chạy pin, đã tạm dừng cuốn …” đúng lúc sách tạm dừng vì rút sạc, và máy tính cũng hiện thông báo trên màn hình Windows.
- Hộp Dừng giữa lúc phân tích nói đúng: phần đã phân tích được giữ nguyên nhưng làm tiếp từ chỗ dừng có thể ra cuốn khác, và mời bạn bấm Tạm dừng; lời khuyên khi gặp lỗi chỉ đúng nút chính của trang (“Làm lại phân tích từ đầu” khi phân tích bị ngắt).
- Cuốn xếp hàng sau một cuốn đang tạm dừng nói rõ vì sao chưa tới lượt và bạn cần làm gì.
- Khi sách đang chạy, Windows không tự cho máy ngủ giữa chừng (làm Ollama treo); tạm dừng, dừng hay xong là máy được ngủ lại như thường.

## [0.4.124] - 2026-10-22

### Sửa lỗi

- Khi bạn gỡ ABook, bộ gỡ đọc vị trí thư viện đã lưu và giữ cây chứa sách; app cũng ngăn bạn chọn thư viện trong các thư mục sẽ bị gỡ.
- Khi bạn có cuốn đang chạy, khởi động hoặc tạm dừng, Studio yêu cầu chờ làm xong trước khi cập nhật để giữ nguyên lượt phân tích.
- Khi bạn đổi tên bộ cài, lần nâng cấp giữa các bản có bộ gỡ mới vẫn nhận đúng chế độ nâng cấp và giữ Studio.
- Nếu bạn bị ngắt khi tải thư viện dùng chung, app giữ bản cũ và chỉ kích hoạt bản mới sau khi giải nén đủ các gói.
- Khi bạn tải giọng và công cụ âm thanh cùng lúc, các lượt tải dùng chung được xếp lần lượt để tránh tranh ghi file.
- Khi bạn nâng app hoặc Studio mất thư viện Python, app nhận ra phần cần sửa và dùng lại môi trường cùng các model đã tải.
- Khi bạn cài thư viện Studio, app kiểm hash từng gói theo bản khóa đi kèm và đối chiếu commit của thư viện Git trước khi cài.
- Khi bạn cài Studio, các model giọng phụ và Faster Whisper được tải theo phiên bản cố định thay vì thay đổi theo nhánh mới nhất.
- Khi máy chủ gửi file quá cỡ đã ghim, app dừng tải và dọn phần dở để tránh chiếm hết ổ đĩa của bạn.
- Khi điện thoại hết chỗ trong lúc giải nén gói, app nhờ bạn giải phóng bộ nhớ và giữ gói nén hợp lệ để thử lại.
- Khi bạn chưa tải xong giọng trên điện thoại, nút “Xoá phần đã tải” giúp lấy lại dung lượng và giữ runtime mà mô-đun khác còn dùng.
- Khi bạn cài Studio, trạng thái đã cài chỉ xuất hiện sau khi kiểm tra cuối cùng và lưu checkpoint thành công.
- Nếu không ghi được trạng thái cài Studio, app vẫn hiện lỗi và nhờ bạn kiểm tra chỗ trống, quyền ghi rồi bấm Cài tiếp.
- Khi đường dẫn của bạn có dấu nháy đơn hay ký tự đặc biệt, bộ gỡ truyền nguyên đường dẫn cho PowerShell và báo lỗi nếu không dừng được tiến trình.

- Khi bạn gửi gói sửa lớn qua mạng chậm, máy đã ghép có đủ thời gian gửi thay vì bị ngắt sau 30 giây.
- Khi bạn vừa nghe qua mạng vừa tải bìa và đồng bộ, app nhận nhiều kết nối hơn và tự thử lại lượt đọc khi máy kia tạm bận, giảm lỗi ngắt quãng.
- File sách hoặc dự án có mục nhận diện lớn bất thường bị từ chối trước khi đọc vào bộ nhớ, giúp bạn mở file an toàn trên cả máy tính và điện thoại.
- Khi bạn ghép máy hoặc đồng bộ, dữ liệu trả về quá lớn hay JSON lồng quá sâu bị từ chối sớm, tránh làm app hết bộ nhớ.
- Khi bạn tải sách từ máy khác, app dừng ngay nếu dữ liệu vượt cỡ đã báo hoặc giới hạn tải, kiểm chỗ trống trong lúc tải và giữ nguyên file cũ khi lỗi.
- Khi bạn mở Đọc theo cùng lúc trình phát tải chữ của chương, điện thoại không còn lưu nhầm file đang ghi dở; tải bị ngắt vẫn giữ bản cũ đầy đủ.
- Nếu danh sách máy đã ghép trên điện thoại bị hỏng hoặc tạm thời không đọc được, app giữ dữ liệu cũ và báo bạn thay vì ghi đè bằng danh sách rỗng.
- Đường dẫn trong sách từ máy đã ghép không còn có thể ghi sang thư mục sách khác của bạn trên điện thoại.
- Khi bạn mở sách từ máy đã ghép, đường dẫn lạ trong sách bị từ chối trước khi máy tính dò file hay truy cập thư mục mạng.
- Khi bạn tải sách từ máy đã ghép, mã sách không hợp lệ bị từ chối trước khi ghi vào thư viện điện thoại.
- Khi PDF không có lớp chữ hoặc có mật khẩu, app nói rõ bạn cần OCR, dùng bản đã mở khóa hoặc chọn TXT/DOCX để tiếp tục.
- Khi bạn nhập thư mục TXT có tên Unicode như ß/SS hay các dạng sigma, điện thoại xếp chương cùng thứ tự với máy tính.
- Khi PDF của bạn có ít trang chữ xen nhiều trang minh họa, app vẫn cho xem và nhập phần chữ, kèm số trang không trích được chữ.
- Trên điện thoại, các TXT có tên rất dài vẫn giữ tên chương và thứ tự theo tên gốc của bạn, dù tên bản chép tạm phải rút ngắn.
- Khi TXT của bạn bị cụt byte hoặc hỏng bảng mã, cả máy tính và điện thoại đều báo bạn lưu lại UTF-8 hoặc tải lại, không tự thay chữ bằng dấu �.
- Khi bạn nhập DOCX dùng kiểu tiêu đề tự đặt tên, kế thừa kiểu hoặc cấp dàn ý, chương được chia theo cấu trúc của tài liệu.
- Khi bạn nhập DOCX có một Heading 1 ở đầu, dòng ấy vẫn nằm trong sách, kể cả khi thông tin tài liệu ghi tên sách khác.
- Khi bạn nhập DOCX có theo dõi thay đổi, câu đã di chuyển chỉ được đọc một lần ở vị trí cuối cùng.
- Khi TXT của bạn có ký tự phân cách ẩn, các từ và tiêu đề chương vẫn được ngăn đúng, không còn dính chữ khi nhập.
- Khi bạn nhập DOCX, ngắt trang, ngắt cột và xuống dòng cứng không còn làm dính hai từ vào nhau.
- Khi bạn nhập light novel, tiêu đề ghép tập–chương, ngoại truyện, lời bạt, minh họa và phần có số được nhận riêng để bạn chọn chương trên cả hai nền.
- Khi bạn nhập sách, câu kể như “Hồi hai đứa còn học…” hoặc “Chương 1 này hay thật.” không còn bị cắt thành chương mới.
- Khi bạn chia TXT, dòng “Tập 2” sát tiêu đề chương đi cùng chương mở tập ấy ở cả Studio, máy tính và điện thoại.
- Khi bạn chia TXT trong Studio, các dòng mục lục không còn thành hàng loạt chương rỗng; điểm chia giống màn Thêm sách.
- Trên điện thoại, nếu một TXT trong thư mục không đọc được, bạn được báo đúng tên file và cách chọn lại; app không còn nhập thiếu chương âm thầm.
- Khi nguồn TXT hay thư mục chương đổi sau bước xem trước, bạn được yêu cầu xem lại trước khi thêm, tránh nhập nhầm chương theo hàng cũ.
- Khi bạn nhập PDF, dòng nghi là đầu/chân trang trở thành lựa chọn có thể tắt ở bước xem trước; câu lặp và câu khác nhau ở con số được giữ nguyên, bạn có thể xem lại cả số trang.
- Khi bạn chia TXT thành chương, phần mở đầu luôn được giữ và chọn sẵn, kể cả chỉ có một dòng giống tên sách; bạn bỏ chọn nếu không muốn đọc phần ấy.
- Khi bạn nhập DOCX, số gọi và lời chú cuối trang/cuối sách được giữ mặc định; bạn chỉ bỏ chúng khi chọn ở bước xem trước.
- Một file sách bạn bè gửi mà thông tin bên trong sai kiểu (thời lượng, số chương, phần...) giờ bị từ chối ngay lúc mở, kèm lời nhờ xin người gửi gửi lại, thay vì làm cả thư viện nghe không hiện được; có một cuốn hỏng thì các cuốn còn lại vẫn hiện bình thường.
- File sách bị nén bất thường (một mục nhỏ xíu giải ra hàng trăm MB) bị từ chối trước khi chép vào ổ đĩa của bạn, trên cả máy tính và điện thoại.
- Khi bạn mở cùng một file sách hai lần liền, lượt sau báo cuốn đã có thay vì báo lỗi quyền ghi sai.
- Khi bạn cập nhật một cuốn đang phát trên máy tính, app nói cuốn đang được mở hoặc đang phát và giữ nguyên bản cũ, không còn báo nhầm là thư mục chỉ đọc.
- File sách hỏng hay mã hoá, và file dự án làm bằng bản ABook mới hơn, giờ báo bằng tiếng Việt cần làm gì thay vì tên lỗi tiếng Anh; file sách không có manifest.json mở được trên cả máy tính lẫn điện thoại.
- File dự án chưa có chương nào hoàn thành, mở trên máy không có Studio, báo bạn mở nó bằng ABook Studio.
- File sách có hai mục chỉ khác nhau hoa thường hay dấu chấm cuối bị từ chối, vì Windows sẽ chép đè mục này lên mục kia và chương này phát nhầm giọng chương kia.
- Khi bạn mở lại file có cùng âm thanh nhưng mang tên khác, app nói tên trong file không được lấy và bạn đổi tên ở đâu.
- Trên điện thoại, nhập sách lớn không còn làm chậm việc lưu chỗ nghe; file zip tải dở báo "chép chưa xong" thay vì "không phải file sách", và bản chép tạm của lần nhập bị ngắt được dọn khi mở app.
- Nhạc nền nối vòng đúng phách, không còn nghe đánh đôi hay vang ở chỗ lặp, cả trên máy tính lẫn điện thoại.
- Trên điện thoại, nhạc nền biết chính xác đang phát tới đâu (trước đây số này chỉ cập nhật bốn lần mỗi giây), nên chỗ nối vòng không còn lệch tới một phần tư giây; bước tự chỉnh pha sau khi nối tạm tắt vì nó có thể làm bản lặp im chừng nửa giây.
- "Bỏ xếp hàng" chỉ bỏ cuốn khỏi hàng: nếu cuốn vừa được tới lượt và đã bắt đầu chạy, app báo cuốn đã bắt đầu chạy thay vì dừng nó giữa lúc phân tích.
- Khi điện thoại gửi sửa về cùng lúc bạn bấm sửa trên máy tính, hoặc bạn bấm "Áp dụng" trong hộp thay đổi từ máy khác, cả hai đều được giữ - không còn việc này nuốt mất việc kia.
- Điện thoại đổi ý và gửi lại cùng một sửa mới hơn thì bản cũ rời khỏi hộp thay đổi từ máy khác, nên bấm "Áp dụng" không đè bản mới bằng bản cũ.
- Khi danh sách yêu cầu của cuốn tạm bị chương trình khác giữ, nút sửa trên máy tính và gói sửa từ điện thoại báo "thử lại sau vài giây" thay vì lặng lẽ ghi đè mất các yêu cầu cũ.
- Bỏ một thay đổi chờ áp khi sách đang chạy: lời hướng dẫn nay đúng ("Tạm dừng", đợi báo "Đã tạm dừng"), bỏ được ngay khi sách đã dừng lại ở chỗ nghỉ, và trang sách có nút "N thay đổi chờ áp" ngay cả lúc đang chạy.
- "Hoàn tác" việc đổi người nói cho cả nhóm câu không còn bị từ chối vô lý chỉ vì trong nhóm có một câu vốn đã đúng người.
- Sửa một câu từ lời kể thành lời thoại kèm người nói chỉ tính là một thay đổi chờ áp, và bỏ nó là bỏ cả hai.
- Đổi người nói khi sách chưa phân vai xong báo đúng lý do ("chưa phân vai xong") thay vì bảo người ấy chưa nói câu nào.
- Hoàn tác hay xác nhận cả chương mà trục trặc giữa chừng nói đúng đã làm được bao nhiêu việc; toast "Áp dụng" từ máy khác nói đúng lúc nào máy làm theo trạng thái sách.
- Công tắc "Chờ tôi duyệt" không còn bị trả về giá trị cũ khi app đúng lúc báo sách phân tích xong.

## [0.4.123] - 2026-10-22

### Sửa lỗi

- Khi giọng dùng khóa riêng của bạn (Azure, FPT.AI, Google) bị từ chối hay hết hạn mức, ABook chỉ đọc tiếp bằng giọng Edge nếu bạn đã cho phép gửi chữ tới Microsoft; chưa cho phép thì đọc tiếp bằng giọng của máy, chữ không rời máy.
- Khi bạn đang nghe mà chọn một giọng trực tuyến chưa cho phép trong menu “Giọng đọc”, ABook hỏi trước rồi mới đổi giọng, không gửi chữ đi ngay như trước; trên điện thoại, nếu chưa cho phép thì giữ giọng cũ và báo bạn.
- Trên điện thoại, mở sách chữ từ Android Auto, widget hay nút tai nghe khi giọng trực tuyến chưa được bạn cho phép thì ABook dừng chờ bạn bấm Phát trong app, không tự gửi chữ đi; gỡ giọng đã tải mà giọng thay thế cần mạng cũng vậy.
- Trên máy tính, đóng sách hay chuyển chương ngay lúc chương đọc to chưa nghe lần nào còn đang chờ đoạn đầu không còn bị kẹt; chỗ nghe vẫn được lưu.
- “Làm trước” bằng giọng trực tuyến hỏi bạn cho phép trước khi gửi chữ các chương đi, và lời mời nói rõ chữ sẽ được gửi tới đâu.
- Khi bạn sửa chính tả ở một đoạn khác (hay chương được nối thêm đoạn) trong lúc đang nghe dở một chương đọc to, mở lại vẫn đúng đoạn và đúng chữ bạn đang nghe, không nhảy lệch.
- Trên máy tính, “Làm trước” gặp lỗi lạ (ví dụ ổ đĩa đầy) thì báo lỗi thay vì hiện “đang làm trước” mãi, và bấm làm việc mới không còn phải chờ tới 30 giây; bộ đệm giọng cũng dọn các file ghi dở của lần tắt ngang.
- Trên điện thoại, sau khi bạn sửa cách đọc của cuốn đang “Làm trước”, các đoạn đã làm theo cách cũ không còn được giữ mãi trong phần bộ đệm của “Làm trước”.
- Khi hai máy mỗi bên có hàng nghìn cách đọc riêng khác nhau, gộp lại không còn làm cuốn mất cả phần sửa của bạn (tên nhân vật, dòng bỏ, nhạc): ABook giữ đủ của máy này rồi lấy thêm của máy kia đến giới hạn.
- Chữ đang đọc được tô sáng đúng chỗ cả khi văn bản chương có ký tự khoảng trắng lạ (U+0085, U+001C-U+001F, U+FEFF).
- Trên điện thoại, hẹn giờ “hết chương” cho sách chữ dừng ở đầu chương kế như trên máy tính: sáng mai bấm Phát không phải nghe lại đoạn cuối chương vừa xong.
- Trên máy tính, cửa sổ ABook nhớ kích thước, vị trí và trạng thái phóng to của lần trước; nếu màn hình phụ cũ đã rút ra thì cửa sổ mở trên màn hình còn lại, không nằm ngoài màn.
- Trên máy tính, chỗ nghe của bạn chỉ được báo đã lưu sau khi ghi thành công; nếu chưa ghi được, app giữ bản chờ để thử lại và nói rõ lỗi.
- Khi bạn nghe cùng một cuốn ở nhiều tab hoặc cửa sổ, phiên cũ không còn ghi đè chỗ nghe của phiên mới.
- Khi bạn bấm chương trước / chương sau lúc đang dừng trên máy tính, app lưu chương mới ngay, máy khác mở sách thấy đúng chương ấy.
- Khi bạn tua lúc đang dừng hoặc đóng trang nghe, app gửi chỗ mới ngay; khi đang phát, app cũng lưu theo nhịp riêng dù sự kiện thời gian đến chậm.
- Khi bạn đổi sách hoặc hồ sơ nghe trên máy tính, lịch sử và thông báo “Quay lại chỗ cũ” của cuốn trước được gỡ.
- Khi bạn đóng app trên máy tính, cả lượt xuất file sách và lượt tạo sách nói từ sách chữ đều nhận yêu cầu huỷ trong cùng hạn đóng app.
- Nếu máy tính từ chối phát tiếng, bạn nhận được lời báo lỗi và có thể bấm Phát để thử lại.
- Khi bạn hẹn giờ ngủ trên máy tính, cả giọng đọc lẫn nhạc nền cùng nhỏ dần và trở lại âm lượng cũ khi bạn gia hạn hoặc huỷ.
- Hẹn giờ phút trên máy tính chỉ tính lúc tiếng đang tiến, nên bạn không mất thời gian nghe trong lúc chờ dữ liệu hoặc khi máy ngủ mà không phát tiếng.
- Khi bạn bấm Tạm dừng trên máy tính, lượt kiểm tra chỗ nghe hoặc chờ máy nguồn quay lại không còn tự phát sau đó.
- Khi bạn nghe sách chữ trên máy tính, thẻ media hệ điều hành nhận đúng tên sách và chương; đóng trình phát sẽ gỡ tên sách cũ.
- Giọng đọc mặc định bạn chọn trên máy tính được nhớ qua các lần mở lại app, kể cả khi địa chỉ cục bộ đổi cổng.
- Khi bạn nghe sách từ thiết bị khác trên máy tính và tải chương bị đứt, lần thử lại tiếp tục phần đã tải nếu sách có ghi dung lượng chương.
- Khi bạn mở file sách lúc trang máy tính còn đang khởi động hoặc nạp lại, kết quả được giữ tới khi trang sẵn sàng để mở sách hoặc báo lỗi cho bạn.
- Trên điện thoại màn nhỏ, menu "…" của trang sách không còn bị cắt mất các mục cuối ("Xuất sách nói (M4B)…", "Xoá khỏi điện thoại…"): menu nào dài hơn chỗ còn trên màn thì cuộn được, trên cả điện thoại lẫn máy tính.
- Khi bạn đóng app lúc có sách đang xếp hàng chờ làm (kể cả các tập sau của "Tạo nhiều tập"), hàng chờ vẫn còn khi bạn mở lại, kể cả khi app bị tắt ngang lúc chuẩn bị chạy cuốn kế; các cuốn tự bắt đầu lần lượt khi cuốn đang chạy xong. Bạn bấm chạy cuốn khác hay bỏ cuốn khỏi hàng đúng lúc chuyển lượt cũng không làm hai cuốn tự chạy cùng lúc hoặc chạy cuốn vừa bỏ; cuốn bạn đã xoá thì tự ra khỏi hàng.
- Khi bạn sửa ghi chú, đặt dấu trang hoặc đổi chỗ nghe trong lúc điện thoại chờ đồng bộ, lời đáp cũ giữ những thay đổi mới của đúng hồ sơ.
- Khi bạn xuất MP3 nhiều lần trên điện thoại, mỗi lần dùng thư mục mới “(2)”, “(3)” để giữ bản xuất trước.
- Khi bạn thêm ghi chú vào chỗ đã có dấu trang trống trên điện thoại, ghi chú được bổ sung và vẫn giữ lúc đặt dấu ban đầu.
- Khi bạn đặt dấu trang từ trình phát, điện thoại gộp các dấu trong phạm vi 5 giây cùng chương giống máy tính.
- Khi bạn hoàn tác xoá dấu trang trên điện thoại, dấu giữ nguyên mã và lúc đặt để đồng bộ không nhân đôi hoặc xoá lại nó.
- Khi bạn hẹn “Hết chương” trên điện thoại, tiếng nhỏ dần theo thời gian nghe thực ở tốc độ bạn đã chọn.
- Khi bạn bỏ bìa trên sách vốn không có bìa, điện thoại không tạo thêm thay đổi chưa gửi.
- Khi bạn nghe thẳng sách từ thiết bị đã ghép, điện thoại lấy lại bìa khi bìa của sách đổi.
- Khi bạn mở phần sửa sách có mã chương hoặc mốc nhạc dùng chữ số ngoài 0–9, máy tính từ chối giống điện thoại.
- Dấu trang bạn xoá trên điện thoại (hoặc trên máy tính đang nghe sách của máy khác) không còn sống lại trên máy tính sau lần đồng bộ kế.
- Khi bạn nghe sách nằm trên máy tính khác, các phiên nghe và đêm nghe cũng được gửi qua lại như với điện thoại, nên thống kê nghe ở hai máy khớp nhau.
- Khi bạn nghe tiếp chương đọc to sau khi app bị đóng hoặc bộ đệm bị dọn, app nhớ đúng đoạn và chữ đang nghe nếu văn bản chương còn khớp.
- Dữ liệu nghe của bạn được đồng bộ xuống bộ nhớ bền trước khi thay file; nếu JSON bị hỏng, app giữ riêng bản hỏng để có thể phục hồi.
- Khi app tắt ngang lúc bỏ bìa hoặc dọn phần sửa đã gửi, bìa của bạn chỉ được xoá sau khi phần sửa đã lưu xong, tránh chặn lần đóng gói tiếp theo.
- Khi bạn đổi hồ sơ nghe rồi điện thoại tắt ngang lúc đồng bộ, chỗ nghe của hồ sơ vừa rời vẫn được gửi lại đúng hồ sơ; trả lời cũ không xoá thay đổi mới đang chờ gửi.
- Khi điện thoại tắt ngang lúc bạn bật “Làm trước”, việc đã lưu tự được xếp lại khi mở app; cập nhật tiến độ không còn xoá checkpoint cũ trước khi ghi bản mới.
- Khi bạn cập nhật điện thoại và app bị tắt ngang lúc chuyển hồ sơ nghe, chỗ nghe và dấu trang vẫn được gắn lại khi mở app.
- Khi điện thoại hoặc máy tính bị tắt ngang sau khi nhận yêu cầu thu lại của bạn, gửi lại yêu cầu ấy không làm câu bị thu lại thêm lần nữa.
- Khi điện thoại bị tắt ngang lúc nhận hoặc đổi mã sách từ máy tính, hồ sơ nghe của bạn tiếp tục đi theo đúng cuốn khi mở lại app.
- Khi bạn chạy bộ cài bản mới trên máy tính, cuốn đang làm trong Studio không còn bị dừng giữa chừng.
- Khi điện thoại bị tắt ngang lúc bạn đang mở file sách, thư viện không còn hiện cuốn dở dang; bản cũ đang được thay thì trở lại, phần dở được dọn ở lần mở app sau.
- Khi điện thoại tự dừng việc xuất MP3, M4B hay sách nói của bạn (hết giờ chạy nền, thiếu bộ nhớ, kể cả Android 11 trở xuống không báo lý do), file đích và quyền ghi được giữ để việc xuất chạy lại; chỉ khi bạn bấm Dừng hoặc xuất thay lượt cũ thì lượt ấy mới bị huỷ.
- Khi máy tính bị tắt ngang lúc bạn xuất MP3, chương ghi dở được dọn ở lần mở app sau, và danh sách phát không còn bị cụt.
- Khi bạn đóng app trên máy tính lúc đang xuất, app chờ dọn Thùng rác và các lượt xuất trong cùng vài giây; ổ đĩa hay Thùng rác chậm cũng không giữ app mở quá lâu. Sách bạn vừa xoá mà chưa dọn xong sẽ được dọn tiếp ở lần mở sau.
- Khi bạn nhập sách đã gỡ khoá còn giữ thông tin quyền, chương có ký tự ngắt trang (từ Word) hay ký tự trống đệm vẫn mở được; ký tự điều khiển vô hình được bỏ trước khi lưu chữ, nên đọc lại không còn thành chữ rác.
- Khi bạn nhập EPUB dùng tên bảng mã như latin-1, l1, cp1252 hay x-sjis, máy tính và điện thoại đọc chữ thống nhất; bảng mã XML không được hỗ trợ như ISO-2022-JP hay HZ đều báo file hỏng.
- Khi bạn nhập EPUB có phần chữ hay bìa khai kích thước sai, cả hai nền tảng dừng đọc và báo rõ khi byte thực giải nén vượt giới hạn.
- Khi bạn nhập EPUB có chương UTF-16 không BOM, cả hai nền tảng đọc đúng chữ và không còn báo nhầm khoá bản quyền.
- Khi bạn nhập sách có XML hỏng (nhiều phần tử gốc, thiếu thẻ đóng hay chữ ngoài phần tử gốc), điện thoại từ chối giống máy tính; mục lục hỏng vẫn được bỏ qua để lấy tên chương từ chữ.
- Khi bạn nhập EPUB có chương bị chia thành hàng nghìn tệp nhỏ, các mảnh được ghép nhanh hơn và giữ đúng thứ tự chữ, kể cả chú thích cuối chương.
- Nút "Áp dụng" không còn tắt oan: nếu bạn sửa cách đọc hay người nói đúng lúc sách đang thu chương cuối, hoặc ngay lúc sách vừa khởi động, thay đổi ấy trước đây có thể chưa được áp mà bộ đếm vẫn về 0. Giờ máy áp chúng trước khi chốt "Hoàn tất", và nút chỉ tắt khi từng thay đổi đã thật sự được áp.
- Khi điểm lặp nhạc nền vượt cuối file thật, máy tính và điện thoại dùng cuối file để bạn nghe nhạc nối vòng đúng lúc.
- Khi nguồn nhạc trả về thân rỗng, điện thoại bỏ lần tải hỏng để bạn có thể tải lại bài, kể cả khi danh mục không ghi dung lượng.
- Khi bạn xuất MP3 hay M4B có chọn "Kèm nhạc nền", tên bài, tác giả, giấy phép và lời "đã chỉnh sửa" của nhạc CC BY đi cùng file: nằm trong thẻ ghi chú (từng chương MP3 ghi nhạc của chính chương ấy), cùng một file "Ghi công nhạc nền.txt" bên cạnh bản xuất trên máy tính; M4B trên điện thoại mang ghi công trong thẻ ghi chú. Bài không có tác giả không còn hiện chữ "by" trống.
- Nhạc nền không còn chọn bài mang giấy phép đòi ghi công mà danh mục thiếu tên tác giả, cả khi chọn tự động lẫn khi bạn ghim bài; máy tính và điện thoại cùng bỏ bài ấy.
- Điện thoại kiểm bài nhạc tải về đúng dung lượng và dấu vân tay danh mục ghi; bài tải cụt hay hỏng bị xoá và tải lại, thay vì nhạc im hay vấp mãi.
- Bài nhạc nền bạn ghim thay một bài cũ không còn thừa hưởng chỗ kết ("đuôi") của bài cũ nên không bị cắt hay dừng giữa chừng trên máy tính và điện thoại.
- Nhạc nền trên điện thoại không còn vọt lên to giữa chừng khi bài tải chậm; nhạc chọn theo cảnh trên điện thoại cũng tính độ phân tán riêng của từng bài như máy tính, nên chọn bài giống nhau ở cả hai máy.
- Khi bạn đóng sách trên điện thoại, nhạc nền được nhả hẳn thay vì giữ bài đang mở tới lần mở sách sau.
- Khi bạn bấm Cập nhật mà mạng đứng yên, quá 60 giây không thêm byte nào thì ABook báo bằng một câu dễ hiểu và trả nút về để bạn bấm lại, không còn kẹt ở “Đang tải bản mới…”; lời báo không còn chép chuỗi lỗi kỹ thuật.
- Cài đặt có nút “Kiểm tra bản mới” để bạn kiểm lại khi lần tự kiểm lúc mở app không có mạng; kiểm xong luôn có một lời (mới nhất, có bản mới, hay chưa hỏi được).
- Khi bạn tải tiếp một chương sách (hoặc một gói giọng, model) sau khi bị ngắt giữa chừng, máy tính và điện thoại chỉ nối tiếp nếu file bên kia vẫn là file cũ; file được dựng lại thì tải lại từ đầu, không còn thành file hỏng mà không báo. Điện thoại còn kiểm cỡ cuối so với cỡ sách ghi trước khi nhận file, nên file thiếu hay sai cỡ không bị coi là đã tải xong.
- Khi bạn tìm bìa trên mạng, lượt tìm có hạn 12 giây cho tất cả các nguồn, nguồn nào chậm thì được báo là chưa hỏi được; đóng hộp tìm là huỷ luôn lượt đang chờ.
- Khi bạn chọn một ảnh bìa trên mạng rồi đặt (hay bỏ) bìa khác, ảnh mạng về chậm không còn đè lên bìa bạn đặt sau; lúc ảnh đang về, nút bìa tạm bận.
- Khi tải ảnh bìa từ mạng không được, lời báo là “Chưa tải được ảnh này, bạn thử lại hoặc chọn ảnh khác” trên cả máy tính lẫn điện thoại, thay vì chuỗi lỗi kỹ thuật; ảnh xem trước lỗi thì không còn hiện ô trống bấm chọn được.
- Khi bạn bấm Huỷ lúc ABook đang tải giọng, model hoặc sách từ máy khác trên mạng chậm, việc huỷ được nghe sau mỗi 64 KB thay vì mỗi 1 MB.
- Khi sách lấy từ điện thoại có bìa mới mà lần tải bìa trước bị lỗi mạng, lần làm mới thư viện sau tải lại bìa, không giữ bìa cũ mãi.
- Khi bạn gửi phần sửa về máy tính khác xong mà ngay lúc ấy mạng đứt không lấy được bản mới, sách vẫn hiện tên và bìa bạn vừa sửa thay vì quay về bản cũ.
- Khi bạn chọn ảnh bìa có quá nhiều điểm ảnh (hơn 40 triệu, như PNG 8000×8000), ABook (máy tính và điện thoại) từ chối bằng lời nhắn thu nhỏ ảnh thay vì ngốn hàng trăm MB bộ nhớ; ảnh chụp bằng điện thoại cỡ lớn vẫn dùng được.
- Khi bạn tạm dừng hay rút tai nghe lúc nhạc nền còn đang tải bài, nhạc không còn tự phát lại riêng sau khi giọng đã dừng.
- Khi bạn bấm tạm dừng lúc app đang lấy chữ của chương đọc to, hay rút tai nghe, sách không còn tự đọc tiếp khi chữ về; chỉ mất tiếng tạm thời (có cuộc gọi, báo thức) mới tự đọc lại.
- Khi bạn tua lúc đang tạm dừng rồi hệ thống đóng app, mở lại vẫn đúng chỗ vừa tua.
- Khi điện thoại hết bộ nhớ lúc lưu chỗ nghe, app không còn dừng đột ngột: chỗ đã lưu cũ được giữ, bạn được báo một lần và app thử lưu lại ở lần sau.
- Đổi giọng đọc không còn bật lại "Tự lùi" mà bạn đã tắt.
- Nút Phát trên tai nghe cũng tự lùi vài giây như nút Phát trong app, đúng theo lựa chọn của bạn.
- Khi bạn đổi tốc độ nghe từ thông báo, tai nghe hay xe, thanh tốc độ trong app đổi theo.
- Nút "Nghe thêm" ở thông báo hẹn giờ ngủ chỉ hiện khi hẹn giờ còn chạy, và biến mất ngay khi bạn tắt hẹn giờ.
- Nút Phát của tai nghe và xe vẫn nghe tiếp đúng cuốn gần nhất sau khi app bị dọn khỏi bộ nhớ hay máy khởi động lại.
- Nút tai nghe, tự lùi, lắc hay úp máy, lịch ngủ, số phút nghe thêm và dừng an toàn giữ lựa chọn của bạn khi app khởi động từ tai nghe, widget hay xe; hẹn giờ ngủ đang chạy vẫn tính đến giờ đã hẹn và được khôi phục nếu chưa hết.
- Lời mời cho phép thông báo nói đúng điều bạn nhận được (báo khi sách xong, có việc cần duyệt, xuất MP3 xong); nút tạm dừng, tua ở màn khoá vẫn dùng được khi bạn không cho phép.
- Đổi sách hay giọng đọc trên máy lúc giọng VieNeu hay Supertonic đang đọc dở không còn làm app đứng chờ.
- Nếu audio nguồn thay đổi lúc bạn xuất .abook, máy báo rõ để bạn xuất lại và không công bố gói bị sai checksum.

- Khi bạn xuất .abook cả bộ qua Studio từ xa, việc chạy nền có tiến độ và mã job để nối lại, kể cả khi đóng trang rồi mở lại.

- Khi bạn huỷ xuất M4B lúc đang ghép cuối, FFmpeg được dừng, file dở được dọn và lượt xuất báo đã dừng.

- Bạn có thể huỷ xuất .abook cả lúc đang băm hoặc ghi gói; đóng ứng dụng cũng yêu cầu dừng và dọn file dở.

- Khi bản thu của câu đổi, phán quyết nghe cũ của bạn được giữ trong lịch sử và câu trở lại “chưa nghe”.

- Bạn có thể tải tiếp hàng “Cần nghe lại” sau 600 câu; bộ lọc “Chưa xem” và “Đã xem” áp dụng cho toàn bộ sách.

- Khi bạn đổi người nói cho nhóm hơn 2.000 câu, máy tính và điện thoại ghi đủ cả nhóm; thông báo dùng đúng số câu máy chủ đã ghi.

## [0.4.122] - 2026-10-22

### Sửa lỗi

- Khi bạn nhập EPUB còn khoá bản quyền (DRM) - của Apple, Adobe, Kobo, Readium LCP, kể cả khi sách không kèm mô tả mã hoá - mà chữ chương vẫn bị mã hoá, máy tính và điện thoại báo rõ lý do cùng cách dùng bản không khoá; sách đã gỡ khoá (vẫn giữ file thông tin quyền), sách có chương trống hay mở đầu bằng khoảng trắng lạ, và sách chỉ làm rối font vẫn đọc được, kể cả mô tả UTF-16 hoặc tên font có emoji.
- Điện thoại đọc mục lục và phần mô tả EPUB đúng như máy tính: file có chữ không giải được theo bảng mã của nó thì cả hai bỏ mục lục ấy và đặt tên chương theo chữ của chương, thay vì điện thoại hiện ký tự lạ trong tên chương; tên bảng mã viết kiểu khác (như utf8, latin-1) cả hai đều đọc được; bảng mã Nhật, Trung, Hàn mà ABook không đọc được thì cả hai báo file hỏng, thay vì máy tính báo lỗi khó hiểu.
- Nội dung XML lạ (khai báo entity) giấu ở bất cứ đâu trong EPUB, bảng mã nào, đều bị chặn trên máy tính và điện thoại để giữ an toàn máy của bạn.
- Khi sách mất file chữ, bạn thấy đúng số chương cần chép bù và hướng dẫn thêm lại file sách gốc; sách đủ audio vẫn được báo đủ chương.
- Khi bạn đóng hoặc nhấn Esc ở hộp thêm sách đang chọn hay đọc file (hay rời màn hình ấy), lựa chọn, bản xem trước và lỗi trả về muộn không còn hiện lại; mở file .abook trả muộn cũng không tự chuyển trang, nhưng cuốn đã mở xong vẫn hiện ngay trong thư viện của bạn.
- Khi bạn đổi tên sách, tên chương hoặc bìa lúc đang nghe, thanh phát và thẻ media hệ điều hành cập nhật ngay trên máy tính và điện thoại; mở sách nghìn chương trên điện thoại không còn khựng, và đổi tên lúc đã nghe hết sách vẫn giữ khối “Hết sách”.
- Khi bạn quay lại Thư viện, danh sách nhớ chỗ cuộn theo bộ lọc và cách sắp xếp, kể cả thư viện nhiều sách.
- Khi bạn hoàn tác xoá sách mà chỗ cũ đã có cuốn khác, sách được khôi phục vào thư mục tên còn trống cạnh đó (lời báo nói tên thư mục mới) và mang theo chỗ nghe, dấu trang, tốc độ, giọng đọc, chỗ đang đọc chữ; cuốn mới thêm vào chỗ cũ không nhận nhầm những thứ ấy và vẫn lưu được chỗ nghe của nó. Bạn xoá một cuốn, thêm cuốn mới cùng tên rồi xoá luôn cuốn ấy và hoàn tác cả hai thì cuốn cũ về đúng chỗ của nó, giữ nguyên những gì của nó. Dự án là một phần của bộ nhiều phần thì vẫn chờ bạn bỏ cuốn kia rồi hoàn tác, để các phần không nối nhầm.
- Khi bạn xoá nhiều cuốn liên tiếp, một thông báo Hoàn tác chung giữ các cuốn còn hạn trên máy tính và điện thoại; gạt thông báo đi là bỏ hoàn tác những cuốn ấy, và nút Hoàn tác không còn biến mất khi lần hoàn tác trước báo lỗi hay khi bạn xoá cuốn kế ngay lúc thông báo cũ đang tắt.
- Khi bạn đóng hoặc xoá cuốn đang nghe, thông báo “Quay lại chỗ cũ” của cuốn ấy cũng được gỡ.
- Khi bạn mở tab Chương của sách hàng nghìn chương, danh sách chỉ dựng phần gần màn hình và chương bạn đang nghe.
- Lời lỗi nhập sách đứng riêng bắt đầu bằng chữ hoa trên máy tính và điện thoại để bạn dễ đọc.

## [0.4.121] - 2026-10-22

### Nghe ngay

- Khi bạn nghe bằng giọng trên điện thoại, đầu chương được giữ theo lịch dự đoán từ các khúc đã đo để bớt khựng sau chuỗi đoạn ngắn; chưa đo trên máy thật.
- Lịch giữ đầu chương được tính ở nền nên bạn không còn bị khựng giao diện lúc mở chương dài (máy tính đo 20-68 ms cho chương 12 nghìn ký tự, điện thoại chậm hơn nhiều lần).
- Khi bạn đổi giọng lúc đầu chương còn đang chuẩn bị, chỗ ấy được đọc lại ngay bằng giọng mới, và nếu chữ chương còn đang tải về từ máy giữ sách thì bạn vẫn nghe tiếp đúng chỗ đã chọn chứ không bị đưa về đầu chương (cả khi bấm Thử lại sau lúc tải chữ hỏng); một đoạn đọc hỏng trong lúc giữ đầu chương không còn bị phát hai lần.
- Khi bạn nghe giọng trên máy mà màn hình tắt, điện thoại được giữ thức trong lúc đọc đoạn bạn đang chờ; chưa đo trên máy thật.

### Sửa lỗi

- Vai phụ giữ đúng giới và tuổi khi lượt xác định người nói chỉ đổi dạng nhãn của cùng vai trong cùng chương; sửa lỗi từ 0.4.119 khiến bạn có thể nhận giọng chưa rõ giới.
- Nếu model chưa sẵn sàng lúc hoà giải nhân vật, khi bạn làm tiếp app thử lại bước này trước khi xác định người nói và phân vai.
- Khi bù độ to hoặc hoàn tất clip bị lỗi, luồng giọng trên máy được đóng cả trên máy tính và điện thoại, tránh gửi thêm tiếng sau khi bạn đã nhận báo lỗi.
- Khi clip đã xong hoặc bị bỏ, app huỷ hẹn giờ phát còn chờ trên máy tính và điện thoại, tránh giữ tài nguyên khi bạn nghe lâu hoặc chuyển đoạn nhiều lần.
- Khi bạn cài bằng script Windows, setuptools được giữ dưới bản 82 để pyworld vẫn nạp được.

## [0.4.120] - 2026-10-21

### Thư viện

- Nâng setuptools 81.0.0 để vá CVE-2025-47273 mà vẫn dùng được pyworld; ctranslate2 4.8.3 sửa treo khi tắt trên Windows; cryptography 50.0.2, vitest 5.0.5, vite 8.3.5, plugin-react 6.1.2, react-query 5.104.5, Kotlin 2.4.21 và WorkManager 2.12.0 cập nhật bảo mật và sửa lỗi.

## [0.4.119] - 2026-10-21

### Sửa lỗi

- Khi bạn làm tiếp giữa lượt xác định người nói, các chương đã xong giữ nguyên nhãn đã chốt.
- Vai phụ cùng mô tả ở hai chương khác nhau không còn bị gộp thành một người khi bạn tạo sách.
- Câu được sửa người nói lấy giới và tuổi theo người mới, giúp bạn tránh nhận giọng của người cũ.
- Khi bạn cài bằng script Windows, bộ đếm token của model người nói được cài sẵn để sách chạy hết pha phân tích.
- Nếu Ollama mất kết nối lúc kiểm model người nói, app thử kết nối lại để bạn làm tiếp; model đổi nội dung vẫn bị chặn.

## [0.4.118] - 2026-10-21

### Nghe ngay

- Giọng trên máy (Supertonic, VieNeu) không còn bắt bạn ngồi im khi khúc đầu của đoạn kế đã đọc xong: trước đây máy giữ khúc ấy lại tới khi chắc phần còn lại theo kịp, giờ hễ bạn hết tiếng là nghe ngay. Trên OPPO, Supertonic bản nhanh, đang sạc: lặng sau tiêu đề chương từ 4,0 và 11,0 giây xuống 0 và 2,0 giây, trước một đoạn dài từ 9,1 xuống 3,7 giây; VieNeu Nano sau tiêu đề từ 13,1 xuống 3,5 giây. Trên điện thoại, VieNeu Nano giờ cũng được chờ thêm tối đa 1,5 giây lúc mở chương (trước đây máy tưởng nhầm Nano đọc chậm hơn bạn nghe nên bỏ qua, để bạn im 4,1-4,6 giây sau tiêu đề). Tiếng đọc không đổi một mẫu.

## [0.4.117] - 2026-10-21

### Nghe ngay

- Giọng Supertonic (bản "Nhanh hơn") và VieNeu Nano đọc nhanh hơn khi bạn đang cắm sạc: trên OPPO một khúc 64 chữ của Supertonic từ 3,1 giây xuống 2,5 giây, khúc 128 chữ từ 5,1 xuống 4,5 giây; Nano khúc dài từ 4,7 xuống 3,7 giây; tiếng đọc không đổi một mẫu. Chạy pin thì giữ như cũ để không tốn pin. Máy tính chạy Supertonic nhanh hơn 10 đến 15% khi cắm điện.

## [0.4.116] - 2026-10-21

### Phân tích truyện

- Sau khi phân tích xong cả truyện, app hỏi lại từng câu thoại và nội tâm "câu này ai nói" bằng một model nhỏ riêng (`abook-speaker:v1`, cài cùng model phân tích, thêm khoảng 4,3 GB trên đĩa), nên nhiều câu được giao đúng người hơn: trên 56 chương thử, độ đúng người nói theo giọng nghe tăng khoảng 5 điểm (từ 73,96 lên 79,00), đổi lại thời gian làm sách dài thêm khoảng 6% (chừng 1 phút mỗi chương). Màn dự án ghi bước này là "Xác định người nói từng câu", có số chương đã xong và thời gian còn lại. Sách mới giờ phân tích bằng model phân tích v5 (`abook-analyzer:v5`, đúng người nói hơn v4 khoảng 4 điểm trên 19 chương thử), và chỉ sách phân tích bằng v5 mới có bước này; sách đã làm giữ nguyên model của nó.

## [0.4.115] - 2026-10-20

### Nhạc nền

- Nhạc nền ít quay lại bài vừa nghe: bài nối tiếp khi một bản hết giữa cảnh giờ cũng được tính là "vừa nghe", nên các chương sau tránh nó. Trên bộ 22 (68 giờ nghe), số lần một bài quay lại trong vòng 1 giờ giảm từ 0,57 xuống 0 mỗi giờ; đổi bài vẫn khoảng 17 lần mỗi giờ, nhạc lệch hẳn không khí từ 7,7% lên 8,0% thời gian nghe. Máy tính và điện thoại cùng đổi.

### Nghe ngay

- Giọng Supertonic trên điện thoại: mỗi khúc làm xong sớm hơn một chút vì bước cắt khoảng lặng đầu cuối nhanh hơn 4 đến 15 lần (máy ảo: khúc 7 giây từ 41 xuống 3 mili giây, khúc ngắn dưới 1 giây từ 4,5 xuống 1 mili giây; âm thanh không đổi một mẫu). Phần còn lại của 1,3 giây cố định mỗi khúc là tính toán của model, không cắt được mà không đổi tiếng.

## [0.4.114] - 2026-10-20

### Sửa cách đọc

- Cách đọc chỉ khác dấu so với chữ viết giờ lưu được, cả trên máy tính lẫn điện thoại: ví dụ "thôi" đọc là "thoi", "Tám" đọc là "Tâm". Trước đây app báo "chưa nhận là cách đọc tiếng Việt" dù đó là âm tiết tiếng Việt thật.

## [0.4.113] - 2026-10-20

### Nghe ngay

- Giọng trên máy (Supertonic, VieNeu): đoạn máy đã đọc trước mà bạn nghe tới lúc nó còn đọc dở giờ cũng phát ngay khi phần đầu xong, thay vì đứng chờ cả đoạn (trên máy tính chỉ dùng CPU, đoạn dài 544 chữ có tiếng sau 4,6 giây thay vì 8,3 giây). Mở chương trên điện thoại, tiêu đề chương không còn bị bỏ khi đoạn đầu bắt đầu phát đúng lúc ấy.
- Supertonic đoạn dài: phần đầu của đoạn được cắt ở dấu câu quanh chữ thứ 120 để phát luồng sớm hơn (đoạn 238 chữ trên máy tính chỉ dùng CPU có tiếng sau 3,0 giây thay vì 5,5 giây; tốc độ đọc không đổi). Trên điện thoại đọc chậm hơn nghe (OPPO Helio P95, bản chất lượng: 1,2 đến 2,6 lần) cắt khúc không rút được khe im giữa tiêu đề và đoạn đầu, nên chương mới mở không còn giữ tiêu đề khi giọng đọc chậm hơn nghe (giữ chỉ thêm im lúc bắt đầu); khi giữ, tối đa vẫn 1,5 giây. Đoạn đã đọc bằng Supertonic được đọc lại một lần vì cách chia đổi.
- Mở trang sách hay trình phát của cuốn đang dùng giọng trên máy (Supertonic, VieNeu): app nạp sẵn giọng ở nền ngay lúc bạn mở, nên bấm phát không phải chờ nạp. Trên điện thoại thử (OPPO, Supertonic bản nhanh) tiếng đầu tiên sau khi bấm đến sau 5,2 đến 5,8 giây thay vì 9,5 đến 11,5 giây. Máy chạy pin dưới 20 % hay còn dưới 1 GB bộ nhớ trống thì không nạp sẵn; giọng vẫn được nhả sau 3 phút không dùng như trước.
- Điện thoại đọc chậm hơn nghe (Supertonic bản chất lượng trên OPPO: một khúc khoảng 110 chữ mất 10,9 giây cho 7,1 giây tiếng): bản "Bản nhanh hơn" ở Cài đặt → Giọng đọc → Tốc độ giọng trên máy đọc khúc cỡ ấy trong 5,4 giây cho 7,5 giây tiếng, tức nhanh hơn nghe. Để "Tự động" thì máy chậm tự chọn bản này sau khi bạn tải nó.

## [0.4.112] - 2026-10-20

### Nghe ngay

- Giọng trên máy (Supertonic, VieNeu) đọc đoạn dài: bạn nghe tiếng ngay khi phần đầu của đoạn đọc xong, không phải chờ đọc xong cả đoạn. Trên một máy tính chỉ dùng CPU, đoạn dài giữa chương bắt đầu sau 0,7 giây thay vì 1,9 giây với VieNeu Nano, sau 2,0 giây thay vì 2,9 giây với Supertonic (1,2 thay vì 1,7 giây ở bậc "Nhanh hơn"); đoạn đầu chương với Nano sau 0,3 giây thay vì 1,1 giây. Trên điện thoại (đo trên máy ảo Android), đoạn dài giữa chương bắt đầu sau 0,7 giây thay vì 1,9 giây với Nano, sau 2,2 giây thay vì 3,3 giây với Supertonic (1,3 thay vì 1,9 giây ở bậc "Nhanh hơn"). Đoạn ngắn đọc trong một lượt thì vẫn như trước. Âm thanh và chữ được tô sáng giữ y hệt. Máy đọc chậm hơn tốc độ bạn nghe thì app chờ đọc đủ trước rồi mới phát, nên tiếng không bị ngắt giữa đoạn. Có trên cả máy tính và điện thoại.

## [0.4.111] - 2026-10-20

### Nghe ngay

- Sửa ngay trong trình phát: ở tab "Đọc theo", chạm một câu hay một chữ là mở cùng menu như màn Đọc (Sửa cách đọc, Ai nói câu này, Dấu trang, Chép). Nút Đọc ở trang sách mở đúng chương đang phát.
- Đổi chương ở màn Đọc thì câu, chữ đang chọn được bỏ chọn.
- Lưu cách đọc ở sách chữ có Hoàn tác, và cách đọc mới áp từ đoạn sau. Thông báo Hoàn tác giữ 15 giây và không che nút "Nghe từ đây". "Sửa câu này" liệt kê các cách đọc trong câu, mỗi cái bỏ được bằng một nút.
- Nghe thử cách đọc dùng cùng phép kiểm như khi Lưu. Cách đọc bị từ chối thì ABook nói rõ lý do.
- Người vừa tạo hiện ngay trong danh sách "Ai nói" của mọi câu. Câu bạn gán cho vai phụ không tên ghi đúng "vai phụ không tên".
- Dấu trang đặt từ trình phát khi nghe sách chữ giữ câu đang đọc, nên danh sách dấu trang hiện câu ấy.
- Gợi ý cho phần đọc (dòng ghi công, lời xin ủng hộ) mở được từ trình phát. Nút "Bỏ qua gợi ý" tắt thẻ "chưa áp" khi bạn muốn giữ sách như cũ. Gợi ý vẫn không tự áp.
- Nút Lưu chỉ đếm thay đổi bạn làm từ lần mở file hay lần lưu trước.

### Hai máy

- Sửa gửi từ điện thoại áp ngay trên máy tính, và điện thoại nói đúng như vậy. Phần cần thu lại giọng ghi riêng: Studio sẽ thu lại khi bạn mở dự án trên máy tính.
- Hai máy cùng đổi người nói một câu thì bản sau vẫn thắng. Máy bị đè hiện lời báo cụ thể, có nút đặt lại bản của máy ấy. "Việc đang chờ" ghi rõ việc đến từ máy nào.
- Cách đọc, dòng bỏ khỏi phần đọc và người nói đặt trên máy tính giờ cũng có trên điện thoại.
- Dấu trang đặt trên điện thoại sang máy tính. Hai lần chạm liền nhau không còn tạo hai dấu trang. Sửa ghi chú trên một máy không bị bản cũ của máy kia đè. Hoàn tác xoá dấu trang không bị xoá lại, và dấu trang giữ giờ đặt ban đầu.

### Điện thoại

- Ở tab "Đọc theo", menu sửa của ABook thay menu Chép/Chia sẻ của hệ thống, và vẫn có "Chép".
- Đổi cách đọc thì đoạn đã đọc sẵn được đọc lại theo cách mới, kể cả khi bạn tua lùi.
- Thông báo dấu trang đặt ở màn Đọc có nút "Ghi chú".
- Ghép xong mà chưa sửa gì thì ABook không còn báo "8 thay đổi đã áp".

## [0.4.110] - 2026-10-20

### Nghe ngay

- Giọng trên máy (Supertonic, VieNeu) trả lại bộ nhớ sau 3 phút bạn không nghe bằng giọng ấy, ví dụ khi bạn chuyển sang giọng trên mạng. Quay lại giọng ấy thì đoạn đầu chờ thêm một chút để nạp lại giọng. Lúc đang xuất sách nói hay "Làm trước" thì giọng được giữ nguyên.
- Tải xong giọng mới trong lúc bạn đã rời Cài đặt: trình phát thấy giọng mới ngay, không cần mở lại app.
- Máy còn nhiều chỗ trống thì giữ được nhiều đoạn đã đọc hơn (tới 2 GB), nên chương nghe lại ít phải đọc lại. Lưu đoạn mới không còn chậm dần khi bộ nhớ đệm đầy.
- Nghe tiếp sau khi tạm dừng: máy tính và điện thoại cùng một cách lùi. Dừng dưới 30 giây thì không lùi, tới 10 phút thì lùi 5 giây, lâu hơn thì lùi 10 giây.

### Điện thoại

- Nút Trước/Sau trên tai nghe Bluetooth, đồng hồ và xe giờ mặc định lùi/tới 15 giây, ở mọi chương kể cả chương cuối, nên bấm nhầm không mất cả chương. Muốn chúng chuyển chương thì tắt "Nút tai nghe lùi/tới" trong Cài đặt. Mở rộng thanh thông báo có thêm nút Chương trước / Chương sau.
- Cài đặt "Tự lùi khi nghe tiếp" thành một công tắc, theo cách lùi ở trên.
- Lúc tải giọng, trình đọc màn hình chỉ đọc một con số tiến độ, không đọc thêm "0%" bên cạnh số đang hiện.

## [0.4.109] - 2026-10-20

### Hai máy

- Sách chỉ có chữ trên máy tính nghe được trên điện thoại, cả nghe thẳng lẫn tải về. Mở cuốn khác thất bại không còn ghi chỗ nghe của cuốn cũ sang cuốn mới.
- Máy tính tắt hay rớt mạng khi bạn nghe thẳng: trình phát không đóng, phần đã tải tiếp tục phát, thanh phát báo "Mất kết nối với <máy> - đang thử lại…" rồi tự nối lại. Chỉ khi máy kia thật sự thôi ghép, ABook mới nói vậy, kèm nút "Ghép lại" (ô địa chỉ điền sẵn địa chỉ lần trước).
- Lỗi ghép nối và tải sách nói rõ chuyện gì (không tới được máy kia, kết nối bị ngắt, lỗi bảo mật kết nối, hết giờ chờ); nguyên văn kỹ thuật nằm trong "Chi tiết".
- Tải sách: thấy cỡ trước khi bấm Tải (gồm cả nhạc nền đi kèm, khớp với thanh tiến độ), có nút Huỷ (phần đã tải được giữ để tải tiếp), và ABook báo trước nếu điện thoại không đủ chỗ trống. "Đang làm" chỉ hiện cho sách máy tính đang làm thật.
- Giọng Nghe ngay bạn chọn riêng cho một cuốn đi theo chỗ nghe sang máy kia; máy kia chưa có giọng ấy thì giữ giọng của nó. Chỗ nghe lúc mất kết nối được gửi về ngay khi nối lại - máy tính không kéo bạn về chỗ cũ.
- Đổi được tên điện thoại (màn Tải sách) và tên thiết bị đã ghép (máy tính, Cài đặt → Điện thoại và thiết bị); tên mặc định dễ đọc hơn. Ngắt kết nối trên điện thoại hỏi trước, thôi ghép trên máy tính có lời xác nhận.
- Thanh "Đang phát trên <máy>" một dòng, không chồng lên thanh phát của cùng cuốn; vị trí trên thanh điều khiển điện thoại ở máy tính không vượt độ dài chương. Hộp ghép trên máy tính chỉ cách nhập địa chỉ ở điện thoại.

## [0.4.108] - 2026-10-19

### Máy tính

- Dùng bằng bàn phím và trình đọc màn hình dễ hơn: bảng Tốc độ đọc, Giọng đọc, Hẹn giờ đi được bằng phím mũi tên; nút Tốc độ / Giọng đọc đọc lên giá trị đang chọn ("Tốc độ đọc: 1,2×") và báo lại khi bạn chọn xong; tải hay huỷ tải giọng, đổi tên chương trong hộp "Thêm sách", nút đang chạy... không còn làm mất chỗ con trỏ.
- Lời báo lỗi của trình phát hiện cả ở trang Cài đặt; bấm Phát khi đang có lỗi thì lời báo được đọc lại. Chọn giọng khác ngay từ lời báo thì sách tự phát tiếp.
- Cỡ chữ trình duyệt 150 % / 200 %: thanh phát xuống hai hàng thay vì chồng nút lên nhau; chân hộp thoại xuống dòng khi chật. Thông báo không còn che chỗ bạn đang bấm phím tới ở cửa sổ nhỏ.
- Giao diện sáng: chữ phụ, chữ cảnh báo và mục Studio trong Cài đặt đậm hơn cho dễ đọc. Nút ✕ của hộp thoại to hơn cho dễ bấm.

### Điện thoại

- Đổi cỡ chữ của điện thoại khi app đang mở: app theo cỡ chữ mới ngay, không quay về Thư viện và không quên tốc độ đọc của cuốn đang nghe. Tốc độ đọc của từng cuốn được nhớ như ở máy tính.
- Nút và mục trong menu cao ít nhất 48 dp cho dễ chạm; biểu tượng to theo cỡ chữ. Tên nút không còn kèm phím tắt của máy tính. Thông báo đang phát của "Nghe ngay" không còn đọc "by null".

### Nghe ngay

- Máy tính và điện thoại: đổi giọng ở trình phát chỉ đổi giọng của cuốn đang nghe; giọng mặc định cho các cuốn khác chỉ đổi trong Cài đặt → Giọng đọc.

## [0.4.107] - 2026-10-19

### Điện thoại

- Màn "Tải sách" cho người chỉ có điện thoại biết máy tính thêm được gì (Studio làm sách nói nhiều giọng, gửi sang điện thoại nghe tiếp) và tải ABook cho máy tính ở đâu, trước phần ghép nối.
- Kết nối qua Bluetooth: ABook nói vì sao cần quyền "Thiết bị ở gần" trước khi Android hỏi; đã từ chối hẳn thì có nút "Mở Cài đặt" thay vì báo lỗi lặp lại.
- Thông báo đang phát và các nút trên đó (Tạm dừng, Lùi, Tới, Chương sau...) bằng tiếng Việt.
- Đổi sáng/tối khi app đang mở: thanh trạng thái đổi màu biểu tượng và nền theo ngay.
- Thanh phát thu gọn dùng bìa vẽ thay hai chữ cái đầu; bìa nhỏ ở màn ngang không còn cắt chữ. Lời nhắc bật thông báo không còn bị lời nhắc nhạc nền đẩy đi.

### Nghe ngay

- Máy tính và điện thoại: mất mạng lúc mở app vẫn thấy nút tải giọng trên máy và các thẻ giọng trong Cài đặt; đang tải mà rớt mạng thì báo lỗi hay "đang thử lại" thay vì đứng ở 0%.
- Máy tính và điện thoại: tải xong một bộ giọng trên máy, giọng mặc định là giọng kể chuyện của bộ ấy (vd Ái Hân với VieNeu Nano), không còn là giọng đứng đầu danh sách. Chọn lại đúng giọng đang dùng trong hộp hỏi gửi chữ lên mạng cũng được ghi nhớ cho cuốn ấy.
- Máy tính và điện thoại: tải giọng hay nhạc lỗi thì báo bằng câu dễ hiểu ngay trên nút "Thử lại" (mất mạng: "Không kết nối được tới máy chủ tải..."); nguyên văn kỹ thuật nằm trong "Chi tiết".
- Máy tính và điện thoại: Cài đặt khuyên tải một bộ giọng (bộ ABook dùng làm giọng mặc định) và chỉ đánh dấu sẵn bộ ấy, không đánh dấu cả hai.
- Máy tính và điện thoại: "Chọn giọng khác" ở thanh phát thu gọn mở thẳng danh sách giọng. Mạng về sau khi lỗi chỉ tự phát tiếp nếu bạn đang nghe; mở app lúc mất mạng thì mạng về chỉ tắt lời báo.
- Điện thoại: chỉ coi là "đang dùng dữ liệu di động" khi thật sự đang dùng mạng di động, và đổi ngay khi mạng đổi.

## [0.4.106] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: giọng VieNeu và Supertonic không còn chỗ to bị vỡ tiếng: câu nào ra quá to thì cả câu được hạ nhẹ xuống thay vì bị xén đỉnh. Lần đầu nghe lại một đoạn đã nghe trước đây bằng các giọng này, máy đọc lại đoạn ấy một lần.

## [0.4.105] - 2026-10-19

### Điện thoại

- Xuất sách nói cho cuốn chưa có ảnh bìa thật không còn làm app tắt ngang khi hộp chọn nơi lưu mở ra; bìa vẽ sẵn vẫn được gắn vào file.
- Mở chương bằng giọng trên máy: máy chờ thêm tối đa 1,5 giây cho đoạn đầu sẵn sàng rồi mới đọc tiêu đề, nên bạn không còn nghe tiêu đề xong lặng một quãng.

### Nghe ngay

- Máy tính và điện thoại: với giọng trên máy, máy đọc sẵn khoảng 20 giây âm thanh phía trước (tối đa 6 đoạn) thay vì một số đoạn cố định, nên đoạn ngắn nối nhau liền hơn.
- Máy tính và điện thoại: tải tiếp một giọng sau khi Huỷ, dòng "Đang tải" ghi đúng số còn phải tải như trên nút và phần trăm tính từ 0 trên số ấy.
- Máy tính và điện thoại: cài hay gỡ một giọng xong thì cỡ tải của các giọng khác cập nhật ngay (vd VieNeu nhỏ lại khi Supertonic đã cài phần dùng chung), không phải rời Cài đặt rồi vào lại.

## [0.4.104] - 2026-10-19

### Máy tính

- Màn Studio và Cài đặt cho bạn biết ngay, trước khi bấm Cài, card đồ hoạ của máy có đủ để làm sách nói không (từ 8 GB là đủ, 6-8 GB có thể chạy nhưng chưa thử), cần tải bao nhiêu và mỗi chương mất chừng bao lâu. Máy không đủ thì trình tạo sách nói nói thẳng "Máy này không làm sách nói được" thay vì hứa chờ cài xong, và mời bạn tạo trên máy tính đã ghép có Studio. Bấm "Cài Studio" ở Cài đặt là cài luôn.
- Trình tạo sách nói và hộp Xuất sách nói giờ ước cùng một độ dài (trước đây cùng cuốn một nơi ghi 4 phút, nơi kia 7 phút).
- Xuất lại sau khi Huỷ báo đúng phần đã đọc sẵn (vd "khoảng 52%") thay vì chỉ đếm chương đã xong.
- Lỗi không ngờ khi thêm sách hiện một câu dễ hiểu; nguyên văn kỹ thuật nằm trong "Chi tiết". Ô dán đường dẫn không còn bị cắt chữ trên màn hẹp.

### Nghe ngay

- Mất mạng khi đang nghe bằng giọng trực tuyến: ABook mời tải một giọng chạy trên máy nhẹ nhất (khoảng 210 MB) thay vì cả gói 535 MB; gói đầy đủ vẫn có ở nút bên cạnh.
- Đang tải giọng, nhạc hay công cụ ghép âm thanh mà mạng chập chờn thì thẻ tải ghi "Mạng chập chờn - đang thử lại…" thay vì đứng im; lời lỗi luôn chỉ đúng nút "Thử lại".
- Hộp "Chọn giọng đọc" lần đầu có nút "Nghe thử" cho từng giọng. Cài đặt › Giọng của máy mở bằng các giọng tải được ngay trong app; cách cài giọng của Windows thành dòng phụ.

## [0.4.103] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: với giọng đọc trên máy (VieNeu, Supertonic), khi bạn nhảy đi chỗ khác hay đổi giọng, máy thôi đọc ngay đoạn bạn vừa bỏ nên đoạn bạn đang chờ có tiếng sớm hơn; bấm Huỷ khi xuất sách nói cũng dừng gần như tức thì. Đổi "Tốc độ giọng trên máy" sang "Nhanh hơn" giữa chương thì các đoạn đã đọc sẵn vẫn được dùng, không phải đọc lại.
- Máy tính và điện thoại: sau khi giọng trên máy được cập nhật, các đoạn đọc bằng bản cũ được đọc lại bằng bản mới; nút Tải / Cập nhật của giọng ghi đúng phần còn phải tải, kể cả sau khi bạn bấm Huỷ giữa chừng.

## [0.4.102] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: với một số bài MP3, nhạc nền khi lặp lại không còn nhảy cóc ở chỗ nối vòng (trước đây có bài vào lại lệch tới 2 giây nên bạn nghe như hụt nhịp); giờ bài vào lại đúng điểm vòng.
- Máy tính và điện thoại: Giọng VieNeu Nano đọc nhanh hơn nữa mà nghe như cũ: mỗi đoạn tốn ít hơn khoảng một phần năm thời gian (Nano đọc 6 bước thay vì 8). Giọng Hữu Quân được đo lại độ to cho cách đọc mới.

## [0.4.101] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: những câu ngắn của Giọng Supertonic như "Hả?" hay "Chờ đã!" không còn nghe nhỏ hơn phần còn lại, ở cả hai mức tốc độ; các đoạn đã đọc sẵn sẽ được đọc lại một lần.
- Máy tính và điện thoại: hai giọng VieNeu Nano Mỹ Duyên và Minh Quân được đo lại độ to sau khi đổi model ở bản 0.4.100, nên giờ phát to ngang các giọng khác.

## [0.4.100] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: Giọng Supertonic đọc nhanh hơn ở cả hai mức (trên OPPO A93: nhanh hơn khoảng 8 % ở "Chất lượng cao nhất", 13 % ở "Nhanh hơn") mà nghe như cũ, và tải nhẹ hơn 56 MB. Giọng VieNeu Nano nhanh hơn khoảng 16 % mà nghe như cũ, tải nhẹ hơn 57 MB. Nếu bạn đã tải giọng, thẻ giọng sẽ báo có bản cập nhật.

## [0.4.99] - 2026-10-19

### Nghe ngay

- Máy tính và điện thoại: Giọng VieNeu Nano không còn mức "Nhanh hơn" nữa, vì trên điện thoại nó chỉ nhanh hơn chừng 5-8 % mà tiếng lại kém hơn và phải tải thêm 48 MB; Nano vẫn đọc 8 bước như bản 0.4.98. "Tốc độ giọng trên máy" nay chỉ áp cho giọng Supertonic (Cài đặt ghi rõ, và giọng VieNeu chỉ có một mức).

## [0.4.98] - 2026-10-19

### Nghe ngay

- Máy tính: Giọng Supertonic và Giọng VieNeu Nano đọc nhanh hơn mà nghe như cũ (Supertonic dùng bản thu gọn của app, tải nhẹ hơn 140 MB; Nano đọc 8 bước thay vì 16), và Cài đặt có thêm "Tốc độ giọng trên máy": Tự động / Chất lượng cao nhất / Nhanh hơn. Để Tự động thì máy tự chọn: đủ nhanh để vừa đọc vừa nghe thì giữ chất lượng cao nhất, không thì dùng bản nhanh hơn (tiếng kém hơn một chút; bản này chỉ tải thêm khi bạn bấm, nút tải có ghi cỡ). Lựa chọn này chỉ áp khi bạn nghe trực tiếp - sách bạn xuất ra luôn dùng chất lượng cao nhất.
- Điện thoại: cùng thay đổi và cùng cài đặt "Tốc độ giọng trên máy" trong Cài đặt → Giọng đọc. Trên điện thoại tầm trung (thử trên OPPO A93), bản nhanh hơn của Supertonic ước đọc nhanh gấp khoảng ba lần trước đây, nên bạn chờ giữa các đoạn ít hơn hẳn.

## [0.4.97] - 2026-10-18

### Nghe ngay

- Máy tính: xoá một cuốn đang xuất sách nói dở rồi bấm "Hoàn tác" thì phần đã xuất vẫn còn, xuất lại làm tiếp không phải đọc lại (trước đây phần ấy bị xoá ngay lúc bấm Xoá). Hết hạn hoàn tác thì phần ấy đi theo sách vào Thùng rác như điện thoại vốn đã làm.

### Studio

- Máy tính: "Xuất MP3" (Studio và menu Thư viện) chạy nền như "Xuất M4B": bạn đóng hộp Xuất rồi đi làm việc khác vẫn thấy "Đang ghi chương 3/12" (hay "Đang tải nhạc nền 2/5 bài") ở thông báo góc màn hình và vẫn bấm được "Huỷ" - huỷ là dừng trong chừng 1 giây và thư mục MP3 ghi dở bị xoá. Mở lại app giữa lúc đang xuất cũng thấy lại thông báo; tắt app thì việc xuất dừng gọn.

## [0.4.96] - 2026-10-18

### Nghe ngay

- "Xuất sách nói" (máy tính và điện thoại): bấm "Huỷ" giữa lúc đang đọc là dừng ngay, kể cả khi giọng Edge đang đọc dở một đoạn - thử trên máy tính: "Đã dừng" hiện chừng 1 giây sau khi bấm (trước đây 7,1 giây, chờ đọc xong đoạn). Đoạn đọc dở không bị giữ lại nửa chừng; các chương đã xong vẫn được giữ để bạn xuất lại làm tiếp. Huỷ lúc kiểm âm lượng cuối của M4B nay cũng dừng thật, không còn ghi file.
- Mất mạng giữa lúc xuất: app báo "Đang chờ mạng…" và tự làm tiếp khi mạng về, chỉ dừng khi mất mạng liền hơn 30 giây. Thử tắt mạng 10 giây: bản xuất chạy tiếp tới xong (trước đây mất mạng chừng 3 giây là dừng cả lượt).
- "còn khoảng …" chỉ hiện sau khi máy đã đọc vài đoạn mới (ít nhất 3 đoạn và 20 giây) và chỉ tính phần chưa đọc sẵn: thử lại, lần ước đầu là 5 giây khi thật còn 4 giây (trước đây "còn khoảng 4 phút" khi thật còn 51 giây).
- Hộp "Xuất sách nói" tính thời gian nghe theo độ dài thật của các đoạn bạn đã nghe hay đã đọc sẵn: cuốn thử báo "khoảng 9 phút" cho file dài 8 phút 43 giây (trước đây "khoảng 10 phút"), và nói rõ phần đã có, như "Đã đọc sẵn 1/4 chương - phần này xuất ngay, không đọc lại."
- Lượt xuất bỏ dở không còn chiếm chỗ mãi: chương tạm của nó được dọn khi bạn xoá cuốn sách, hay khi mở app sau 7 ngày không ai đụng tới (lượt đang chạy không bao giờ bị dọn). Trước đây mỗi giờ nghe bỏ dở để lại chừng 80 MB.

## [0.4.95] - 2026-10-18

### Máy tính

- Xuất M4B giờ có nút "Huỷ" trong thông báo tiến độ ở mọi bước: lúc tải nhạc nền, lúc trộn nhạc từng chương, lúc ghép file. Bấm Huỷ là dừng trong chừng 1 giây (thử trên cuốn 3 chương: 1,05 giây khi đang tải bài, 0,5 giây khi đang trộn chương 2), không để lại file M4B hay thư mục tạm nào. Trước đây không có cách nào dừng, phải chờ hết cả lượt.
- Xuất M4B kèm nhạc nền báo "Đang tải nhạc nền 2/5 bài" trong lúc tải bài chưa có trên máy, thay vì đứng im gần một phút chỉ báo thời gian đã trôi.
- Xuất thư mục MP3 trong Studio cũng có nút "Huỷ xuất": các chương đã ghi dở được xoá, thư mục bạn chọn không còn bản xuất nửa chừng. Huỷ khi đang tải nhạc cho file sách hay dự án cũng dừng ngay bài đang tải, không chờ hết bài (trước đây có lúc phải chờ 20 giây).
- Tắt app giữa lúc xuất vào một thư mục bạn tự chọn: lần mở app sau dọn file tạm còn sót ở đó (sau 1 giờ), như vẫn làm với thư mục "Đã xuất". Trước đây file tạm cỡ vài chục MB nằm lại mãi.
- Danh sách phát `.m3u8` của bản xuất MP3 ghi đúng độ dài từng chương (903 / 989 / 859 giây, khớp file), không còn lệch 2-9 giây. Điện thoại ghi danh sách phát của bản xuất MP3 cũng theo độ dài thật của file như vậy.
- Mở file `.abook` có nhạc nền trên máy khác: app dùng luôn bài nhạc nằm trong file, không tải lại danh mục nhạc và bài từ mạng (trước đây mỗi lần mở tải thừa khoảng 6,5 MB).

## [0.4.94] - 2026-10-18

### Studio

- Lần đầu mở tab "Nhạc nền" của một cuốn trên máy chưa từng tải danh mục nhạc: nhạc của các đoạn hiện ra sau chừng 9 giây thay vì gần một phút (cuốn 44 chương thử: 59 giây còn 8,6 giây). Bài nhạc vẫn tải sau ở nền, và tải theo thứ tự bạn sẽ nghe, nên đầu chương 1 có nhạc ngay (trước đây chờ 9 giây).
- Nhãn không khí của từng đoạn ở tab "Nhạc nền" khớp với bài đã chọn hơn: đoạn không có cảm xúc nào rõ thì gọi tên theo đúng độ căng và vui/buồn mà máy dùng để chọn bài ("căng thẳng", "buồn", "tươi vui"), thay vì luôn ghi "êm". Trên cuốn thử, 22 đoạn trước ghi "êm" nay ghi "căng thẳng".

## [0.4.93] - 2026-10-18

### Studio

- Máy tính và Studio từ xa: nhạc theo cảnh của sách làm bằng Studio chọn đúng không khí hơn. Trên 60 chương thử, nhạc sai rõ không khí giảm từ 13,9 % xuống 6,5 %. Studio nay dùng học sinh nhẹ có sẵn trong app, cùng loại với Nghe ngay, thay cho gói "Học sinh không khí cảnh", nên bạn không còn phải tải thêm 0,71 GB (nút tải và thẻ "Nhạc theo sát từng đoạn trong chương" đã bỏ). Sách đã dựng nhạc bằng gói cũ sẽ dựng lại khi bạn bấm "Chọn lại nhạc". Số đo này chỉ cho sách mới phân tích câu; khi có thêm chia cảnh bằng LLM hay cảm xúc cả đoạn thì chưa có số.

## [0.4.92] - 2026-10-18

### Nghe ngay

- Mất mạng giữa lúc nghe bằng giọng cần mạng: mạng về thì app tự đọc tiếp sau chừng 1,5 giây, không còn đứng yên chờ bạn bấm Phát (máy tính và điện thoại). Mạng vẫn chưa dùng được thì lời báo hiện lại với nút "Thử lại".

### Điện thoại

- Xuất sách nói kèm nhạc nền đã được đo trên máy thật (bộ mã hoá AAC phần mềm của Android): một chương 13 phút mã hoá trong 49 giây; đỉnh âm sau mã hoá −1,8 dBTP, dưới mức an toàn −1 dBTP nên không phải mã hoá lại; chỗ nối giữa hai chương không thêm khoảng lặng nghe được (dưới 0,2 ms). Máy dùng bộ mã hoá AAC của hãng chip có thể phải mã hoá lại một lần nên lâu hơn. Nên bật "Cho phép hoạt động dưới nền" cho ABook để máy không tạm dừng việc xuất.
- Máy OPPO, Xiaomi, Samsung... hay cho app "ngủ" khi ở nền: khi bạn xuất sách nói, M4B hay MP3 mà ABook chưa được phép chạy nền, màn xuất có một ghi chú nhỏ nói xuất sách dài lúc tắt màn hình có thể bị máy tạm dừng, kèm nút mở thẳng trang cài đặt và lời chỉ đường theo hãng máy. Bật xong quay lại thì ghi chú tự ẩn; máy đã cho phép thì không hiện gì.

## [0.4.91] - 2026-10-18

### Nghe ngay

- Giọng VieNeu (máy tính và điện thoại): câu thoại ngắn như "Ừ.", "Hừ." không còn nhỏ hơn hẳn câu thường, cả 36 giọng. Trên 720 câu thoại ngắn thử riêng, số câu nhỏ hơn mức giọng quá 3 LU giảm từ 39 (5,4 %) về 0; câu nhỏ nhất từ -7,1 LU lên -2,4 LU, còn câu thường (1080 câu) không đổi chút nào. Các đoạn VieNeu đã nghe hay đã làm trước sẽ được đọc lại một lần.
- Máy tính và điện thoại: bài nhạc nền có đoạn kết, khi phải lặp lại, nối vòng ở giữa bài thay vì nhảy từ đoạn kết về đầu bài; lần chơi cuối của bài trước khi sang bài khác vẫn kết bằng chính đoạn kết ấy. Trên 60 bài thử, chỗ nối kiểu cũ nghe gãy hơn chỗ nối mới ở 91 % số cặp so sánh (AUC 0,91). Có hiệu lực khi danh mục nhạc có điểm vòng cho từng bài (bản danh mục kế tiếp); bài chưa có thì lặp như cũ.

## [0.4.90] - 2026-10-18

### Nghe ngay

- Máy tính: nhạc nền không còn im bặt chờ tải rồi vào đột ngột khi sang cảnh mới - bài của cảnh kế và bài đầu chương kế được tải sẵn trong lúc bạn nghe, bài mới chỉ mờ vào từ lúc có tiếng. Mô phỏng một giờ nghe với mạng 0,64 MB/giây: chờ nhạc gần như hết (259 giây còn khoảng 11 giây), không còn lần nhạc vào đột ngột (17,8 lần/giờ), đầu chương có nhạc ngay (trung vị 15,5 giây còn 0).
- Máy tính và điện thoại, giọng trực tuyến: khi một khúc ở giữa đoạn không tải được trong lúc bạn đang nghe, app xin ngay phần tiếp từ đúng chữ ấy và vẫn đọc hết những gì đã về trước nó, nên chỗ nối không còn khoảng lặng (đo khi mạng chậm: 2,5 giây trước đây, nay 0 giây, không lặp hay bỏ chữ nào).

## [0.4.89] - 2026-10-17

### Nghe ngay

- Máy tính: nhạc theo cảnh luôn dùng học sinh nhẹ có sẵn (ranh cảnh + mức chương), kể cả khi bạn đã tải gói "Học sinh không khí cảnh". Trước đây có gói thì nhạc sai màu rõ nhiều hơn (bộ thử 19: 19,1 % so với 10,2 %). Gói ấy giờ chỉ dùng cho sách làm bằng Studio, và thẻ tải nói rõ như vậy.
- Máy tính: khi giọng trực tuyến vừa đọc vừa tải mà giọng chững lại giữa đoạn, chữ đang tô không còn nháy sang chữ cuối đoạn rồi quay lại; và khi lỗi giọng đã báo rồi app tự thử lại mà vẫn hỏng, bạn chỉ thấy đúng một lời báo (được cập nhật tại chỗ) thay vì báo, mất, rồi báo lại.
- Điện thoại, giọng trực tuyến: đổi giọng hay sửa cách đọc lúc một đoạn đang về thì đoạn ấy đọc nốt bằng giọng cũ, không im bặt giữa chừng; kéo thanh thời gian, lùi/tới 15 giây hay bấm một chữ đã đọc trong đoạn đang về thì nhảy tới ngay, không phải chờ đọc lại; thông báo, màn khoá và xe hơi giữ được thanh tua khi đoạn đang về; nghe sớm hơn một chút sau khi bấm.
- Điện thoại: đoạn đứt kết nối mà phần nối cũng trục trặc thì lần hỏi lại và nút "Thử lại" vẫn đọc tiếp từ chữ bạn chưa nghe, không về đầu đoạn, và chỉ báo lỗi một lần; chữ đang sáng không còn nhảy vụt sang cuối đoạn khi âm thanh về chậm.

## [0.4.88] - 2026-10-17

### Nghe ngay

- Giọng trực tuyến (máy tính và điện thoại): đoạn đang nghe mà đứt kết nối giữa chừng thì phần đã về vẫn được đọc hết, phần còn lại được xin ngay từ chữ bạn chưa nghe (có thể nghe lặp lại vài chữ) và nối liền sau đó; chỉ khi phần nối cũng hỏng mới báo lỗi, đúng một lần.
- Bấm vào chữ cuối của một từ (nửa bên phải) không còn nhảy sang từ kế; vào lại một đoạn từng nghe dở thì đọc từ đầu chỗ bạn chọn, không tiếp ở chỗ cũ; sau khi bấm giữa đoạn, từ liền trước không còn sáng lóe lên một thoáng.
- Máy tính: nghe lùi rồi tiến qua một đoạn từng bấm vào giữa không còn khựng chừng 2 giây giữa hai đoạn.

## [0.4.87] - 2026-10-17

### Nghe ngay

- Giọng trực tuyến (máy tính và điện thoại): bấm một câu hay mở một chương là nghe sau chừng 2 giây, ngay khi âm thanh đầu tiên về, không chờ đọc xong cả đoạn; bấm vào giữa một đoạn chưa đọc thì nghe ngay từ chữ bạn bấm. Máy đọc tiếp phần còn lại trong lúc bạn nghe, và thanh thời gian chỉ nhích nhẹ khi đoạn đọc xong.

## [0.4.86] - 2026-10-17

### Nghe ngay

- Mở một đoạn dài bằng giọng trực tuyến (máy tính và điện thoại): đoạn bạn đang chờ nghe được chia đều hơn, nên không còn có một mảnh dài gấp rưỡi các mảnh khác kéo lùi lúc có tiếng; câu vừa dài vừa nhiều vế cũng được chia ở dấu phẩy, dấu chấm phẩy, dấu hai chấm như trước nhưng sớm hơn.

## [0.4.85] - 2026-10-17

### Nghe ngay

- Nhạc nền theo cảnh hợp màu cả chương hơn khi máy không cài gói phân tích nhạc (máy tính và điện thoại): máy đọc không khí chung của cả chương từ chữ rồi mới chia cho từng cảnh, nên nhạc buồn hay vui, êm hay gay cấn theo đúng chương hơn. Trên bộ chương thử, nhạc sai màu rõ giảm từ 11,4 % xuống 7,7 %, nhạc đúng màu rõ tăng từ 35,6 % lên 47,4 %; số lần đổi bài và quãng lặng gần như không đổi. Nhạc của chương đã nghe sẽ được dựng lại một lần.

## [0.4.84] - 2026-10-17

### Nghe ngay

- Mở một chương bằng giọng trực tuyến: tên chương ngắn không còn làm đoạn đầu phải chờ thêm vài giây sau khi tên chương đọc xong. Chỉ những đoạn dài mới tính là "phải nghe trước", nên đoạn dài đầu tiên cũng được ưu tiên và chia nhỏ như đoạn bạn đang chờ (máy tính và điện thoại).
- Bấm sang chương khác khi nhạc nền của chương trước còn đang tải: nhạc cũ được nhả hẳn, không còn giữ đường truyền làm tên chương của chương mới đến chậm thêm vài giây (máy tính).
- Bấm "đoạn trước" khi nghe: hai đoạn bạn vừa nghe được giữ sẵn, nghe lại ngay không phải chờ (máy tính).

## [0.4.83] - 2026-10-17

### Nghe ngay

- Mở một chương bằng giọng trực tuyến trên máy tính: tên chương không còn thỉnh thoảng bị trễ thêm vài giây dù đã đọc xong. Bạn nghe tiếng ngay khi đoạn đọc xong, không chờ các đoạn đọc trước phía sau.
- Nhảy tới câu xa bằng giọng trực tuyến: đoạn bạn đang chờ nghe không còn bị các đoạn đọc trước đến sau chiếm hết đường truyền, nên không còn có lần phải chờ lâu hơn hẳn các lần khác (máy tính và điện thoại).

## [0.4.82] - 2026-10-17

### Nghe ngay

- Nhảy tới câu xa hay mở một chương bằng giọng trực tuyến: đoạn bạn đang chờ nghe được chia nhỏ hơn để đọc cùng lúc (tới 6 phần thay vì 3), nên giọng cất lên sớm hơn khoảng 1,5 giây. Các đoạn khác vẫn chia như cũ, chỗ nối giữa các phần nghe không đổi (máy tính và điện thoại).
- Khi chương sắp hết, phần mở đầu của chương kế được chuẩn bị trước nhưng không chen vào các đoạn của chương bạn đang nghe, và vẫn đi trước việc "Làm trước" hay xuất sách nói (máy tính và điện thoại).

## [0.4.81] - 2026-10-17

### Nghe ngay

- Nhảy tới câu xa hay mở một chương bằng giọng trực tuyến: đoạn bạn đang chờ nghe không còn phải xếp hàng sau các đoạn máy đọc sẵn phía sau nữa. Khi nhiều đoạn cùng cần giọng, đoạn gần chỗ bạn nghe nhất được đọc trước (máy tính và điện thoại).
- Giọng trực tuyến trục trặc làm việc nghe dừng, rồi giọng đọc được trở lại: bạn không phải bấm phát nữa, nghe tự tiếp tục khi đoạn đang chờ sẵn sàng. Nếu chính bạn đã bấm dừng thì việc nghe vẫn đứng yên (máy tính và điện thoại).

## [0.4.80] - 2026-10-16

### Nghe ngay

- Giọng trực tuyến đọc nối các câu liền hơn: chỗ giữa hai phần của một đoạn dài không còn thừa quãng lặng (sau dấu chấm vẫn nghỉ như người đọc, sau dấu phẩy chỉ nghỉ ngắn). Đoạn đã nghe trước đây sẽ được đọc lại một lần theo cách nối mới.
- Kết nối tới giọng trực tuyến bị treo giữa chừng không còn khiến chương dừng với dòng "Không có mạng": giọng tự nối lại, chỉ khi mạng thật sự mất mới báo.
- Dòng báo giọng "đang không dùng được" tự biến mất khi giọng đọc được trở lại, bạn không phải bấm gì thêm.

## [0.4.79] - 2026-10-16

### Nghe ngay

- Trên máy tính, khi một phần của đoạn không đọc được bằng giọng trực tuyến, đoạn ấy báo lỗi ngay thay vì đợi các phần khác đọc xong. Kết nối của các phần còn lại cũng được trả ngay nên đoạn bạn sắp nghe không phải xếp hàng sau chúng (giống điện thoại từ 0.4.78).
- Nhạc nền theo cảnh đổi bài đúng chỗ hơn khi máy không cài gói phân tích nhạc (máy tính và điện thoại): máy tự nhận ra chỗ không khí của chương đổi từ êm sang buồn hay sang gay cấn, thay vì chỉ chia theo độ dài. Trên 108 chương thử, nhạc lệch rõ so với cảnh giảm từ 16,7 % xuống 11,1 %, và cảnh buồn bị phát nhạc vui giảm từ 18,3 % xuống 12,2 % số giây, đổi lại nhạc đổi bài thường hơn một chút (12,9 → 15,5 lần mỗi giờ nghe); chương nào bạn đã nghe dở thì nhạc được dựng lại theo cách mới khi bạn nghe tiếp.

## [0.4.78] - 2026-10-16

### Nghe ngay

- Trên điện thoại, đoạn phía sau lỡ không đọc được bằng giọng trực tuyến (mạng chập chờn, dịch vụ trục trặc) không còn làm giọng dừng giữa chừng khi bạn vẫn còn đoạn đã đọc sẵn để nghe: máy hỏi lại ngầm, chỉ báo lỗi nếu bạn nghe tới đoạn ấy mà vẫn chưa có. Những lần hỏi lại ngầm nhẹ hơn trước (một lượt, không giữ máy thức).
- Tua hay nhảy sang chỗ khác lúc giọng trực tuyến đang đọc dở trên điện thoại thì lượt đọc cũ dừng ngay, đoạn mới không phải chờ sau nó; đoạn nào hỏng một phần thì báo ngay thay vì chờ hết thời gian.

## [0.4.77] - 2026-10-16

### Nghe ngay

- Nhạc nền theo cảnh bám cảm xúc của chữ hơn, kể cả khi máy không cài gói phân tích nhạc (máy tính và điện thoại): trên 60 chương thử, nhạc lệch rõ so với cảnh giảm từ 37,8 % xuống 17,4 %; cảnh buồn bị phát nhạc vui chỉ nhích 15,7 → 16,5 % và nhạc đổi bài 11,7 → 11,5 lần mỗi giờ nghe, nên bạn nghe nhạc hợp cảnh hơn mà không thấy nhạc đổi dồn dập.
- Giọng trực tuyến bắt đầu đọc nhanh hơn: ở đầu chương, sau khi bạn nhảy tới chỗ khác hay bấm "Thử lại", đoạn văn dài được đọc theo từng cụm câu cùng lúc nên chờ chừng một nửa thời gian trước (máy tính và điện thoại).

## [0.4.76] - 2026-10-16

### Nghe ngay

- Mạng hay dịch vụ giọng đứt cả chục giây rồi có lại, giọng đọc không còn kẹt mãi ở một đoạn đã bỏ cuộc: tới đoạn ấy máy hỏi lại một lần mới, và trong lúc bạn còn nghe các đoạn trước, cứ khoảng 10 giây máy thử lại đoạn đang thiếu một lần (máy tính và điện thoại).
- Đầu chương kế được đọc sẵn nhiều hay ít theo độ nhanh của giọng, như các đoạn trong chương: giọng chậm thì chương sau bắt đầu sớm hơn (máy tính).
- Nhạc nền đã tải về máy có trần dung lượng: quá trần thì máy xoá bài lâu không nghe nhất; nhạc bạn nhập, nhạc đi kèm sách, bài đã ghim và bài của chương đang nghe thì luôn được giữ (máy tính).

## [0.4.75] - 2026-10-16

### Nghe ngay

- Lần đầu mở một cuốn sách chữ trên máy mới, nhạc nền của chương đầu có sau chừng 10 giây thay vì vài phút (máy tính và điện thoại): máy không còn tải từng bài ứng viên một để xem bài nặng hay nhẹ, mà chỉ kiểm bài đã chọn; bài nào nặng quá thì chọn lại bài khác.
- Mất mạng sau khi đã từng mở app, nhạc nền theo cảnh không còn im lặng khó hiểu: hộp "Nhạc nền" nói rõ chưa tải được danh mục nhạc, có mạng thì dòng ấy biến mất (máy tính và điện thoại).
- Chuyển sang cuốn khác lúc đang tạm dừng, nhạc của cuốn cũ không còn được mở lại thoáng qua (máy tính và điện thoại).
- Giọng trực tuyến (Edge) có lúc chậm, giọng đọc không còn im giữa chương: máy đọc sẵn nhiều đoạn hơn (đủ khoảng 20 giây trở lên, nhiều hơn nếu giọng đang chậm) khi mạng hay dịch vụ giọng chậm; mạng nhanh hay giọng chạy trên máy thì như cũ (máy tính và điện thoại).
- Một đoạn bị lỗi thoáng qua (dịch vụ giọng bận, đứt kết nối giữa chừng) được máy tự thử lại ở nền, tổng cộng không quá khoảng 20 giây cho một đoạn; bạn chỉ thấy giọng dừng và nút "Thử lại" khi tới đoạn ấy mà vẫn chưa có (máy tính và điện thoại).
- Giọng đọc cạn hàng đợi thì nhạc nền theo cảnh vẫn tiếp tục thay vì tắt đột ngột; bạn tạm dừng thì máy ngừng thử lại và nhả khoá Wi-Fi (điện thoại).
- Điện thoại giữ máy thức trong lúc đang lấy đoạn bạn đang chờ, tắt màn hình giọng đọc cũng không đứng giữa chừng.
- "Tự chọn nhạc nền" trên điện thoại nhớ lựa chọn của bạn cả khi app được mở lại từ tai nghe hay màn hình khoá.
- Điện thoại đang dùng dữ liệu di động tính cước thì nhạc nền máy tự chọn chờ có Wi-Fi mới tải (hộp "Nhạc nền" nói rõ, và bạn chọn nhạc ở nút "Nhạc nền" thì nghe ngay, tải bằng dữ liệu di động như bạn muốn); thư mục nhạc đã tải có giới hạn dung lượng, bài lâu không nghe được dọn trước, các bản danh mục cũ cũng được dọn.
- Nhạc theo cảnh tự hỏi lại sau khi gặp lỗi hay chưa có bài, thưa dần chứ không dồn dập (máy tính và điện thoại); chương đang nghe được dựng nhạc trước các chương kế, và đổi sang cuốn khác thì việc dựng cuốn cũ bị bỏ (điện thoại).

## [0.4.74] - 2026-10-16

### Nghe ngay

- Nhạc nền theo cảnh không còn bỏ trống cả một cảnh vì bài quá nặng: bài nhạc nặng hơn 40 MB không bao giờ được chọn nữa (máy tính và điện thoại), và cuốn đã nghe từ trước được chọn lại bài cho đúng.
- Sang chương mới, giọng đọc không còn lặng 10-20 giây sau tiêu đề chương: máy đọc sẵn tiêu đề và đoạn đầu của chương kế khi bạn sắp nghe hết chương này (giọng trực tuyến, máy tính).
- Chọn một danh sách nhạc dài, nút "Nhạc nền" quay vòng chờ cho tới khi nhạc sẵn sàng; rê chuột vào nút cho biết bài đang chọn và bấm để đổi.
- Lần đầu nhạc nền tự kêu, máy nhắc một lần: nhạc đổi theo cảnh và bạn chọn nhạc khác ở nút "Nhạc nền".
- Chưa tải được danh mục nhạc (lần đầu mở mà không có mạng), hộp "Nhạc nền" nói rõ lý do thay vì luôn ghi "lần đầu cần mạng"; có mạng thì dòng ấy biến mất.
- Bật / tắt "Tự chọn nhạc nền" trong Cài đặt khi đang nghe có hiệu lực ngay trên máy tính, không phải đợi sang chương sau; sang chương mới cũng không còn nháy bài đầu của chương cũ.

## [0.4.73] - 2026-10-16

### Điện thoại

- Sách chữ trên điện thoại giờ cũng có nhạc nền theo cảnh (máy tự dựng từ chữ, không cần model), và đó là mặc định như trên máy tính: bài nhạc đổi đúng đầu đoạn mà cảnh mới bắt đầu đọc, không đổi giữa câu; chương chưa dựng xong thì nhạc vào ở câu kế tiếp, giọng đọc không phải chờ. Menu "Nhạc nền" có thêm "Theo cảnh (máy tự dựng)"; bạn vẫn chọn được danh sách khác, "Nhạc của tôi" hay tắt.

## [0.4.72] - 2026-10-16

### Nghe ngay

- Máy tính đã cài Studio và gói "Phân tích nhạc": nhạc theo cảnh của sách chữ giờ dùng cả học sinh nhận ra không khí từng cảnh, nên bài nhạc sát hơn với cảnh đang đọc. Việc này chạy ngầm bằng Python của Studio, bạn không phải làm gì thêm.

## [0.4.71] - 2026-10-16

### Nghe ngay

- Trên máy tính, nhạc nền của sách chỉ có chữ giờ đổi theo cảnh, và đó là mặc định: nhạc êm, đổi bài đúng lúc đoạn đầu cảnh mới bắt đầu đọc (không đổi giữa câu), thay cho một danh sách nhạc chạy suốt cả cuốn. Chương đang nghe được dựng trước, vài chương sau dựng ngầm; chương nào chưa xong thì nhạc vào ở câu kế tiếp, giọng đọc không phải chờ. Menu "Nhạc nền" có thêm "Theo cảnh (máy tự dựng)"; bạn vẫn chọn được danh sách khác, "Nhạc của tôi" hay tắt. Điện thoại chưa đổi.
- Ký hiệu trong truyện lại được đọc sát ý hơn (máy tính và điện thoại): "8:00 → 10:00" đọc "đến"; "9x", "thứ 9x", "3x tuổi" đọc "ích" cho số bị che, "10x Sức mạnh", "kính ngắm 8x" là "10 lần", "8 lần"; dấu "×" đánh dấu sai, dấu "××" che chữ hay "Tên 〇〇 ×" không còn đọc thành "nhân"; "↑↑↓↓←→←→BABA" đọc từng phím và từng chữ, còn "→→→→" chỉ là trang trí; "-1600" đầu câu là "âm 1600", "sức khỏe / 2" là "chia 2", và "100/250" luôn đọc "100 trên 250" kể cả với giọng Edge.

## [0.4.70] - 2026-10-16

### Nghe ngay

- Dòng "Đã làm trước Chương 2…" ở menu "Giọng đọc" giờ chỉ hiện ở đúng cuốn đã làm trước (không còn lẫn sang cuốn khác) và mất đi khi bạn bấm "Xoá bản đọc đã làm".
- Nhảy liên tiếp bằng giọng chạy trên máy (kéo thanh tua, bấm hết câu này tới câu kia): khi máy đọc chậm (mỗi câu hơn một giây), máy chờ bạn ngừng nhảy một chút rồi mới đọc câu cuối, không còn đọc uổng các câu bạn đã bỏ qua nên tiếng đến sớm hơn; máy đọc nhanh thì không đổi.
- Khi giọng đang chọn không dùng được, lời báo có thêm nút "Chọn giọng khác" mở thẳng danh sách giọng; chọn xong giọng khác thì lời báo của giọng cũ tự mất và câu đang dừng được đọc lại bằng giọng mới.
- Ở chương cuối, menu "Giọng đọc" không còn nhắc "Làm trước các chương tới" khi không còn chương nào để làm.
- "Đọc từ này là…": bấm nhầm một chữ chỉ đổi chữ đang chọn, không tự gộp thành cụm làm các chữ xê dịch; muốn đọc cả cụm ("Hạ Vy") thì bấm "Nối thành cụm". Thông báo sau khi lưu nói rõ cách đọc mới áp dụng ngay.
- Cài đặt > Giọng đọc cho biết bản đọc đã làm chiếm bao nhiêu chỗ trên máy và có nút "Dọn bản đọc đã làm" (máy tính và điện thoại).

### Thêm sách từ file

- File TXT có dòng "Tác giả: …" (hay "Tác giả - …", "Author: …") ngay dưới tên truyện: ô tác giả được điền sẵn; dòng ấy vẫn nằm nguyên trong chữ của truyện, không bị tự bỏ.

## [0.4.69] - 2026-10-16

### Nghe ngay

- Ký hiệu trong truyện giờ được đọc theo ngữ cảnh kỹ hơn (máy tính và điện thoại): "-50% Nhanh nhẹn", "HP -20" đọc "trừ", còn "nhiệt độ -5", "năm -2324" đọc "âm"; "4/5 sao" đọc "bốn trên năm", "3/4 cốc" là "ba phần tư", "8/3" là ngày 8 tháng 3; "Tầng 8x", "năm 200x", "19××" đọc "ích" cho phần bị che, còn "3x tốc độ" là "gấp ba lần"; "a >= 3" đọc "lớn hơn hoặc bằng", "y=ax²" đọc "bằng"; "Trans+Edit" đọc "và"; "DEF↓" đọc "giảm"; "８－２＝６" viết kiểu toàn khổ đọc như số thường.
- Chuỗi mũi tên "A → B → C" đọc "rồi" ngay cả khi dài; mũi tên đứng sau một tiêu đề ngắn ("Biến hóa → Honnoshi mở miệng nói.") chỉ là một nhịp ngắt, không đọc thành chữ.
- Chữ bị che bằng dấu sao ("hent*i", "E**alibur") đọc phần nhìn thấy kèm một nhịp ngắt thay vì dính thành một từ sai; "*Khụ*Khụ*" đọc "Khụ, Khụ".
- Các câu "Làm trước" đã làm bằng cách đọc cũ sẽ được làm lại theo cách đọc mới.

## [0.4.68] - 2026-10-16

### Nghe ngay

- Giọng Edge (Hoài My, Nam Minh) giờ đọc đúng như giọng trên máy: tên Nhật/Hàn, tiếng kêu (Grrr, Hmm, Uh…), số kiểu 1,500, ký hiệu +50 / x2 / 3-5 / 100/250, chữ viết tắt (máy tính và điện thoại).

## [0.4.67] - 2026-10-16

### Nghe ngay

- Giọng Edge (Hoài My, Nam Minh) đọc lại được trên cả máy tính và điện thoại - Microsoft đã đổi cách xác thực nên mấy hôm nay giọng này báo lỗi với mọi người.
- Khi giọng Edge bị từ chối hay không phản hồi, bạn thấy thêm lối đi (đổi giọng, dùng giọng trên máy) thay vì chỉ nút "Thử lại"; bấm "Thử lại" là thử lại thật, không bị nhớ lỗi cũ.
- Sau khi bạn dạy giọng đọc một từ ("Đọc từ này là…"), các câu đã nạp sẵn đọc lại ngay theo cách mới, không cần mở lại chương (máy tính và điện thoại).
- Nhảy liên tiếp tới những câu xa bằng giọng chạy trên máy (VieNeu, Supertonic): tiếng đầu đến sớm hơn, không phải chờ máy đọc nốt các câu của lần nhảy trước.
- Nhãn giọng ở thanh phát và ở màn "Đang nghe" đổi ngay khi bạn đổi giọng, không còn trễ một bước.
- Máy tính: menu "Giọng đọc" cho biết bản đọc đã làm chiếm bao nhiêu chỗ (của cuốn này và của cả máy) và có nút "Xoá bản đọc đã làm"; trước "Làm trước" cũng có ước lượng giờ nghe và thời gian máy cần, như trên điện thoại.
- Máy tính: bấm "Làm trước" bỏ qua các dòng bạn đã bỏ khỏi phần đọc, đúng như lúc nghe.

### Thêm sách từ file

- Chương nào bạn thấy chưa tích trong bước xem trước thì không bị nhập: trang tựa của file DOCX (và đoạn "Mở đầu" của file TXT chia theo "Chương N") nằm chưa tích, nhập xong đúng như bạn thấy (máy tính và điện thoại).
- File TXT một chương không có dòng "Tác giả:" lấy tên truyện từ dòng đầu thay vì tên file.
- File TXT cả tập chưa tách chương không còn gợi ý bỏ cả truyện của chương sau như "ghi chú cuối chương" (máy tính và điện thoại).

## [0.4.66] - 2026-10-15

### Nhạc nền

- Trên điện thoại, mất mạng không còn làm một bài nhạc bị bỏ: bài vẫn tốt, được thử lại khi có mạng thay vì im lặng cả phiên nghe. Một nguồn nhạc lỗi mạng chỉ tạm nghỉ riêng nguồn ấy, bài ở nguồn khác vẫn chạy.
- Một phần danh mục nhạc không tải được không còn làm cả danh sách nhạc nền im lặng: điện thoại phát các bài đã có, phần còn thiếu được tải lại khi có mạng.
- Khi nhạc nền bị giữ lại vì mất mạng, điện thoại cũng báo "Không tải được nhạc vì mất mạng - giữ nguyên nhạc hiện tại, bạn thử lại sau nhé" như máy tính.

### Điều khiển từ máy khác

- Ở trang sách trên điện thoại, nút "Mở Studio" mờ kèm lý do khi máy tính đang giữ cuốn ấy chỉ cho nghe, dù máy tính khác vẫn mở được.

### Nghe ngay

- Đọc to trên điện thoại hiểu "10Gà" là một chữ liền như trên máy tính (không đọc thành "10 giê à"), còn "10G" vẫn là "10 giê".
- Sau khi app cập nhật cách đọc, các đoạn đã đọc hoặc "Làm trước" từ bản cũ được đọc lại theo cách mới, không còn giữ cách đọc cũ (máy tính và điện thoại).

## [0.4.65] - 2026-10-15

### Nhạc nền

- Bấm "Chọn lại nhạc" đúng lúc mạng vừa rớt không còn làm mất nhạc đang có: nhạc cũ được giữ nguyên và bạn thấy thông báo "Không tải được nhạc vì mất mạng" ngay cả ở lần bấm đầu tiên.

### Điều khiển từ máy khác

- Từ máy khác đã được bật quyền sửa, bạn dạy giọng đọc một từ ("Đọc từ này là…") ngay ở trang đọc của sách chữ; máy chỉ được nghe thì không thấy mục này.
- Máy chỉ được nghe không còn nút "…" với menu trống ở trang sách, và không còn báo lỗi quyền khi mở trang sách.
- Danh sách "Cách đọc tên" ở hộp "Sửa sách" luôn là bản mới nhất, kể cả khi máy khác vừa đổi một từ.

### Tạo sách

- Tải lên lẫn file lẻ và một thư mục, tên sách gợi ý là tên thư mục, không còn là "Chương 1".

## [0.4.64] - 2026-10-15

### Nhạc nền

- Một nguồn nhạc bị lỗi mạng giờ chỉ tạm nghỉ riêng nguồn ấy, các bài ở nguồn khác vẫn dùng bình thường. Khi mất mạng thật, "Chọn lại nhạc" không còn ghi
  đè nhạc đang có bằng một rãnh trống: bạn thấy thông báo "Không tải được nhạc vì mất mạng", nhạc cũ được giữ nguyên để thử lại sau.

### Điều khiển từ máy khác

- Trang sách chữ mở từ máy khác giờ hiện được gợi ý bỏ dòng ghi công và danh sách "Cách đọc tên"; nếu không đọc được, hộp báo rõ thay vì ghi "Chưa có từ nào".
- Từ máy khác đã được bật quyền sửa, bạn dạy giọng đọc một từ ("Đọc từ này là…") và bỏ dòng ghi công khỏi phần đọc của sách chữ như ngay trên máy tính; máy chỉ
  được nghe thì chỉ xem và hiện "ở máy tính <tên máy>" thay cho nút sửa.
- Hộp Xuất mở từ máy khác biết máy tính đã có công cụ ghép âm thanh chưa, và nhắc bạn tải nó ở máy tính khi còn thiếu.

### Tạo sách

- Gửi cùng lúc file lẻ và một thư mục, gợi ý chia nhiều tập không còn gọi nhóm file lẻ bằng tên thư mục lần gửi ("Tải lên 05-10-2026 18h22 ab12").

## [0.4.63] - 2026-10-15

### Nghe ngay

- Nhiều tên Hàn viết theo lối quen (Sehee, Heejung, Noh, Yi, Jinyoung, Jungwoo, Haeun...) trước đây bị đọc như tiếng Anh, giờ bạn nghe đúng âm Hàn;
  cả máy tính lẫn điện thoại.
- Tiếng thở dài, ngập ngừng và gầm gừ trong truyện (Ahh, Ehh, Haizz, Ừmm, Um, Uh, "Mm", Haaah, Grrr, kkkk, Pfffft...) giờ bạn nghe thành tiếng kêu thật
  thay vì bị đọc lên từng chữ cái hay đọc sai; "Mm" không còn bị đọc thành "mi-li-mét" (số đo như "5 mm" vẫn đọc đúng). Cả máy tính lẫn điện thoại.
- Tiền trong game như "10G" hay "9,999G" giờ bạn nghe "mười giê", "chín nghìn chín trăm chín mươi chín giê" thay vì "gờ"; số La Mã sau tên nối gạch
  ("El-Melloi II") và chữ "I" đánh số sau tên hay môn học ("Toán I", "Khu I") cũng được đọc thành số, còn chữ "I" tiếng Anh ("But I...") vẫn giữ nguyên.

## [0.4.62] - 2026-10-15

### Nghe ngay

- Truyện Nhật và truyện Hàn có nhiều tên phương Tây lẫn vào (kiểu tên nhân vật phép thuật) giờ được nhận ra đúng hơn: bạn ít phải tự chọn xuất xứ
  sách nữa, tên Nhật và tên Hàn trong những truyện này được đọc theo âm Nhật/Hàn thay vì đọc như tiếng Anh. Xuất xứ bạn đã chọn tay vẫn được giữ nguyên.
- Khi bạn nghe truyện Hàn có nhân vật phương Tây (Ruel, Elise, Aranea, Jude...), những tên đó không còn bị đọc như tên Hàn mà được đọc như tiếng Anh,
  còn tên Hàn quen thuộc (Seo-yeon, Hyunseok, Jiah...) vẫn giữ âm Hàn.

## [0.4.61] - 2026-10-15

### Nghe ngay

- Tên và từ Nhật bắt đầu bằng chữ "o" (Otsuki-san, Okayama, onii-sama, otaku) giờ được đọc là "o", không còn bị đọc thành "ô"; cả máy tính lẫn
  điện thoại. Tên Hàn có đuôi -ssi/-nim hoặc đứng cạnh họ Hàn (Park Yeeun, Won-hyeok) được đọc theo âm Hàn thay vì đọc như từ tiếng Anh, và tên dính
  sát dấu ngoặc ("Jigen(trong") cũng được tách ra đọc đúng.

## [0.4.60] - 2026-10-15

### Studio từ xa

- Chương bạn gửi lên từ trình duyệt hay điện thoại (cả thư mục có nhiều tập, file cả truyện được tách chương, EPUB/DOCX/PDF) giờ cũng
  không để lộ đường dẫn trên máy tính của bạn: danh sách chương, các thư mục con gợi ý và kết quả tách chỉ hiện tên. Tạo sách từ
  chúng vẫn như trước.
- Điện thoại: nút “Mở Studio” ở trang sách cũng mờ kèm lý do khi máy tính chỉ cho điện thoại này nghe; nếu có nhiều máy tính cùng
  chỉ cho nghe, lý do nêu tên cả hai (hơn hai máy thì nói “các máy tính đã ghép”).
- Ở chế độ từ xa hay chỉ nghe, hộp “Phím tắt” và thông báo thiếu thư mục thư viện không còn chỉ bạn tới Cài đặt mà bạn không đổi
  được từ đó; chỗ cần đổi ghi “… ở máy tính <tên máy>”.
- Đổi tên một chương xong, trang sách hiện tên mới ngay (trước đây vẫn hiện tên cũ cho tới khi sách có thay đổi khác).

## [0.4.59] - 2026-10-15

### Studio từ xa

- Làm lại phân tích từ đầu, “Sửa thiết lập” và “Làm tiếp cuốn này” giờ dùng được ngay trên trình duyệt hay điện thoại của bạn:
  máy tính tự tìm lại các chương của cuốn cũ, nên phân tích bị ngắt không còn buộc bạn bấm “Tiếp tục” rồi ra một cuốn khác.
- Đổi tên sách, tác giả, ảnh bìa, nhạc nền, tên chương và tên nhân vật làm được từ xa. Hộp “Thay đổi từ máy khác” (việc điện
  thoại gửi về) cũng duyệt được từ xa.
- Xuất file sách, MP3, M4B từ xa có thanh tiến độ và nút “Huỷ”, tải lại trang vẫn thấy việc đang chạy. Xong thì app nói file nằm
  ở máy tính nào (“Đã xuất vào máy tính … : tên file”); file không tải về thiết bị của bạn.
- Việc chỉ làm được trên máy tính (xoá dự án, tải giọng, đổi phím tắt chữ, thêm chữ sáng theo giọng đọc) giờ ghi rõ “… ở máy
  tính <tên máy>” thay vì biến mất. Thiết bị chỉ được nghe không còn thấy mục xuất file hay “Mở trong Studio”; nếu quyền sửa bị
  thu hồi giữa chừng, trang tự đổi sang “Chỉ nghe” thay vì cứ “Đang thử lại…”.
- Thiết bị ở xa không bao giờ nhận đường dẫn thư mục trên máy tính của bạn (nơi có tên người dùng Windows). Sách tải lên từ
  thiết bị mang tên file chứ không mang mã ngẫu nhiên của lần gửi.
- Điện thoại: nút “Mở Studio” mờ kèm lý do nếu máy tính chỉ cho điện thoại này nghe.

### Nhạc nền

- Nhạc nền đổi bài đúng chỗ đổi cảnh hơn (máy đã tải model đọc không khí).

## [0.4.58] - 2026-10-15

### Mẫu thiết lập (Studio từ xa)

- Dùng Studio của máy tính qua mạng (trình duyệt, điện thoại) giờ lưu được mẫu thiết lập mới, ghi đè mẫu trùng tên, và vào
  Cài đặt để đổi tên hay xoá mẫu (xoá có “Hoàn tác”, mẫu về đúng chỗ cũ). Chế độ chỉ nghe vẫn không sửa được mẫu.
- Hai thiết bị cùng sửa mẫu một lúc không còn đè mất mẫu của nhau; mẫu vừa bị máy khác xoá hay đổi tên thì app báo và tải lại
  danh sách.

## [0.4.57] - 2026-10-12

### Người kể “tôi” (máy tính và điện thoại)

- Sách đã thu xong mà bạn bật hay tắt “Người kể xưng “tôi” tự kể chuyện” (hay đổi giọng một người) thì trang dự án giờ có nút
  “Tiếp tục” để thu lại những chương chờ, và danh sách sách ghi “N chương chờ thu lại”. Khi sách đang chạy, công tắc nói thẳng
  là cần bấm “Dừng” (Tạm dừng chưa đủ) mà vẫn giữ lời giải thích công tắc; “Sửa thiết lập” điền sẵn giới của người kể “tôi”,
  công tắc này và chương đổi người kể. Nhật ký “Chi tiết kỹ thuật” kể việc máy tự đổi giọng dẫn bằng câu dễ đọc.
- Điện thoại mở file dự án: thẻ “Lời dẫn nên đọc bằng giọng nữ…” bấm được như trên máy tính, và công tắc của người kể “tôi” hiện
  ở dạng khoá kèm câu “Đổi ở máy tính có Studio (cần thu lại)” thay vì biến mất.

### Mẫu thiết lập (máy tính)

- Mẫu để giọng kể cho máy chọn thì lưu đúng như vậy; áp mẫu ấy rồi, ô giọng và bước “Xác nhận” cùng nói “máy chọn”, không còn
  tô sáng giọng cũ. Mẫu trỏ tới giọng đã gỡ khỏi máy được nhắc như với model. Áp mẫu giờ báo đã đổi những gì và có nút
  “Hoàn tác” trả lại lựa chọn trước đó.

### Thẻ người nói (máy tính và điện thoại)

- Bấm nhanh nhiều thẻ liền nhau không còn làm mất câu nào. Thẻ “hai tên một người” có Hoàn tác, và dòng “Chờ áp dụng: gộp vào X”
  có nút “Bỏ gộp” (cả lúc đang “Duyệt trước khi thu”). Quyết xong một thẻ thì tiêu điểm sang thẻ kế; mở “Người khác…” thì con
  trỏ vào ô nhập; thẻ gọi người bằng tên hiển thị như tab Nhân vật; trình đọc màn hình đọc được tên từng thẻ. Trên điện thoại,
  gộp hai tên cho kết quả giống hệt máy tính.
- Thẻ “Ai nói câu này” giờ cũng hỏi khi một câu nghĩ thầm gọi chính người được gán bằng tên kèm kính ngữ (-kun, -san…), như đã hỏi với lời nói ra. Bạn chọn người nói khác thì mới đổi, mặc định giữ nguyên.

## [0.4.56] - 2026-10-12

### Truyện kể ngôi thứ nhất (máy tính và điện thoại)

- Truyện có người xưng “tôi”: lời dẫn giờ đọc bằng giọng cùng giới với người kể (người kể là nữ thì giọng dẫn nữ, nam thì giọng dẫn
  nam) và những câu “tôi” tự nghĩ trong đầu nghe liền mạch với lời dẫn. Lời “tôi” nói ra vẫn giữ giọng của nhân vật; nội tâm của
  người khác và truyện kể ngôi thứ ba giữ nguyên như trước. Giọng kể bạn đã tự chọn không bao giờ bị máy đổi.
- Lúc tạo sách, sau ô tên người kể “tôi” có thêm “Người kể là” (Chưa rõ / Nam / Nữ). Chưa rõ thì máy tự đoán sau khi đọc truyện.
  Bạn không chọn giọng kể thì ô giọng ghi “máy chọn, cùng giới với người kể”.
- Sách đã thu âm rồi (hay bạn đã chọn giọng kể riêng) thì máy không tự đổi: “Việc cần duyệt” hiện hai thẻ “Giọng lời dẫn” và
  “Nội tâm của người kể”, mặc định không áp, bạn bấm mới đổi và chỉ những câu bị ảnh hưởng mới phải thu lại.
- Tuỳ chọn mới, mặc định tắt: “Người kể xưng “tôi” tự kể chuyện”. Bật thì cả lời dẫn của những đoạn do “tôi” kể cũng đọc bằng
  giọng của chính họ (và nội tâm của họ cũng vậy), nghe như một người đang kể lại chuyện của mình; đoạn do người khác kể thì theo
  người ấy, đoạn ngôi ba vẫn dùng giọng dẫn. Công tắc nằm ở bước “Tôi là ai?” khi tạo sách và dưới hàng “Người kể chuyện” ở tab
  Nhân vật. Sách đã thu âm thì hộp xác nhận nói trước phải thu lại bao nhiêu câu, mất khoảng bao lâu, và chỉ những câu đổi giọng bị
  thu lại. Tắt công tắc thì mọi thứ trở về đúng như trước khi bật.
- Dòng lệnh: `abook create ... --first-person TÊN --teller-mode` bật tuỳ chọn này ngay lúc tạo sách.

### Mẫu thiết lập khi tạo sách (máy tính)

- Mẫu thiết lập giờ nhớ thêm “Chờ tôi duyệt trước khi thu”: lưu mẫu thì lưu cả lựa chọn này, chọn mẫu thì nó được điền sẵn (bạn vẫn
  đổi được trước khi tạo), và danh sách mẫu ở Cài đặt ghi “chờ bạn duyệt trước khi thu” cho mẫu có bật.
- Mẫu dùng một model phân tích mà máy không còn: ABook giữ model bạn đang chọn thay vì chọn một model không có, và nhắc một dòng
  “Model … trong mẫu không còn trên máy - giữ model đang chọn”. Các lựa chọn khác của mẫu vẫn được điền như thường.

### Sửa lỗi

- Thẻ “Hai tên này có phải một người?”: bấm “Cùng một người” rồi đổi ý, nút Hoàn tác giờ rút cả hai tên khỏi danh sách bí danh,
  không chỉ các câu (trước đây bí danh ở lại và phần sau của cuốn vẫn gộp hai tên). Thẻ vừa quyết nằm ở “Đã quyết” với nút
  Hoàn tác cho tới khi được áp.
- Thẻ “Người này có phải X?” không còn đưa ra người chưa có giọng trong sách (bấm vào chỉ báo “chưa gán được”); không còn ai
  thì thẻ hỏi “… là ai?” như trước.

## [0.4.55] - 2026-10-12

### Nhạc nền (máy tính và điện thoại)

- Xuất sách nói MP3 / M4B có ô "Kèm nhạc nền": nhạc của cuốn được trộn thẳng vào file, vào ra đúng chỗ như khi nghe trong app và
  không bao giờ làm vỡ tiếng; ô tích sẵn khi cuốn đang bật nhạc nền. Sách nói M4B, có nhạc hay không, cũng không còn chỗ chát tiếng
  do nén.
- Trên điện thoại: "Xuất M4B cho app sách nói" và "Xuất sách nói" của sách Nghe ngay cũng có ô "Kèm nhạc nền". Bài nhạc chưa có trong
  máy được tải trước khi trộn; bài không tải được thì báo "N đoạn thiếu nhạc vì chưa tải được bài" khi xong. Đổi nhạc nền rồi xuất lại
  sách Nghe ngay có thể phải đọc lại vài đoạn - hộp xuất báo trước số đoạn. Cuốn dài (trên 20 chương) kèm nhạc thì nên cắm sạc.

### Làm sách trong Studio (máy tính)

- Truyện kể ngôi thứ nhất có dòng như "Góc nhìn của Mai" hay "[POV: Mai]": "Việc cần duyệt" đề xuất luôn "đoạn này kể bởi Mai" (hay
  "kể ở ngôi thứ ba" với "Góc nhìn thứ 3"), bấm "Nhận" là xong; chưa bấm thì máy giữ nguyên. Truyện người kể xưng "ta" không còn bị
  báo nhầm "có vẻ không phải … kể".
- Truyện viết thoại bằng gạch đầu dòng ("- Đi thôi.", "— Ừ.") không còn bị đọc cả cuộc hội thoại bằng giọng của người nói câu
  đầu: mỗi dòng gạch là một lượt nói riêng, như với thoại trong ngoặc kép.
- "Việc cần duyệt" hỏi thêm hai chỗ người nghe hay gặp hai giọng cho một người (cả trên điện thoại): hai tên viết gần giống nhau
  ("Arya" / "Aria") - "Cùng một người" hay "Hai người khác nhau"; và một người không tên nói ngay cạnh lời kể gọi tên một nhân vật
  ("cô gái tóc đỏ" có phải Mira?) - tên được tô trong lời kể, chọn tên (Hoàn tác được) hay "Không ai trong số này". Chưa bấm thì
  máy giữ nguyên.

### Dùng bằng bàn phím và trình đọc màn hình (máy tính và điện thoại)

- Đóng ô Tốc độ, Hẹn giờ hay bảng bên, quyết xong một việc ở "Việc cần duyệt" hay sang trang khác thì con trỏ bàn phím nằm ngay chỗ
  đang làm, không phải Tab lại từ đầu trang; vòng chỉ chỗ đang chọn rõ ở giao diện sáng; trình đọc màn hình đọc chương thành đoạn văn
  (không còn "nút" trước mỗi câu) và không đọc lại tiến độ xuất sách mỗi giây.
- Cài đặt › Phím tắt có công tắc "Phím tắt một chữ cái" để tắt các phím B, M, [ ], ?, J, K, số…; chữ cả app to theo cỡ chữ của
  trình duyệt; vòng quay "đang tải" đứng yên khi máy đặt giảm chuyển động.

## [0.4.54] - 2026-10-12

### Nhạc nền (máy tính và điện thoại)

- Bài nhạc lặp lại liền mạch: vòng mới mờ chéo vào từ chỗ có tiếng, không còn khoảng im hay tiếng click ở chỗ nối; bài có đoạn im cuối
  thì bài kế vào ngay khi tiếng hết.
- Bài có đoạn quá to được hạ cho vừa, không lấn giọng đọc; mức "Rất nhỏ" ghi rõ là dễ nghe lời nhất.
- Bài thay cho bài không tải được không còn mang cách kết của bài gốc; trên điện thoại, sang chương mới cùng bài thì nhạc mờ ra rồi vào
  lại như trên máy tính.

### Sách rất dài (máy tính và điện thoại)

- Tìm chữ trong sách dài nhanh hơn nhiều: ô "Tìm trong sách" của cuốn 3.000 chương tìm hết trong khoảng 1 giây thay vì 5–20 giây
  (máy tính).
- Danh sách chương dài và thư viện vài trăm cuốn không còn giật hay nhảy chỗ khi cuộn lên, kể cả sau khi đổi cỡ cửa sổ; mở chương hay
  Thư viện rồi quay lại thì trang sách (và danh sách chương trong Studio) về đúng chỗ đang xem, mở sách lần đầu thì thấy ngay chương đang
  nghe; dùng bàn phím cuộn xa rồi bấm Tab vẫn đi tiếp từ chương đang chọn.

## [0.4.53] - 2026-10-11

### Nhạc nền (máy tính và điện thoại)

- Bài nhạc kết tự nhiên trước khi bài kế mờ vào, không còn quay lại đoạn dạo đầu; hết chương thì nhạc mờ xong trước khi giọng hết,
  và sang chương mới không còn nghe sót nhạc của chương trước.

### Sách rất dài (máy tính và điện thoại)

- Sách vài nghìn chương không còn ì: trang sách 3.000 chương mở trong khoảng 0,1 giây thay vì 0,7 giây, danh sách chương trong Studio 0,3 giây thay vì 1–1,6 giây, thư viện vài trăm cuốn cũng nhanh hơn. Chương rất dài (hơn một triệu chữ) mở ô "Tìm trong sách" trong khoảng 0,2 giây thay vì 0,6–0,9 giây.
- Làm sách dài trong Studio: tạo sách từ thư mục 3.000 chương mất khoảng 6 giây thay vì 12 giây; xuất file sách 3.000 chương mất khoảng 18 giây thay vì gần 4 phút và báo đang ở chương nào; mở tab Kịch bản của dự án lớn khoảng 1,3 giây thay vì 6–8 giây; điện thoại lấy danh sách chương của sách 3.000 chương dưới 1 giây thay vì gần 20 giây.
- Lưu chỗ nghe nhanh hơn ba lần khi đã nghe nhiều sách (khoảng 0,06 giây thay vì 0,2 giây mỗi lần), file chỗ nghe nhỏ còn một nửa; nhập vài trăm file sách cũng nhanh hơn.

## [0.4.52] - 2026-10-11

### Khi có sự cố (máy tính)

- Máy tắt ngang hay file cài đặt, chỗ nghe, dấu trang bị hỏng thì app không còn lặng lẽ về mặc định rồi ghi đè: bản hỏng được giữ lại cạnh đó (tên có thêm `.hong-` và giờ) và app báo một dòng. Chuyển hay đổi tên thư mục thư viện rồi chọn lại chỗ mới thì chỗ nghe, dấu trang đi theo sách; ổ chứa thư viện chưa cắm thì app nói thẳng thay vì hiện thư viện trống.
- Cuốn đang bị chương trình khác giữ (diệt virus, sao lưu, đồng bộ đám mây) thì app nói vậy, kèm nút "Thử lại" và "Mở thư mục", không gợi ý xoá; sổ dự án hỏng mà còn bản sao tự chụp trước lần nâng cấp thì có nút "Khôi phục bản sao". Thư mục chỉ đọc hay ổ đầy thì app nói đúng như vậy và chỉ cách chọn thư mục khác.
- File sách chép dở hay hỏng được gọi đúng tên ("chép lại từ nguồn") thay vì "không phải file sách"; cuốn đã mở mà mất file chương thì trang sách ghi số chương mất, mở lại đúng file sách ấy là chép bù, chỗ nghe giữ nguyên. Ảnh bìa hỏng không còn làm hỏng cả lượt xuất - sách xuất bằng bìa vẽ từ tên.
- Lưu chỗ nghe không được thì trình phát báo một lần thay vì im lặng; danh sách sách tải lỗi thì hiện lỗi với nút "Thử lại" thay vì "Chưa có sách". Hai cửa sổ app cùng mở không còn ghi đè chỗ nghe, cài đặt của nhau. File cài đặt, chỗ nghe hay danh sách điện thoại đã ghép đang bị chương trình khác giữ lúc mở app thì app chờ một chút, rồi nếu vẫn chưa đọc được thì báo và không ghi đè lên nó cho tới khi đọc được.

### Liên kết máy (điện thoại)

- Điện thoại mở Studio của máy tính như app máy tính: trang cuốn đang làm trên máy tính có “Mở Studio” mở thẳng cuốn ấy; ghép nhiều máy tính thì nút “Mở Studio” ở màn Tải sách hỏi máy nào. Máy tính chưa cho điện thoại sửa thì Studio nói bật ở máy nào, cùng câu với app máy tính.
- Máy tính tắt hay đổi mạng lúc đang mở Studio thì điện thoại không còn để trang trắng: hiện "Máy … không trả lời - đang chờ nối lại" (có Thử lại, Đóng), tự hỏi lại vài giây một lần và mở lại đúng trang đang xem khi máy tính trả lời. Hai máy khác bản thì báo cập nhật ABook ở hai máy cùng phiên bản.

## [0.4.51] - 2026-10-11

### Làm sách trong Studio (máy tính)

- Nhạc nền đa dạng hơn: một bài không còn quay lại ở rất nhiều chương. Bài đã dùng trong 100 đoạn gần nhất chỉ được chọn lại khi không còn bài mới hợp; khi ấy lấy bài dùng lâu nhất, và đoạn vẫn có nhạc chứ không im lặng. Ở bộ đo, số bài khác nhau trong một cuốn tăng gấp đôi mà nhạc không kém hợp truyện.

### Liên kết máy và Nghe sách (máy tính và điện thoại)

- Hai máy cùng sửa một chỗ (người nói, giọng nhân vật, cách đọc tên hay từng câu, phán quyết Nghe lại, “Thu lại”; cả trên điện thoại) thì máy hỏi "Lấy của máy kia" hay "Giữ của tôi" thay vì thay im lặng; sửa gửi từ máy khác cho cuốn đã đổi ở đây chờ bạn chọn. Nghe tiếp một cuốn mà máy kia đã nghe xa hơn thì mở ở chỗ mới hơn (có "Quay lại").
- Thôi ghép ở một máy thì máy kia cũng thôi liệt kê máy này; ghép lại từ cùng máy không thêm dòng trùng. Lỗi ghép nói rõ hơn: ABook bên kia chưa mở hay chưa bật chia sẻ, hay địa chỉ không phải của ABook.
- Sách của máy tính khác: chương đã nghe vẫn đọc theo được khi máy kia tắt; dự án máy kia chưa làm không còn hiện thành sách, cuốn đang làm ghi "Đang làm trên <máy>"; tải về chỉ báo xong khi đủ cả chữ đọc theo và nhạc nền. Máy kia mất mạng thì "Thử lại" nạp lại đúng chỗ đang nghe và tự phát tiếp khi máy kia trả lời.
- Bấm một câu ở chương khác rồi dừng ngay không còn đưa trình đọc về đầu chương.
- Mở Studio của máy tính đã ghép ngay trong app: nút “Mở Studio” ở dòng máy ấy (Cài đặt) và ở trang cuốn đang làm trên máy ấy - không ghép lần hai, không cảnh báo chứng chỉ. Máy ấy chưa cho sửa thì app nói bật ở đâu; máy ấy tắt thì app báo và tự nối lại khi nó bật. Danh sách máy đã ghép bị hỏng thì bản hỏng được giữ lại và app báo một dòng, không còn mất im lặng.
- Lời tác giả / người dịch ở cuối chương (“Lời tác giả:”, “A/N”, “T/N”, lời xin bình luận, ủng hộ…) được gợi ý bỏ khỏi phần đọc như dòng ghi công - mặc định vẫn đọc, bạn bấm mới bỏ.

### Bảo mật (máy tính)

- App Windows dùng Python 3.14.8: bản vá bảo mật cho kết nối mã hoá giữa các máy trong nhà (OpenSSL 3.5.9 và hai lỗi của SSLContext).

## [0.4.50] - 2026-10-11

### Điện thoại và Nghe sách (máy tính và điện thoại)

- File sách có một bài nhạc nền hỏng vẫn mở được: đoạn ấy chỉ không có nhạc, máy báo một dòng; sách xuất lúc còn chương chờ thu lại ghi đúng giọng đang nghe trong file, không lộ số "câu chờ thu lại". Bài nhạc của chương không phát được thì hộp "Nhạc nền" nói ra, và tua giữa chương thì nhạc theo đúng chỗ.
- Hết phần 1 nghe nối sang phần 2 không còn báo "Đã nghe hết sách", và phần 2 giữ tốc độ đang nghe; thẻ "Tối qua nghe tới đâu" ẩn khi bạn đã nghe tiếp sau đó; thẻ "Đang nghe dở" và nút trên trang sách cùng một chỗ nghe tiếp (chương nghe dở giữa chừng mở lại đúng chỗ, không về 0:00), "Còn x phút" khớp thanh phát.
- Thanh "Nghe từ câu này" không che thẻ "Chương tiếp theo"; ở cửa sổ hẹp tên chương trên thanh phát co trước các nút; dấu trang không còn hai lớp ngoặc kép.

## [0.4.49] - 2026-10-11

### Làm sách trong Studio (máy tính)

- Cài Studio nhẹ đi khoảng 258 MiB: bộ cài không còn kéo theo 64 thư viện thí nghiệm mà app không dùng (voxcpm, funasr, modelscope, datasets, pyarrow...); Studio đã cài thì vẫn chạy như cũ.
- Đổi giọng người kể chắc chắn vào sách: giọng bạn đã chọn cho người kể (dù chưa áp dụng) không còn chọn được cho nhân vật và ngược lại, người kể được áp trước; nếu giọng ấy vẫn không đổi được thì "Việc cần duyệt" có thẻ "Chưa đổi được giọng…" với nút chọn giọng khác. Đầu trang ghi giọng kể sẽ dùng kèm "chờ áp dụng", hàng người kể ghi số câu chờ thu lại, và chương chờ thu lại theo sửa của bạn vẫn nghe được bản cũ (cùng chữ đọc theo của bản ấy) thay vì báo "Có lỗi"; hộp Xuất sách báo bao nhiêu chương đang chờ thu lại và sách xuất dùng bản thu cũ, file .abook như thế vẫn là sách trọn vẹn.
- Trình tạo sách cho "Xem hết" mọi dòng ghi công / xin ủng hộ theo từng chương và bỏ riêng dòng đầu chương hay cuối chương, danh sách ghi rõ dòng nào bỏ, dòng nào vẫn đọc; nhập EPUB không còn chép một dòng gợi ý cho mỗi chương vào danh sách lưu ý.
- Khi máy gộp hai cách viết một tên ("Toko" về "Tooko"), Diễn biến ghi rõ chương nào, bao nhiêu câu; phép gộp chạm từ 5 câu có thẻ nhẹ "Đúng, cùng một người" / "Không, là người khác". Cách đọc mà ký hiệu trong từ khiến máy không dùng được (như "Mở/đóng") không lưu được nữa (cả trên điện thoại) và không làm thu lại câu nào; tab Nghe lại chỉ gọi là "tên riêng" khi câu thật sự lệch ở tên.
- Phán quyết ở tab Nghe lại đi theo dự án (cả trong file .abookproj); tab "Duyệt trước khi thu" có con số, cộng với "Việc cần duyệt" đúng bằng số điện thoại báo.
- Mở file .abookproj của dự án đã có trên máy (máy tính và điện thoại) gộp sửa của cả hai bên (cách đọc, người nói, giọng, phán quyết Nghe lại, thẻ đã quyết) thay vì bỏ một bên: sửa chỉ có ở một bên thì giữ, cùng một chỗ sửa khác nhau thì bản sửa sau thắng, và máy báo "Đã gộp N sửa từ file, M sửa giữ bản của máy này vì mới hơn".
- Giao câu cho người mới ở tab Kịch bản không còn bị báo "không áp được"; thẻ lượt thoại không còn ghi "chưa thu" cho câu đã thu; hộp Áp dụng không đếm là thu lại khi câu được giao cho người cùng giọng.

### Điện thoại và Nghe sách (máy tính và điện thoại)

- Nhạc nền "Nghe ngay" trên điện thoại có lại khi mạng về: mở sách lúc mất mạng (mọi bài tải hỏng) không còn im tới khi mở lại cuốn, và khi chỉ còn một bài lặp thì bài tải hỏng về hàng lúc bài ấy quay lại đầu (thử lại sau 5, 10, 20 phút như đã định).
- Chỉnh mức nhạc nền của sách "Nghe ngay" trên máy tính có hiệu lực ngay, không phải tải lại trang; "Nhạc của tôi" đổi bài mà số bài như cũ cũng vậy.
- Nhạc nền "Nghe ngay" trên máy tính như điện thoại: bài tải hỏng thì bài sau vào ngay thay vì im cả khoảng của bài ấy; bài hỏng thử lại sau 5, 10, 20 phút ở chỗ đổi bài rồi thôi tới lần mở sau.
- Bài nhạc nền tải đứt giữa chừng (Wi-Fi rớt, nguồn ngắt kết nối) không còn nằm lại trong máy như bài tốt rồi phát mãi một mẩu đầu bài: máy coi là mất mạng và tải lại sau.

### Phát triển

- `uv.lock` khoá đúng môi trường Studio: torch/torchvision/torchaudio bản CUDA từ index cu128 (trước là bản CPU của PyPI), lock chỉ cho Windows, và một test giữ lock với `studio-requirements.txt` khớp từng gói (kèm `uv lock --check`).
- Kiểm thượng nguồn so với ghim của origin/main (`--pins-ref`), không với cây đang chạy công cụ: chạy từ checkout cũ từng báo timm, vieneu, sea-g2p "có bản mới" dù main đã ghim bản mới nhất.
- Đóng băng thư viện Studio từ chối khi runtime dev lệch ghim của pyproject (bộ cài lùi bản mà không ai thấy), và để ngoài bộ cài hai wheel Qt mới của PySide6 6.12 (WebEngine, Pdf).

## [0.4.48] - 2026-10-11

### Làm sách trong Studio (máy tính)

- Đổi được giọng người kể mà không phải tạo lại sách: hàng "Người kể" ở tab Nhân vật có nút đổi giọng như một nhân vật (nghe thử, hộp Áp dụng nói trước bao nhiêu câu kể đã thu sẽ thu lại); giọng nhân vật đang dùng thì không chọn được để người kể luôn có giọng riêng.
- Trình tạo sách gợi ý bỏ cả dòng xin ủng hộ, quảng cáo hay "Đọc truyện tại…" ở cuối chương (ghi "cuối chương"), cùng chỗ với dòng ghi công đầu chương; mặc định vẫn đọc như file truyện, chỉ bỏ khi bạn bấm "Bỏ khỏi phần đọc".
- Khi máy viết tên nhân vật lệch với sách ("Toko" trong khi chương chỉ viết "Tooko", "Kim Jae Hun" cho Kim Jaehun), Kịch bản và danh sách nhân vật hiện đúng tên sách viết; bí danh bạn đã gộp vẫn theo bạn.

### Điện thoại và Nghe sách (máy tính và điện thoại)

- Thông báo "có việc mới cần duyệt" trên điện thoại báo đúng con số trên tab Việc cần duyệt của Studio (không còn đếm việc đã quyết hay câu đã chấm), và bản chụp "Việc cần duyệt" trong file dự án chỉ liệt kê việc còn phải quyết.
- Nhạc nền trên điện thoại như máy tính: bài trên 40 MB không tải mà chọn bài khác, bài tải hỏng thử lại thưa dần rồi thôi thay vì tải đi tải lại mãi.
- Gộp người trên sách mở từ file có dấu "Chờ áp dụng: gộp vào …" như trong Studio; ý muốn chưa áp (gộp, đổi giọng) không theo file sách hay đồng bộ sang máy khác; "Thu lại" cả nhóm câu chạy cả trên điện thoại.
- "km/h", "50km/h", "m/s", "kg/m2", "mg/ml" đọc là "ki lô mét trên giờ", "mét trên giây"… thay vì "ki lô mét, hát"; "và/hoặc", ngày "12/3" hay phân số "1/2" vẫn đọc như trước. Cả Studio lẫn Nghe ngay.
- "Đọc từ này là…" trên sách mở từ file (máy tính và điện thoại) nói trước khi lưu từ ấy có trong bao nhiêu câu và bao nhiêu câu đã thu sẽ phải thu lại, ở những chương nào; cả hai máy còn báo những câu mà ký hiệu trong từ (như "Mở/đóng") khiến cách đọc không dùng được.

## [0.4.47] - 2026-10-11

### Làm sách trong Studio (máy tính)

- Lời báo nói đúng cái giá: sách chưa thu câu nào thì đổi giọng, giới tính hay cách đọc tên không còn dọa "thu lại N câu"; hộp Dừng / Tiếp tục giữa lúc phân tích nói thẳng có thể ra một cuốn khác và mời "Làm lại phân tích từ đầu"; "Giữ nguyên" hay "Để máy quyết" không còn đếm là thay đổi chờ áp dụng; hộp Gộp và hộp đổi giới tính nói giọng sẽ dùng, người đã gộp có dấu "Chờ áp dụng: gộp vào …".
- "Việc cần duyệt" gọn hơn: số trên tab chỉ đếm việc quyết được ngay (thẻ chỉ áp khi làm lại phân tích nằm nhóm riêng cuối trang), thẻ thu âm lỗi bỏ câu đã chấm ở tab Nghe lại, thẻ giọng chung tự xong khi đã chọn giọng mới, thẻ ngoặc 『』 có "Đúng rồi, giữ nguyên"; vai phụ không tên không còn hiện "Unknown".
- Mất kết nối tới ABook thì trang dự án vẫn giữ và báo "đang thử lại" thay vì trang lỗi tiếng Anh; sửa người nói hay cách đọc tên mà máy chủ từ chối thì màn hình trở lại đúng như trước; đóng bảng cách đọc chưa lưu hay Ctrl+Z khi không còn gì để hoàn tác đều có lời báo.
- Nhạc nền chỉ tải khi cần: tắt nhạc không tải gì, "Đổi bài" chỉ tải bài mới, tab Nhạc nền báo "Đang tải sẵn nhạc nền: x MB / y MB" và có nút "Huỷ tải"; bài trên 40 MB (bản dài 30-50 phút) máy chọn bài khác thay vì tải.
- Tab Kịch bản: có ô tìm chữ trong chương (gõ không dấu cũng thấy, Enter nhảy tới chỗ kế, phím / để gõ), bấm tên người nói là CHỈ xem câu của họ (bấm lại để xem tất cả; thêm "Chưa rõ" cho câu máy chưa biết ai nói), "Thu lại câu này" (nút ↻ hay phím R, cả nhóm câu Shift-chọn), tải lại trang vẫn về đúng câu đang chọn, và hai cửa sổ sửa cùng một câu thì cửa sổ sau được báo "Câu này vừa được sửa ở cửa sổ khác" (không chặn).
- "Cách đọc tên" thêm "Thêm cách đọc cho từ bất kỳ" (viết tắt, địa danh, ký hiệu liền nhau, không chỉ tên nhân vật): gõ xong thấy có bao nhiêu câu có chữ ấy và bao nhiêu câu đã thu sẽ phải thu lại trước khi lưu.

## [0.4.46] - 2026-10-11

### Thêm sách từ file (máy tính và điện thoại)

- EPUB đọc đúng chương hơn: chương cắt thành nhiều file không còn thành nhiều "chương", mục lục hỏng hay thiếu vẫn mở được sách, bảng số trang và mốc không thành chương, nút "Quyển" không cướp tên chương con. Chữ ẩn (số trang, chú âm ruby) không bị đọc, chữ cái đầu chương vẽ bằng ảnh không mất, ô bảng, chú thích, thơ không dính chữ. Bìa, bản quyền, mục lục, lời Project Gutenberg / Wikisource hiện ra nhưng chưa tích, kèm lý do.
- TXT và DOCX: "Hồi thứ nhất", mục lục trong file, tên / tác giả Project Gutenberg, file không phải UTF-8 (đoán đúng tiếng Việt, Tây Âu, tiếng Trung và nói ra đã đọc theo bảng mã nào); DOCX có tiêu đề cảnh, tên sách ở Heading 1 hay chương in đậm "I. KHỞI ĐẦU" chia đúng chương.
- Sách EPUB và DOCX có chú thích: bước xem trước nói "Tìm thấy N chú thích" kèm ví dụ và đề xuất ba ô, mặc định không tích gì - "Không đọc số chú thích", "Đọc lời chú ở cuối chương" (cả lời chú ở chương Endnotes riêng, hay trong footnotes.xml của Word), "Bỏ lời chú"; lời chú nằm giữa chương được đặt xuống cuối chương cho khỏi cắt ngang câu, chữ không đổi; chương toàn lời chú hiện ra chưa tích với nhãn "Chú thích". ABook không tự bỏ hay sửa chữ của truyện.
- Dòng xin ủng hộ ("Xin ủng hộ: Momo…, Agribank…"), "Đọc truyện mới nhất tại…", "Nguồn: …", dòng converter và "Hết chương" ở CUỐI chương cũng hiện thành gợi ý "Bỏ dòng này khỏi phần đọc" như dòng ghi công đầu chương (bước xem trước và trang sách), mặc định không bỏ gì; lời thoại hay câu truyện chỉ nhắc đến "ủng hộ", ngân hàng hay một địa chỉ web thì không bị gợi ý nhầm. Máy tính và điện thoại như nhau.

## [0.4.45] - 2026-10-10

### Làm sách trong Studio (máy tính)

- Dự án và thư viện lớn mở nhanh hơn: hộp "Việc cần duyệt" của cuốn 400 chương từ khoảng 3 phút còn vài giây, "Áp dụng N thay đổi" xem trước từ 16 giây còn nửa giây, trang "Cách đọc tên" và "Phân vai" mở trong chưa tới một giây; tab Việc cần duyệt chỉ tải con số, danh sách đầy đủ khi mở tab.
- Thư viện hàng trăm cuốn: trang Nghe và việc mở một cuốn theo mã nhanh hơn (hỏi thư viện cách 0,14 giây xuống vài chục mili giây), bìa sách tải khi cuộn tới, lưu một cách đọc tên hiện ngay không chờ tải lại cả danh sách, và xoá nhiều cuốn liền không còn mở mỗi lần một luồng chờ.
- Xuất cả dự án (`.abookproj`) chạy nền: bấm là hộp "Xuất" có ngay thanh tiến độ "Đang đóng gói (k/n)…" và nút "Huỷ xuất" (huỷ thì không còn file nào, kể cả file dở), đóng hộp hay sang trang khác thì việc vẫn chạy và mở lại hộp là thấy tiến độ, đóng app giữa chừng thì dọn gọn (file tạm sót lại cũng được dọn ở lần mở app sau); file ra y hệt bản trước từng byte. Rời trang giữa lúc đang gói thì thông báo nổi giữ tiến độ và báo khi xong (không còn báo nhầm "Đã huỷ xuất"), chuyển sang phần khác của bộ không mang nút Huỷ hay kết quả sang phần kia, và xuất file sách `.abook` chạy cùng lúc không còn lẫn tiến độ tải nhạc hay bị huỷ chéo.

## [0.4.44] - 2026-10-10

### Làm sách trong Studio (máy tính)

- Hàng tab của trang dự án (và của trang cuốn sách) ở cửa sổ hẹp giờ lăn chuột thường là chạy sang ngang, hai đầu có nút mũi tên tròn báo còn tab; trước đây phải giữ Shift mới lăn được.
- Bấm "Áp dụng" ở sách đã xong mà Studio không khởi động được (chưa cài, thiếu Ollama...) không còn làm mất các sửa đang chờ: nút "Áp dụng N thay đổi" vẫn còn, và lỗi hiện ngay trên trang kèm nút "Thử lại".
- Studio đã cài mà mất Ollama (file bị xoá hay hỏng) giờ có thẻ "Sửa Studio" ở màn Dự án tải lại đúng phần ấy; lời khuyên khi Ollama không chạy không còn bảo mở biểu tượng ở khay (Studio dùng Ollama riêng, tự bật). "Nghe thử" khi chưa có Studio có nút dẫn tới chỗ cài; cài Studio dở vì mất mạng nói "Mất mạng giữa chừng - bấm Cài tiếp để làm tiếp" (nguyên văn lỗi nằm trong "Chi tiết").
- Hộp "Xuất…" chọn "Sách nói M4B" mà máy chưa có công cụ ghép âm thanh (khoảng 31 MB) mời tải ngay trong hộp, thay vì báo lỗi sau khi bấm. Xuất file sách / dự án có nhạc nền chưa tải về máy nói "Đang tải nhạc nền (k/n)…" và có nút "Huỷ xuất" (huỷ thì không ghi file nào).
- Xuất lần hai vào cùng thư mục không còn ghi đè lên bản trước: file hay thư mục mới thành "tên (2)", "tên (3)".
- Mở file dự án `.abookproj` sang máy khác giữ được mốc chữ sáng theo giọng đọc (trước đây mất hết vì giờ sửa file đổi khi giải nén). "Mở dự án có sẵn" chọn nhầm thư mục nói rõ cần chọn thư mục dự án; hộp xoá dự án / xoá khỏi thư viện nhắc có 30 giây để "Hoàn tác"; sửa cách đọc tên xong bằng Enter thì tiêu điểm bàn phím về nút "Sửa" của dòng ấy.
- Thư viện có dự án và bản nhập từ file cùng tên: dưới tên ghi "Dự án" hoặc "Đã nhập" (kèm ngày thêm).
- Giao diện sáng: viền nút phụ và ô nhập đậm hơn (đạt 3:1 với nền), mục menu đang chọn bằng bàn phím có vòng viền rõ; giao diện tối không đổi.

### Ghép máy và thêm sách (máy tính và điện thoại)

- Ghép máy với chính nó (gõ địa chỉ của máy này kèm mã đang hiện) bị từ chối bằng câu rõ ràng thay vì nhân đôi thư viện. Nhập sai mã nói còn mấy lần thử; mã sai 5 lần thì nói phải tạo mã mới ở máy kia.
- Khung mã ghép luôn ghi địa chỉ máy này (không chỉ khi bật điều khiển sản xuất), vân tay nằm trong "Chi tiết kỹ thuật" và nói đối chiếu với dòng nào bên máy kia; "Hết hạn sau" thẳng hàng dưới mã ở màn hẹp. Lỗi chứng chỉ máy kia đổi bảo "Thôi ghép rồi ghép lại".
- Trình duyệt ghép xong vào thư viện (chỉ vào Studio khi thiết bị có quyền điều khiển sản xuất). Trang ghép ghi tên máy.
- Một từ "Thôi ghép" ở mọi nơi; hộp Thôi ghép trong Cài đặt gọi "thiết bị" cho cả máy tính, điện thoại lẫn trình duyệt. Điện thoại hỏi trước khi thôi ghép một máy đang nghe thư viện của nó.
- Tên sách lấy từ tên file bỏ dấu gạch dưới và chuỗi "--" (Tam_Quoc_Dien_Nghia thành Tam Quoc Dien Nghia; máy tính và điện thoại như nhau). File TXT không có chữ nói rõ tên file và cách thử (mở bằng Notepad, lưu UTF-8).
- Điện thoại nói cùng lời với máy tính khi ghép (cả điện thoại): nhập sai mã vào điện thoại cũng đếm lùi số lần thử, ghép bằng địa chỉ của chính điện thoại bị từ chối, và lỗi chứng chỉ máy kia đổi bảo "Thôi ghép rồi ghép lại".
- Chip nhạc nền "Máy chọn: …" hiện đủ tên tâm trạng thay vì cắt giữa chữ.

### Nhạc nền (máy tính và điện thoại)

- Bài nhạc hết khi cảnh chỉ còn dưới 20 giây thì để bài kết tự nhiên rồi lặng tới cảnh sau, không còn nối một bài mới chỉ vài giây rồi lại đổi.
- Lời dẫn thoại bao gạch kiểu "– Lizz nói –" và câu thường mở bằng "Phần…", "Phía…" không còn bị coi là chỗ đổi cảnh, nên nhạc không đổi bài giữa đoạn hội thoại. Tiêu đề góc nhìn ghi tên ("—Nanato—"), "Phần 4:", "-o0o-" vẫn đổi cảnh như cũ.
- Bài kết sớm trước khi đổi cảnh thì cảnh sau không mở lại đúng bài ấy; nếu không còn bài nào khác, bài mở lại sau quãng lặng chứ không lặp ngay từ đầu.
- "Phần 1: Khởi đầu", "Phần II: Bóng tối", "Phần thứ hai" lại được nhận là tiêu đề phụ. "— Vâng —", "— Rầm —", "— Hết —" thì không.

## [0.4.43] - 2026-10-10

### Làm sách trong Studio (máy tính)

- Bấm liên kết ngoài trong cửa sổ app (trang mã nguồn ở Cài đặt, giấy phép và trang bài nhạc ở màn "Đang nghe") giờ mở bằng trình duyệt mặc định; trước đây không có gì xảy ra.
- "Nghe thử" khi máy đang bận nói rõ cuốn nào đang chiếm máy và đang ở bước phân tích hay thu âm, và nói thật việc nên làm (không mời Dừng giữa lúc phân tích).
- Thời gian còn lại cạnh "N% tổng" ghi rõ của bước nào ("pha phân tích còn khoảng 2 giờ"), không còn "sắp xong" khi còn bước sau.
- Lỗi của lần làm sách hiện bằng câu tiếng Việt kèm việc nên làm (card đồ hoạ hết bộ nhớ, Ollama chưa chạy, ổ đĩa đầy); nguyên văn kỹ thuật nằm trong "Chi tiết" - chương nào lỗi cũng hiện thế trên hàng chương, không còn dòng lỗi thô.
- Tab Nhân vật: dưới hàng "Người kể chuyện" nói giọng kể đổi ở đâu (cuốn chưa chạy có nút "Đổi giọng kể") hay vì sao không đổi được.
- Hộp "Xuất…" của dự án có thêm "Sách nói M4B". Tên chương tự đặt từ dòng đầu của file không còn bị cắt giữa từ (nhập EPUB cũng vậy, máy tính và điện thoại cắt giống nhau). Tab "Cần nghe lại" của cuốn chưa thu âm ghi "chưa có câu nào để kiểm".
- Trang dự án đã bị xoá hiện "Dự án này không còn" và thôi hỏi máy chủ; phần nào của trang bị lỗi thì máy chủ trả lời gì hiện lên trang và nhịp hỏi lại thưa dần.
- Xoá một dự án hay bỏ một cuốn nhập từ file `.abook` khỏi thư viện có nút "Hoàn tác" trong 30 giây (lỡ tay thì cuốn về đúng chỗ cũ); hết hạn, hay lúc mở / đóng app, cuốn vào Thùng rác của Windows như trước. Mở lại đúng file `.abook` vừa bỏ trong 30 giây, đổi thư mục thư viện giữa chừng, hay Thùng rác lỗi giữa hai bước đều không làm cuốn đã xoá kẹt lại hay sống lại; cuốn quá lớn so với Thùng rác (Windows sẽ hỏi "xoá hẳn") được hỏi ngay lúc bấm xoá, bấm "Không" thì cuốn ở nguyên chỗ cũ, và đóng app không bao giờ hiện hộp ấy. Ctrl+lăn trên hàng tab là phóng to của trình duyệt, không bị hàng tab nuốt; ghép với chính máy này gõ bằng tên máy (`.local`) hay địa chỉ IPv6 cũng bị từ chối.

### Nghe ngay (điện thoại)

- "Xoá khỏi điện thoại" có nút "Hoàn tác" trong 30 giây (lỡ tay thì cuốn về đúng chỗ cũ, cả chỗ đang nghe và phần đã sửa); điện thoại không có Thùng rác nên hết hạn, hay lúc mở lại app, cuốn bị xoá hẳn như trước.

## [0.4.42] - 2026-10-10

### Sửa nhỏ khi dùng hằng ngày (máy tính và điện thoại)

- Đóng hộp thoại thì con trỏ bàn phím về đúng nút đã mở nó (kể cả khi mở từ menu …); chọn giọng bằng ←/→ và Tab không còn dừng ở từng nút "Thử giọng".
- Sửa sách: đổi tên hay tác giả xong hộp vẫn mở để sửa tiếp; sách chỉ có chữ đổi tên chương bằng một ô "Tên chương"; menu ghi "Sửa tên, tác giả, bìa…". Có thể đặt mức to nhỏ của nhạc nền ngay trong menu nhạc của sách chỉ có chữ.
- Xoá sách khỏi máy thì lời chào buổi sáng không còn nhắc đêm nghe của sách đó. Cài đặt giọng: nút "Lưu" khóa mà không cần kiểm tra; Giới thiệu có đường dẫn GitHub bấm được và không còn ghi chú dành cho người bảo trì.
- Chữ "Hoàn tất" đủ tương phản; "Lần xuất gần nhất" ghi định dạng và giờ; màn 375 px không còn nút tràn hay thông báo che đầu hộp; ghép máy lỗi được đọc ra, tắt chia sẻ Wi-Fi có thông báo; Nhạc của tôi đọc rõ tên bài ở mỗi nút.
- Chưa chọn giọng thì giọng VieNeu mặc định là giọng dẫn truyện trung tính (Phạm Tuyên, Ngọc Linh, Thanh Bình) thay vì giọng đầu danh sách.

### Nghe ngay (điện thoại)

- Sách chỉ có chữ (EPUB, TXT) xuất được thành sách nói ngay trên điện thoại: menu … của sách → "Xuất sách nói (M4B)…". Điện thoại đọc cả cuốn bằng giọng đang chọn cho cuốn rồi ghép thành MỘT file M4B có mục lục chương, tên sách, tác giả và bìa; bạn đặt tên và chọn nơi lưu. Việc chạy nền (tắt màn hình vẫn chạy) có thông báo tiến độ và nút "Dừng", nhường cho chương bạn đang nghe; dừng hay app bị đóng giữa chừng thì phần đã đọc xong được giữ, xuất lại làm tiếp từ đó. Giọng trực tuyến gửi cả cuốn ra ngoài nên hộp nói rõ trước khi bắt đầu. Điện thoại chỉ làm M4B (máy tính còn làm được MP3).

### Trình phát và bàn phím (máy tính)

- Màn "Đang nghe": menu Nhạc nền và Giọng đọc không còn tràn đáy màn điện thoại (danh sách cuộn trong hộp); thanh mini ở cửa sổ 1280 px giữ chỗ cho tên chương dù có đủ nút nhạc / giọng / hẹn giờ; chữ "15" ở nút lùi / tới đủ lớn để đọc.
- Bàn phím và trình đọc màn hình: Tab đầu tiên là "Bỏ qua tới nội dung"; các tab Đọc theo / Chương / Dấu trang đổi bằng ←/→ (Home/End); hộp Tốc độ và Hẹn giờ có tên, hộp tốc độ mở ra ngay ở mức đang chọn; thanh tua không đọc vị trí quá độ dài chương; Tìm trong sách chọn kết quả bằng ↑/↓. Phím ? (hay nút bàn phím ở màn "Đang nghe") mở bảng phím tắt.
- Thông báo "Đã thêm dấu trang" hiện ở dưới khi màn "Đang nghe" mở, không che tab Dấu trang; tiêu đề cửa sổ theo chương đang nghe; thẻ "Lần hẹn giờ vừa rồi" không bị nút × đè lên chữ ở màn hẹp.

## [0.4.41] - 2026-10-10

### Nghe ngay và thư viện

- Bản tăng tốc của giọng VieNeu không khởi động được thì đọc ngay bằng bản thường (trước đây có thể im tới hai phút); thẻ giọng không còn khoe số đo của bản tăng tốc đã hỏng, và nói rõ khi máy không chạy được nó (cần Windows 64-bit, CPU có AVX2).
- Chưa chọn giọng mà máy đã có giọng VieNeu thì Nghe ngay đọc bằng giọng VieNeu (chữ không rời máy) thay vì giọng trực tuyến.
- Hộp thoại cao hơn cửa sổ (điện thoại, cửa sổ thấp) cuộn được bên trong, nút Đóng luôn thấy; tải tiếp sau Huỷ không còn làm thanh tiến độ tụt về 0.
- Thư viện: sách không tác giả không còn lấy tên giọng làm phụ đề; hai sách trùng tên hiện ngày thêm; tìm không thấy nói "không có sách nào khớp"; thông báo xoá và xuất nói đúng (Thùng rác, cỡ "0,5 MB", chỉ tên file); nút lớn hơn trên màn hẹp.
- Sách chỉ có chữ (EPUB, TXT) xuất được thành sách nói: menu … của sách → "Xuất sách nói (MP3 / M4B)…" chọn MP3 (mỗi chương một file kèm danh sách phát) hay M4B (cả cuốn một file có mục lục chương), giọng đang chọn đọc cả cuốn ở nền (hiện chương i/N, phần trăm, còn bao lâu; nhường cho chương bạn đang nghe). Huỷ hay tắt app giữa chừng thì phần đã làm được giữ, xuất lại làm tiếp từ đó; máy chưa có ffmpeg thì tải ngay trong hộp. Chỉ máy tính; điện thoại chưa có.
- Điện thoại: chưa chọn giọng mà điện thoại đã tải giọng VieNeu thì lõi đọc (cả khi phát từ widget, xe hơi) cũng dùng giọng VieNeu đầu danh sách, đúng như tên giọng màn hình hiện - không còn đọc bằng giọng Edge gửi chữ ra ngoài.
- Sửa sách: có ô "Tác giả" dưới ô tên (máy tính và điện thoại). Tên mới hiện ở thư viện (phụ đề, xếp và tìm theo tác giả), trên trang sách, trong file sách nói xuất ra và đi theo file .abook / bản gửi về máy kia; để trống nếu không rõ tác giả. Sách làm trong Studio chưa có mục này.
- Xuất sách nói: dòng "Lần xuất gần nhất" trong menu sách nói tên file (hoặc thư mục) thay vì đoạn đầu đường dẫn bị cắt; rê chuột vào là thấy đường đầy đủ. Tải lại app khi đang ở trang khác (không phải trang sách đang xuất) vẫn thấy lại thông báo tiến độ có % và nút Huỷ.
- Xuất sách nói: bấm "Tải công cụ" ghép âm thanh xong thì hộp biết ngay (trước đây vẫn mời tải vì yêu cầu kế bị máy chủ từ chối), nút Huỷ và "Tải công cụ" không còn làm hỏng yêu cầu kế tiếp; thông báo "Đã dừng" không còn nút Huỷ cũ; xuất MP3 xong thông báo tên thư mục + số file thay vì cả đường dẫn dài.

## [0.4.40] - 2026-10-10

### Việc cần anh và Studio

- Hộp "Đổi giọng": đang tải giọng thêm (ZeroTTS, Supertonic) có nút "Huỷ" như ở Cài đặt; huỷ rồi hộp ghi "Đã huỷ - lần tải sau làm tiếp từ chỗ dừng", phần đã tải giữ lại nên bấm "Tải giọng" là tải tiếp, không phải tải lại từ đầu.
- Thẻ "Người kể của đoạn": đoạn đã phân tích xong thì lựa chọn chỉ áp khi làm lại sách, nên thẻ xuống cuối danh sách, và sau khi bấm nằm trong nhóm riêng "Đã ghi, áp khi làm lại sách" thay vì "chờ áp dụng". Nút nói rõ đổi thành gì ("Không phải X kể - đoạn kể ngôi thứ ba", "Giữ X là người kể").
- Tab Kịch bản đánh dấu thêm câu máy chỉ chắc vài chục phần trăm ai nói và câu có cách xưng hô lệch - đúng những câu hộp "Việc cần anh" hỏi. "Xác nhận cả chương đúng" có Hoàn tác (nút trên thông báo và Ctrl+Z).
- Đổi sang giọng khác giới: hộp "Đổi giọng" hỏi "đổi cả giới?" ngay trong hộp, rồi ghi giới theo; dòng chờ áp dụng ở tab Nhân vật hiện giới mới.
- Thẻ có nhiều lựa chọn gom bớt vào "Người khác…"; thẻ 『』 và thẻ lượt đối đáp có một dòng giải thích hai phạm vi, số "Ảnh hưởng" đổi theo phạm vi đang chọn. Thẻ lượt đối đáp không tô lựa chọn đầu như thể máy đề xuất.
- Cài Studio (và mọi mô-đun tải thêm) trên mạng chập chờn: khi kết nối đứt giữa chừng mà máy chủ không báo lỗi, app tự nối tiếp từ chỗ đã tải thay vì báo "không đúng bản đã ghim" rồi xoá cả phần đã tải; hết lượt thử thì báo mất mạng và giữ phần đã tải để bấm "Cài tiếp".
- Chữ rõ hơn: lỗi nghe thử không còn hiện tên lỗi của máy; báo "Thu lại N câu" thống nhất; gợi ý tên người kể không còn mảnh chồng lấn; ô chọn chương ở màn hẹp không còn bị cụt chữ; thông báo có nút ✕ để gạt đi khi che chữ; nhãn cách đọc của mỗi câu hiện mờ trên màn cảm ứng.
- Máy chưa cài Studio: menu sách chữ, trang dự án và trình "Tạo sách nói" nói thẳng "cần card NVIDIA, tải khoảng 20 GB" kèm nút "Cài Studio" dẫn tới thẻ cài; vẫn tạo được dự án (dự án chờ tới khi cài xong) và không còn hiện ước tính thời gian khi chưa có Studio. Cài đặt > Studio có khối trạng thái ở đầu mục, các tuỳ chọn chỉ dùng cho Studio hiện mờ khi chưa cài.
- Trang dự án gọi model phân tích bằng tên dễ hiểu ("Model phân tích bản 4") thay vì tên kỹ thuật.
- Nút "Huỷ" khi tải thêm giọng VieNeu, giọng Supertonic, Phân tích nhạc và model nhạc theo đoạn: phần đã tải được giữ, lần tải sau làm tiếp từ chỗ dừng ("Đã huỷ - lần tải sau làm tiếp từ chỗ dừng").
- Điện thoại cũng có nút "Huỷ" khi tải giọng VieNeu, giọng Supertonic và Phân tích nhạc (cả trong khối lỗi của trình phát): phần đã tải được giữ, lần tải sau làm tiếp từ chỗ dừng, như trên máy tính.
- Màn hẹp hay màn cảm ứng: lựa chọn trong Cài đặt, "Thử giọng", nút bìa, "Xem các tab sau", menu chương, nút ✕ của thông báo, "Quay lại chỗ cũ", nút "Thư viện" và các nút tương tự đủ 40 px để chạm trúng; màn rộng giữ nguyên.
- Câu "chữ của sách không rời khỏi máy" nói thêm cho đủ: app có hỏi mạng lấy cấu hình và danh mục nhạc, không gửi chữ của sách.

### Nhạc nền

- Nhạc nền theo sát chỗ truyện lúc căng lúc dịu TRONG một chương hơn: trong "Phân tích nhạc" có thêm một model nhỏ tuỳ chọn ("Học sinh không khí cảnh", tải thêm 0,71 GiB, chạy trên CPU, khoảng 18 giây cho mỗi giờ audio) đọc chữ từng đoạn rồi đoán đoạn nào vui hơn, căng hơn mức chung của chương. Khi chưa tải, nhạc chọn như trước. Sách làm ở máy tính vẫn mang sẵn lựa chọn ấy sang điện thoại.
- Cũng model ấy giờ đoán cả đoạn nào sôi nổi, đoạn nào lặng trong chương, nên nhạc nhanh/chậm, mạnh/nhẹ đổi theo đúng chỗ truyện hơn hẳn trước (trước đây độ sôi nổi chỉ lấy từ cảm xúc từng câu). Mức sôi nổi chung của chương giữ như cũ.
- Cũng model ấy giờ đoán mức vui/buồn chung của cả chương, sát hơn cách suy từ cảm xúc từng câu như trước. Ai đã tải model thì chỉ cần cập nhật thêm vài chục KB (không phải tải lại 0,71 GiB) rồi bấm "Tính lại cảm xúc nhạc" cho sách muốn dùng.
- Nút tải ghi rõ việc và dung lượng thật theo một đơn vị (MB = 1 triệu byte), vd "Tải Phân tích nhạc (57 MB)". Thẻ "Nhạc theo sát từng đoạn" giờ hiện ngay trong Cài đặt > Nhạc nền kể cả khi chưa nhập bài nào, ghi tổng dung lượng gồm cả Phân tích nhạc nếu chưa có, và nói lý do khi máy chưa dùng được thay vì ẩn đi.
- Trang nhạc không còn khựng vài giây khi kiểm gói model cũ (máy ổ cứng quay, máy yếu): việc kiểm chạy ngầm, trong lúc ấy cỡ cần tải là ước lượng.

### Nghe ngay

- Giọng VieNeu trong "Nghe ngay" (máy tính và điện thoại) đọc câu hỏi và câu cảm ngắn ("Thật sao?", "Đi!") đúng giọng hỏi, giọng cảm: trước đây câu dưới 5 từ bị đọc như câu kể, cuối câu không lên giọng.
- Khối lỗi của trình phát có nút ✕ để gạt đi (màn hẹp không còn chiếm hai hàng che nội dung). Mất mạng mà giọng đang chọn cần mạng: "Tải giọng VieNeu" tải ngay tại chỗ - có thanh tiến độ và nút Huỷ - xong thì "Đọc bằng giọng VieNeu", không phải rời màn nghe; "Xem trong Cài đặt" vẫn còn nếu muốn.
- Sửa lỗi ngầm khiến bên nghe sau không chạy khi máy kia không gửi tên thiết bị.
- Giọng VieNeu trên máy tính có thêm "Bản tăng tốc" (tải thêm khoảng 200 MB, chỉ hiện trên Windows có CPU hỗ trợ AVX2): cùng giọng, đọc nhanh gấp hai đến ba lần và tốn ít bộ nhớ hơn nhiều (một chương thử: đoạn đầu có tiếng sau 2,7 giây thay vì 7,7 giây, đỉnh bộ nhớ khoảng 1,2 GB thay vì 9 GB). Có công tắc "Dùng bản tăng tốc" trong thẻ Giọng VieNeu; máy không chạy được thì tự đọc bằng bản thường, không báo lỗi giữa chừng. Âm thanh không giống từng chút so với bản thường (cùng giọng, mỗi lần đọc một khác biệt nhỏ), chất lượng nghe thử ngang nhau.

## [0.4.39] - 2026-10-10

### Sách của máy tính khác

- Sửa cách đọc hay chọn nhạc cho sách của máy khác rồi gửi: lần gửi xong không còn báo "1 thay đổi đang chờ gửi" mãi, "Gỡ ghép" không còn bắt "Gửi trước rồi gỡ" lặp vô hạn; cách đọc và nhạc bạn chọn vẫn giữ nguyên ở máy này (trước đây nhạc chọn cho sách chỉ có chữ của máy kia bị quên sau khi gửi).
- Dòng bạn bỏ khỏi phần đọc (vd dòng "Dịch: …") của sách máy khác không hiện lại sau khi gửi phần sửa: trên máy tính máy kia không mang lựa chọn này nên trước đây dòng ấy đọc lại ngay sau lần gửi; giờ vẫn bỏ và không tính là "đang chờ gửi".
- Sách nhập từ file của máy kia hiện tác giả trên thẻ, trang sách và tìm theo tác giả được.
- Khi hai máy cùng đổi một chỗ (vd tên sách), lời báo viết theo máy bạn đang dùng: "máy kia (tên) đã đổi thành …, bản của bạn … đã thay vào". Lời báo "Đã gửi" chỉ còn khi có điều đáng đọc, kèm nút "Đã hiểu"; nút và thông báo gọi đúng tên máy kia thay vì "máy tính" chung chung.
- Điện thoại cũng vậy: cách đọc và nhạc bạn chọn cho sách của máy tính đã gửi xong không còn báo "thay đổi đang chờ gửi" mãi (và "Thôi ghép" không còn bắt gửi trước lặp lại), lời báo hai máy cùng đổi một chỗ viết theo điện thoại của bạn. Điện thoại chỉ chia sẻ cho máy đã ghép những cuốn bạn tự thêm từ file (kèm tác giả), không chia sẻ lại sách đã lấy từ máy khác - hai máy không còn thấy sách của chính mình hai lần.
- Hộp "Sửa sách": "Lưu tên" đóng hộp và báo đã đổi; dòng dẫn nói tên gửi về máy kia khi kết nối. Trang sách bỏ dòng "Nghe thẳng…" ngược nghĩa khi đã có "Đã tải về máy". Thông báo ghép xong nói tên máy thật.
- "Thôi ghép" hỏi ngay trong trang trước khi gỡ, nói rõ sẽ mất gì (bao nhiêu cuốn, bao nhiêu MB đã tải) và báo sau khi gỡ. Chỗ nghe và dấu trang của các cuốn giữ lại: ghép lại đúng máy ấy thì nghe tiếp đúng chỗ cũ.
- Cách đọc, dòng bỏ khỏi phần đọc và danh sách nhạc đã gửi rồi mà sau đó bạn bỏ đi: lần gửi sau mang lệnh gỡ sang máy kia (chỉ gỡ khi bên ấy chưa đổi khác đi), hai máy không còn lệch nhau. Điện thoại cũng vậy.
- Máy kia tắt hay mất mạng: nghe thẳng, tải về và gửi sửa đều nói đúng "máy <tên> không trả lời (tắt hay mất mạng)", trang sách không ghi "Đang nghe" lúc lỗi. Chương tải dở được tải tiếp từ chỗ đã có (không tải lại từ đầu) và tự thử lại khi máy kia bật lên; chữ "Tải nốt" không hiện khi chưa tải gì; trang sách không còn lỗi 404 lặp trong nhật ký.
- Huy hiệu và dải "Đang phát trên / Đang dừng trên" giữ cả đầu lẫn đuôi tên máy khi hẹp, rê chuột để đọc tên đầy đủ.

### Điện thoại và cửa sổ hẹp

- Trang sách ở khổ tablet không còn tràn ngang vì tên chương dài ở nút "Nghe tiếp". Màn đọc ở khổ điện thoại: tên chương xuống hàng riêng đủ chữ, thanh "Nghe từ đây / dấu trang / sửa cách đọc" nằm một hàng, không che câu đang đọc. Cài đặt › Máy tính khác: nút ở khổ điện thoại có chữ thay vì chỉ biểu tượng.
- Thanh "Đọc theo / Chương / Dấu trang" của màn "Đang nghe" ở khổ 768 px không còn tràn (chỉ còn biểu tượng khi hẹp).

### Việc cần anh và Cài đặt

- Thẻ "Ai nói câu này" cho xem câu liền trước và liền sau để quyết, và không còn mời chọn người chưa có giọng trong sách. "Đã quyết, chờ áp dụng" đếm khớp số trên nút "Áp dụng"; quyết xong thẻ cuối của một loại thì địa chỉ trang về "Tất cả".
- Hộp "Việc cần anh" chỉ hỏi những câu chính máy đọc không chắc (cùng cách xưng hô, hai câu liền nhau, lời gọi tên): bỏ loại thẻ đề xuất theo "máy chấm thứ hai" vì đo thấy nó đề xuất sai nhiều hơn đúng.
- Cài đặt › Nhạc nền nhắc đến công tắc tự chọn nhạc và báo khi bật/tắt. Dự án hỏng báo "sổ làm việc của sách bị hỏng…" thay vì lỗi SQL.
- Thẻ "Ai nói câu này": nhãn chương/câu nằm ngay trên câu được hỏi, câu ấy có vạch đánh dấu.

## [0.4.38] - 2026-10-09

### Việc cần anh

- Những câu mà máy tự thấy mình gán người nói không chắc (nhiều nhất khoảng một câu trong năm, câu kém chắc nhất của cuốn; trên 19 chương đo thử, cứ hai thẻ thì hơn một thẻ đúng là câu máy gán sai) hiện thành thẻ "Ai nói câu này - …?" kèm mức chắc của máy ("Máy gán cho … nhưng chỉ chắc khoảng 20%."), bấm chọn người đúng ngay trên thẻ như các thẻ khác; thẻ này không tô sẵn ai như gợi ý của máy; máy ghi mức chắc này cho mọi sách phân tích từ bản này (không làm phân tích chậm hơn); sách phân tích trước đó thì không có thẻ này.

### Máy tính: sửa lỗi nhỏ khi dùng

- Một dự án bị hỏng (không đọc được) không còn làm trắng cả trang Dự án: dòng "Không đọc được" hiện ra và bấm "…" là xoá được; một dòng lỗi khi vẽ cũng chỉ báo "Không đọc được dự án này" chứ không kéo cả danh sách theo.
- Thanh phát không còn chồng nút lên nhau khi cửa sổ không quá rộng (1024-1500 px): nhãn nhạc nền và tên giọng chỉ hiện chữ khi thanh đủ chỗ, còn lại chỉ là biểu tượng; không nút nào bị che.
- "Thêm sách từ file…" chọn nhiều file: nhấn Esc hay bấm ra ngoài khi còn sách chưa thêm thì hộp hỏi lại ("Còn 2 cuốn chưa thêm…") thay vì lặng lẽ bỏ cả hàng; "Thêm tất cả phần còn lại" xếp các cuốn vào thư viện đúng thứ tự đã chọn; thông báo sau khi thêm nói "Đọc được ngay; bấm Nghe ngay để nghe." thay vì "chưa có âm thanh".
- Thẻ sách chữ trong Thư viện ghi tác giả (nếu có) thay vì "Hoài My (Edge)"; huy hiệu tên máy trên sách của máy khác nằm ở dải dưới bìa, không đè lên tên sách.
- Gỡ ghép một máy tính khác còn sửa chưa gửi: hộp nói tên sách như bạn đã đổi, và hỏi thật máy kia có đang bật không - máy kia tắt thì "Thử gửi trước rồi gỡ" không còn là nút chính, kèm dòng báo máy ấy đang tắt. Lời báo "không kết nối được" nhắc đúng tên công tắc ở Cài đặt ("Cho phép thiết bị khác kết nối qua Wi-Fi").
- Cài đặt › Máy tính khác: lời báo lỗi ghép xuống dòng cho đọc hết thay vì bị cắt; dòng "Vân tay" chỉ hiện 8 ký tự đầu để đối chiếu (đủ 64 ký tự khi rê chuột vào).
- "Thêm sách từ file…" nhiều file: bấm "Chọn lại" khi còn sách chưa thêm cũng hỏi lại như khi nhấn Esc, không lặng lẽ bỏ cả hàng.

### Thư viện

- Sách bạn thêm từ file (nút "Thêm sách": .abook, .abookproj, EPUB, Word, PDF) giờ cũng hiện và nghe được ở điện thoại và máy tính đã ghép, y như sách tự làm - kể cả tên sách, tên chương, bìa và nhạc bạn đã đổi. Sửa tên, bìa, nhạc từ máy kia gửi về cuốn ấy cũng được nhận và giữ trong "N thay đổi" của cuốn; ý muốn cần Studio (cách đọc, giọng) được giữ lại để lưu theo file. Sách bạn chỉ xem lại từ máy khác thì không chia sẻ tiếp.
- Sách chưa có chương nào nghe được (mới thêm, máy chưa làm âm thanh) giờ cũng hiện ở máy đã ghép: đọc được chữ ở máy kia, và nghe ngay bằng giọng của máy kia nếu máy ấy có giọng.

### Cách đọc tên

- "Sửa cách đọc" ở màn đọc dạy được cả CỤM chữ liền nhau, không chỉ một chữ: bấm chữ đầu rồi chữ cuối của tên ("Hạ Vy" -> "Hà Vi", "ông Tư" -> "Tứ"), tối đa 6 chữ, cụm sáng lên trong hộp. Cụm áp cho mọi chỗ có đúng các chữ ấy liền nhau trong cuốn (dấu câu chen giữa như "Hạ, Vy" thì không tính), chữ trong sách giữ nguyên. Có ở máy tính và điện thoại.

### Dấu trang và nhạc nền

- Màn đọc: chọn một câu rồi bấm "Đặt dấu trang ở câu này". Dòng dấu trang ghi chính câu chữ ấy (không còn chỉ có giờ phút, vô nghĩa với sách chỉ có chữ), bấm vào là mở màn đọc đúng câu đó. Có ở máy tính và điện thoại.
- Cài đặt › Nhạc nền: công tắc "Tự chọn nhạc nền cho sách chỉ có chữ" (mặc định vẫn bật). Tắt thì sách chưa chọn nhạc sẽ im lặng, cuốn nào bạn đã chọn nhạc ở menu "Nhạc nền" của sách vẫn có nhạc. Lúc chưa tải được danh mục nhạc, nút nhạc nền không còn hiện tên mã kỹ thuật của bộ nhạc.

## [0.4.37] - 2026-10-09

### Thư viện

- Ô "Tìm sách" tìm được cả theo tên tác giả (sách chữ nhập từ EPUB, DOCX, PDF có ghi tác giả), không phân biệt hoa thường và dấu: gõ "nguyen" ra mọi cuốn của Nguyễn. Có ở máy tính và điện thoại.
- "Thêm sách từ file…" chọn được nhiều file một lúc (EPUB, Word, PDF, TXT, cả file sách .abook), trên máy tính lẫn điện thoại: từng cuốn hiện ra ở bước xem trước quen thuộc với tiêu đề "Sách 2/5", bạn đổi tên, chọn chương rồi thêm, hoặc "Bỏ cuốn này". Có nút "Thêm tất cả phần còn lại" để thêm hết số còn lại bằng đúng lựa chọn mặc định của bước xem trước. File không đọc được chỉ báo lý do trong danh sách, không chặn các cuốn sau; chữ của truyện vẫn giữ nguyên.
- Tìm chữ hay câu trong một cuốn rồi nhảy tới đó: nút kính lúp ở trang sách và ở màn đọc (hay Ctrl+F khi đang đọc) mở ô "Tìm trong sách" - gõ từ 2 ký tự, không cần dấu, hoa hay thường đều được ("nguyen" ra "Nguyễn"). Kết quả xếp theo thứ tự trong sách, mỗi dòng ghi chương và đoạn chữ quanh chỗ khớp (chữ tìm được tô đậm); sách dài thì hiện 200 kết quả đầu và cho biết còn bao nhiêu. Bấm một kết quả là mở màn đọc đúng câu ấy, và nếu đang nghe cuốn này thì nghe tiếp từ câu đó. Có ở máy tính và điện thoại, cho cả sách nói lẫn sách chỉ có chữ.
- Máy tính: kéo một hay nhiều file thả vào màn Thư viện là mở đúng danh sách xem trước ấy ("Thả để thêm sách"); loại file ABook chưa đọc được thì báo rõ ngay.

- Thư viện có ô "Xếp theo": Nghe gần đây (như trước), Tên sách, Tác giả, Mới thêm. Tên xếp theo tiếng Việt - bỏ dấu khi so, "Đào" đứng cạnh "Dưa" chứ không ra cuối bảng chữ cái, "Tập 2" đứng trước "Tập 10". Cách xếp được nhớ trên từng máy, và các tập cùng bộ vẫn nằm cạnh nhau theo số tập.

### Điện thoại

- Xuất cả cuốn thành MỘT file M4B để nghe ở app sách nói khác (Smart AudioBook Player, Audiobookshelf, BookPlayer, Apple Books...): menu "…" của cuốn có "Xuất M4B cho app sách nói", cùng file với bản máy tính - mỗi chương một mục lục với tên chương thật, ảnh bìa, tên sách và giọng kể. Bạn đặt tên và chọn chỗ lưu; việc chạy nền (ra khỏi app hay tắt màn hình vẫn chạy tiếp), có thông báo tiến độ và nút "Dừng". Hết chỗ hay dừng giữa chừng thì báo rõ và không để lại file dở. Chương nào chưa làm xong không có trong file.
- Mỗi cuốn trên máy cho biết nó chiếm bao nhiêu chỗ: menu của cuốn ghi "Chiếm 1,2 GB" ngay cạnh "Xoá khỏi điện thoại…", và màn "Tải sách" liệt kê các cuốn trên máy, cuốn nặng nhất đứng đầu, kèm nút xoá - để biết nên xoá cuốn nào khi máy đầy.

- Sửa được cả những cuốn bạn đang nghe thẳng từ máy tính (chưa tải về) và cuốn của máy tính khác đã ghép: đổi tên, bìa, tên nhân vật, tên chương, nhạc nền không còn bị từ chối. Sửa xong tự gửi về máy giữ sách như cuốn đã tải, và nghe thẳng vẫn không bắt tải cả cuốn. Cuốn của một điện thoại khác thì máy kia không nhận phần sửa: bạn vẫn sửa được, và trang sách ghi rõ "thay đổi chỉ có trên điện thoại này".
- Gỡ ghép một thiết bị không còn lặng lẽ xoá những thay đổi bạn đã sửa mà chưa gửi: nếu các cuốn nghe thẳng của máy ấy còn sửa chưa gửi, app hỏi trước ("2 cuốn có 3 thay đổi chưa gửi về … sẽ mất") với ba lựa chọn - "Gửi trước rồi gỡ" (khi máy ấy là máy tính và đang tới được; gửi hỏng thì không gỡ gì), "Vẫn gỡ, bỏ thay đổi", hoặc "Huỷ". Máy tính cũng hỏi như vậy khi thôi ghép một máy tính khác (Cài đặt → Máy tính khác). Không còn sửa nào thì gỡ như trước.

### Nghe qua trình duyệt

- Trên iPhone, iPad hay Android, "Thêm vào màn hình chính" ở trang nghe của máy tính giờ ra một biểu tượng ABook đúng nghĩa, mở toàn màn hình như một app thật, thanh trên cùng theo màu sáng / tối của giao diện.

## [0.4.36] - 2026-10-09

### Việc cần anh

- Câu thoại gọi đúng tên người đang được gán nói nó ("Kasagi-san, …" mà giọng lại là Kasagi) mà app không đủ chắc để tự sửa nay hiện thành thẻ "Câu này gọi tên … nhưng lại gán cho chính …" - ở hộp "Việc cần anh" và đánh dấu trong tab Kịch bản, cả trên máy tính và điện thoại. Các lựa chọn là những người nói quanh câu ấy, rồi người nói nhiều nhất chương, Người kể và Vai phụ không tên; app vẫn giữ nguyên người nói cho tới khi anh chọn.

### Phân vai giọng đọc

- Truyện ghi người nói bằng gạch + tên ở cuối câu ("… –Noru.") không còn bị đọc sai: tên ấy là nhãn người nói chứ không phải lời gọi, nên app không chuyển câu sang người khác nữa (bản 0.4.35 từng đổi nhầm những câu đúng thành giọng người khác ở loại truyện này).

## [0.4.35] - 2026-10-09

### Phân vai giọng đọc

- Người nói chỉ được mô tả ("người đàn ông", "cậu bé") không còn bị đoán bừa là một nhân vật có tên trong chương - lỗi hay gặp nhất là gán cho chính người đang nói chuyện với họ. App chỉ gộp khi chính nhãn đã gọi tên ("tiểu thư Clara") hoặc truyện viết rõ ngay bên cạnh ("Cậu bé Iven…"). Trên 10 lượt đo 19 chương: thêm 81 câu đúng người nói, điểm giọng +0,65.
- Câu thoại gọi tên một người ("Này Kou, …", "…, Satomi-san") không còn bị đọc bằng giọng của chính người được gọi: không ai gọi tên mình. Khi hai người nói qua lại liền mạch, app dựa vào những câu gọi tên ấy để xếp lại lượt nói cả đoạn; câu lẻ thì trả về người duy nhất đang nói chuyện quanh đó, không chắc thì để nguyên. Trên 10 lượt đo 19 chương: thêm 133 câu đúng người nói, điểm giọng +0,97, không lượt nào kém đi.
- Khi truyện viết rõ ai nói ngay cạnh câu thoại ("…” Shizuka khẽ đáp." hay "Shizuka lên tiếng: “…”"), app đọc câu ấy bằng giọng người được nêu thay vì giọng model đoán; nếu nhiều người nói qua lại liền mạch thì cả đoạn được xếp lại theo đó. Chỉ tính lời dẫn là động từ nói - "Eun nhe răng cười" hay "Add trả lời rồi đứng dậy" là phản ứng của người nghe, không đụng tới. Trên 10 lượt đo 19 chương: thêm 13 câu đúng người nói, điểm giọng +0,12 mỗi lượt (chỉ ở model yếu hơn B9; B9 không đổi), không câu nào đúng thành sai.

### Điện thoại

- Sách chữ chép từ web có mã chú thích lẫn vào ("[note54360]") không còn hiện ra trong màn đọc và không còn bị đọc lên "note năm bốn ba sáu không" - giống máy tính; "[Note]" không số hay "[1]" giữ nguyên.

## [0.4.34] - 2026-10-09

### Đọc tên

- Giọng chỉ nói được âm tiết Việt đọc tên và từ tiếng Anh đúng hơn: họ có đuôi -well (Cromwell), tên đuôi -ore (Pellinore), các cụm như
  Libra, Daydream, Miranda, Oscar, Chrono, chữ viết hoa cả từ như LYLE, và thêm vài từ đã quen tai (beta, motor, pharaoh).

### Phân vai giọng đọc

- Một nhân vật mà truyện viết tên theo cả hai thứ tự ("Yakishio Remon" và "Remon Yakishio") không còn bị đọc bằng hai giọng
  khi chỗ này gọi họ, chỗ kia gọi tên.
- Tên kèm chức danh viết bằng chữ có dấu ("Tướng quân Niên Phi", "Tiểu thư Bạch Dạ") gộp về đúng người khi truyện có viết
  đúng như thế; thêm các chức danh "bác sĩ", "tướng quân", "thái tử", "trưởng lão". Cách gọi theo quan hệ ("chị Dậu") vẫn
  giữ riêng.
- Nhân vật được gọi bằng tên gọi tắt ("Kou" của Koutarou) hay biệt danh mà truyện tự giải thích ("tên đầy đủ là Matsudaira
  Kenji; cứ gọi tắt là Mackenzie cho gọn") giờ đọc bằng một giọng. Hai người có tên na ná nhau ("Mai" và "Maika" cùng xuất
  hiện) vẫn là hai người.

### Điện thoại

- Xoay ngang màn "Đang nghe": cả cột bìa, nút và tab Đọc theo / Chương cuộn dọc được, không còn mất hàng nút tốc độ, hẹn giờ, nhạc nền, dấu trang.
- Nút Back của máy khi một menu, hộp thoại hay tấm trượt đang mở chỉ đóng nó lại, không rời trang đang xem.
- "Thêm sách từ file…" nhận luôn file sách .abook / .abookproj (mở như "Mở file sách" và báo "Đã thêm sách" kèm nút mở), nên chỉ còn một nút
  thêm sách ở thư viện trống; "Mở file sách" ở tab Tải sách vẫn còn, và nhận cả EPUB / Word / PDF / TXT.
- Giọng trực tuyến chập chờn mạng giữa câu: máy thử lại ba lần, lùi dần (0,5 - 1,5 - 4 giây) rồi mới dừng; hết cách thì nói thẳng: "Mất mạng - giọng trực
  tuyến tạm dừng…" khi mạng mất thật, "Giọng Edge đang không trả lời…" khi mạng còn mà dịch vụ cắt / bận - cả hai kèm "bấm phát để thử lại, hoặc chọn giọng trên máy".
- Hộp "Chọn giọng khác" (hỏi trước khi đọc bằng giọng trực tuyến) có thêm "Tải giọng chạy trên máy…" dẫn tới nơi tải VieNeu / Supertonic trong Cài đặt;
  máy tính cũng có.
- Sách mở từ file .abook mà chưa đủ chương không còn ghi "việc thu đang dừng" hay hứa "nghe được khi máy làm xong": ghi "Sách này có N/M chương đã thu".
- Thanh tiến độ của sách chỉ có chữ chạy theo chương đã nghe thay vì luôn 0 (máy tính cũng vậy); vị trí đang nghe không bao giờ lớn hơn độ dài chương (hết cảnh "1:00 / 0:59").
- Tab Tải sách, mục "Cho máy khác nghe thư viện này": địa chỉ và "Vân tay" 64 chữ số gập vào "Chi tiết"; khi thiếu quyền "Thiết bị ở gần" có nút
  "Mở cài đặt để cho phép".
- Giọng trực tuyến gọi thống nhất là "Edge" ở mọi nơi hiện cho người nghe (nhóm giọng, chọn giọng, Cài đặt, thư viện, câu báo); riêng câu báo quyền riêng tư vẫn nói rõ
  chữ đi đâu: "Giọng Edge gửi chữ của sách tới máy chủ Microsoft để đọc." (cả máy tính và điện thoại).
- Thư viện trống chỉ còn một nút "Thêm sách từ file…" ở giữa màn (nút trùng ở đầu trang hiện lại khi đã có sách); trang sách chưa đủ chương không đếm chương hai lần.
- Màn "Đang nghe": hàng nút xếp thành hai nhóm nên nút phát trên loa / TV không rơi lẻ một mình; nút hẹn giờ ghi "15 phút" thay cho "14:51" dễ lẫn với giờ.
- Mở app khi chưa có sách: "Chưa có sách trên máy" hiện ngay, không còn hàng thẻ chờ cả chục giây (thư viện không chờ danh sách giọng đọc khi không có sách chỉ-có-chữ).
- "Thêm sách từ file…" ở bước xem trước: "Chọn lại" mở thẳng bộ chọn file thay vì quay về hộp rồi phải bấm thêm một lần.
- Dòng "Đang chuẩn bị giọng đọc…" chỉ hiện khi phải chờ giọng hơn một giây rưỡi; chờ ngắn giữa câu không còn làm dòng chữ nháy.
- Dưới mỗi chương chỉ có chữ ghi đúng giọng đang đọc cuốn ("Hoài My (Edge)", "Giọng đọc của máy") thay vì luôn "Giọng đọc của máy".
- Xuất MP3 xong: thông báo nói rõ lưu ở thư mục nào, kèm nút "Mở thư mục" (máy không mở được thì chỉ đường bằng chữ).
- Cài đặt: "Giọng đọc" lên đầu; nhóm "Hẹn giờ ngủ" gọn lại còn bốn dòng chính, phần chỉnh tinh (cách lắc, độ nhạy, mỗi lần thêm, nhỏ dần) gập vào "Tuỳ chỉnh thêm".
- "Lưu" ở trang sách chỉ hỏi chỗ lưu lần đầu rồi nhớ: những lần sau ghi thẳng vào file đã lưu (chỗ ấy hỏng thì hỏi lại); "Lưu thành…" luôn hỏi. File gốc bạn mở sách ra không bị ghi đè.
- Sửa cách đọc một từ có hai đường ở cả sách chỉ có chữ lẫn sách nói: giữ một chữ (hay bấm chuột phải), hoặc chạm câu rồi "Sửa cách đọc" / "Sửa câu này"; lời nhắc đầu trang đọc nói cả hai.

## [0.4.33] - 2026-10-08

### Mạng giữa các máy

- Máy tính dùng thư viện của điện thoại qua Bluetooth khi không chung Wi-Fi (trước đây chỉ điện thoại gọi máy tính được). Ghép
  một điện thoại mới: ở "Máy tính khác" chọn điện thoại trong danh sách thiết bị Bluetooth đã ghép với máy tính (ghép trong Cài
  đặt Windows trước, và trên điện thoại bật "Cho máy khác nghe thư viện này"), gõ mã 6 số. Nghe sách, chỗ nghe và điều khiển trình
  phát đi qua Bluetooth như qua Wi-Fi, vẫn chỉ tin đúng máy đã ghép lúc đầu.
- Điện thoại đã ghép qua Wi-Fi mà Wi-Fi hỏng: máy tính tự tìm điện thoại ấy trong các thiết bị Bluetooth đã ghép (trùng tên) rồi
  đi Bluetooth; Wi-Fi quay lại thì tự về Wi-Fi. Không tự tìm ra thì bấm biểu tượng Bluetooth cạnh máy ấy ("Dự phòng qua
  Bluetooth…") để chọn một lần, hay chọn "Không dùng". Máy chỉ đọc danh sách đã ghép của Windows, không dò sóng. Đã thử trên
  sóng Bluetooth thật với một điện thoại Android (ghép bằng mã, đọc thư viện, tải sách, nối lại sau khi đứt); khi thử tìm ra và sửa
  một lỗi khiến máy tính không thấy ABook trên điện thoại.
- "Máy tính khác": lời hướng dẫn tách riêng hai đoạn "Cùng Wi-Fi" và "Không chung Wi-Fi" (Bluetooth); ở màn hẹp ô địa chỉ máy kia
  rộng cả hàng nên đọc được hết gợi ý.
- Điện thoại: khi bật "Cho máy khác nghe thư viện này", ABook hiện một thông báo thường trực ("Đang cho máy khác nghe thư viện này",
  có nút "Tắt chia sẻ"; bấm nút ấy thì công tắc trong app tắt theo, kể cả khi đang mở app). Trên OPPO (ColorOS) app vẫn bị hệ thống
  "đóng băng" ~30 giây sau khi tắt màn hình dù có thông báo: máy tính gọi qua Wi-Fi được trả lời sau ~19 giây, qua Bluetooth thì
  phải chờ tới lần hệ thống tình cờ đánh thức app (đo thật: tới vài phút). Điện thoại cũng báo tên Bluetooth của nó, nên máy tính
  tự nhận ra điện thoại trong các thiết bị đã ghép dù tên Bluetooth khác tên máy.
- Qua Bluetooth, đang tải sách lớn thì những việc nhỏ (thư viện, chỗ nghe, điều khiển trình phát) vẫn về ngay: trước đây tải 3 MB
  làm chúng chờ 3-4 giây, nay khoảng nửa giây (đo trên điện thoại thật; tải sách chậm đi chừng 15%). Máy tính và điện thoại phải
  cùng bản mới.
- "Máy tính khác": khi điện thoại đang ngủ (ABook trên điện thoại bị hệ thống tạm dừng), máy tính không báo lỗi mà ghi "Điện thoại
  đang ngủ - mở ABook trên điện thoại để trả lời ngay", chờ thêm tối đa 5 phút qua Bluetooth / 1 phút qua Wi-Fi, có nút "Thôi chờ".
- Điện thoại, màn Tải sách: khi đang cho máy khác nghe thư viện, nút "Để máy tính khỏi phải chờ: cho ABook chạy nền" mở trang cài
  đặt của ABook, kèm lời chỉ đường theo hãng máy (OPPO/realme/OnePlus, Xiaomi, Samsung).

### Nhạc nền

- Tab Nhạc nền: "Đổi từ đây" ở đoạn nối tiếp thẳng hàng với "Đổi bài" của các dòng khác; ở màn hẹp, thể loại truyện dài được ghi đủ tên dưới ô
  chọn thay vì bị cắt giữa chữ.
- Tab Nhạc nền của dự án: mỗi đoạn chỉ còn một nút "Đổi bài" và một nút "…" (im lặng, bỏ ghim, không dùng bài này cho cả cuốn), nên các cột thẳng hàng ở mọi dòng. Đoạn dài được cắt mảnh mà vẫn chơi
  tiếp một bài hiện gọn "↳ tiếp bài của đoạn trên"; "Đổi từ đây" ở đó đổi bài từ chỗ ấy trở đi. Sửa một đoạn chỉ hiện "Đang lưu lựa chọn…"; "Chọn lại nhạc" (và đổi thể loại) nói "Đang chọn lại nhạc cho cả cuốn - cỡ nửa phút"
  thay vì lặng lẽ khoá nút (các đoạn khác có thể đổi bài theo cách máy chọn lại - đó là cách chọn nhạc, không phải lỗi). "Thế giới của truyện" đổi thành "Thể loại truyện" và ô chọn không còn bị cắt chữ;
  các nút đọc không khí bằng AI nói theo điều người nghe được ("Chọn nhạc sát không khí hơn", "Đọc lại không khí các đoạn").
- Nhạc của tôi: "Đổi bài" ở từng đoạn cũng hiện "Có vẻ có lời" / "Máy không tự chọn bài này" như Cài đặt; Cài đặt > Nhạc nền hiện dòng "Chưa phân tích" như tab dự án; hai nơi nói cùng một câu
  về bài đã ghim đi theo file sách (.abook / .abookproj, cả sang điện thoại); mô tả không còn nhắc "Sửa sách".
- "Đổi bài" -> "Chọn" cho một đoạn giờ xong gần như ngay (trước đây phải chờ dựng lại nhạc cả cuốn, sách 43 chương ~35 giây), và chỉ cảnh của
  đoạn ấy đổi - các chương khác giữ nguyên cả bài lẫn các bài nối tiếp. Đoạn được chọn lại không lấy trùng bài của cảnh liền trước hay liền sau.

### Studio

- Tạo sách từ file TXT cả truyện: dòng tên truyện đứng một mình ở đầu file không còn thành một chương "Mở đầu" riêng - ở Thư viện nó thành tên sách (có ghi chú), ở Studio nó thành tên sách khi trùng
  Tên sách bạn đã nhập, còn khác thì giữ làm chương để không mất chữ nào. "Tách thành N chương" không còn đặt lại Tên sách bạn đã có. Thư viện "Thêm sách từ file…" tự tích tách chương khi file chắc chắn có
  từ ba dòng "Chương N" và lấy tên truyện từ dòng đầu thay vì tên file; điện thoại làm giống hệt.
- Tạo sách: "Chia thành mấy phần?" thay "Chia thành 1 phần" và ô nhập ghi "từ 2 đến N"; lời mô tả bộ phân tích truyện bỏ chữ kỹ thuật ("model", tên thẻ Ollama chỉ còn là ghi chú nhỏ).
- Hộp "Việc cần duyệt": mỗi mục "Đã quyết, chờ áp dụng" có nút "Hoàn tác" riêng (vai phụ, giới, giọng, người nói, người kể, cách đọc),
  còn đó đến khi máy áp - không chỉ vài giây của thông báo. Thẻ người kể của một đoạn ghi "câu 6" khi chỉ một câu, "Chọn người kể…"
  gợi sẵn các tên có trong đoạn và nhân vật đã có (vẫn gõ tự do được), và sau khi quyết thì tiêu đề nói kết quả ("Đoạn này do Mai kể").
  Thẻ vai phụ cả cuốn không còn mời "Người kể" trước với một lính gác ngôi ba, mà có lựa chọn "Là một người mới tên “Lính gác”".
- "Duyệt trước khi thu" > "Nhân vật và giọng": các dòng cùng tên (ba “Lính gác”) hiện "Cùng tên với người khác trong sách - một người?"
  kèm nút "Gộp vào…". Ở màn điện thoại, phần giới thiệu gập lại để bốn bước hiện ngay màn đầu.
- Sách đang "chờ bạn duyệt" mà máy chủ vừa khởi động lại không còn hiện "Tạm ngưng lúc phân vai" cùng "Tiếp tục tạo" song song khung
  "Duyệt ngay": trang ghi "Chờ bạn duyệt" và nút chính là "Thu âm".
- Trang dự án: chỉ ghi "sắp xong" khi thật sự gần xong; cảnh báo khi dừng giữa lúc phân tích ngắn lại còn vài câu bằng lời thường;
  câu đầu hộp việc không còn tự mâu thuẫn khi sách đang dừng; ở màn hẹp phần đầu trang gọn hơn (các chi tiết phụ gập vào "Chi tiết"),
  nút "Xuất…" không bị cắt và thông báo hiện ở đáy, không đè đầu trang.
- "Nghe thử" cách đọc tên cho biết đang phát, đã xong hay lỗi; lúc máy đang thu sách thì nói rõ nghe thử sau khi xong chương đang làm.
- "Cần nghe lại": dòng phím tắt chỉ hiện khi đang nghe liền; "khớp" nói rõ là khớp với chữ của câu; nút "Sửa chữ đem đọc" nói lời tự
  nhiên; câu hỏng không còn nút nghe vô nghĩa. Thẻ nhân vật xuống dòng thay vì cắt tên và giọng, và "trầm hẳn/sáng hẳn" ghi rõ là
  chỉnh so với giọng gốc.
- Ở màn hẹp (Studio từ xa trên điện thoại, cửa sổ nhỏ): thông báo không còn đè lên thanh tab dưới cùng; ô "Chia thành mấy phần?" không cắt
  tên sách; gợi ý tách file TXT cả truyện hết dấu chấm thừa sau "Chương 3”…".

### Đọc từ và tên tiếng Anh

- Đọc từ và tên tiếng Anh đúng hơn khi giọng chỉ nói được âm tiết Việt (máy tính và điện thoại như nhau; giọng nói được tiếng Anh vẫn
  giữ nguyên chữ Anh): "Beatrice" thành "Bi-a-trít", "Jaxon" thành "Giác-xơn", "Party" thành "Pa-ti", "Lich" thành "Lích", "video"
  thành "vi-đê-ô", "Fire" thành "Phai", "Lyle-kun" thành "Lai-ồ cun"; tên bịa có chữ o như "Docora" đọc "Đo-co-ra" thay vì "Đô-cô-ra";
  OK và TV đọc "ô-kê", "ti-vi". Trên bộ nhãn đo, tên và từ Anh đọc đúng từ 86% lên 91% ở phần dùng để chỉnh luật và từ 73% lên 77% ở
  phần để riêng.

## [0.4.32] - 2026-10-08

### Nhạc nền

- Nhạc của bạn: bài có lời hát được nhận ra và không tự phát làm nền dưới giọng đọc (lời át chữ). Bài ấy hiện nhãn "Có vẻ có lời". Bạn vẫn có thể ghim hay bấm "Vẫn cho máy tự chọn".
- Nhạc của bạn: mỗi bài có một nút để bạn quyết máy có được tự chọn nó làm nhạc nền hay không. "Đừng tự chọn bài này" cho bài nào bạn chỉ muốn ghim tay (kể cả bài máy không nhận ra là có lời); "Cho máy tự chọn lại" để trả về như cũ. Bài đã tắt hiện nhãn "Máy không tự chọn bài này", ghim tay vẫn được.

### Studio

- Chọn người nói ở thẻ "Vai phụ không tên" (hay đọc tên, ai nói câu này) của một sách đã làm xong không còn làm cả trang dự án
  hiện "Không mở được sách" - quyết định vẫn được ghi như trước, nay trang giữ nguyên.
- Phân tích cùng một cuốn bằng cùng một model không còn đổi theo câu hỏi đứng trước: Studio khởi Ollama với bộ đệm câu
  hỏi trong RAM tắt (bộ đệm ấy lấy lại phần đã tính cho câu trước, kể cả sau câu mồi của 0.4.31), và câu mồi không còn
  chung chữ nào với câu hỏi thật. Dừng giữa lúc phân tích rồi làm tiếp giờ ra đúng cùng một cuốn: thử 4 chương, dừng ở
  đoạn 624/955, hai lượt trùng từng chữ (0.4.31: 10 đoạn khác, 4 đoạn đổi người nói). Phân tích chậm hơn khoảng 7–12%.
- Card đồ hoạ hết bộ nhớ giữa lúc phân tích (vd một app khác vừa lấy thêm bộ nhớ card) không còn làm hỏng chương: Ollama
  báo lỗi trước khi trả lời thì máy chờ một lúc cho card trống rồi hỏi lại câu ấy, tối đa hai lần.
- Giọng làm sách đọc chữ như "Nghe ngay": số La Mã ("Chương IV" thành "Chương bốn", "Thế chiến II"), viết tắt ("HP" thành "hát pê"), tiếng reo kéo dài ("Aaaa"),
  kính ngữ ("Ariel-sama"), "~", số kiểu Anh "1,000", mũi tên và ký hiệu theo ngữ cảnh. Chữ đã có trong bảng cách đọc của cuốn vẫn đọc theo bảng. Trên bộ 612 câu
  thử, câu đọc đúng từng chữ tăng từ 31% lên 65%, đọc đúng chữ (bỏ dấu câu) từ 43% lên 86%; ngang với Nghe ngay.
- Truyện kể ngôi thứ nhất mà có đoạn do người khác kể (chương đổi người kể, đoạn chèn giữa hai dòng ngắt cảnh): hộp "Việc cần duyệt"
  hiện thẻ "Chương 195, câu 40–112: có vẻ không phải <tên> kể" ngay sau khi chia câu, với ba nút "Đúng, đổi người kể", "Không, giữ
  nguyên" và "Chọn người kể…". Đồng ý thì phần chưa phân tích của đoạn ấy được nói đúng người kể, máy thôi gán lời người khác cho
  "tôi"; chưa trả lời thì máy giữ nguyên. Chương đã phân tích xong thì thẻ nói rõ lựa chọn chỉ áp khi làm lại sách, và đồng ý một
  đoạn không bắt cả cuốn phân tích lại. Dùng được từ điện thoại điều khiển máy tính; việc hiện thẻ này trong app điện thoại độc lập
  chưa có.

## [0.4.31] - 2026-10-07

### Nghe

- File TXT cả truyện: ô tách chương giờ ghi đúng số dòng "Chương N" có trong file, và nói riêng khi phần chữ trước chương đầu thành một chương "Mở đầu" (ví dụ "Tách theo
  3 dòng “Chương N” (thêm phần Mở đầu - 4 chương)"); trước đây nó gộp cả phần ấy vào số chương nên trông như đếm sai. Máy tính và điện thoại như nhau.
- Bớt chữ "Studio" ở những chỗ người nghe hay gặp: thay đổi chưa áp ghi "Đang chờ máy làm sách" (hay "chờ gửi về máy tính" với sách tải từ máy tính), nghe hết phần đã có thì
  "Chương tiếp theo sẽ nghe được khi máy làm xong chương ấy", và sách đọc bằng giọng có sẵn của máy ghi "Giọng đọc của máy" như trong Cài đặt.
- Sách chỉ có chữ: giọng đọc đọc sai một tên hay một từ thì giữ ngón tay vào chữ ấy ở màn đọc (máy tính: bấm chuột phải) và chọn "Đọc từ này là…": gõ cách đọc
  (vd "Ha ru tô"), bấm "Nghe thử" để nghe bằng giọng đang đọc cuốn này, rồi "Lưu cho cả cuốn" - mọi chỗ có đúng từ ấy đọc theo cách mới, chữ trong sách giữ
  nguyên và chữ đang đọc vẫn sáng đúng chỗ. Danh sách "Cách đọc tên" trong hộp "Sửa sách" để xem, sửa, nghe thử hay bỏ từng từ; cách đọc đi theo file sách khi
  xuất. Hộp "Sửa câu này" của sách nói chưa có Studio cũng nghe thử được cách đọc tên bằng giọng đọc của máy. Máy tính và điện thoại như nhau.
- Hồ sơ nghe chuyển được sang cuốn khác ("Chuyển sang cuốn khác…" trong menu hồ sơ nghe; cuốn chỉ có một hồ sơ thì "Chuyển chỗ nghe sang cuốn khác…" ở menu "…"):
  chỗ nghe, dấu trang và lịch sử đi theo, thành hồ sơ đang dùng ở cuốn kia - tiện khi có bản làm lại của cùng truyện. Máy tính và điện thoại như nhau.

### Điện thoại

- Giọng Supertonic có cả trên điện thoại, đọc như trên máy tính: 10 giọng nam nữ, âm thanh 44 kHz, số và ngày giờ được đọc thành chữ. Giọng không có sẵn
  trong app: vào Cài đặt › Nghe, bấm tải "Giọng Supertonic" (khoảng 400 MB), có thanh tiến độ và nút gỡ. Tải xong máy tự đo xem điện thoại đọc kịp
  không; không kịp thì thẻ nói rõ và chỉ sang "Làm trước" (máy làm sẵn trước khi nghe), hay giọng trực tuyến. Máy tính cũng vậy khi máy chậm.
- Giọng VieNeu, giọng Supertonic và Phân tích nhạc dùng chung phần chạy model (giọng đọc còn dùng chung bộ đọc số, ngày giờ): tải cái nào trước thì
  cái sau không tải lại phần ấy, và gỡ một cái không làm hỏng cái còn lại. Ai đã có Giọng VieNeu hay Phân tích nhạc thì sau khi cập nhật bấm tải lại
  phần dùng chung một lần (khoảng 40 MB với VieNeu, 12 MB với Phân tích nhạc); bản cũ của phần ấy được xoá khỏi máy.
- "Xuất MP3 để nghe ở app khác" có ở điện thoại (menu "…" của trang sách), ra đúng bản xuất của máy tính: một thư mục mang tên sách, mỗi chương đã xong một file
  MP3 có tên sách, tên chương, giọng kể, số thứ tự và ảnh bìa, kèm danh sách phát. Lần đầu bạn chọn thư mục lưu (vd Music), lần sau máy nhớ; muốn đổi thì bấm
  "Đổi thư mục" lúc đang xuất. Việc chạy nền - ra khỏi app vẫn tiếp, tiến độ và nút "Dừng" ở thông báo. Chương chưa làm xong không có trong bản xuất.
- Báo "Sẵn sàng duyệt" khi máy tính phân tích xong một cuốn và đang chờ bạn duyệt giọng, tên lạ, câu chưa chắc trước khi thu; bấm thông báo là mở thẳng màn duyệt. Cuốn đứng
  chờ duyệt không bị báo nhầm là "Đã dừng".
- "Chia sẻ…" trong menu "…" của trang sách: gửi file sách (.abook, kèm những thay đổi của bạn) qua Zalo, Drive, email hay bất kỳ app nào trong bảng chia sẻ của điện thoại.
- Mở được file EPUB, Word (DOCX), PDF và TXT từ app khác: chọn ABook trong "Mở bằng" hay chia sẻ file tới ABook là hộp "Thêm sách từ file" mở sẵn danh sách chương để xem
  trước rồi thêm.
- Cài đặt có nhóm "Giới thiệu": phiên bản đang cài, mã nguồn mở (giấy phép MIT, mở trang GitHub) và danh sách thành phần bên thứ ba cùng giấy phép của từng thứ.
  Máy tính có cùng danh sách ở mục "Giới thiệu" của Cài đặt (nút "Thành phần bên thứ ba").

### Máy tính

- Menu "…" của trang sách có thêm "Xuất M4B cho app sách nói": cả cuốn thành một file `.m4b` mà Apple Books, Smart AudioBook Player, BookPlayer... mở là thấy
  đủ danh sách chương (tên chương thật, nhảy đúng đầu chương), có bìa, tên sách và giọng kể. Máy làm ở nền như "Xuất file sách" - sách dài mất vài phút, tải
  lại trang vẫn thấy tiến độ, xong thì báo nơi file nằm. Chỉ chương đã làm xong được đưa vào; thiếu chương thì thông báo nói rõ có bao nhiêu chương trong file.
- Sách "Trên máy khác" (máy tính): menu "…" của sách có "Tải về máy", như trên điện thoại - máy tải cả cuốn ở nền, tiến độ hiện ngay dưới tên sách, dừng được; xong thì nghe trọn cả khi máy kia đã tắt. Máy kia tắt hay mất mạng giữa chừng thì phần đã tải vẫn giữ, bấm "Tải tiếp" chỉ lấy phần còn thiếu; máy kia thu lại một chương thì "Tải nốt về máy" lấy đúng chương ấy.
- Sách của một máy tính khác giờ sửa được ngay ở máy tính đang nghe (tên sách, bìa, tên nhân vật, tên chương, nhạc nền, cách đọc, người nói...), như điện thoại với máy tính: phần sửa tự gửi về máy giữ sách (hay bấm "Gửi về máy tính"), sửa áp ngay thì máy ấy áp liền, việc cần Studio vào hộp "Thay đổi từ máy khác" (trước đây "Thay đổi từ điện thoại") trong Studio của máy ấy, chờ chủ máy duyệt. Máy kia đang tắt thì phần sửa nằm chờ ở máy này, gửi khi tới được.

### Phát trên loa / TV

- Phát trên loa / TV có hẹn giờ tắt: thanh "Đang phát trên <thiết bị>" (máy tính và điện thoại) có nút trăng như trình phát trong app - chọn 5 tới 90 phút, số phút tự đặt,
  hay "Dừng khi hết chương này"; nút đếm ngược, thêm được 10 phút, tắt được. Đồng hồ chỉ chạy khi loa / TV đang phát. Hết giờ thì thiết bị tạm dừng và chỗ đang nghe
  được lưu; hẹn "hết chương" thì dừng ở cuối chương và lần nghe sau vào thẳng chương kế.
- Điện thoại phát lên loa / TV: màn hình khoá, nút tai nghe / Bluetooth và đồng hồ điều khiển được thiết bị - phát / tạm dừng, lùi / tới 15 giây, chương trước / sau -
  và hiện tên chương, tên sách. Phím âm lượng và thanh âm lượng ở màn hình khoá chỉnh âm lượng của chính loa / TV (khi thiết bị cho chỉnh từ xa; loa, TV giữ
  âm lượng riêng thì phím vẫn chỉnh điện thoại).
- Máy tính phát lên loa / TV mà điện thoại đang hiện thanh "Đang phát trên…": màn hình khoá, tai nghe của điện thoại cũng điều khiển được - phát / tạm dừng, lùi / tới,
  chương trước / sau, dừng. Hết khi máy tính thôi phát.

### Nhạc nền

- Cài đặt có mục "Nhạc nền": kho "Nhạc của tôi" (nhập, xoá, "Phân tích nhạc") dùng chung cho mọi cuốn nên giờ mở thẳng từ đây, trước chỉ có trong hộp "Sửa sách"
  của từng cuốn. Máy tính và điện thoại như nhau.
- Nhạc nền đổi bài khi truyện đổi cảnh, không còn cứ vài phút lại đổi: ở dòng ngăn cảnh, tiêu đề, tiêu đề phụ ("Góc nhìn
  của…", "— Phần hai —") hay câu chuyển thời gian ("Sáng hôm sau…", "Vài ngày sau…"). Trong một cảnh dài, bài đang chơi
  chơi tiếp; hết bài thì chuyển êm sang một bài cùng không khí đúng lúc bài kết thúc, và máy ưu tiên bài đủ dài cho cả
  cảnh, nên ít phải nghe lại một bài. Trong cảnh, nhạc nhích to hay nhỏ dần theo độ căng của truyện. Sách xuất ra mang
  theo các thay đổi ấy, nghe trên máy tính hay điện thoại đều như nhau.
- Nhạc nền đổi bài ít sai chỗ hơn: không còn đổi ở dòng hệ thống / thông báo trong ngoặc (`[…]`, `【…】`) hay ở câu mở đầu
  bằng "trong khi đó", "lúc ấy"; chỉ tiêu đề góc nhìn, dòng bao gạch và dòng ngắt cảnh của sách mới đánh dấu cảnh mới.
- Nhạc nền chọn không khí sát truyện hơn: độ vui/buồn và độ căng của nhạc được đặt theo mức của cả chương, rồi mới thay đổi
  nhẹ theo từng đoạn. Không còn nhảy mạnh giữa các đoạn, và bớt hẳn kiểu chương bình thường mà nhạc vẫn căng. Sách đã dựng
  nhạc từ bản trước vẫn giữ cách chọn cũ cho tới khi bấm "Tính lại cảm xúc nhạc" ở thẻ nhạc của cuốn một lần (cũng để AI đọc
  lại những đoạn vừa đổi chỗ vì cách chia cảnh mới); chương nào AI chưa đọc xong thì vẫn chơi theo cách cũ.
- Nghe trên máy tính: một bài nhạc không tải được (mất mạng) thì 5 phút sau máy tự thử lại như trên
  điện thoại, không còn im đến khi sang đoạn khác.

### Làm sách

- "Cần nghe lại": câu có bản thu riêng đã được dọn sau khi ghép chương giờ vẫn nghe được - máy phát đúng đoạn ấy trong file chương rồi dừng ở cuối câu, nên bấm
  được "Ổn" hay "Cần thu lại", và "Nghe liền" cũng đi qua những câu ấy. Trước đây nút nghe bị tắt.
- "Việc cần duyệt": một vai phụ không tên xuất hiện ở nhiều chương (như "lính gác" ở bốn chương, mỗi chỗ một giọng) giờ
  là một thẻ cho cả cuốn thay vì một thẻ mỗi chương. Thẻ liệt kê mọi câu kèm chương; bỏ chọn câu nào không phải rồi chọn
  một lần: một nhân vật có sẵn, người kể, hay người mới (gõ tên + giới). "Mỗi chỗ một người" giữ nguyên như máy đang làm.
  Một nút "Hoàn tác" lấy lại cả nhóm; sách vẫn chạy tiếp, không phải chờ.

### Studio

- Câu hỏi "'Tôi' là ai?" lúc tạo sách gợi ý đúng người kể ở vị trí đầu thường hơn hẳn: 16/17 truyện ngôi thứ nhất
  để riêng không dùng khi chỉnh (trước 12/17), và người kể luôn nằm trong ba gợi ý đầu. Trước đây gợi ý đầu hay là tước
  hiệu hay tên người khác ("Quỷ Vương", "Lôi Long").
- Dừng giữa lúc phân tích rồi làm tiếp (hay app tắt đột ngột) không còn tự đổi cách app hỏi model: mỗi câu trả lời của
  model được ghi lại, làm tiếp thì dùng lại đúng câu trả lời cũ, và danh sách nhân vật, lượt thử, lời góp ý mang sang
  được dựng lại y như lúc chưa dừng.
- Phân tích cùng một cuốn bằng cùng một model ít đổi theo câu hỏi đứng trước hơn: trước mỗi câu hỏi app gửi một câu
  ngắn không liên quan, để câu hỏi sau không nối tiếp phần Ollama vừa tính cho câu trước (phần ấy làm câu trả lời đổi
  theo câu hỏi đứng trước - người nói, giọng, audio đổi theo). Thời gian phân tích không đổi. Chưa bảo đảm: Ollama
  vẫn có thể lấy lại phần đã tính từ bộ đệm riêng của nó, và việc này chỉ có tác dụng khi không có app khác hỏi cùng
  Ollama trong lúc ấy.

### Cách đọc tên

- Tên bị máy tách thành từng âm tiết ("Kim Jae Hun") trong khi sách viết liền ("Kim Jaehun") không còn thành hai nhân vật hai
  giọng: app gộp về cách viết của sách, nhưng chỉ khi sách viết liền như thế ít nhất ba lần và không chỗ nào viết đúng như máy.

### Âm thanh

- Dòng chỉ có ký hiệu ngăn cảnh trong truyện ("***", "◆", "———", "~~~") giờ là chỗ nghỉ thật: sách nói dừng khoảng 1,5 giây
  khi đổi cảnh thay vì nghỉ ngắn như hết một câu, và nhạc nền đổi đoạn đúng chỗ ấy. Chữ của truyện không bị đổi.
  Nghe ngay (máy tính và điện thoại) cũng vậy: ở dòng ngăn cảnh, trình phát im 1,5 giây thay vì đi tiếp ngay.
  Một dấu "*" hay "-" đứng riêng một đoạn cũng được tính là ngăn cảnh.

## [0.4.30] - 2026-10-07

### Studio

- Dự án mở từ `.abookproj` ở máy cài Studio chỗ khác (hay sau khi thư mục app đổi chỗ) **làm tiếp được**: app tìm model
  cùng tên trong Studio của máy này thay vì báo thiếu model / từ chối làm tiếp. Cài đặt khoá theo sách không đổi.

### Phân vai giọng đọc

- Ngoặc mở mà truyện quên đóng không còn kéo cả đoạn lời kể phía sau thành lời thoại hay nội tâm: ngoặc ‘ đóng bằng
  dấu ' thẳng được nhận, và ngoặc thiếu dấu đóng tự đóng ở cuối đoạn của nó khi đoạn sau mở ngoặc mới.
- Cả dòng bọc trong cặp ' thẳng ('Chắc mình phải chăm chỉ thêm thôi.') đọc bằng giọng nội tâm của người đang nghĩ,
  như ‘…’ - trước đây đọc bằng giọng người kể.
- Câu nói có dấu chấm đặt ngoài ngoặc (“…”.), hai lời thoại liền nhau trên một dòng, và câu nói có ngoặc lồng
  (“… “…” …”) được tách và gán giọng đúng; "vui lòng" không còn bị hiểu là giọng vui, lời tự giới thiệu ("Tôi, Liz, ...")
  không bị nhầm là đang gọi người khác.

### Cách đọc tên

- Tên viết kiểu nói lắp ("A-Azuma-san") không còn làm dừng cả lượt phân tích sách: cách đọc "A A-du-ma-xan" được
  khoá như mọi tên khác. Một cách đọc tên nào đó không khoá được thì app ghi cảnh báo và đọc tiếp cuốn, không dừng.

## [0.4.29] - 2026-10-06

### Studio

- Đổi giọng một nhân vật: ngoài câu mẫu chung, mỗi giọng có thêm nút nghe giọng ấy đọc một câu của chính nhân vật trong sách (máy chọn một câu thoại vừa dài, giọng
  bình thường) trước khi chọn; nghe rồi thì bấm lại là phát lại ngay. Danh sách giọng lọc được Nam / Nữ / Tất cả, và hộp nói trước đổi giọng sẽ thu lại bao nhiêu câu
  đã thu, mất chừng bao lâu. Hộp "Áp dụng N thay đổi" cũng có nút "Nghe thử" cho giọng đang chờ áp, và nói rõ khi thời gian chỉ là ước chừng (cuốn chưa xong chương
  nào để đo). Đang làm sách hay card đồ hoạ bận thì máy báo để nghe thử sau, không chen vào việc đang làm.
- Mở Studio trong trình duyệt hay từ điện thoại, bước "Nội dung" của "Tạo sách nói" có nút "Chọn file", "Chọn thư mục" (trình duyệt máy tính) và kéo thả
  file hay cả thư mục truyện vào khung - thay cho ô dán đường dẫn, ô ấy lui vào "Nâng cao". File gửi lên máy tính, có thanh tiến độ và dung lượng; file không
  phải truyện hay quá 8 MB được nói rõ tên. Chọn cả thư mục thì tên thư mục thành tên sách gợi ý; thư mục chỉ có các thư mục tập con thì mỗi thư mục là một tập.

### Nhạc nền

- "Nhạc của tôi" (máy tính) có thêm tuỳ chọn "Đo cảm xúc nhạc chính xác hơn", mặc định tắt: máy nghe kỹ từng bài bạn nhập hơn (tải thêm 1,27 GB một lần, chỉ khi bạn bật, và chỉ hiện ở máy có từ 8 GB RAM) để chọn nhạc nền
  vui / buồn đúng không khí truyện hơn. Bài nhập vào vẫn dùng được và có số ngay; việc nghe kỹ chạy ngầm vài giây mỗi bài, nhẹ máy, bài chưa tới lượt giữ số cũ, tắt máy giữa chừng thì mở lại làm tiếp.
- Bài nhập đo vui / buồn khớp thang của nhạc có sẵn hơn: ABook cập nhật bộ nghe nhạc ("Phân tích nhạc" báo có bản mới, chỉ tải phần đổi), bài đã phân tích bằng bản cũ vẫn dùng được và bạn bấm "Phân tích lại" khi muốn. Máy có Studio và điện thoại dùng chung một bộ như nhau.

### Nghe

- Nghe hết một cuốn rồi quay lại nghe một đoạn: trang sách giờ có "Nghe tiếp" đúng chỗ bạn dừng (trước đây chỉ còn "Nghe lại từ đầu"), cuốn ấy trở lại thẻ "Đang nghe dở", và thanh tiến độ theo chỗ đang nghe thay vì đứng ở 100%. Máy tính và điện thoại như nhau.
- Màn "Đã nghe hết" không còn mời tập kế hai lần.
- "Xuất file sách" chạy ngầm: bấm là máy đóng gói ở nền, thông báo đếm thời gian; tải lại trang giữa chừng thì mở lại trang sách vẫn thấy nó đang đóng gói, xong rồi thì báo "Đã xuất" kèm nơi file nằm (và nút "Mở thư mục"), mục trong menu "…" ghi lần xuất gần nhất.
- Sách nói có nhạc nền: nút nhạc ♪ ở trình phát (thanh dưới và màn "Đang nghe") bật/tắt nhạc và chọn mức nhạc dưới giọng đọc ngay lúc nghe, khỏi vào "Sửa tên, bìa, nhạc nền…"; trong hộp sửa sách, công tắc ghi rõ "Nhạc nền: Bật" / "Nhạc nền: Tắt".
- "Phát trên thiết bị khác" có cả ở màn "Đang nghe", nên cửa sổ hẹp hay trình duyệt điện thoại cũng chuyển được sang loa / TV / máy khác; khi chưa thấy máy nào, menu nhắc máy kia cần bật và cùng Wi-Fi.
- Màn "Đang nghe" ở cửa sổ thấp: bìa co lại vừa chỗ, không còn đè lên chữ "ĐANG NGHE" và tên chương; nghe hết sách thì dòng tiến độ ghi "Đã nghe hết cả cuốn" thay vì "98%".
- Hẹn giờ tắt: lúc mở lại, tiêu điểm nằm ở mức đang đặt (và mức ấy được tô sáng), không nhảy về "5′" như thể đang chọn; ghi chú trong Cài đặt nói đúng cách nghe thêm trên màn cảm ứng ("chạm màn hình").
- Dấu trang: giờ trong thông báo "Đã thêm dấu trang" trùng với giờ trong danh sách dấu trang (trước đây có thể lệch 1 giây).
- Hộp "Thêm sách từ file…" (máy tính) giờ mở được cả file sách .abook / dự án .abookproj, kể cả khi dán đường dẫn từ trình duyệt; trước đây nó báo "Chưa đọc được file .abook" mà không chỉ sang "Mở file sách".
- Cài đặt gọn hơn trên điện thoại: đầu trang có hàng mục lục bấm nhảy tới từng mục, bốn khung khoá giọng trực tuyến (Azure, Google Cloud, FPT.AI, Viettel AI) gập sẵn - đã dán khoá thì tự mở -, mục "Phím tắt" không hiện trên màn chỉ có cảm ứng. Lời mô tả mục Thư viện nói theo người nghe ("sách thêm vào hay mới làm đều nằm ở đây"), và nút bật kết nối đổi thành "Cho phép thiết bị khác kết nối qua Wi-Fi" - đúng với cả điện thoại lẫn máy tính khác cần ghép.
- Menu "…" của trang sách: mục "Đổi giọng, sửa lời đọc, thu lại chương" bị mờ chỉ còn một dòng nói thiếu gì ("Cần cài Studio", "Cuốn này chưa có dự án Studio"), không còn ba dòng chữ nội bộ.
- Tab Nhân vật: "Gộp vào người khác…" nằm trong menu "…" của từng người với chữ rõ ràng thay cho nút chỉ có biểu tượng; "từ Chương 1" không còn gãy dòng giữa chữ và số.
- Thư viện: hai bản cùng tên không số (bản chỉ-chữ và bản sách nói của một truyện, hay một file nhập hai lần) không còn bị gom thành "4 tập" không số - chỉ cuốn nghe được duy nhất mới tính là Tập 1 của bộ. Tập 1 không đánh số trong tên giờ cũng có nhãn "TẬP 1" trên bìa như Tập 2.
- Thư viện trên điện thoại: tiêu đề "Thư viện" luôn một dòng, hai nút "Thêm sách từ file…" và "Mở file sách" xuống dòng dưới.
- Bìa tự vẽ co chữ theo cỡ bìa: bìa nhỏ (thẻ "Đang nghe dở", hộp "Sửa sách") hiện đủ tên, không cắt chữ giữa chừng hay đè nhãn "TẬP"; bìa sách chỉ-chữ không còn bị kéo dài thành hình chữ nhật dọc.
- "Xuất file sách": menu ghi sẵn file sẽ nằm ở đâu (hay "Bạn chọn thư mục lưu ở bước kế"), và lúc đóng gói thông báo đếm thời gian đã trôi để biết máy chưa treo.

## [0.4.28] - 2026-10-05

### Giọng đọc

- Câu nội tâm (nghĩ thầm) giờ đọc bằng giọng của chính người đang nghĩ, như chủ sách đã quyết; chỉ câu nào không rõ ai nghĩ mới do người kể đọc.
- "Nghe ngay" (máy tính và điện thoại, mọi giọng) đọc ký hiệu theo chỗ nó đứng thay vì một kiểu cố định: "sinh nhật 7/9" là ngày, "10 người/ngày" là "mỗi ngày", "x4" là "nhân bốn", "3x" là "gấp ba", "-20" sau "Độ thiện cảm:" là "âm hai mươi" còn "-50% Nhanh nhẹn" là "trừ", "Q&A" là "hỏi đáp", "★★★☆☆" là "ba sao", "Aki × Rin" là "Aki và Rin", đường dẫn gọn thành "đường dẫn"; dấu chấm giữa, "^", "#", "@", mặt cười và dấu "===" trang trí không còn bị đọc ra thành tiếng nữa, chỉ ngắt nhịp.

### Studio

- Model đọc hiểu truyện mặc định đổi sang `abook-analyzer:v4`: gán đúng người nói hơn hẳn bản cũ - đo trên 11 chương truyện Nhật F1 giọng
  56,0 -> 61,8, 8 chương truyện Hàn 61,4 -> 68,5 (cùng cỡ 4,3 GB). Sách tạo trước giữ model của nó; sách mới tự tải bản mới.
- Truyện dịch dùng ngoặc vuông cho lời nói - "[Về thôi.]", câu nghĩ thầm, bảng thông báo game "[Bạn nhận được 30 điểm kinh nghiệm]", tiếng quái vật "[GDESAAAAA!!]" -
  nay mỗi dòng như thế là một giọng riêng thay vì bị người kể đọc hết (có cuốn gần như cả quyển bị đọc bằng một giọng); ai nói thì máy phân tích đoán như với lời thoại
  thường. Dòng bảng hệ thống trong 【…】 cũng vậy. Dấu ngoặc ấy không được đọc thành tiếng. Ngoặc nằm giữa câu kể ("kỹ năng [Hỏa Cầu]") vẫn là lời người kể.
- Máy phân tích thấy ai vừa nói ở 9 đoạn ngay trước mỗi lượt nó đọc, nên đối đáp không lời dẫn vắt qua hai lượt ít bị gán nhầm người
  hơn (đo trên truyện Nhật: ít hơn hẳn lỗi "câu sau lặp người nói câu trước"); thời gian phân tích như cũ.
- Phân tích bị ngắt giữa chừng (bấm Dừng, tắt máy): trang dự án nay đưa "Làm lại phân tích từ đầu" làm nút chính - chạy tiếp từ chỗ ngắt ra một
  cuốn sách khác so với chạy liền một mạch (người nói và giọng đoạn sau có thể đổi). "Tiếp tục" vẫn còn, kèm lời cảnh báo; hộp "Dừng" nói thẳng là dừng
  giữa lúc phân tích thì mất phần đã phân tích, còn "Tạm dừng" thì giữ.
- Bước "Xác nhận" khi tạo sách ghi rõ model sẽ đọc hiểu truyện (cả khi là mặc định), nói truyện dài có thể mất nhiều giờ, và nhắc nếu còn gợi ý bỏ dòng ghi công chưa chọn.
- "Duyệt trước khi thu": câu mẫu chưa thu không còn nút ▶ báo lỗi - ghi "chưa thu" thay vào đó. Tab "Kịch bản" của chương chưa thu nói rõ vì sao chưa có nút ▶ cạnh câu.
- Hộp "Xuất" ghi cỡ file .abook đã tính cả nhạc nền đi kèm (trước đây báo "khoảng 0 MB" trong khi file thật hàng chục MB); nhạc chưa tải về máy thì nói còn bao nhiêu bài.
- Người nói không tên không còn hiện chữ "Unknown" trong các thẻ "Việc cần duyệt" - gọi là "Vai phụ không tên" như tab Kịch bản - và không bị hỏi "nam hay nữ?".
- Bảng chương: cột "Độ dài" giải thích khi rê chuột là số phút (chương đã thu) hay số câu (chưa thu).
- Hộp "Xuất": nói trước file sẽ lưu ở đâu; lúc đóng gói hiện thanh chạy kèm số chương ngay trong hộp (đóng hộp vẫn được, việc chạy tiếp và báo
  khi xong); xong thì hộp ghi đường file đã lưu và có nút "Mở thư mục". "Chữ sáng theo giọng đọc" nói rõ là tuỳ chọn, mất khoảng vài phút, nút
  đổi thành "Thêm chữ sáng".
- Tạo sách, bước chọn file: gõ đường dẫn có dấu "/" (hay khác dạng với đường máy quét) vẫn nhận ra file đã tách chương - không còn giữ cả file
  lẫn thư mục tách ("0000 Mở đầu", "2 tập") - và thông báo sau khi tách không còn hiện đường dẫn hệ thống. Ô đường dẫn ngắn gọn hơn ở điện
  thoại, nút "Lấy chương" thay cho "Mở"; phần hướng dẫn thành ba gạch đầu dòng, bỏ đoạn lặp trong khung thả file.
- "Nâng cao: model đọc hiểu truyện": model mặc định đứng đầu kèm một dòng giải thích; các model khác nằm riêng dưới "Model khác (thử nghiệm)",
  mỗi cái ghi cỡ tham số, bộ nhớ card cần và nặng / nhẹ hơn mặc định.
- Trang dự án trên điện thoại gọn lại: bìa nhỏ nằm cạnh tên sách, nút gom ít hàng hơn, hàng tab có mũi tên báo còn tab ("Nhân vật", "Nhạc
  nền", "Nhật ký"...) và tự cuộn tới tab đang mở. Giữ chờ duyệt: chỉ còn MỘT nút "Thu âm" ở đầu trang (trước đây "Tiếp tục" và "Thu âm"
  cùng làm một việc), chip ghi "Chờ bạn duyệt"; thẻ đã nằm ở "Duyệt trước khi thu" không hiện lặp ở "Việc cần duyệt".
- Chọn giọng: giọng đang dùng không còn ghi "Chưa ai dùng"; nhóm giọng gọi "Giọng chính" / "Giọng thêm" thay vì tên máy đọc.
- Tên sách gợi ý lấy từ dòng tiêu đề của truyện khi cả truyện nằm trong một file (thay vì tên file); tên chương bỏ số thứ tự đầu file ("0000 Mở
  đầu" thành "Mở đầu").
- Danh sách dự án không ghi tên thư mục thư viện; cùng trạng thái thì chip cùng màu ở danh sách và trang dự án. Tab Nhạc nền: ô chọn không còn
  bị cắt chữ. Tab Kịch bản: không lặp "Bình thường · vừa" dưới mọi câu (chỉ hiện khi khác mặc định hay khi chọn câu), tên người viết giống tab
  Nhân vật. Thông báo nổi dời lên góc trên bên phải, không che nút ở đáy trang.

## [0.4.27] - 2026-10-04

### Studio

- "Duyệt trước khi thu": phân tích xong là Studio báo (thông báo Windows, và ngay trong Studio trên máy tính lẫn điện thoại) và mở một màn
  duyệt ba bước - giọng của những người nói nhiều nhất, cách đọc tên lạ, rồi câu "ai nói" máy chưa chắc ở các chương sắp thu - lúc sửa chưa phải
  thu lại gì. Bật "Chờ tôi duyệt trước khi thu" (lúc tạo sách hay ở trang dự án) thì sách tạm dừng ở đó tới khi bấm "Thu âm"; mặc định không chờ.

### Giọng đọc

- "Nghe ngay" (máy tính và điện thoại, mọi giọng) đọc đúng thêm vài chỗ hay gặp: tiếng gọi viết hoa cả ("ONII-CHAN" thành "o-ni-chan", "OPPA" thành "óp-pa"), "Mr. Lyle" / "Dr. Stone" thành "mister Lyle" / "doctor Stone", mũi tên chữ "1780 --> 1940" hay "A -> B" thành "thành" (mũi tên ngược "<-" thì bỏ).
- "Nghe ngay": mũi tên chữ đọc theo ngữ cảnh - đổi giá trị thì "thành" ("HP: 1780 --> 1940", "Lv 5 -> Lv 6"), chỉ hướng đi, giờ, trang, bước thì "đến" ("Tokyo -> Osaka", "8h -> 10h", "Bước 1 -> Bước 2"); giọng không nói được tiếng Anh đọc "Mr." là "mít-tơ", "Mrs." là "mít-xịt", "Ms." là "mít", "Dr." là "đốc-tơ".

## [0.4.26] - 2026-10-04

### Giọng đọc

- Studio: hộp "Đổi giọng" của một nhân vật có thêm các giọng chủ sách đã nghe đạt của hai máy đọc khác - năm giọng ZeroTTS (Bảo Trang, Kim Oanh,
  Gia Huy, Hữu Đức, Quang Minh) và bốn giọng Supertonic (F1, F3, M4, M5) - xếp thành nhóm riêng sau các giọng VieNeu, có nghe thử. Mỗi máy tải
  thêm một lần ngay trong hộp (ZeroTTS khoảng 860 MB; Supertonic dùng chung bản tải với "Nghe ngay") và chỉ đến tay nhân vật khi người nghe chọn -
  phân vai tự động vẫn y như trước. Tốc độ và độ to của các giọng này được đưa về cùng mức với giọng VieNeu; câu ngắn của Supertonic đọc chậm lại
  cho khỏi nuốt chữ, câu dài của ZeroTTS đọc từng đoạn cho đỡ tốn bộ nhớ.
- Sách làm trong Studio đọc tên theo cùng cách với "Nghe ngay": cuốn gốc Nhật / Hàn đọc tên theo phiên âm chủ sách đã chốt ("Haruto-kun" thành "Ha-ru-tô-cun", "Kyouko" thành
  "Ki-âu-cô"), còn tên tiếng Anh như "Kate", "Michael", "Washington" được đọc nguyên tiếng Anh thay vì Việt hoá thành "Mai-cồ", với mọi giọng. Cách đọc bạn đã chọn cho
  một tên không đổi.
- Thêm cách đọc tên Nhật / Hàn theo tai chủ sách (máy tính và điện thoại): "Ohto" thành "Ô-tô", "Ohka" thành "Ô-ca", "Sanjyo" thành "Xan-giô", "Hiiraghi" thành "Hi-ra-ghi",
  "tokki" thành "tô-ki", "Gangwon" thành "Cang-guôn", "Shinomiya" thành "Si-nô-mi-a", "Futayo" thành "Phu-ta-giô", "Koizumi" thành "Coi-du-mi", "Yejin" thành "Gie-gin",
  "Chaeyeon" thành "Che-gion", "oppa" thành "óp-pa", "unnie" thành "un-ni"; tên "Gesunoh", "Theia", "Fina", "Tio" đọc cố định ("Ghét-xu-nô", "Thi-a", "Phi-na", "Ti-ô").
  Chữ hiện trên màn hình không đổi.
- Dạng Việt hoá từ / tên tiếng Anh (cho giọng không nói được tiếng Anh) theo hơn 150 cách đọc của chủ sách: "William" thành "Guy-li-am", "water" thành "Guốt-tờ",
  "nation" thành "Nây-sừn", "Scotland" thành "Xờ-cót-lừn", "taxi" thành "tắc-xi".
- "Nghe ngay" (máy tính và điện thoại, mọi giọng) đọc đúng thêm nhiều chỗ hay gặp trong truyện dịch: tiếng cười ("haha" thành "ha ha", "fufu" thành "phu phu"), nói lắp ("T-tôi" thành
  "tờ… tôi", "E-em" thành "e… em"), từ quen đọc như người Việt ("sofa" thành "xô-pha", "anime" thành "a-ni-me", "ninja" thành "nin-gia", "3 triệu won" thành "guôn"), "Lv 5" thành "level 5"
  (không đi với số thì đọc "lờ vê"), "1/3" thành "một phần ba", "3-4000" thành "ba đến bốn nghìn", "x2" thành "nhân hai", "$5" thành "năm đô la"; dấu "*" và mặt cười ":3" không còn bị đọc
  ra, gạch ngang dính chữ và khung 【Kỹ năng】 có nhịp ngắt, "ssi" thành "xi". Chữ hiện trên màn hình không đổi.

### Nhạc nền

- "Nghe ngay" (máy tính và điện thoại): sách chỉ có chữ giờ TỰ CÓ nhạc nền hợp với truyện, không cần chọn. App đọc tên sách và vài nghìn chữ đầu của phần truyện rồi chọn một danh sách
  nhạc (tu tiên thì nhạc phương Đông, kinh dị thì nhạc rùng rợn, dị giới thì nhạc phiêu lưu...); trên nửa số sách đo thử, danh sách máy chọn hợp tai hơn danh sách cố định khoảng 24 điểm phần
  trăm (đúng 84% so với 60%). Menu "Nhạc nền" hiện "Máy chọn: <tên danh sách>"; muốn khác thì chọn một danh sách cụ thể, "Tắt" để không nhạc, hoặc "Để máy chọn" để máy chọn lại. Máy mới
  chưa tải danh mục nhạc vẫn chọn được ngay (tên danh sách có ngay, bài nhạc tải khi có mạng). Sách đã chọn nhạc từ trước giữ nguyên lựa chọn; sách nhạc do người làm sách gắn không đổi.
- Danh mục nhạc nền giờ có chữ ký (máy tính và điện thoại): app chỉ dùng danh mục và các mảnh danh sách nhạc đúng bản của ABook, nên không ai tráo được bài hay link nhạc giữa đường tải về.
  Danh mục đổi giữa chừng, bị sửa, hay là bản cũ dựng lại thì app giữ danh mục đã tải trước đó và không bao giờ mở link lạ; lần đầu mà chưa có bản hợp lệ thì "Nghe ngay" vẫn chọn được danh sách
  nhạc, bài nhạc chỉ tải khi có danh mục hợp lệ. Điện thoại cũng đọc nơi đặt danh mục từ cấu hình từ xa có chữ ký như máy tính (làm mới mỗi 6 giờ), nên đổi chỗ đặt danh mục không cần cập nhật app.
  Bản APK nặng thêm khoảng 1 MB.

### Điện thoại

- App điện thoại nhẹ hơn nhiều khi tải về: file cài đặt giảm từ khoảng 9,5 MB xuống khoảng 4 MB (bỏ phần mã và hình ảnh không dùng tới). Mọi việc app làm
  vẫn như cũ: thêm sách từ file, mở .abook, nghe ngay bằng giọng Edge hay VieNeu, nhạc nền, phát nền và tai nghe.

- Widget trình phát trên màn hình chính dùng được trở lại: trước đây không thêm được (khung xem trước xám), và bấm nút trên widget làm app đóng
  đột ngột. Giờ widget hiện bìa, tên sách, tiến độ; các nút phát / dừng, tua 15 giây và hẹn giờ 30 phút đều chạy.

## [0.4.25] - 2026-10-04

### Giọng đọc

- "Nghe ngay" bằng giọng VieNeu (máy tính và điện thoại) đọc tên Nhật / Hàn theo cách người Việt quen thay vì âm tiếng Anh: cuốn mà tên nhân vật là romaji ("Haruto-kun", "Kyouko", "Yamato")
  được app tự nhận ra, và các tên ấy đọc thành "Ha-ru-tô-cun", "Ki-âu-cô", "Gia-ma-tô". Tên Anh / Âu (Kate, Mike, Rose, Anne, Emma), từ tiếng Anh và tiếng Việt vẫn đọc như cũ; cuốn
  không rõ gốc thì không đổi gì. Chữ hiện trên màn hình không đổi.

- "Nghe ngay" (máy tính và điện thoại) đọc thêm những tên Nhật / Hàn viết không theo mẫu: tên viết hoa hết ("KANATA" thành "Ca-na-ta", "NEE-SAN" thành "Ne-xan"), dính liền kiểu CamelCase ("OkabeRintarou" thành "O-ca-be Rin-ta-râu"), có gạch nối và hậu tố ("Seol-Ah", "Tenshi-chwan", "Vương-sama" thành "Vương-xa-ma"; phần chữ Việt, chữ Anh hay viết tắt như "PD-nim" giữ nguyên), và các cách viết quen của tên Hàn ("Shinhyun", "Joo", "Jaemoon", "Ahn"). Tên nào không chắc cách đọc thì vẫn để nguyên. Chữ hiện trên màn hình không đổi.

- Mỗi giọng của "Nghe ngay" giờ ghi rõ nó có nói được âm tiếng Anh hay không. Đo trên 2.040 đoạn (60 từ và tên tiếng Anh, 7 giọng): VieNeu, ZeroTTS,
  Edge và Supertonic đều đọc chữ Anh để nguyên rõ ngang dạng Việt hoá, nên mọi giọng vẫn giữ nguyên chữ Anh như trước. Giọng nào sau này cần thì app chuyển
  sang đọc âm tiết Việt cho riêng giọng đó.

- "Nghe ngay" (máy tính và điện thoại) không còn đọc sai bốn kiểu ký hiệu: "Hmm~" không còn thành "hmm khoảng" ("~" kéo giọng thì bỏ, "3~5" và
  "10,000 ~ 15,000" đọc "đến", "~50" vẫn là "khoảng"); "500,000" và "100,000 yen" đọc đủ "năm trăm nghìn" thay vì "năm trăm"; tên kỹ năng trong
  "<Angel Wings>" đọc trơn, ngắt hai bên, không còn "nhỏ hơn ... lớn hơn"; "Đóng băng / yếu" ngắt ở dấu gạch chéo thay vì "trên". Chữ hiện trên màn hình
  không đổi.

- "Nghe ngay" (máy tính và điện thoại, mọi giọng) đọc đúng ba thứ hay gặp trong truyện dịch: chữ viết tắt toàn hoa đọc bằng tên chữ cái ("HP" thành "hát pê", "NPC" thành "en pê xê";
  "VIP", "ID", "OK", "TV" đọc như từ, còn "LINE", "MAX" vẫn là chữ), tiếng kêu kéo dài thành một tiếng ngân ("Aaaa" thành "a… a", "Hmmm" thành "hừm…", "rồiiii" thành "rồi… ì"),
  và hậu tố gọi dù app chưa nhận ra gốc của cuốn ("Ariel-sama" thành "Ariel-xa-ma", "hiệp sĩ-sama" thành "hiệp sĩ-xa-ma", "Oppa" thành "ốp-pa"). Chữ hiện trên màn hình không đổi.

- Chuẩn bị cho giọng chỉ nói được tiếng Việt (chưa dùng khi đọc): app biết đọc từ / tên tiếng Anh bằng âm tiết Việt theo cách chủ sách chọn - "level" thành
  "le-vồ", "Michael" thành "Mai-cồ", "skill" thành "xờ-kiu", "Mike" thành "Mi-ke"; tên tự đặt không có trong từ điển đọc theo mặt chữ ("Encrid" thành
  "En-cơ-rít"). Bản máy tính mang theo từ điển phát âm gọn (0,8 MB); điện thoại sẽ tải khi cần.

- Cách đọc tên và từ nước ngoài bằng âm tiết Việt (máy tính và điện thoại) chỉ ra những âm tiết viết đúng chính tả tiếng Việt: "queen" thành "quin" thay vì
  "quyn", "Wayne" thành "Oen" thay vì "Uên", "quick" thành "quích"; tên nào máy không viết nổi cho đúng thì giữ chữ gốc thay vì đọc một âm tiết không có trong tiếng Việt.

### Studio: cân bằng giọng

- Các giọng trong cùng một cuốn nghe đều nhau hơn: mỗi giọng VieNeu có sẵn một bộ hằng số đo trước (tốc độ so với điểm giữa của các giọng, độ to về một
  mức chung, màu giọng giữ như đã chọn) và Studio tự áp khi thu âm, thay vì cân từng câu. Câu giận vẫn to hơn, câu thì thầm vẫn nhỏ hơn, câu gấp vẫn nhanh
  hơn - cảm xúc trong một giọng được giữ nguyên.
- Kéo tốc độ giọng bằng một cách mới (WSOLA) giữ giọng tự nhiên: đo trên 3 giọng, kéo 5% không còn mất gì, kéo 10-15% mất rất ít; cách cũ (WORLD) làm giọng
  kém tự nhiên rõ (Mỹ Duyên tụt từ 3,17 xuống 2,10 điểm) và làm nhỏ tiếng một số giọng không đều.
- Sửa lỗi: một bản thu quá ngắn (vài mẫu âm thanh) có thể làm tắt hẳn tiến trình thu âm; nay nó được để nguyên cho bước kiểm loại bỏ.

### Nhạc nền

- Studio (máy tính) chọn nhạc nền sát không khí hơn nếu bạn bật "Đọc không khí cả đoạn bằng AI" ở tab Nhạc (tải thêm một model 3,2 GB, chỉ khi bấm).
  - Một model nhỏ đọc trọn mỗi đoạn để chấm vui / buồn và căng thẳng, thay vì cộng cảm xúc từng câu. Trên 20 chương thử, độ khớp với người chấm tăng ở 15 chương.
  - Việc này chạy ngay sau bước phân tích, khoảng 1 phút GPU cho mỗi giờ sách, và dừng / tạm dừng cùng cuốn sách.
  - Nút "Tính lại cảm xúc nhạc" làm lại cho cuốn đã làm xong. Các đoạn chấm bằng AI có nhãn "AI".
  - Chưa tải model, hoặc trên điện thoại, thì nhạc nền chọn như cũ.

## [0.4.24] - 2026-10-04

### Giọng đọc

- **Giọng Supertonic cho "Nghe ngay" (máy tính)**: Cài đặt › Giọng đọc có thêm "Giọng Supertonic" - mười giọng nam nữ (Supertonic F1, F3, M4,
  M5 xếp đầu) đọc ngay trên máy, không cần mạng, chữ của sách không rời khỏi máy. Bấm "Tải" một lần (khoảng 400 MB; bộ cài không mang gì), tải
  xong máy tự thử vài giây xem có kịp đọc trực tiếp không, và bấm "Gỡ" là lấy lại chỗ. Số, ngày, giờ được đổi thành chữ trước khi đọc. Giọng
  này đọc nhanh nên không cần "Làm trước"; lỗi thì đoạn ấy tạm đọc bằng giọng của máy như các giọng khác.
- **Mất mạng nói gọn và đưa đúng nút**: "Không có mạng - giọng Hoài My cần mạng." Đã tải giọng chạy trên máy (VieNeu…) thì nút chính là "Đọc bằng
  …" (đổi giọng cuốn này rồi đọc tiếp); chưa tải thì "Tải giọng VieNeu" đưa thẳng tới thẻ tải giọng trong Cài đặt. Có mạng lại là khung tự ẩn; ở màn
  Cài đặt khung không che nữa. "Thử giọng" gặp lỗi thì lỗi hiện ngay dưới giọng vừa bấm.
- Thư viện ghi giọng đang đọc từng cuốn ("Đức Trí (VieNeu)", "Hoài My (Edge)") thay cho "Giọng máy đọc". Menu giọng trong trình phát có bóng mờ và dòng
  nhắc khi còn giọng ở dưới. Lúc tải giọng VieNeu, phần trăm không lùi và cỡ mỗi giọng đứng yên (không nhảy từ 313 xuống 297 MB).
- Điện thoại: gỡ giọng VieNeu (hay xoá khoá giọng) khi cuốn đang nhớ giọng ấy thì bấm nghe đọc luôn bằng giọng đang hiển thị (Hoài My), không còn ra
  "Giọng VieNeu chưa tải"; tải lại giọng thì cuốn tự về giọng cũ.
- "Nghe ngay" đọc số La Mã sau danh từ chung thành số ("Trường Phổ thông II" thành "hai", "Chương IV" thành "bốn", "Thế chiến II" thành "hai") thay vì
  đánh vần "i i"; đề mục "I. Mở đầu" đọc "một". Chữ cái đơn chỉ thành số sau từ dùng để đánh số ("Phần V", "thế kỷ X"), nên "ông X", "tia X" vẫn
  là chữ; chữ "I" đầu câu và các chữ viết tắt (CV, MC, VIP) giữ như cũ. Chữ hiện trên màn hình không đổi.

### Thư viện

- Thêm lại cùng một file mà chọn chương khác: bước xem trước nói "Bạn đã thêm file này thành “…” (N chương)" kèm "Mở cuốn đó" / "Vẫn thêm bản mới"
  (máy tính và điện thoại), thay vì lặng lẽ thành cuốn thứ hai cùng tên.
- Tích "Bỏ dòng này khỏi phần đọc" ở trang sách: màn đọc và giọng đọc bỏ dòng ấy ngay cả khi cuốn đang nằm trong trình phát (trước đây kịch bản dựng
  sẵn theo bản cũ có thể ở lại). Chương đang nghe đổi từ lần nghe sau.
- Màn "Đang nghe" phủ kín thì phần bên dưới ra khỏi cây trợ năng (đọc màn hình và phím Tab không lạc xuống đó).
- **Hết sách thì có chỗ đi tiếp (máy tính và điện thoại)**: màn "Đã nghe hết sách" ngoài "Nghe lại từ đầu" còn mời tối đa ba cuốn khác (cuốn đang nghe dở
  trước, rồi cuốn chưa nghe; có bìa nhỏ, tên và tiến độ; bấm là nghe tiếp từ chỗ đã dừng) và nút "Về thư viện".
- **Thêm nhạc của bạn ngay từ menu "Nhạc nền" của trình phát (máy tính và điện thoại)**: mục "Thêm nhạc của bạn…" mở hộp chọn file, nhập xong tự chọn
  "Nhạc của tôi" cho cuốn đang nghe và báo "Đã thêm N bài". Máy không thêm nhạc được (điện thoại nghe thư viện máy tính) thì menu chỉ đường sang máy tính.

### Điện thoại

- Quyền thông báo (Android 13+) không còn chặn lần nghe đầu: tiếng phát trước, rồi một câu nói vì sao ("để có nút tạm dừng và tua ở khay thông báo
  và màn khoá") với nút "Cho phép". Từ chối hay bỏ qua thì Cài đặt › Nghe có một dòng và nút mở cài đặt thông báo của ABook.

## [0.4.23] - 2026-10-03

### Thư viện

- **File TXT cả truyện tách được thành từng chương khi thêm sách (máy tính và điện thoại)**: "Thêm sách từ file…" với một file TXT có từ hai
  dòng "Chương N" trở lên hiện ô "Tách thành N chương theo các dòng “Chương N”", không tích sẵn. Tích thì danh sách chương xem trước đổi theo
  và sách vào Thư viện có N chương (chữ trước chương đầu thành chương "Mở đầu"); không tích thì cả file vẫn là một chương như trước. Chữ của
  truyện không đổi, chỉ chỗ cắt.
- **Chọn chương và đổi tên chương trước khi thêm sách (máy tính và điện thoại)**: bước xem trước của "Thêm sách từ file…" cho tích / bỏ tích từng
  chương (có "Chọn hết" / "Bỏ chọn hết"; bỏ hết thì nút Thêm mờ và nói lý do), bấm tên chương để sửa (Enter lưu, Esc huỷ), và tên dài xuống dòng
  thay vì bị cắt. Mục rất ngắn mà trước đây bị bỏ âm thầm (bìa, trang bản quyền) nay hiện ra đúng chỗ của nó, chưa tích, ghi "rất ngắn - có thể là
  bìa / trang bản quyền" - tích là đưa vào sách. Đổi tên chỉ đổi tên hiện ở thư viện và trang sách; chữ của chương không đổi.
- **Thư viện trống mời thêm sách trước**: nút chính là "Thêm sách từ file…" (nghe ngay), "Tạo sách nói" là nút phụ. Menu "…" của trang sách
  không còn rộng cả màn hình, mô tả tự xuống dòng. Sách chỉ có chữ ghi "Chỉ có chữ · nghe bằng giọng đọc" thay cho dòng nghe như lỗi.

### Giọng đọc

- Khi mất mạng mà máy chưa có giọng đọc không cần mạng, thông báo nói rõ cài giọng ở đâu (Cài đặt của Windows) và có nút "Mở Cài đặt › Giọng
  đọc" để tải Giọng VieNeu. Danh sách giọng trong Cài đặt gom theo mô-đun (không lặp "(VieNeu Nano)" ở từng giọng); giọng VieNeu ghi nam / nữ.
  Giọng VieNeu Nano được mô tả đúng: đọc tốn ít bộ nhớ hơn nhưng file tải nặng hơn. "Sáng đúng từng chữ" đổi thành "Tô đúng từng chữ đang
  đọc"; hướng dẫn lấy khoá giọng trực tuyến giữ tên nút của hãng kèm giải nghĩa tiếng Việt.
- Menu chọn giọng trong trình phát gom giọng theo nhóm như Cài đặt, ghi nam / nữ, có nút "Thử" cho từng giọng và dòng "Thêm giọng…" mở
  Cài đặt › Giọng đọc. Hộp chọn giọng lần đầu chỉ nói "không gửi chữ đi đâu" khi trong danh sách có giọng chạy trên máy.

### Trình phát

- **"Làm trước" giọng trực tuyến trên máy tính**: như trên điện thoại, chọn giọng Edge hay giọng dùng khoá riêng rồi bấm "Làm trước N
  chương tới" trong menu giọng - máy đọc sẵn vào bộ đệm, lên tàu hay máy bay không có mạng vẫn nghe tiếp được (đến khoảng 14 giờ nghe).
- Thẻ "Đang nghe dở" ở Thư viện theo đúng cuốn đang phát. Đang mở màn nghe thì không còn hiện thêm thông báo "Đã nghe hết sách". Dòng
  tiến độ nói rõ: "Đã nghe 10% phần đã có · còn khoảng 33 phút ở tốc độ 1,5×".
- Menu nhạc nền: mô tả không bị cắt, độ dài danh sách phát ghi "dài 8 giờ", chọn xong có xác nhận. Hẹn giờ ngủ: "Dừng khi hết chương
  này" là một nút rõ ràng.

### Sửa lỗi

- **File Word có câu bị xuống dòng giữa chừng không còn đọc thành hai đoạn (máy tính và điện thoại)**: chữ dán từ web hay PDF vào Word
  thường xuống dòng cứng (Shift+Enter) ở cuối mỗi dòng hiển thị, nên một câu bị tách làm hai đoạn và giọng đọc ngừng ở giữa câu. Giờ
  dòng chưa hết câu mà dòng sau viết thường thì được nối lại; thơ (mỗi dòng viết hoa) và thoại từng dòng vẫn giữ nguyên. Chữ của
  truyện không đổi, chỉ chỗ ngắt đoạn.

## [0.4.22] - 2026-10-03

### Thư viện

- **Thêm sách từ file EPUB, Word, PDF hay thư mục TXT để đọc ngay (máy tính và điện thoại)**: ở Thư viện bấm "Thêm sách từ file…", chọn
  file (hay thư mục mà mỗi file TXT là một chương), xem danh sách chương - tên, số chữ, số ký tự - rồi "Thêm vào thư viện". Sách vào Thư viện với nhãn "Chỉ có chữ": mở ra
  đọc được từng chương như một cuốn ebook và nghe ngay bằng giọng máy (mục dưới). Đặt lại tên sách,
  bìa, tên chương như mọi cuốn, và "Lưu thành .abook" ghi ra file sách chỉ có chữ để chép sang máy khác. Thêm lại đúng file đã thêm thì về
  cuốn cũ, không nhân đôi. Máy không bao giờ tự sửa chữ của truyện: dòng ghi công người dịch chỉ hiện ở bước xem trước như một gợi ý.
  PDF phải có chữ (PDF chụp từ máy quét thì nói rõ là chưa đọc được). Trên máy tính có Studio, "Làm sách nói từ cuốn này" ở menu của sách tạo một
  dự án Studio từ đúng chữ các chương ấy.

- **Bỏ dòng ghi công khỏi phần đọc - chỉ khi bạn chọn (máy tính và điện thoại)**: dòng ghi công của người dịch, biên tập ở đầu chương
  ("Trans: …", "Dịch: …") hiện ở bước xem trước kèm ô "Bỏ dòng này khỏi phần đọc", mặc định không chọn. Một dòng lặp ở đầu cả trăm chương
  chỉ cần chọn một lần. Chọn rồi thì màn đọc và giọng đọc bỏ qua dòng ấy; chữ trong sách vẫn còn nguyên, đổi ý lúc nào cũng được ở mục
  "Gợi ý cho phần đọc" trên trang sách.

- **Thêm sách từ file: biết ngay cuốn đã có, tên chương và tác giả đúng như lúc xem trước (máy tính và điện thoại)**: cuốn đã có trong thư
  viện thì bước xem trước nói luôn, kèm "Mở cuốn đó" hay "Thêm bản riêng" (bản riêng giữ tên bạn vừa đặt). Thư mục TXT: tên chương lấy từ
  dòng tiêu đề đầu chương ("Chương 1: Buổi sáng") thay vì tên file, và trang sách, trình phát, màn đọc thấy đúng tên đã xem trước. Tác giả
  trong file EPUB / Word / PDF hiện trên trang sách. Bước xem trước gọn hơn: mỗi chương một con số (số chữ), mục lục tự sinh của file Word
  không còn bị đọc như một chương, file TXT trống được nói ra thay vì lặng lẽ biến mất, PDF chụp từ máy quét báo "PDF này là ảnh chụp, chưa
  có chữ để đọc." Máy tính và điện thoại đọc cùng một file ra cùng một cuốn (kể cả EPUB viết chữ có dấu bằng mã HTML, file Word lưu bằng
  công cụ khác Word, tên chương rất dài trên điện thoại). Nhập cuốn hơn nghìn chương nhanh gấp đôi.
  EPUB gói nhiều chương trong một file (mục lục trỏ vào từng đoạn của file ấy) giờ tách đúng thành từng chương theo mục lục, thay vì gộp
  thành một chương dài mang tên chương đầu. Trên điện thoại, bước xem trước không tự bật bàn phím che mất nút "Thêm vào thư viện".

- **Nghe ngay: file TXT mỗi dòng một đoạn không còn dồn cả chương thành một đoạn (máy tính và điện thoại)**: file chỉ có một dòng trống
  (sau tên chương) trước đây bị đọc như một đoạn khổng lồ - chờ rất lâu mới có tiếng, có khi không đọc được. Nay mỗi dòng là một đoạn.

- **Nghe ngay: máy đọc to sách chỉ có chữ, chữ đang đọc sáng lên (máy tính và điện thoại)**: sách vừa thêm từ file có nút "Nghe ngay" -
  không cần phân tích hay cài thêm gì. Giọng mặc định là Hoài My của Microsoft Edge (cần mạng; có thêm giọng Nam Minh), lần đầu dùng app
  hỏi trước khi chữ của đoạn đang đọc được gửi tới Microsoft (kể cả khi chương có audio vừa hết và sắp tự sang một chương chỉ có chữ: app
  đứng ở đầu chương ấy chờ bạn bấm phát); mất mạng thì đoạn ấy chuyển sang giọng của máy (Windows hay Android) mà không dừng.
  Màn đọc sáng đoạn và từng chữ đang đọc như "Đọc to" của Edge; bấm vào chữ nào thì đọc từ đúng chữ ấy. Đọc trước vài đoạn nên không
  phải chờ giữa các đoạn, đoạn đã đọc được giữ lại để nghe lại không cần mạng. Tốc độ, hẹn giờ ngủ, nhớ chỗ đang nghe như
  sách nói; trên điện thoại tắt màn hình vẫn đọc tiếp và tự sang chương sau, điều khiển được ở màn hình khoá và tai nghe, thanh tiến
  độ trong thông báo kéo được theo cả chương. Giọng sang chương sau thì màn đọc đang mở chương ấy cũng sang theo. Đọc hết cuốn rồi bấm
  Phát ở màn hình khoá là nghe lại từ đầu, như nút "Nghe lại" trong app.

- **Giọng VieNeu: nghe ngay bằng giọng hay mà không cần mạng (máy tính)**: Cài đặt → Giọng đọc có mục "Giọng VieNeu" để tải thêm giọng VieNeu
  đọc ngay trên máy - chữ của sách không rời khỏi máy. Chọn Giọng VieNeu (25 giọng, âm thanh 48 kHz), Giọng VieNeu Nano (11 giọng, nhẹ
  hơn cho máy yếu) hay cả hai; app ghi "Khuyên dùng" cho loại hợp với máy của bạn. "Sáng đúng từng chữ" (đánh dấu sẵn) tải thêm bộ căn
  chữ để chữ đang đọc sáng đúng lúc; không tải thì máy ước theo âm tiết. Dung lượng ghi là phần máy còn thiếu - phần đã có (của Phân
  tích nhạc hay Studio) không tải lại. Tải xong máy tự thử vài giây và nói giọng có kịp tốc độ nghe không; không kịp thì đề nghị đổi
  sang giọng nhẹ hơn - chỉ đổi khi bạn bấm. Giọng mới hiện ngay trong nút Giọng đọc lúc nghe. Có bản mới thì một lần bấm chỉ tải
  phần đổi. Máy không kịp đọc trực tiếp vẫn nghe được giọng VieNeu: nút Giọng đọc có "Làm trước các chương tới" - máy đọc sẵn ở nền
  (việc đang nghe luôn được ưu tiên), nói rõ còn bao lâu, bấm "Dừng làm trước" là thôi. Trên điện thoại "Làm trước" có cho cả giọng
  trực tuyến (Edge, giọng dùng khóa của bạn): làm sẵn ở nhà rồi nghe trên tàu điện, máy bay mà không cần mạng. Điện thoại làm cả khi app
  đã đóng, mặc định chỉ khi đang cắm sạc (tắt được ở ô "Chỉ khi đang sạc"), giọng trực tuyến chỉ làm khi có Wi-Fi, pin yếu thì chờ; báo
  "Đã sẵn sàng 3/5 chương · còn khoảng 12 phút" ở nút Giọng đọc và ở thông báo, nói đang chờ gì (cắm sạc, Wi-Fi), và trước khi bấm cho
  biết máy cần bao lâu. Chương đã làm xong có dấu "Đã làm sẵn" trong danh sách chương; nghe trực tiếp không đẩy chúng ra khỏi bộ nhớ
  trước khi bạn nghe tới. Tắt app hay khởi động lại máy thì làm tiếp đúng chỗ. Mất mạng giữa chừng thì dừng và nói rõ - phần đã xong vẫn
  giữ; chương làm trước luôn đọc bằng đúng giọng bạn chọn, không bao giờ xen giọng khác.

- **Giọng VieNeu trên điện thoại**: Cài đặt → Giọng đọc có cùng mục "Giọng VieNeu" để tải giọng đọc ngay trên điện thoại, không cần mạng.
  Điện thoại được khuyên Giọng VieNeu Nano (nhẹ hơn); Giọng VieNeu chỉ được khuyên khi lần tự thử sau khi tải cho thấy máy đủ nhanh. Dung
  lượng ghi là phần điện thoại còn thiếu (thư viện chạy model của "Gói nhạc" đã có thì không tải lại); đang dùng dữ liệu di động thì app
  nhắc trước. Mỗi giọng gỡ được để lấy lại chỗ. Điện thoại tầm trung chưa đọc kịp trực tiếp (máy đo thử đọc chậm khoảng 1,8 lần so với tốc độ nghe) - app nói rõ và gợi ý "Làm trước", cách dùng tốt nhất trên máy loại này. Giọng
  VieNeu chưa đọc được (chưa tải xong, thiếu bộ nhớ) thì đoạn ấy tạm đọc bằng giọng của máy, không bao giờ gửi chữ ra mạng.

- **Cài đặt → Giọng đọc: chọn giọng mặc định, nghe thử, và dùng giọng trực tuyến bằng khóa của bạn (máy tính và điện thoại)**: mục mới
  liệt kê mọi giọng đọc được cho "Nghe ngay" - Edge, giọng của máy, và giọng của các dịch vụ bạn có tài khoản - kèm gợi ý giọng nam / nữ,
  nút "Thử giọng" đọc một câu mẫu, và chọn một giọng làm mặc định cho các cuốn chưa chọn giọng riêng (giọng riêng của từng cuốn vẫn đổi ở
  nút "Giọng đọc" trong trình phát). Ở "Giọng trực tuyến dùng khóa của bạn", dán khóa của Azure Speech (kèm vùng), Google Cloud, FPT.AI hay
  Viettel AI rồi bấm "Kiểm tra": khóa dùng được thì giọng tiếng Việt của dịch vụ ấy hiện trong danh sách giọng. Azure và Google sáng đúng
  từng chữ khi đọc; FPT.AI và Viettel AI sáng từng chữ theo ước lượng. Khi đọc, chữ của sách được gửi tới dịch vụ đó và dịch vụ có thể tính
  tiền vào tài khoản của bạn khi vượt phần miễn phí - app nói rõ điều này; khóa chỉ lưu trên máy (trên điện thoại được mã hoá), chỉ hiện 4
  ký tự cuối. Khóa hết hạn mức hay bị từ chối thì đoạn ấy tạm đọc bằng giọng Edge, rồi giọng của máy, không dừng, và app báo một lần.

- **Nghe ngay có nhạc nền: chọn một danh sách nhạc cho cả cuốn (máy tính và điện thoại)**: sách chỉ có chữ có mục "Nhạc nền" ở menu
  của sách và ở trình phát lúc đang nghe: Tắt (mặc định), một trong 12 danh sách nhạc theo kiểu truyện - kỳ ảo phiêu lưu, kỳ ảo êm
  đềm, học đường, lãng mạn, hài hước, hành động, kinh dị, trinh thám, tiên hiệp - cổ phong, khoa học viễn tưởng, buồn, êm để ngủ -
  hay "Nhạc của tôi". Các bài nối nhau, chuyển êm, nằm dưới giọng đọc như nhạc của sách nói, và chơi tiếp qua các chương thay vì
  bắt đầu lại mỗi chương; mở lại sách là nghe tiếp đúng bài. Lựa chọn nằm trong phần sửa của cuốn nên đi theo khi "Lưu thành .abook"
  hay gửi sang máy kia. Lần đầu cần mạng để tải danh sách và bài; bài đã tải thì nghe lại không cần mạng.

### Cài đặt

- **Bộ cài ABook trên Windows chỉ còn mang phần nghe (bớt khoảng 16 MB)**: từ điển phát âm tiếng Anh và 21 bản nghe thử giọng
  đọc chỉ Studio dùng nên không còn nằm trong bộ cài; khi bạn bấm "Cài Studio" chúng được tải cùng (bước đầu tiên, 15 MB) và
  nghe thử giọng vẫn nghe được như cũ. Máy chưa cài Studio thì danh sách giọng không hiện nút nghe thử, thay vì báo lỗi. Bộ cài
  cũng bỏ phần thư viện ảnh và Python không dùng đến (codec ảnh AVIF, bộ vẽ chữ, công cụ gỡ lỗi...); đặt ảnh bìa vẫn nhận PNG,
  JPEG, WebP, GIF và BMP, đúng cỡ và chất lượng như trước.

### Studio

- **Nghe sách, chữ đang đọc sáng lên**: ở chế độ đọc theo (máy tính và điện thoại), trong câu đang đọc chữ nào đang vang lên thì sáng riêng
  chữ ấy, đi theo giọng đọc từng chữ một. Studio căn từng chữ vào audio lúc đóng gói sách (model nhận dạng tiếng Việt chạy ngay trên máy,
  khoảng 1-2 giây cho mỗi phút audio; máy chưa có model thì chia theo âm tiết và tự dò chỗ ngắt hơi), nhớ kết quả nên đóng gói lại không
  căn lại. Sách đã làm từ trước: hộp Xuất > File .abook có nút "Căn từ cho sách đã làm". Sách chưa căn vẫn sáng cả câu như cũ. Model nằm
  trong Studio (thêm một bước 122 MB), không nằm trong bộ cài chỉ-nghe.

- **Tạo sách từ file Word (DOCX) và PDF, không chỉ TXT và EPUB**: chọn một file `.docx` hay `.pdf` (hay cả thư mục chứa chúng) ở bước chọn
  chương, máy tách thành các chương rồi bạn xem danh sách - tên chương, số chữ và số ký tự - trước khi tạo. Word: chia theo tiêu đề
  "Heading 1/2" (không có thì theo các dòng "Chương N"). PDF: bỏ tiêu đề chạy và số trang lặp ở đầu / cuối mỗi trang, nối các dòng
  bị ngắt thành đoạn văn, chia chương theo các dòng "Chương N". PDF chụp từ máy quét (chỉ có ảnh, không có chữ) thì nói rõ là cần OCR,
  chưa đọc được. EPUB giờ cũng lấy tên tác giả, ngôn ngữ và bìa, và nói trang nào chỉ có ảnh nên bị bỏ. Máy không bao giờ tự sửa chữ của
  truyện: dòng ghi công người dịch ở đầu chương chỉ được GỢI Ý bỏ, bạn bấm đồng ý mới bỏ. Đọc file TXT cũng nhận thêm UTF-16.

- **Thay đổi từ điện thoại gửi về, và hộp thư chờ duyệt**: điện thoại đã ghép giờ gửi được phần sửa của một cuốn về máy tính.
  Tên sách, bìa, tên nhân vật, tên chương và nhạc nền (kể cả bài "Nhạc của tôi" điện thoại đã ghim - ABook chép bài vào kho nhạc
  của máy này) được áp NGAY, bằng đúng các hàm Studio dùng. Còn những việc cần Studio - cách đọc tên, ai nói câu nào, giọng,
  thu lại một câu - thì tuỳ điện thoại: nếu bạn đã cho nó điều khiển sản xuất từ xa (Cài đặt) chúng thành yêu cầu thật trong
  "Áp dụng thay đổi"; nếu không, chúng nằm trong khung "Thay đổi từ điện thoại" ở tab "Việc cần duyệt" của cuốn, mỗi việc có
  nút Áp dụng / Bỏ qua (và "Áp dụng tất cả" / "Bỏ qua tất cả" cho từng điện thoại). Không việc nào tự áp; "Áp dụng" cũng chỉ
  biến việc thành yêu cầu - chưa thu lại gì. Hai nơi cùng sửa một mục thì bản đến sau thắng, nhưng nếu bạn đã đổi mục ấy kể từ
  lần điện thoại gửi trước thì khung ghi rõ "máy tính đã có bản riêng, đã thay bằng bản từ điện thoại". Chỉ điện thoại đã ghép,
  chỉ sách có trong thư viện, và gói gửi bị kiểm như một file sách của người lạ (sai một chỗ là từ chối cả gói, không áp gì).

- **Mở file `.abook` đã sửa của chính dự án**: bài nhạc người nghe ghim vào sách giờ cũng được áp - bài được nhập vào "Nhạc của tôi" của máy này (không trùng bản) rồi ghim đúng đoạn; bài nào thiếu file thì bỏ qua và nói rõ lý do.

- **Nhập nhạc không còn phải đợi tải gì, và bộ cài nhẹ hơn**: nhập “Nhạc của tôi” đọc tên bài, nghệ sĩ, độ dài ngay trên máy, không cần ffmpeg
  nữa. Phần nghe nhạc để hiểu không khí của bài (ffmpeg, thư viện chạy model, model: ~117 MB) giờ là một mô-đun “Phân tích nhạc” gộp một
  nút, một thanh tiến độ, một dung lượng; chỉ tải khi bạn bấm, không nằm trong bộ cài (bộ cài không còn mang numpy và onnxruntime, ~25 MB).
  Chưa tải thì bài nhập vẫn nghe, ghim tay, đi theo sách .abook như thường - chỉ chưa có “Đã phân tích” và chưa đo độ to (nhạc nền dùng mức
  mặc định). Máy có Studio chỉ tải phần model. Có bản mới thì báo “có bản mới - N MB”, một lần bấm chỉ tải phần đổi, và không tự phân tích
  lại các bài cũ (nút “Phân tích lại N bài bằng bản mới”).

- **File dự án `.abookproj` nhỏ hơn, mở được và lưu được cả trên điện thoại**: audio chương, câu mẫu và bìa không còn nằm hai lần trong file (bản chép giống hệt chỉ còn là một dòng ghi chú). File thêm ba bản chụp chỉ đọc của "Việc cần duyệt", mục lục kịch bản và "Cách đọc tên", nên điện thoại (hay máy Windows chưa cài Studio) cho xem được mà không mở sổ dự án. Điện thoại mở file dự án để nghe, sửa tên sách / bìa / tên nhân vật / nhạc như mọi cuốn, rồi "Lưu" ra lại đúng file dự án - phần xưởng đi theo nguyên vẹn. Mở file của một dự án đã có trên máy tính thì không tạo dự án thứ hai: các thay đổi trong file chờ bạn bấm "áp vào dự án". Một cuốn sách `.abook` cũng lưu thành `.abookproj` được: file chỉ có phần nghe, và máy có Studio mời "Dựng xưởng" - tạo dự án mới từ chữ, giọng nhân vật, tên bạn đặt và những việc bạn ghi cho Studio (làm lại toàn bộ audio; nguồn chương gốc, lịch sử phân tích, từng câu đã thu không có trong file). File dự án của các bản dev cũ không còn đọc được: mở bằng bản đã gói rồi gói lại.

### Điện thoại và thiết bị

- **Điện thoại tự nghe nhạc bạn nhập để hiểu không khí của bài**: ở “Nhạc của tôi” có nút “Phân tích nhạc (N MB)” - một nút, một dung
  lượng, tải một lần, chỉ khi bạn bấm (không bao giờ tự tải, và app nhắc nếu bạn đang dùng dữ liệu di động). Tải xong, các bài đã
  nhập từ trước được nghe nốt ngay trên điện thoại, bài nhập sau được nghe ngay lúc nhập, không cần mạng và không gửi nhạc đi đâu.
  Bài chưa nghe được (quá ngắn, file lạ) vẫn hiện “Chưa phân tích”, ghim tay như trước; việc nhập không bao giờ phải chờ việc phân tích.
  Phần chạy model không nằm trong app (app vẫn ~7 MB, không phải 31 MB): nó là một phần của gói tải ấy.
- **“Phân tích nhạc” có bản mới thì báo và chỉ tải phần đổi**: khi bản app mới mang model hay thư viện khác, “Nhạc của tôi” hiện “Phân tích
  nhạc có bản mới - N MB”; bấm một lần chỉ tải phần đổi. Bản cũ vẫn chạy cho tới lúc đó. Các bài đã phân tích giữ kết quả cũ - app KHÔNG
  tự phân tích lại; có nút “Phân tích lại N bài bằng bản mới” để bạn quyết.

- **Nhạc nền đi theo khi điện thoại chia sẻ thư viện**: máy tính hay điện thoại khác nghe sách từ điện thoại của bạn giờ nghe cả
  nhạc nền dưới giọng đọc, như khi nghe từ máy tính - gồm nhạc người làm sách đã gắn và bài "Nhạc của tôi" bạn đã ghim vào sách,
  theo đúng cách bạn đã chỉnh (tắt nhạc, mức, đoạn im lặng). Chỉ những bài sách đang dùng mới được chia sẻ, không bao giờ cả kho
  "Nhạc của tôi". Sách tải về điện thoại từ máy tính hay điện thoại khác cũng tải luôn nhạc nền (đủ byte mới giữ; bài nào hỏng thì
  bỏ bài ấy, sách vẫn tải xong), nên nghe được nhạc cả khi không có mạng và chia sẻ tiếp được cho máy khác.

- **Tìm ảnh bìa trên mạng, ngay trên điện thoại**: trong "Sửa sách", cạnh "Chọn ảnh bìa…" có "Tìm ảnh bìa trên mạng…" - hỏi iTunes,
  Open Library và Google Books theo tên bộ truyện (như trên máy tính), bấm một ảnh là đặt làm bìa. Ảnh chỉ lấy từ các nguồn ấy,
  tối đa 16 MB, và là gợi ý để bạn chọn - không bao giờ tự đặt. Nguồn nào không trả lời thì báo tên nguồn, các nguồn khác vẫn
  hiện. Máy tính cũng có nút này trong "Sửa sách" của cuốn không có xưởng.

## [0.4.21] - 2026-10-03

### Studio

- **Nhập nhạc của tôi làm nhạc nền**: trong tab "Nhạc nền" của một cuốn có phần "Nhạc của tôi" - bấm "Nhập nhạc của tôi…",
  chọn một hay nhiều file nhạc (mp3, m4a, ogg, opus, flac, wav). File được chép vào kho nhạc riêng của máy này (nhập lại cùng
  một bài thì không thành hai bản), ABook đọc sẵn tên bài, nghệ sĩ, độ dài trong file và đo độ to để nhạc nằm đúng dưới giọng
  đọc. Danh sách cho xem từng bài, nghe thử, xoá. Ở "Đổi bài" có thêm nhóm "Nhạc của tôi": ghim được bài nào cho đoạn nào,
  kể cả bài mới nhập. Máy chưa có bộ phân tích âm thanh nên bài nhập vào hiện "Chưa phân tích - máy chưa tự chọn, bạn vẫn ghim
  được": máy không tự đoán không khí của bài, và chưa tự chọn nó cho đoạn nào. Bài bạn ghim đi cùng file sách `.abook` /
  `.abookproj` (không ai khác tải được nó) và sang điện thoại khi nghe hay đồng bộ; nơi ghi công chỉ hiện tên bài và nghệ sĩ có
  sẵn trong file, không nói gì về giấy phép. Xoá một bài khỏi kho thì sách đã xuất vẫn giữ bản của nó. Điện thoại phát được
  những bài này khi chúng nằm trong sách hay đến qua đồng bộ; điện thoại cũng tự nhập được nhạc của riêng nó (xem mục
  "Điện thoại và thiết bị").

- **Xuất cả bộ nhiều phần thành MỘT file `.abook`**: trong hộp Xuất, chọn "Cả bộ" rồi file `.abook` - có hai cách,
  "Một file" (mặc định: cả bộ gộp trong một file, mở ra là nghe liền từ phần 1 sang phần 2, danh sách chương chia theo
  "Phần N · tên") hay "Mỗi phần một file". Hộp báo cỡ ước tính và cảnh báo khi quá 4 GB (thẻ nhớ / USB định dạng FAT32 không
  chứa nổi một file lớn như vậy - khi đó chọn "Mỗi phần một file"). Thông báo sau khi xuất nói đúng "một file" hay "N file".
  Mở file cả bộ ở máy khác (Windows hay điện thoại) thì nhân vật gộp theo tên, nhạc nền dùng chung chỉ nằm một lần; xuất lại
  bộ dài hơn rồi mở đè lên thì chỗ đang nghe và dấu trang vẫn còn. Mở file trên máy mà ổ đĩa không đủ chỗ thì báo rõ cần bao
  nhiêu thay vì chép dở. File `.abook` không còn mang mã nội bộ của máy xuất ra nó.

### Điện thoại và thiết bị

- **Sửa cuốn tải từ máy tính, và "Gửi về máy tính"**: cuốn đã tải về từ máy tính giờ sửa được ngay trên điện thoại như cuốn mở
  từ file - đổi tên sách, bìa, tên nhân vật, tên chương, nhạc nền, ghi việc cần Studio (cách đọc, người nói, giọng, thu lại).
  Phần sửa tự gửi về máy tính vài giây sau khi sửa, và mỗi lần điện thoại tới được máy tính; hoặc bấm "Gửi về máy tính" trong
  menu của sách. Dưới tên sách có dòng tình trạng: "N thay đổi đang chờ gửi về máy tính" (và vì sao chưa gửi được nếu lần trước
  hỏng), hay "Đã gửi về máy tính lúc …" kèm máy tính đã làm gì: bao nhiêu thay đổi đã áp, bao nhiêu việc đang chờ chủ máy
  duyệt (không việc nào tự áp), bao nhiêu mục máy tính đã đổi khác. Máy tính nhận xong thì điện thoại tải lại sách từ máy tính
  (bản ấy đã mang các sửa) rồi gỡ phần đã gửi; sửa nào bạn làm trong lúc đang gửi thì ở lại, gửi ở lần sau. Mất kết nối thì
  phần sửa vẫn nằm trên máy, thử lại sau 1 phút, 5 phút, và mỗi lần mở thư viện. Cuốn tải từ máy tính không có "Lưu thành file"
  (sách là của máy tính). Cuốn nghe thẳng chưa tải và cuốn của thiết bị ghép khác vẫn sửa ở máy giữ chúng.

- **Nhập nhạc của tôi ngay trên điện thoại, và đổi nhạc nền của một cuốn sách đã mở**: trong "Sửa sách" của một cuốn nhập từ file
  (cả điện thoại lẫn máy tính) có mục "Nhạc của tôi" - bấm "Nhập nhạc của tôi…", chọn một hay nhiều bản (mp3, m4a, ogg, opus,
  flac, wav) trong hộp chọn file của hệ thống; điện thoại chép chúng vào kho nhạc riêng của máy (nhập lại cùng một bài thì
  không thành hai bản), đọc tên bài, nghệ sĩ, độ dài trong file và đo độ to để nhạc nằm đúng dưới giọng đọc. Ở từng đoạn nhạc
  của sách có nút "Đổi bài": chọn một bài của bạn thay cho bài người làm sách gắn, "Về bài gốc" để trả lại. Bài bạn chọn đi cùng
  file sách khi "Lưu" hay "Lưu thành…", nên máy khác mở file là nghe được đúng bài ấy dù không có nó trong kho; xoá bài khỏi kho thì
  sách đã chọn nó vẫn giữ bản của nó. ABook chỉ hiện tên bài và nghệ sĩ có sẵn trong file, không nói gì về giấy phép. Máy chưa có
  bộ phân tích âm thanh nên bài nhập vào là "chưa phân tích": ABook không đoán không khí của bài và không tự chọn nó - bạn chọn.
- **Ghi ý muốn cho Studio ngay trên sách nhập từ file, không cần Studio**: trong tab "Nhân vật" của một cuốn không có
  xưởng, đổi giới tính hay gộp hai tên thành một người nay ghi lại được - giọng đọc và chữ truyện chưa đổi gì, chỉ có dấu
  "Đang chờ Studio" cạnh người ấy. "Tuỳ chọn khác" có thêm "Việc đang chờ Studio (N)" liệt kê từng việc, bỏ được từng việc
  một. "Lưu" và "Lưu thành…" mang các ý muốn đi cùng file; mở lại file ở máy khác thì hợp với những gì máy ấy đã ghi (chỗ hai
  bên khác nhau thì theo máy đang mở). Máy của người làm sách mở file sẽ hỏi có áp vào dự án không, và đồng ý thì các ý muốn
  thành những thay đổi thật chờ "Áp dụng thay đổi" - audio chỉ đổi khi người làm sách áp. Trong trang Đọc, chạm vào một
  câu rồi bấm "Sửa câu này": đổi người nói, loại câu / cảm xúc / chữ đem đọc, sửa cách đọc một từ (tên riêng), hay thu lại câu
  - cùng những việc tab Kịch bản của Studio làm. Câu có việc đang chờ hiện dấu đồng hồ "Đang chờ Studio", mỗi việc bỏ được
  ngay trong hộp; "Nghe thử" cách đọc và "Dùng cho mọi sách" vẫn hiện nhưng mờ, nói rõ cần Studio. Cuốn nghe thẳng từ máy
  tính khác hiện nút mờ kèm lý do (sửa ở máy ấy); cuốn có xưởng thì nút mở đúng câu ấy trong Kịch bản của Studio.
- **Sửa sách đã nhập ngay trên trang nghe, cả máy tính lẫn điện thoại, không cần Studio**: trong "Tuỳ chọn khác" của một
  cuốn nhập từ file `.abook`, đổi được tên sách, bìa, nhạc nền (bật/tắt, to nhỏ, im lặng một đoạn); trong danh sách chương
  đổi được tên chương, trong "Nhân vật" đổi được tên hiển thị. Đổi xong là thấy ngay ở thư viện, thông báo, widget, màn
  hình xe và máy khác nghe qua mạng nhà; chữ truyện và audio không bao giờ bị đụng tới. Mở lại cùng một file sách (bản mới
  hơn) thì phần đã sửa vẫn còn. "Lưu" và "Lưu thành…" ghi các thay đổi ra một file `.abook` mới để chuyển sang máy khác; máy
  của người làm sách mở file ấy sẽ hỏi có áp thay đổi vào dự án không. Cuốn đã có Studio vẫn sửa như trước (thêm đổi tên
  chương); những việc cần Studio ghi rõ "cần cài Studio".
- **File dự án `.abookproj` giờ nghe được ở mọi nơi nghe được file sách `.abook`**: điện thoại mở file dự án (từ trình
  quản lý file, Zalo, Drive...) là các chương đã xong vào Thư viện để nghe, không chép sổ dự án hay nguồn chương và chỉ cần
  chỗ trống cho phần nghe, không phải cho cả dự án. File dự án cũng mang theo cả nhạc nền của sách, nên mở ở máy khác là
  nghe đúng bản có nhạc, không phải tải lại. Mở file dự án trên máy tính vẫn ra thẳng dự án trong Studio; máy chưa cài Studio
  vẫn xem, nghe, sửa cách đọc, nhạc nền, bìa và xuất được - chỉ phần phân tích và thu âm cần cài Studio, và các nút ấy nói rõ
  điều đó.

## [0.4.20] - 2026-10-02

### Điện thoại và thiết bị

- **Ở ngoài nhà dùng mạng riêng ảo nào cũng được**: Cài đặt nhận ra địa chỉ "dùng khi ở ngoài" trên mọi mạng riêng ảo
  (Tailscale, ZeroTier, NetBird, WireGuard, OpenVPN...) theo card mạng của nó, không còn chỉ nhận Tailscale; chữ hướng dẫn
  nói "mạng riêng ảo" và chỉ lấy Tailscale làm một ví dụ.
- Máy tính: **phát lên Chromecast, TV Google TV và loa Nest** (Google Cast) trong mạng nhà, bên cạnh loa / TV DLNA. Mở
  "Phát trên…" là thấy thiết bị, ghi "Google Cast" cạnh tên; bấm là phát đúng chương, đúng giây đang nghe. Thiết bị tự tải
  chương từ máy tính, máy tính lưu chỗ nghe và tự sang chương sau, thanh "Đang phát trên…" có tạm dừng / tua / "Nghe trên
  máy này" (bấm thì màn hình TV, loa trở về như cũ). Có người khác phát gì đó lên thiết bị, hay tắt nó đi, thì ABook thôi
  điều khiển và giữ chỗ nghe ở đó. Chỉ phát ở tốc độ 1x và giọng đọc thôi - nhạc nền không đi theo sang thiết bị, như loa /
  TV DLNA. Điện thoại cũng tự tìm thấy các thiết bị này và phát sách đã có trên máy, không cần mở máy tính (ghi "Google
  Cast" cạnh tên, bấm "Nghe ở đây" thì thiết bị trở về như cũ); sách của máy tính thì điện thoại đã ghép vẫn điều khiển
  được thiết bị qua máy tính.
- **Vân tay máy đã ghép hiện ngay trong danh sách** ("Máy tính khác" trên máy tính; thẻ máy tính và "Thiết bị khác" trên
  điện thoại) để đối chiếu với dòng "Vân tay" đang hiện bên máy kia. Và nút **"Phát trên…" không biến mất** khi chưa thấy
  loa / TV nào: mở ra là "Không thấy loa / TV nào trong mạng" cùng nút "Tìm lại".

## [0.4.19] - 2026-10-02

### Studio

- **Nghe thử cách đọc tên trước khi lưu**: sửa cách đọc một tên (tab Nhân vật, hay thẻ "Cách đọc tên" ở Việc cần duyệt) có
  nút "Nghe thử" cạnh "Lưu" - máy đọc thử một câu ngắn có tên ấy bằng cách đang gõ, đúng giọng của người nói câu, không ghi
  gì vào sách. Bản thu thật có thể khác đôi chút (âm thanh không phải lúc nào cũng giống từng chi tiết), nên đó là "bản thu
  đầu sẽ gần như vầy". Nghe thử cần máy rảnh: đang làm sách hay card đồ hoạ đang bận thì máy nói rõ, và bấm "Bắt đầu" một cuốn
  thì phần nghe thử tự nhả card. Lần đầu mất vài chục giây nạp giọng; các lần sau trong vài phút thì tức thì. Điều khiển từ xa
  nghe thử được khi thiết bị có quyền điều khiển sản xuất.
- **Mẫu thiết lập cho sách mới**: làm nhiều kiểu truyện (light novel, tiên hiệp...) thì lưu bộ lựa chọn - giọng kể, chất lượng,
  model đọc hiểu, có bắt đầu ngay không - thành một mẫu có tên ("Lưu thành mẫu…" ở trình tạo sách), lần sau chọn lại một cú
  bấm. Chọn mẫu chỉ đổi các lựa chọn ấy, không đụng tới truyện hay tên sách; đổi tay sau khi chọn thì tên mẫu hiện "(đã sửa)".
  Đổi tên hay xoá mẫu (có "Hoàn tác") ở Cài đặt > Studio. Việc bỏ dòng ghi công vẫn do bạn đồng ý riêng từng cuốn, không nằm
  trong mẫu. Điều khiển từ xa chỉ chọn được mẫu có sẵn.

## [0.4.18] - 2026-10-02

### Studio

- **Chia thành nhiều phần**: truyện nhiều tập (mỗi tập một thư mục hay một file EPUB, hay chương có dòng "Tập 2", "Volume 2"...)
  được máy đề xuất chia; bấm đồng ý thì tạo một lượt cả bộ, sửa chỗ cắt theo số chương. Phần 1 như sách thường, các phần sau
  nối tiếp, tự xếp hàng và mang giọng nhân vật, cách đọc tên từ phần trước khi tới lượt chạy.
- **Xuất cả bộ**: truyện chia nhiều phần ("Làm tiếp cuốn này") có thêm lựa chọn "Cả bộ (N phần)" trong hộp Xuất - thư
  mục MP3 mỗi phần một thư mục con, hay mỗi phần một file `.abook` trong thư mục của bộ; phần chưa có chương xong được
  bỏ qua và kể tên.

### Điện thoại và thiết bị

- **Kết nối giữa các máy được mã hoá**: điện thoại, máy tính và trình duyệt trong cùng Wi-Fi nói chuyện qua kênh mã hoá thay
  vì chữ rõ, nên người lạ cùng mạng không đọc trộm được mã thiết bị rồi dùng lại. Lúc ghép, mỗi máy ghi nhớ "vân tay" của
  máy kia; sau đó chỉ nói chuyện với đúng máy đó - máy kia cài lại ABook hay có ai giả mạo thì app báo rõ và bảo ghép lại,
  không âm thầm nối vào. Cài đặt hiện vân tay của máy này để đối chiếu. Máy đã ghép từ bản trước phải ghép lại một lần.
  Trình duyệt mở Studio từ xa sẽ báo trang "không an toàn" vì chứng chỉ do chính máy tính cấp - chọn tiếp tục.
- **Nhạc nền trong Studio từ xa**: điện thoại và trình duyệt điều khiển máy tính giờ mở được tab Nhạc nền - nghe thử,
  chỉnh, "Đổi bài" cho từng đoạn - và trình phát ở xa phát cả nhạc nền như trên máy tính. Trước đây các yêu cầu này bị
  chặn nên tab trống.

## [0.4.17] - 2026-10-02

### Studio

- Tab Nhân vật: nút "…" ở mỗi người có **Đổi tên** (chỉ đổi tên trên màn hình, kịch bản và file sách; không thu lại câu
  nào, có hiệu lực ngay, mang sang phần sau; "Về tên gốc" để bỏ) và **Đổi giới tính** (một thay đổi chờ "Áp dụng thay
  đổi"; hộp nói trước số câu đã thu sẽ phải thu lại nếu giọng đang đọc không hợp giới mới).

### Nhạc nền

- Độ to nhạc so với giọng tính đúng như lúc phát ra hai loa: giọng đọc một kênh được tính to hơn 3 dB, nhạc đo hai kênh
  thay vì trộn xuống một kênh (trước lệch 0,5-3 dB tuỳ bài), và bài đã có trên máy dùng số đo thật thay cho số ước lượng
  của danh mục. Nhạc ở mức "Vừa" vì thế to hơn trước tới khoảng 2,5 dB, đúng khoảng cách 20 LU đã chọn.
- Bài nhạc tải từ nguồn gốc như trước; nguồn gốc hỏng (mất mạng tới nguồn, bài bị gỡ) thì tải bản dự phòng trên
  archive.org mà danh mục ghi kèm, chỉ nhận bản dự phòng khớp đúng bản gốc.

### Phát triển

- Gói Python và mọi tên bên trong đã đổi theo tên app: `ebook_reader` thành `abook` (`python -m abook.cli`, lệnh `abook-headless`),
  biến môi trường `EBOOK_READER_*` thành `ABOOK_*`, và các tên lưu trữ nội bộ cũng theo. Mã chất lượng bị khoá đổi hash theo.

## [0.4.16] - 2026-10-02

### Studio

- Bước chọn chương soát **số chương**: chương trùng (hai file cùng "Chương 11"), chương thiếu (14 rồi 18), thứ tự lùi, và
  phần nối tiếp không bắt đầu ngay sau chương cuối của phần trước - máy chỉ nhắc, không bỏ file nào.
- Cài đặt > Studio: chọn **giọng kể và chất lượng mặc định cho sách mới** - trình tạo sách điền sẵn ("Làm tiếp cuốn này" vẫn
  theo phần trước).
- **Cần nghe lại** có nút **Nghe liền N câu**: phát lần lượt mọi câu nghe được; đang nghe thì phím **O** = Ổn, **R** = Cần
  thu lại, rồi sang câu kế ngay.
- **Gói cả dự án thành một file `.abookproj`** (Xuất > Cả dự án): sổ dự án, audio đã thu, nguồn chương, bìa - để sao lưu
  hay chuyển sang máy khác. Bấm đúp file (hay Mở file sách) là có lại dự án ấy trong Studio, luôn thành một dự án MỚI,
  không đè dự án đang có. Nguồn chương đã bị dời hay xoá thì vẫn gói được, app báo rõ thiếu file nào. Dự án đang chạy
  thì gói sau khi nó chạy xong hoặc đã dừng.
- Sách đã tạo mà **chưa bắt đầu** có nút **Sửa thiết lập**: trình tạo sách mở lại với mọi lựa chọn cũ (chương, tên, giọng kể,
  chất lượng, người xưng "tôi", model đọc hiểu) để đổi; tạo xong thì bản cũ vào Thùng rác, bìa đã chọn đi theo.

### Nhạc nền

- Mỗi cuốn có **rãnh nhạc nền**, mặc định bật, máy tự chọn bài theo không khí từng đoạn (danh mục nhạc CC0 / CC BY đã phân
  tích sẵn, cập nhật qua mạng). Tab **Nhạc nền** của dự án: bật / tắt, thế giới của truyện, mức nhạc dưới giọng đọc, im
  lặng một đoạn, không dùng một bài nữa, chọn lại nhạc - mọi chỉnh là tuỳ chọn và được giữ khi máy chọn lại.
- Trình nghe trên máy tính phát nhạc nền dưới giọng đọc: đổi bài mờ dần khi sang đoạn mới, dừng và tua theo giọng.
- Đoạn nhạc dài tối đa khoảng **3 phút**: nhạc đổi theo không khí trong chương thay vì một bài cho cả chương (đo trên 13
  chương có đáp án cảnh, docs/MUSIC_RESEARCH.md).
- **File sách `.abook` mang theo nhạc nền** người sản xuất đã gắn (cả file nhạc và ghi công): mở ở máy khác vẫn nghe đúng
  nhạc ấy. Sách có nhạc dùng định dạng mới - app bản cũ sẽ nhắc cập nhật; sách không nhạc vẫn mở được ở app cũ.
- **Điện thoại cũng phát nhạc nền** (sách tải từ máy tính hay file `.abook`), mờ dần khi đổi bài, dừng và tua theo giọng.
- Màn đang nghe có dòng **Nhạc nền: tên bài · tác giả**, chạm để xem ghi công đầy đủ (giấy phép, trang của bài).
- **Đổi bài** cho một đoạn: danh sách bài hợp không khí khác, **Nghe thử** khoảng 20 giây trước khi chọn.
- Sửa một đoạn (ghim, im lặng, bỏ bài, bật / tắt, mức nhạc) **không làm đổi nhạc các đoạn khác**; chỉ "Chọn lại nhạc" hay đổi
  thế giới của truyện mới chọn lại cả cuốn. Bỏ một bài có **Hoàn tác** và danh sách **Bài đã bỏ** để dùng lại.
- **Nhạc luôn nằm dưới giọng đọc một khoảng như nhau**, bài to hay nhỏ máy tự bù (trước đây khoảng cách lệch 10-27 LU tuỳ
  bài, 1/5 số bài sát giọng quá). Mức nhạc nay chọn theo "nhỏ hơn giọng bao nhiêu", mặc định 20 LU.
- Danh mục nhạc thêm bài từ Jamendo và Freesound (CC0 / CC BY), mỗi bài ghi công và dẫn về trang gốc.

## [0.4.15] - 2026-10-01

### Studio

- **Cả truyện trong một file TXT**: trình tạo sách nhận ra các dòng "Chương N" (cả "Hồi", "Chapter", "第N章") và đề nghị
  **Tách thành N chương** - không bấm thì giữ nguyên như file. Tách là ghi các chương ra thư mục mới trong thư viện, file
  gốc không đổi; chữ trước tiêu đề đầu tiên thành chương "Mở đầu". Làm được cả từ Studio trên điện thoại.
- **Áp dụng N thay đổi** mở hộp xem trước: từng thay đổi nói bằng lời (cách đọc tên, ai nói câu này, giọng mới…), bao
  nhiêu câu đã thu phải thu lại, ở những chương nào, và hết khoảng bao lâu theo tốc độ thật của chính cuốn ấy. Nút ✕
  cạnh mỗi mục bỏ riêng thay đổi ấy (lựa chọn trước đó, nếu có, trở lại) - không phải đi tìm lại đúng thẻ ở tab khác.
- Danh sách dự án: cuốn "Hoàn tất" mà còn việc ghi rõ ngay trên dòng ("15 thay đổi chờ áp · 40 chương mất audio"); cuốn
  đang chờ ghi "Xếp hàng · thứ N". Chương "Mất file audio" tô màu cảnh báo thay vì xanh như chương xong.
- Tạo sách khi máy đang bận cuốn khác: thông báo nói rõ cuốn mới đã vào hàng chờ.
- **Kịch bản** sửa nhanh hơn: thanh chọn chương và chú giải người nói (số phím tắt) dính ở đầu khi cuộn; **Shift + ↑ ↓**
  (hay Shift + bấm) chọn nhiều câu rồi một phím số gán cả nhóm; người gán qua ô tìm được thêm vào chú giải với số kế
  tiếp; chọn người trong danh sách xong tự sang câu kế; **Ctrl+Z** hoàn tác lần gán gần nhất; **P** nghe câu đang chọn.
- Tab Nhân vật: **Gộp vào người khác** khi máy tách một người thành hai tên ("Heit" và "Heidi") - mọi câu của người này
  đọc bằng giọng người kia, và các phần sau của truyện cũng hiểu hai tên là một. Như mọi sửa khác: chờ "Áp dụng", bỏ
  được trong hộp ấy (bỏ là bỏ cả bí danh).
- Một lần bấm cho nhiều câu (cả nhóm vai phụ, Shift-chọn ở Kịch bản, gộp nhân vật, thu lại cả chương) tính là **một**
  thay đổi trên nút "Áp dụng", không phải mỗi câu một.
- **Làm tiếp cuốn này**: tab Nhân vật của phần mới hiện dàn mang từ phần trước (giọng giữ nguyên) thay cho "Chưa có dàn"; bấm ở một phần cũ khi cuốn đã có phần sau thì trình tạo nói rõ phần mới nối sau phần MỚI
  NHẤT (không lặng lẽ nhảy "Phần 1" → "Phần 3"); phần mới đọc bằng đúng model đọc hiểu của phần trước (bước Xác nhận
  ghi "như phần trước", báo nếu máy không còn model ấy); khung "chưa có chương mới" tự tắt khi đã có file.
- Trang dự án có nút **Xuất…**: chọn thư mục MP3 hay file .abook ngay trong Studio, và hộp nói trước bản xuất có gì -
  bao nhiêu chương chưa có audio, sách đang chạy, còn thay đổi chưa áp (kèm nút "Áp dụng trước").
- Mỗi chương có menu **…**: nghe chương, mở **Kịch bản chương này**, và **Thu lại cả chương** (mọi câu đã thu, hạt giống
  mới - khi cả chương nghe không ổn). Cả chương tính là một thay đổi trong hộp "Áp dụng", bỏ được bằng một nút.
- Trình tạo sách: bấm "Nghe thử" một giọng kể không còn đổi luôn giọng đang chọn; chế độ "Nhanh" vẫn có ước thời gian
  (trần trên); cảnh báo giai đoạn phân tích nhắc **Tạm dừng** là cách an toàn; tắt "Bắt đầu tạo ngay" thì lời mô tả nói
  đúng điều sẽ xảy ra. Chữ dễ hiểu hơn ở vài chỗ ("4 tỉ tham số", nguồn bìa nào chưa trả lời, "máy nghe khớp 15%").
- **Việc cần duyệt** có phím tắt: **J / K** chọn thẻ, **1–9** bấm lựa chọn thứ N của thẻ ấy - duyệt cả trăm thẻ không cần
  chuột; quyết xong thì thẻ kế đứng vào đúng chỗ.
- Lọc theo một loại thẻ thì có nút **Giữ như máy đang làm - cả N thẻ** (hỏi lại trước, hoàn tác được): soát vài thẻ thấy
  máy đúng thì khỏi bấm "giữ" từng thẻ một.
- **Cần nghe lại**: câu hỏng sau mọi lần thử (tượng thanh "Tách tách tách", "Coong…", chữ lạ) có nút **Sửa chữ đem đọc**
  ngay trên thẻ - viết lại cách đọc thành tiếng, lưu cho một câu hay cả các câu cùng chữ; chữ của sách giữ nguyên. Câu đã
  ghi chữ mới rời mục "Chưa xem" và hiện "Sẽ đọc là …" cho tới khi áp.
- Phân vai: tên có chức danh tiếng Anh mà model đọc hiểu viết thêm ("Professor Glast", "Lady Marla", "Sir …") gộp về
  đúng người ("Glast") - không còn thành nhân vật thứ hai với giọng khác.

### Nghe

- Điện thoại: thông báo "Đang phát trên <TV>" có nút **Tạm dừng / Phát tiếp / Dừng** - điều khiển loa, TV ngay từ thanh
  thông báo hay màn khoá, không phải mở app. "Dừng" lưu đúng chỗ đang nghe.

## [0.4.14] - 2026-10-01

### Nghe

- Điện thoại **tự phát lên loa / TV** trong nhà, không cần máy tính: sách đã có trên điện thoại (tải về, mở file .abook)
  phát thẳng từ điện thoại; sách nghe thẳng từ máy tính vẫn đi qua máy tính. Mỗi loa / TV một mục trong "Phát trên…",
  điện thoại tự chọn đường. Đang phát lên loa thì điện thoại giữ một thông báo "Đang phát trên <TV>" để không ngủ quên
  giữa chương khi tắt màn hình.

## [0.4.13] - 2026-10-01

### Nghe

- Máy tính: **phát lên loa / TV trong mạng nhà** (DLNA - TV Samsung, LG, Sony, ampli, loa mạng, máy Windows bật điều khiển
  Windows Media Player từ xa). Nút "Phát trên…" ở thanh phát liệt kê cả loa / TV bên cạnh điện thoại; thiết bị tự tải
  chương từ máy tính, máy tính lưu chỗ nghe và tự sang chương sau, thanh "Đang phát trên <TV>" có dừng / tua / "Nghe trên
  máy này". Loa / TV phát ở tốc độ 1x.
- Điện thoại: nút "Phát trên…" ở màn đang nghe liệt kê cả loa / TV mà máy tính (đang mở ABook) thấy trong nhà - phát sách
  của máy tính lên đó, dừng / tua / "Nghe ở đây" từ thanh "Đang phát trên <TV>" của điện thoại. Máy tính phục vụ audio.
- Bấm "Phát trên <máy khác>" rồi đóng hay tải lại app không còn đưa chỗ nghe về chỗ lúc chuyển đi.

## [0.4.12] - 2026-10-01

### Studio (sản xuất sách nói)

- Trình tạo sách, bước Chất lượng: chọn **model đọc hiểu truyện** riêng cho cuốn này (các model đang có trong Ollama của
  Studio) - thử một model mới trên sách thật mà không đổi model mặc định của app. Trang dự án ghi model đã dùng.
- **Tạo sách từ file EPUB**: ở bước chọn chương, chọn (hay gửi từ điện thoại) một file `.epub` - mỗi chương trong EPUB
  thành một chương, tên chương theo mục lục, tên sách theo metadata. Chương tách ra nằm trong thư viện ("Nguồn EPUB"),
  không ghi cạnh file của bạn; EPUB hỏng thì trình tạo sách nói lý do.
- **Cách đọc chung cho mọi sách**: sửa cách đọc một tên rồi tích "Dùng cho mọi sách" (hay thêm trong Cài đặt → Studio →
  Cách đọc chung) - sách mới có tên ấy tự dùng cách đọc này ngay lúc tạo; sách có sẵn hiện dòng "Dùng N cách đọc chung" ở
  tab Nhân vật → Cách đọc tên. Đi đúng đường của một lần sửa tay (cùng phép kiểm, máy áp ở ranh giới chương).
- Thẻ "Hai người chung một tên?" không còn hỏi khi một nhân vật chỉ nói thêm "chúng ta" bên cạnh "tôi… cậu" (một người,
  không phải hai) - đo trên 8 chương một cuốn LN: bớt một thẻ hỏi nhầm, các ca nhập người thật vẫn bắt đủ.
- Trang dự án ghi model đã phân tích cuốn ấy ("Phân tích bằng qwen3:8b") - đổi model mặc định thì biết cuốn nào làm bằng model cũ.

## [0.4.11] - 2026-09-30

### Studio (sản xuất sách nói)

- Tab Kịch bản, chương kể ngôi thứ nhất: dòng gợi ý và nút "Soát câu của …" làm nổi riêng câu máy gán cho người kể "tôi" -
  chỗ máy nhầm nhiều nhất (đo trên bộ truyện thử: khoảng 1/3 câu gán cho người kể là của người khác). Người kể theo từng
  chương nếu truyện đổi người kể.
- Từ Việc cần duyệt sang Kịch bản ("Đọc cả N câu…", "Mở trong Kịch bản") rồi bấm Back hay nút "← Về Việc cần duyệt" là trở
  lại đúng thẻ vừa rời, giữ nguyên bộ lọc.
- Hộp "Đổi giọng" hiện giọng đang chờ áp dụng và có "Giữ giọng này" để bỏ lựa chọn bất cứ lúc nào trước khi máy áp - không
  chỉ trong 8 giây của nút Hoàn tác.
- Sách đang tạm dừng: danh sách Dự án ghi "tạm dừng", Thư viện ghi "Đang tạm dừng", thông báo sau mỗi quyết định nói máy áp
  dụng khi sách làm tiếp; hộp "Dừng" nói Dừng hẳn khác Tạm dừng ở chỗ nào (nhả bộ nhớ card đồ hoạ).
- Các phần của một cuốn đứng chung một khung cả khi một phần đang chạy; phần đã đổi tên vẫn mang nhãn "Phần N" trên bìa.
- Bảng chương giữ cột Chương khi cửa sổ hẹp (dưới 1024 px chỉ còn số, tên và trạng thái).
- Sửa nhỏ: hộp Đổi tên đặt con trỏ vào ô tên; tên trong thông báo đổi giọng viết như tiêu đề (không in hoa); tiêu đề thẻ
  dùng nháy cong; câu Hoàn tác của thẻ "Nam hay nữ" nói cụ thể; ô sửa cách đọc tên viết hoa như dòng bên cạnh; màn hẹp: bảng
  chọn người nói / cách đọc trích lại câu vừa chạm, thông báo nằm đầu màn không đè trình phát.

### Điện thoại

- Sách đã tải về điện thoại vẫn gom các phần của "Làm tiếp cuốn này" theo chuỗi thật khi không nối máy tính.
- App điện thoại tự biết có bản mới trên GitHub (hỏi tối đa một lần mỗi ngày): nhắc một lần mỗi bản mới lúc mở app, nút
  "Tải" mở file APK bằng trình duyệt để cài đè - sách và chỗ đang nghe giữ nguyên. Cài đặt có mục "Cập nhật" khi có bản
  mới, và cuối trang ghi bản đang cài.

## [0.4.10] - 2026-09-30

### Studio (sản xuất sách nói)

- Nút "Tạm dừng" / "Tiếp tục" khi sách đang chạy: sách đứng yên sau phần đang làm dở và làm tiếp đúng chỗ ấy, không đổi
  gì - an toàn cả giữa lúc phân tích truyện, nơi "Dừng" rồi chạy tiếp có thể ra một cuốn khác. Hộp thoại "Dừng giữa lúc
  phân tích truyện?" mời tạm dừng thay vì dừng. Tạm dừng vẫn giữ bộ nhớ card đồ hoạ. Lượt chạy bắt đầu bằng bản app cũ
  hơn thì không có nút tạm dừng.
- Máy tính xách tay rút sạc hơn một phút thì Studio tự tạm dừng (chạy pin làm sách rất chậm mà hao pin) và tự làm tiếp
  khi cắm sạc lại; trang sách nói "Tạm dừng · máy đang chạy pin". Bấm "Tiếp tục" để làm tiếp ngay trên pin, hay tắt hẳn ở
  Cài đặt → Studio → "Tạm dừng khi rút sạc". Máy khởi động lại thì sách đã bấm tạm dừng vẫn đứng yên.
- Sách đang làm dở chạy tiếp bằng đúng bản mã đã bắt đầu nó khi app lên bản đổi file khoá chất lượng (trước đây bản mã
  ghim bị bỏ qua); các cuốn khác luôn chạy mã mới nhất của app.
- Danh sách Dự án và Thư viện gom các phần của "Làm tiếp cuốn này" theo chuỗi thật: đổi tên một phần không làm mất nhóm,
  dự án khác tình cờ tên "X · Phần 2" không bị gom vào X.
- Bảng chương ở trang dự án không còn ngắt "2 ngày trước" thành hai dòng.
- Mục "Cách đọc tên", bảng "Tên trong câu" và thẻ "Đọc … là …?" trong Việc cần duyệt hiện cách đọc với chữ đầu mỗi từ viết
  hoa ("Rên-ta-rô" thay cho "rên-ta-rô"); cách đọc đã lưu và ô sửa giữ nguyên.

### Điện thoại

- Studio từ xa trên điện thoại cũng tạm dừng / tiếp tục được sách đang chạy.
- Điện thoại đã bật thông báo Studio báo "Máy tính đang chạy pin" khi máy tính tuột sạc - cả khi máy không làm sách nào
  (điện thoại hỏi mỗi 15 phút và khi mở app).

## [0.4.9] - 2026-09-29

### Nghe sách - máy tính và điện thoại

- Cài đặt → Điện thoại và thiết bị nói cách nghe khi ra khỏi nhà: sách đã tải về điện thoại nghe ở đâu cũng được; muốn
  nghe thẳng từ máy tính hay điều khiển từ xa thì cài Tailscale (hoặc ZeroTier, NetBird) trên cả hai máy, cùng một tài
  khoản, rồi mở Thư viện trên điện thoại một lần ở nhà. Trên điện thoại, màn Tải sách nói điều ấy khi không nối được máy
  tính.

### Studio (sản xuất sách nói)

- "Việc cần duyệt" có thẻ mới "N câu của X ở chương này là của một người khác?": trong truyện kể ngôi thứ nhất, khi một
  nhân vật nói theo hai kiểu xưng hô không bao giờ đi chung câu ("cậu… ta" và "anh… bà") và một kiểu khác hẳn cách người
  ấy nói ở các chương khác - thường là máy đã gán lời một người không tên (bà thầy bói) cho nhân vật có tên (Lucia). Một
  thẻ cho cả nhóm câu: chọn "Vai phụ không tên", một người khác, hay "Người khác…" để đặt tên và có giọng riêng.
- Thẻ nhiều câu (thẻ trên, "Một người hai tên", lời trong 『』) có nút "Đọc cả N câu trong Kịch bản": mở đúng chương tại câu
  đầu của nhóm để đọc đủ ngữ cảnh - không bật ô chọn người nói che chữ như "Tìm trong truyện…".

## [0.4.8] - 2026-09-29

### Nghe sách - máy tính và điện thoại

- Chế độ đọc: "Nghe từ đây" nghe tiếp từ câu đang dừng nếu câu ấy còn trên màn hình, không lùi về câu đầu màn hình.
- Chạm một câu rồi nghe từ câu ấy: thông báo trích câu ("Nghe từ “Cậu ấy nói rằng hôm nay…”") thay cho "Đã tới 0:41";
  nhảy tới dấu trang có ghi chú thì thông báo nói ghi chú ấy. "Quay lại" trên thông báo giữ nguyên.
- Điện thoại học lại các địa chỉ của máy tính mỗi lần mở thư viện: cài Tailscale (hay mạng riêng ảo khác) SAU khi đã ghép
  thì ra khỏi nhà điện thoại vẫn tự nối được. Trước đây địa chỉ chỉ được lưu lúc ghép.

### Studio (sản xuất sách nói)

- Thẻ đã quyết trong "Việc cần duyệt" nói kết quả thay vì lặp câu hỏi: "Giữ: “Arcanist” đọc là “A-rờ-ca-nít”", "Noah là
  nữ", "Câu này của Natasha", "“St. Kati” là Kati". Thẻ gộp tên từng ghi nhầm "“Hai người khác nhau” là Kati".
- "Đã hoàn tác" nói cụ thể điều gì trở lại ("“Lucien” lại đọc là “Lu-si-en”", "Câu này lại là của Ali", hay "Trở lại
  quyết định trước: …").
- Thông báo sau khi sửa (cách đọc tên, người nói, giọng, cách đọc một câu) chỉ nói điều đúng với sách này: sách đang chạy
  thì "máy áp ở ranh giới chương kế tiếp", sách đang dừng thì "thu lại khi sách chạy tiếp", sách đã xong thì "bấm “Áp dụng
  thay đổi”" - trước đây thông báo nào cũng nói cả hai vế.
- Đổi giọng một nhân vật trong hộp chọn giọng cũng có "Hoàn tác" trên thông báo. Dòng "Đã ghi … - chờ áp dụng" trên thẻ
  và trên từng câu ở tab Kịch bản cũng nói theo tình trạng sách như thông báo.
- Cách đọc tên bị từ chối vì sai chính tả tiếng Việt ("Hên-kơ") nói đúng âm tiết sai ("Tiếng Việt viết “cơ”, không viết
  “kơ”") và có nút "Dùng “Hên-cơ”" ngay dưới ô nhập - trước đây chỉ có một câu báo chung.
- Tab Kịch bản trên điện thoại: bảng cách đọc câu và ô chọn người nói mở thành tấm trượt từ đáy màn, rộng hết màn, thay
  cho bảng nổi bị ép sát mép; ô chọn người nói không tự bật bàn phím che danh sách.
- Tên nhân vật máy gõ nửa hoa nửa thường ("LOUise") hiện đúng dạng tên ("Louise"); tên viết kiểu "McDonald" giữ nguyên.

## [0.4.7] - 2026-09-29

### Nghe sách - máy tính và điện thoại

- Cài đặt → Điện thoại nói rõ địa chỉ nào để làm gì: địa chỉ trong nhà, và địa chỉ Tailscale để mở từ bất cứ đâu khi
  thiết bị kia cũng bật Tailscale cùng tài khoản (trước đây các địa chỉ chỉ nối nhau bằng "hoặc").
- Chế độ đọc: câu được cuộn tới không còn nằm khuất dưới thanh đầu; lời nhắc nói rõ chạm câu rồi bấm "Nghe từ câu này".

### Studio (sản xuất sách nói)

- Tab Kịch bản: chọn người nói cho một câu xong cũng có "Hoàn tác" trên thông báo, như trong Việc cần duyệt.
- Mục "Cách đọc tên": gõ tìm tên không còn bị ô "thêm cách đọc" giành con trỏ (gõ "Lan" + Enter từng ghi nhầm một cách
  đọc cho chữ "L"); tên chưa có chỉ hiện nút "Thêm cách đọc cho …" khi không tên nào khớp. Tìm không dấu hiểu cả "đ" và bỏ
  qua gạch nối ("dac lat" ra "Đác-lát"). "Mọi cách đọc tên…" trên thẻ điền sẵn tên của thẻ vào ô tìm.
- Quyết định "giữ như cũ" không còn bị ghi là "chờ áp dụng": thẻ ghi "Giữ “…” - không cần áp dụng" và không tính vào số
  thay đổi chờ áp.
- Tab Kịch bản: bảng cách đọc của câu có lối xuống "Sửa cách đọc N tên trong câu", nút lưu của câu đổi thành "Lưu cho câu
  này", Esc trong ô sửa tên chỉ đóng ô ấy.
- Trình tạo sách: thanh "Quay lại / Tiếp tục / Tạo" luôn nằm trong màn hình; gợi ý dòng ghi công nói rõ file truyện không
  bị sửa.
- Nút nhỏ dễ chạm hơn trên điện thoại; câu mẫu chưa có bản thu chỉ báo một lần; câu mẫu của sách đã chuyển thư mục vẫn
  nghe được.

## [0.4.6] - 2026-09-29

### Studio (sản xuất sách nói)

- Thẻ cách đọc tên trong "Việc cần duyệt" có nút "Mọi cách đọc tên…" mở thẳng mục "Cách đọc tên" ở tab Nhân vật.
- "Hoàn tác" trên thông báo sau mỗi quyết định trong Việc cần duyệt (người nói, nam hay nữ, cách đọc tên, giữ nguyên) và
  sau mỗi lần sửa ở mục "Cách đọc tên": bấm nhầm "Nữ" cạnh "Nam" thì thẻ trở lại như trước khi bấm, kể cả thẻ đã có quyết
  định cũ (quyết định cũ được trả về chỗ). Máy đã kịp đưa quyết định vào sách thì thông báo nói thật và chỉ chỗ đổi lại;
  riêng cách đọc tên thì máy xin lại cách đọc cũ.
- Trình tạo sách phát hiện dòng ghi công người dịch / biên tập ở đầu chương ("TL : NicK", "*Edit: Lắc", "Translator: …"),
  vốn bị đọc như một câu kể, và đề xuất bỏ chúng khỏi phần đọc. Chỉ áp dụng khi bấm "Bỏ khỏi phần đọc"; không bấm thì sách
  giữ nguyên như file truyện. Sách đã tạo trước đó không đổi gì.
- Cập nhật app không còn bắt kiểm lại âm thanh cả cuốn: trước đây số phiên bản của app nằm trong dấu vân tay chất lượng,
  nên sau mỗi lần cập nhật, lần "Áp dụng thay đổi" hay "Làm tiếp" đầu tiên trên một cuốn cũ nhận dạng giọng lại mọi câu
  và dựng lại mọi chương. Đổi thư viện giọng đọc hay nhận dạng vẫn kiểm lại như trước.

## [0.4.5] - 2026-09-29

### Nghe sách - máy tính và điện thoại

- Thẻ "Đang nghe dở" của sách đã nghe hết phần đã có ghi "Chờ chương mới" thay cho nút phát không phát gì.
- Tab Lịch sử: phiên nghe trong cùng một phút ghi một mốc giờ; nút ghi rõ "Nghe tiếp từ mm:ss".
- Chế độ đọc trên điện thoại có nút "Nghe từ đây" (trước chỉ có trên máy tính), lần đầu nhắc "Chạm vào một câu để nghe
  từ câu ấy"; câu đang chọn được gạch chân thay vì đóng khung từng dòng.

### Studio (sản xuất sách nói)

- Tab Nhân vật có mục "Cách đọc tên": mọi tên riêng máy đọc thế nào, bao nhiêu câu có tên ấy, máy đoán hay đã chọn,
  một câu mẫu để nghe. Sửa ngay trên dòng - kể cả tên máy chắc (Việc cần duyệt không hỏi) và cách đã chọn rồi muốn đổi;
  gõ một tên chưa có trong danh sách để thêm cách đọc cho nó.
- Tab Kịch bản: bảng sửa cách đọc một câu có thêm "Tên trong câu" - nghe sai tên ở câu nào sửa ngay ở câu ấy (cho cả
  cuốn). Bảng cao hơn màn nhỏ giờ cuộn được thay vì tràn ra ngoài màn.

## [0.4.4] - 2026-09-29

### Studio (sản xuất sách nói)

- Trang dự án của một cuốn làm nhiều đợt chỉ sang các phần kia: "Phần 1/2 · Phần 2 →", "Phần 2/2 · ← Phần 1".
- Chương chưa làm tới lấy tên theo dòng đầu file truyện, không theo tên file (nguồn đánh số file lệch một so với truyện
  từng làm ranh giới hai phần trông như lặp chương).
- Điện thoại: bốn bước của trình tạo sách nằm một hàng ngang gọn.
- Hộp "Việc cần duyệt" mở nhanh gấp ba (sách 43 chương: 2,1 -> 0,7 giây). Thẻ cách đọc tên bỏ con số "máy chắc 88%" (gần
  như tên nào máy đoán cũng mang đúng số ấy) và dòng "máy gán: …" không liên quan.
- "Làm tiếp cuốn này…" mờ kèm lý do ở dự án chưa phân tích câu nào (không có gì để mang theo).
- Trình tạo sách: chip "N chương đầu" giữ các chương đã bỏ bằng tay và ghi "còn N chương cho đợt sau"; bước xác nhận ghi
  rõ "Là phần 3 của …, nối sau phần 2 · Chương 768 → Chương 817"; khi thư mục chưa có chương mới thì nêu tên thư mục và file
  chương cuối; tải lại trang ở bước 4 không còn về bước 1.
- Hộp "Việc cần duyệt": thẻ đã quyết ở sách đã xong bảo bấm "Áp dụng thay đổi" (không còn "chờ … chạy tiếp"); thẻ nam/nữ
  ghi đúng giọng đang đọc và thông báo nói đúng cái giá của lựa chọn; thẻ gộp tên ghi "“X” là Y - cả cuốn và các phần sau".
- Sách đã xong còn thay đổi chờ áp: chỉ "Áp dụng thay đổi" là nút chính.
- Chương đã làm xong mà file audio bị mất (dời, xoá tay) được ghi "Mất file audio", và trang dự án chỉ đếm chương nghe
  được thật - trước đây vẫn báo "43/43 chương nghe được".

## [0.4.3] - 2026-09-29

### Studio (sản xuất sách nói)

- Danh sách dự án gom các phần của một cuốn ("Tên", "Tên · Phần 2"...) thành một nhóm theo thứ tự phần - truyện dài
  làm nhiều đợt không còn rải thành hàng chục dòng rời.
- Câu hỏi "“Tôi” là ai?" lúc tạo sách nhận ra truyện kể ngôi thứ nhất theo TỪNG CHƯƠNG: truyện chen chương ngoại truyện
  kể ngôi ba (Nageki, Hướng dẫn sinh tồn trong học viện) trước đây bị coi là ngôi ba nên câu hỏi chỉ hiện thành một dòng
  liên kết nhỏ - mà không biết "tôi" là ai thì lời của nhân vật chính dễ bị gán cho người đang nói chuyện với họ.
- Gợi ý tên cho câu hỏi ấy đưa người kể lên trước: tên người khác hay GỌI trong lời thoại mà lời kể hiếm nhắc (người kể
  xưng "tôi" nên lời kể không có tên họ). Yamiyo no Hotaru: "Tomobe" lên đầu, trước đây không có trong gợi ý.
- Hộp "Việc cần duyệt" hỏi thêm "Ai nói câu này?" theo XƯNG HÔ ở truyện kể ngôi thứ nhất: câu dính người kể "tôi" mà cách
  xưng hô ("ta… ngươi", "tớ… cậu") giống một người khác trong chương hơn hẳn. Đo trên 12 chương light novel có đáp án:
  85-96% câu bị hỏi là máy gán sai thật. Truyện kể ngôi ba không bị hỏi (ở đó ai cũng "ta/ngươi").
- Thẻ "vai phụ không tên" không còn tô cam một nhân vật chính như lựa chọn nên chọn (một cú bấm vội từng làm lời của
  "trộm" đọc bằng giọng nhân vật chính); nút giữ ghi "Đúng là vai phụ". Quyết định giữ nguyên ("Giữ…", "Đúng rồi") không
  còn làm tăng số trên nút "Áp dụng N thay đổi".
- Làm tiếp cuốn này: giọng kể của phần trước đứng đầu bước chọn giọng, chọn giọng khác thì được nhắc kèm nút "Dùng lại";
  "Bỏ nối tiếp…" (phân vai lại từ đầu) có nút Hoàn tác. Điện thoại: chip "Đợt này làm" xuống dòng thay vì làm cả trang
  lắc ngang, đổi bước thì về đầu trang, nút "Bỏ chương" luôn hiện.

### Nghe sách - máy tính và điện thoại

- Các phần của một cuốn làm nhiều đợt ("Tên · Phần 2"...) nghe liền như một cuốn: hết phần này tự nghe tiếp phần sau.
  Tập khác của một bộ ("Tập 17") vẫn chỉ hiện nút mời nghe tiếp.
  Đã thử trên Android lúc tắt màn hình: phần sau tự phát.
- Nút trong thông báo ("Hoàn tác", "Ở lại đây") nhìn thấy được ở giao diện tối.
- Nghe thử giọng nhân vật chỉ dừng sách khi câu mẫu phát được thật; chưa có câu mẫu thì báo, sách vẫn phát tiếp.
- Điện thoại: bốn tab của trang sách vừa màn hình, hàng tab còn tab bị che thì mờ ở mép; nút chính một hàng riêng nên
  "Từ đầu" không nhảy chỗ khi bấm phát/dừng. "Từ đầu" khi đang nghe là một cú nhảy như mọi cú nhảy khác - nút ↺ quay
  lại được chỗ cũ.
- Thanh phát ở máy tính không cắt tên chương khi còn chỗ; sách chưa thu xong ghi "Phần đã có 99%" thay vì "Cả cuốn
  99%"; màn cảm ứng không gợi ý phím tắt; Đọc theo mở ra nhảy thẳng tới câu đang đọc thay vì cuộn dài từ đầu chương.
- App không xưng hô với người dùng nữa (bỏ "bạn" ở 15 chỗ).
- Tab Nhân vật của trang sách không lộ nội dung: người chỉ xuất hiện sau chỗ đang nghe được ẩn tới khi bấm "Hiện N
  người…"; dòng việc của Studio ("Chờ áp dụng") không hiện ở phía nghe.
- Tìm sách theo cả tên giọng kể, có nút xoá ô tìm; nút "Nghe tiếp" ở trang sách ghi rõ chương và phút.
- Màn cảm ứng: nút biểu tượng nhỏ có vùng chạm cao 44 px.

## [0.4.2] - 2026-09-29

### Studio (sản xuất sách nói)

- Trình tạo sách có nút chọn nhanh **"Đợt này làm 20 / 50 / 100 chương đầu"** khi truyện có nhiều chương - làm truyện dài
  từng đợt không phải bỏ từng chương một.
- Thẻ "Lời trong 『』 là của một người?" có phạm vi **"Cả cuốn"**: một lần chọn (vd lời 『』 luôn là của linh thể, hay
  luôn là lời người kể) áp cho mọi chương của sách và các phần sau của cuốn - không phải chọn lại từng chương. Nhiều
  cuốn dùng 『』 theo quy ước riêng mà máy không tự đoán được.
- "Làm tiếp cuốn này" bấm ở phần cũ (khi đã có phần sau) giờ nối tiếp từ phần mới nhất, không làm lại các chương phần
  sau đã làm.

## [0.4.1] - 2026-09-29

### Studio (sản xuất sách nói)

- **Làm tiếp cuốn này**: truyện dài làm được nhiều đợt mà không đổi giọng giữa chừng. Ở trang dự án, nút "Làm tiếp cuốn
  này" (hiện khi thư mục truyện có chương mới sau chương cuối; luôn có trong menu "…") mở trình tạo sách đã điền sẵn các
  chương kế tiếp, tên "· Phần 2", giọng kể, chất lượng và người xưng "tôi" của phần trước. Phần mới mang theo giọng của
  từng nhân vật đã gặp, cách đọc tên (kể cả cách đọc đã chọn trong "Việc cần duyệt"), ghim giới tính/tuổi và danh sách
  nhân vật đã biết cho bước phân tích; trình tạo nói trước sẽ mang theo bao nhiêu. Làm được cả từ Studio từ xa
  (điện thoại, trình duyệt đã ghép): chương mới do máy tính tự tìm trong thư mục truyện. Dòng lệnh: `create --seed-from`.
- Gộp hai tên ở thẻ "Một người hai tên" (ví dụ một danh hiệu luôn đi kèm một nhân vật) giờ được nhớ theo TÊN: các phần
  sau của cuốn tự hiểu danh hiệu ấy là người ấy, câu của danh hiệu không có giọng thứ hai và thẻ không hỏi lại.
- Thư viện nghe xếp các phần của một cuốn cạnh nhau như một bộ ("Tên · 3 phần"), và nghe hết phần này thì mời nghe tiếp
  phần sau - trên máy tính, điện thoại và trình duyệt.

### Điện thoại (Android)

- **Nghe trên màn hình xe bằng Android Auto.** Thư viện trên điện thoại (sách đã tải và sách nghe thẳng từ máy tính)
  hiện trong Android Auto: cuốn nghe gần nhất đứng đầu, bấm một cuốn là nghe tiếp đúng chỗ đang dở, mở cuốn để chọn
  chương. App cài từ file APK (không qua CH Play) thì trong Android Auto phải bật chế độ nhà phát triển rồi bật "Nguồn
  không xác định" thì ABook mới hiện.

## [0.4.0] - 2026-09-29

### Điểm chính

- **Làm sách nói từ truyện chữ ngay trên máy tính (Studio)**: model phân tích tự huấn luyện (`abook-analyzer`) nhận ai
  nói câu nào và nói với cảm xúc gì; mỗi nhân vật một giọng riêng trong 25 giọng tiếng Việt; tự nghe lại để bắt câu đọc
  lỗi. Studio tải về một lần khi cần.
- **Sửa được khi máy không chắc**: hộp "Việc cần duyệt" và tab Kịch bản - cách đọc tên, ai nói câu này, giọng, cách đọc từng
  câu. Chỉ thu lại những câu bị đổi, kể cả khi sách đã xong.
- **Nghe trên máy tính, điện thoại Android và trình duyệt** (iPhone, iPad): văn bản đọc theo, chế độ đọc bằng mắt, hẹn giờ
  ngủ, dấu trang, hồ sơ nghe.
- **Máy tính và điện thoại liên thông**: điện thoại nghe thẳng thư viện máy tính qua Wi-Fi hoặc Bluetooth, đồng bộ chỗ
  nghe, chuyển máy đang nghe, điều khiển trình phát từ xa, Studio từ xa.
- **File sách `.abook`**: mỗi cuốn một file, mở được trên máy tính và điện thoại.
- **Dữ liệu ở lại trên máy của bạn**: sách, audio và chỗ nghe không gửi lên máy chủ nào - chỉ đi giữa các máy bạn đã
  ghép; link sách không còn chứa đường dẫn thư mục.
- App Windows tự báo bản mới và tự cập nhật bằng gói có chữ ký.

- **Riêng tư: mã sách không còn chứa đường dẫn thư mục.** Link một cuốn sách (`#/book/…`, cả khi nghe từ xa bằng trình
  duyệt trên iPhone, iPad) trước đây giải ra được đường dẫn thư mục, tức lộ tên tài khoản Windows và tên truyện qua link
  chia sẻ hay ảnh chụp màn hình. Giờ là một mã ngắn không giải ngược được. Link cũ vẫn mở đúng cuốn.
- Studio: **sửa một cuốn đã xong** giờ có đường áp dụng. Sửa người nói, giọng, cách đọc tên hay cách đọc một câu sau
  khi sách đã "Hoàn tất" thì trang dự án hiện nút **"Áp dụng N thay đổi"**. Bấm là chỉ thu lại những câu bị ảnh hưởng,
  không làm lại cả cuốn. Trước đây các thay đổi ấy chờ mãi một "lần chạy tới" không bao giờ đến. Tab Nhân vật ghi
  "Chờ áp dụng: giọng …" dưới người vừa đổi giọng.
- Studio: **"Cần thu lại" thu lại thật.** Ở tab "Cần nghe lại", câu bấm "Cần thu lại" (hay "Thu lại câu này" với câu
  hỏng) được thu lại thành một bản MỚI khi sách chạy tiếp - sách đã xong thì bấm "Áp dụng thay đổi". Trước đây phán quyết
  chỉ được ghi lại mà không gì thu lại. Đổi ý trước khi áp thì bỏ yêu cầu. Câu đọc sai chữ hay sai tên thì sửa ở tab Kịch
  bản (nút ngay dưới câu).
- Studio: **đổi tên và xoá dự án** (nút "…" cạnh "Mở thư mục sách"). Đổi tên chỉ đổi tên hiện trong thư viện, trên
  điện thoại và trong file xuất. Xoá chuyển cả thư mục dự án vào **Thùng rác** của Windows, nên khôi phục được; file
  truyện gốc không bị đụng. Sách đang chạy phải dừng trước. Chỉ làm được trên chính máy tính, không từ Studio từ xa.
- Sách **mở từ file .abook** giờ bỏ được khỏi thư viện (menu "…" của trang sách → "Xoá khỏi thư viện…"): bản đã nhập
  vào Thùng rác, file .abook gốc giữ nguyên - mở lại là nhập lại.
- Điện thoại: **sách đã tải xoá được khỏi điện thoại** để lấy lại chỗ trống (menu "…" của trang sách → "Xoá khỏi điện
  thoại…"). Sách của máy tính hay thiết bị đã ghép tải lại được bất cứ lúc nào, chỗ nghe đồng bộ lại từ máy ấy.
- Studio: chọn truyện **đã có dự án** thì bước đầu báo "Truyện này đã có dự án" kèm nút mở dự án ấy. So nội dung file,
  nên truyện chép sang thư mục khác vẫn nhận ra. Vẫn tạo được dự án mới, ví dụ để thử một giọng kể khác.
- Hộp "Việc cần duyệt":
  - Việc đã quyết thu vào mục "Đã quyết, chờ áp dụng" và không còn tính vào số đếm; nút tô đúng lựa chọn đã bấm.
  - Thẻ "Ai nói câu này" có **"Tìm trong truyện…"**, mở đúng câu ấy ở tab Kịch bản với ô chọn người nói (tìm được mọi
    nhân vật).
  - Nhiều đoạn thoại liền nhau cùng gán một người giờ là **một thẻ**, không còn mỗi cặp một thẻ chồng lên nhau. Thẻ đổi
    các câu xen kẽ (hai người đối đáp) hoặc **cả chuỗi** (độc thoại của một người khác), câu nào sẽ đổi được đánh dấu.
  - Cách đọc bị từ chối báo lỗi ngay dưới ô nhập.
  - Vai phụ trùng tên ở nhiều chương ghi thêm tên chương.
  - Thanh lọc xuống hàng thay vì bị cắt chữ.
- Nghe trên **trình duyệt điện thoại** (iPhone, iPad nghe thư viện máy tính): thanh phát gọn như app Android thay cho
  thanh đầy đủ (ở 375px các nút chồng lên nhau), màn "Đang nghe" xếp dọc - trước đây tràn ngang và không mở được đọc theo,
  danh sách chương hay dấu trang. Cửa sổ máy tính hẹp (dưới ~1024px) cũng dùng thanh gọn; màn "Đang nghe" co cột trái
  để chừa chỗ cho đọc theo.
- Nghe: dòng "Đã nghe hết phần đã có" biến mất ngay khi tua, lùi hay nhảy về một chỗ trước đó (trước đây còn nguyên tới
  khi tải lại trang). Esc đóng màn "Đang nghe" ở bất kỳ đâu. Thông báo có nút "Hoàn tác", "Ghi chú", "Quay lại chỗ cũ"
  hiện đủ lâu để kịp bấm. **Âm lượng được nhớ** qua các lần mở app (trước đây lần nào cũng về 90%); tắt tiếng thì lần
  mở sau về mức nghe được gần nhất.
- Sửa nhỏ từ đợt soát trước phát hành:
  - Lịch đêm chọn giờ theo **24 giờ** ("22:00", không còn "10:00 Chiều").
  - Ghép thiết bị: địa chỉ nên gõ đứng đầu, không còn địa chỉ card ảo (WSL, Hyper-V…). Ô mã chỉ nhận số. Nút "Huỷ ghép"
    đổi thành "Huỷ mã này".
  - Bật điều khiển sản xuất từ xa phải xác nhận.
  - Công tắc đang tắt thấy rõ ở giao diện sáng.
  - Bảng chương và danh sách dự án không vỡ trên màn hẹp.
  - Câu Whisper "nghe ảo" không hiện ở hàng chờ nghe lại.
  - Câu chưa có bản thu chỉ còn nút "Thu lại câu này".
  - Sách chưa có chương nghe được không còn ghi "Đang làm" khi đang dừng. Không xuất được sách chưa có chương nào.

- Làm sách: Studio phân tích bằng **model riêng của ABook** (`abook-analyzer`, học từ đáp án soát tay của dự án) thay cho
  qwen3:8b - đoán đúng người nói nhiều hơn rõ ở light novel và truyện mạng (bộ đo 6 chương LN chưa học: 64% câu thoại đúng
  người, qwen3:8b 49%), mà nhẹ hơn. Thiếu model thì Studio tự tải từ Hugging Face. Sách đang làm dở giữ model đã bắt đầu nó.
- Làm sách: tên nhân vật mà model phân tích viết sai **ở mọi câu** (vd "GAST" cho Glast) được viết lại theo tên trong sách,
  nên danh sách nhân vật hiện đúng tên.
- Làm sách: lời kể nói về **lời nguyền** ("bị nguyền rủa", "lời nguyền rủa") không còn bị đọc bằng giọng tức giận - chỉ
  người đang nguyền rủa ("thầm nguyền rủa", "đáng nguyền rủa") mới là giận. Câu thoại mở bằng "(" ngay sau lời thoại của
  người khác được hiểu là một lượt nói mới, không gộp vào người vừa nói.
- Hộp **"Việc cần duyệt"** hỏi khi một **danh hiệu hay biệt danh** có giọng riêng mà sách luôn viết nó sát tên một người
  ("Thợ In Bảy Màu Krai", "Krai giữ chức danh Thợ In Bảy Màu"): một cú bấm đọc các câu ấy bằng giọng của
  chính người đó. Trước đây chỉ hỏi khi tên ngắn nằm trong tên dài ("Lucien" / "Lucien Evans").
- **Tự chọn đường Wi-Fi hay Bluetooth**: ghép điện thoại với máy tính một lần (qua Wi-Fi hay Bluetooth) là đủ - khi
  cùng Wi-Fi thì đi Wi-Fi, ra khỏi nhà thì tự đi Bluetooth (nếu hai máy đã ghép Bluetooth và máy tính bật Bluetooth),
  không phải ghép lại. Yêu cầu nào hỏng lúc nối qua Wi-Fi thì thử lại ngay qua Bluetooth.
- Làm sách: **chương đổi người kể**. Light novel hay có chương kể bằng "tôi" của một nhân vật khác ("Chương 11: Yuuko
  Hayase" trong một cuốn Kakeru kể). Ở bước "'Tôi' là ai?", Studio tự tìm những chương như thế (tên chương là tên
  một nhân vật chính và chương kể bằng "tôi") và đề nghị đúng người kể cho từng chương; giữ chọn thì chương ấy được
  phân tích với đúng người kể, lời của người kể đọc bằng đúng giọng của họ. Dòng lệnh: `--first-person-chapter 11=TÊN`.
- **Nghe sách của máy tính trong trình duyệt** của bất kỳ máy nào đã ghép - iPhone, iPad, TV, máy tính khác: mở
  `http://<máy tính>:47630`, nhập mã 6 số như ghép điện thoại. Không cần bật "Cho phép điều khiển sản xuất": thiết bị
  chỉ nghe thấy Thư viện, trình phát, dấu trang, đọc theo - không có Studio, không thấy thư mục trên máy tính. Bật
  quyền điều khiển sản xuất cho thiết bị ấy thì Studio hiện ra như trước.
- Bluetooth và điều khiển từ xa **đáng tin hơn**: tua hay đổi chương khi nghe thẳng qua Bluetooth không còn làm kết nối
  nghẽn dần; trả lời chậm (lệnh điều khiển chờ tới 25 giây) không còn bị cắt ngang; bật Bluetooth trên máy tính hay
  điện thoại sau khi đã mở app là tự kết nối được, không phải tắt mở lại. Lệnh "dừng", "phát"... gửi sang máy khác
  không còn rơi khi mạng chập chờn đúng lúc bấm (máy nhận làm mỗi lệnh đúng một lần). Hai điện thoại cùng đời máy đang
  nghe hai thứ khác nhau hiện hai thanh riêng.
- **Kết nối điện thoại với máy tính qua Bluetooth** khi không chung Wi-Fi: ghép hai máy trong Cài đặt Bluetooth của hệ
  điều hành, rồi trên điện thoại vào Tải sách → "Không chung Wi-Fi? Kết nối qua Bluetooth" → chọn máy tính → nhập mã 6 số
  như thường. Nghe thẳng, tải sách, đồng bộ chỗ nghe và điều khiển trình phát đều chạy qua Bluetooth (tải cả chương chậm
  hơn Wi-Fi, nghe thẳng thì đủ nhanh). Cài đặt trên máy tính cho biết Bluetooth đang bật hay tắt.
- **Điều khiển trình phát giữa mọi máy, hai chiều.** Máy tính đang phát sách thì điện thoại (và máy tính khác) đã ghép
  thấy thanh "Đang phát trên <máy tính>" ngay trên thanh phát: dừng/phát, lùi/tới 15 giây, và **"Nghe ở đây"** - máy tính
  tự dừng, điện thoại nghe tiếp đúng chương, đúng giây (nghe thẳng nếu chưa tải). Ngược lại, máy tính thấy và điều khiển
  điện thoại đang bật "Cho máy khác nghe thư viện này", và máy tính khác ở "Máy tính khác"; "Phát trên <máy kia>" chuyển
  cuốn đang nghe sang máy ấy nếu máy ấy có cuốn đó. Lệnh không làm được thì máy bấm được báo lý do. Máy tính phát được
  ngay khi nhận lệnh từ xa, không cần bấm vào cửa sổ trước.
- Studio: **sửa chữ đem đọc của một câu** - câu có lỗi chữ hay cách viết lạ thì mở bảng cách đọc của câu ấy trong tab
  Kịch bản, sửa ô "Chữ đem đọc" rồi lưu: câu được thu lại theo chữ đã sửa, còn sách và phần đọc theo giữ nguyên chữ gốc.
  Xoá ô (hoặc bấm "Trả về chữ của sách") là bỏ sửa.
- Studio: **tạo người nói mới** khi sửa "ai nói câu này" - gõ tên chưa có trong truyện ở ô tìm người nói (tab Kịch
  bản) hay bấm "Người khác…" trên thẻ của hộp "Việc cần duyệt", chọn Nam / Nữ / Không rõ. Trước đây chỉ chọn được người
  đã có giọng - linh thể chỉ nói trong ngoặc 『』 mà máy chưa từng gán câu nào thì không chọn được. Dây chuyền tạo người
  ấy ở ranh giới chương kế tiếp với một giọng riêng, khác giọng những người cùng chương, rồi thu lại các câu đã chọn.
- Làm sách: câu thoại có lời dẫn kiểu “Được,” Liz gật đầu. giờ **đọc bằng giọng nhân vật**. Trước đây câu ấy chỉ được
  nhận là thoại khi lời dẫn dùng vài động từ quen (nói, hỏi, đáp...); "gật đầu", "lầm bầm", "lên tiếng", "giải thích"...
  thì cả đoạn thành lời kể và câu thoại đọc bằng giọng người kể. Gặp nhiều ở truyện dịch từ tiếng Anh/Hàn: gần 1.800 câu
  trong kho thử (Young Master's POV, Nageki). Sách đang làm dở giữ cách tách cũ; sách tạo mới dùng cách mới.
- Máy tính: **app Windows cài bằng một file (~30 MB)**, không cần quyền quản trị, không cài Python hay gì khác vào máy.
  Bấm đúp file `.abook` là mở sách. App tự tìm bản mới mỗi lần mở: có bản mới thì thanh bên hiện "Có ABook x.y.z" -
  bấm "Cập nhật và mở lại" trong Cài đặt là xong (gói có chữ ký, sai chữ ký thì không cài). Gỡ app không xoá sách hay chỗ
  đang nghe.
- Máy tính: **Studio tải ngay trong app** (Studio > Dự án > "Cài Studio", khoảng 20 GB, cần card NVIDIA): từng bước có
  tiến độ, mất mạng hay tắt máy giữa chừng thì bấm lại là làm tiếp. Studio **mang theo mọi thứ nó cần** - Python, thư
  viện, Ollama và model, Git, thư viện C++ của Microsoft - trong một thư mục riêng, không dùng hay sửa gì đã cài trên máy
  (máy đã có Ollama vẫn giữ nguyên Ollama ấy). Gỡ app là gỡ luôn Studio; sách đã làm và chỗ đang nghe giữ lại, trừ khi
  tích ô xoá dữ liệu. Bản app mới cần phần Studio khác thì thẻ "Cập nhật Studio" hiện ra và chỉ tải lại đúng phần ấy.
  Cuốn đang làm dở tiếp tục bằng đúng bản mã đã bắt đầu nó, kể cả sau khi app tự cập nhật.
- Máy tính: **nghe sách trên máy tính khác** mà không phải chép sang. Cài đặt → "Máy tính khác": bấm "Tìm máy trong
  mạng" (hoặc gõ địa chỉ) rồi nhập mã 6 số đang hiện trên máy kia (đúng mã điện thoại dùng). Sách của máy ấy hiện trong
  Thư viện với nhãn "Trên <tên máy>";
  nghe, đọc theo, nhân vật, dấu trang, hồ sơ nghe đều như sách của máy này. Chương được tải lần đầu nghe tới rồi giữ
  lại, nên phần đã nghe vẫn nghe được khi máy kia tắt. Chỗ đang nghe và dấu trang đi hai chiều: nghe
  ở máy nào thì mở ở máy kia cũng tiếp đúng chỗ. Thôi ghép là xoá phần đã giữ.
- Điện thoại: **nghe thư viện của điện thoại khác** - màn Tải sách → "Thiết bị khác" → "Ghép thiết bị" (tự tìm trong
  mạng, hay gõ địa chỉ) và nhập mã 6 số đang hiện trên máy kia. Sách của máy ấy hiện trong Thư viện với nhãn "Trên <tên
  máy>": nghe thẳng, đọc theo, tải hẳn về; chỗ đang nghe và dấu trang đi hai chiều. Ghép được nhiều máy cùng lúc, cả
  máy tính thứ hai; máy tính chính vẫn như trước.
- Điện thoại: sửa lỗi app tự đóng lặp lại khi mở lại trong lúc trình phát còn giữ sách (đọc trạng thái trình phát sai
  luồng).
- Điện thoại: **cho máy khác nghe thư viện của điện thoại** - màn Tải sách → bật "Cho máy khác nghe thư viện này" →
  "Ghép máy mới" hiện mã 6 số và địa chỉ. Máy tính ghép như ghép một máy tính khác (Cài đặt → Máy tính khác; "Tìm máy
  trong mạng" hiện điện thoại với biểu tượng điện thoại) rồi nghe thẳng những cuốn chỉ có trên điện thoại. Điện thoại
  cần đang mở ABook; chỉ sách đã tải về điện thoại. Chỗ đang nghe, tốc độ và dấu trang đi hai chiều như giữa hai
  máy tính: nghe trên máy tính tới đâu, mở điện thoại là tiếp đúng chỗ ấy.
- Tab **"Kịch bản"**: cuối mỗi chương có nút **"Chương này đúng"** - một lần bấm ghi nhận người nói của mọi câu chưa
  ai quyết (trừ câu máy còn nghi). Mỗi câu xác nhận là một nhãn đúng để máy phân tích học.
- Tab **"Kịch bản"**: mỗi câu có nhãn **cách đọc** (cảm xúc và mức, vd "Sợ · mạnh"); bấm vào để đổi cảm xúc, mức,
  hay loại đoạn - lời kể, lời thoại, nội tâm (phím tắt `e` cho câu đang chọn). Lời kể đổi thành lời thoại thì chọn luôn
  người nói; lời thoại đổi thành lời kể thì câu về giọng người kể. Mức được giữ trong tầm giọng đọc được (thì thầm,
  dịu dàng tối đa "Vừa"). Áp ở ranh giới chương kế tiếp; câu đã thu được thu lại.
- Điện thoại: công tắc **"Báo khi sách xong hay có việc cần duyệt"** (màn Tải sách, dưới nút Studio của máy tính).
  Điện thoại hỏi máy tính mỗi 15 phút (cả khi app đã đóng) và mỗi lần mở app, rồi báo: sách đã xong, dừng vì lỗi,
  dừng giữa chừng, hay có thêm việc cần duyệt. Bấm thông báo mở thẳng Studio từ xa đúng cuốn, đúng tab. Cần máy tính
  bật "Cho phép điều khiển sản xuất" và điện thoại có quyền ấy - như chính trang Studio từ xa. Lần bật đầu chỉ ghi
  mốc, không đổ ra tin cũ.
- Studio, tab **Nhân vật**: nút **"Đổi giọng"** trên mỗi nhân vật mở danh sách mọi giọng dùng được, nghe thử từng
  giọng, thấy giọng đang dùng, giọng máy gợi ý cho giọng nam và giọng nữ, và ai cùng chương đang dùng giọng gốc ấy.
  Chọn giọng khác giới là đổi luôn giới của nhân vật. Áp ở ranh giới chương kế tiếp như các sửa khác; câu đã thu của
  người ấy được thu lại bằng giọng mới.
- Hộp **"Việc cần duyệt"**: thẻ **"Nam hay nữ"** và **"Chung giọng"** giờ bấm được. Thẻ nói máy đang đọc nhân vật bằng
  giọng nam hay nữ và cái giá của từng lựa chọn ("giữ giọng đang đọc" hay "đổi giọng, thu lại 3 câu"). Chọn xong,
  dây chuyền ghim giới cho các lô sau và - khi giọng phải đổi - chọn giọng mới đúng cách bước phân vai chọn (không trùng
  bậc giọng với người cùng chương, mọi người khác giữ nguyên giọng), rồi thu lại đúng các câu của người ấy. "Chung giọng"
  đổi giọng người ít câu hơn trước. Không phải dừng sách.
- Hộp **"Việc cần duyệt"**: thẻ **"Một người hai tên"** bấm được - "Gộp vào X" chuyển mọi câu của tên ít câu hơn
  sang giọng của tên nhiều câu hơn (người nghe đã quen giọng ấy, ít câu phải thu lại nhất), "Hai người khác nhau" thì
  thẻ không hỏi lại. Thẻ giờ bắt cả trường hợp tên NGẮN nói nhiều hơn ("Kati" / "St. Kati") mà trước đây bỏ sót.
- Studio có tab mới **"Kịch bản"**: đọc từng chương như kịch bản - câu nào của ai - và đổi người nói của bất kỳ câu
  thoại hay câu nghĩ nào bằng cách bấm tên ở đầu câu (tìm được mọi nhân vật đã có giọng, gõ không dấu cũng được). Câu
  máy nghi có dấu vàng kèm lý do và gợi ý người đáp lại; bộ lọc "Máy nghi" chỉ hiện những câu ấy cùng câu liền trước.
  Máy tính có phím tắt: ↑ ↓ chọn câu, phím số gán người theo dàn của chương rồi sang câu kế. Sửa không dừng sách: áp ở
  ranh giới chương kế tiếp, câu đã thu thì thu lại bằng giọng người mới; câu nào đã ghi hiện "đang chờ", áp rồi có dấu
  tích. Dùng được cả từ điện thoại qua Studio từ xa.
- Hộp **"Việc cần duyệt"** có loại việc mới **"Lượt đối đáp"**: hai đoạn thoại liền nhau không lời dẫn mà máy gán cho cùng một người - đo trên đáp án 7 truyện, 9/10 cặp như thế là máy bỏ lỡ lượt đổi người. Thẻ hỏi câu sau là của ai; truyện kể ngôi thứ nhất thì "tôi" đứng đầu các lựa chọn.
- **Tên mới: ABook** (trước là Ebook Reader), trên máy tính lẫn điện thoại: lối tắt ở thư mục gốc và Start Menu tên
  "ABook" (lối tắt tên cũ tự gỡ khi mở app), cửa sổ khởi động, dữ liệu app ở `%LOCALAPPDATA%\ABook` (tự chuyển từ thư
  mục tên cũ nếu có). Trình khởi động là `_internal\ABook.vbs`; repo GitHub là `ntanhpro1221/ABook` (địa chỉ cũ
  `EbookReader` tự chuyển hướng). Ai đã đăng ký file `.abook` trước khi đổi tên thì chạy lại
  `_internal\scripts\register_file_types.ps1` và `_internal\scripts\install_windows_shortcut.ps1` để trỏ sang chỗ mới.
- **Icon mới**: cuốn sách mở xoè thành cái loa (nền xanh rừng, bìa đất nung), dùng chung cho Windows và Android. File
  `.abook` và `.abookproj` có icon riêng cùng họ - ô icon app gấp góc trang; dự án đang làm thì hai nét sóng là nét đứt
  (sách chưa thành tiếng). Android có icon thích ứng theo mọi dáng launcher và icon đơn sắc nhuộm theo hình nền.
- Windows: file `.abook` và `.abookproj` hiện **bìa sách làm thumbnail** trong Explorer (chế độ icon vừa trở lên), góc
  thumbnail mang icon loại file để phân biệt hai loại. Sách chưa có bìa thì hiện icon. Đăng ký một lần bằng
  `_internal\scripts\register_file_types.ps1` (chỉ cho người dùng hiện tại, không cần quyền quản trị).
- **File sách `.abook`**: mỗi cuốn làm xong là một file duy nhất - bìa, văn bản có tag cảm xúc, audio từng chương, nhân
  vật và câu mẫu giọng - mở bằng ABook ở máy khác. Studio tự ghi file này khi sách xong và có nút "Xuất file sách". File
  được kiểm từng phần khi mở: hỏng hay bị sửa thì từ chối, không bao giờ vào thư viện nửa cuốn.
- **Máy tính mở file `.abook`**: bấm đúp file trong Explorer (kể cả khi ABook đang mở) hoặc nút "Mở file sách" trong
  Thư viện. Cuốn được chép vào thư viện (`Sách đã nhập`) và nghe đầy đủ: chương, đọc theo, nhân vật, câu mẫu, dấu trang,
  hồ sơ nghe. Không thành hai cuốn: file do chính Studio máy này xuất ra mở đúng dự án ấy; mở lại cuốn đã có thì về cuốn
  ấy, bản nhiều chương hơn thì cập nhật tại chỗ (chỗ đang nghe giữ nguyên).
- Máy tính: ABook mở bằng **cửa sổ mới** (giao diện Nghe + Studio mới). Bản chạy từ mã nguồn vẫn mở được giao diện cũ
  bằng `app.py --classic`.

### Nghe sách - máy tính và điện thoại

- Giao diện nghe mới, giống nhau trên hai nền tảng: thư viện theo bộ truyện (tập kế tiếp tự nối), trang sách, màn "Đang
  nghe" có **văn bản đọc theo** (tô câu đang đọc), **chế độ đọc sách bằng mắt** đi cùng chỗ đang nghe và ngược lại.
- **Ảnh bìa thật**: đặt từ file, kéo thả hoặc dán; hoặc tìm trên iTunes, Open Library, Google Books rồi chọn. Bìa đi theo
  sách ở mọi nơi (thư viện, trình phát, màn hình khoá, widget); màu bìa nhuộm màn "Đang nghe".
- **Hẹn giờ ngủ** đầy đủ: số phút tuỳ chỉnh, hết chương, nhỏ dần trước khi tắt, lịch tự bật theo giờ, lưới an toàn khi
  ngủ quên (tự dừng sau 2 giờ không chạm máy), thẻ **"Tối qua bạn nghe tới đâu?"** mỗi sáng.
- Dấu trang có ghi chú, **lịch sử nghe** theo ngày, tiến độ cả cuốn ("còn 3 giờ 48 ở 1,5×"), tốc độ đọc theo từng sách.
- Hỏi khi thiết bị kia đã nghe xa hơn, thay vì lặng lẽ nhảy chỗ.
- **Hồ sơ nghe**: một cuốn có nhiều hồ sơ, mỗi hồ sơ giữ chỗ nghe, dấu trang và lịch sử riêng. Ô "Hồ sơ nghe" trong trang
  sách: đổi hồ sơ, **nghe lại từ đầu bằng hồ sơ mới** (lần nghe trước còn nguyên), đổi tên, xoá. Dùng được cả khi cuốn
  đang phát - chỗ đang nghe lưu vào hồ sơ cũ rồi trình phát chuyển sang chỗ của hồ sơ mới. Hồ sơ, tên và việc xoá đồng bộ
  giữa máy tính và điện thoại; chọn hồ sơ ở máy này thì máy kia theo (đang phát thì chờ dừng rồi mới theo).
- Xuất MP3 có tag đúng (sách, chương, giọng kể, ảnh bìa) để nghe ở app khác.
- Hoạt ảnh: bìa bay vào trình phát, trang và kệ sách chuyển mượt; theo chế độ sáng/tối của hệ thống.

### Điện thoại (Android)

- Trình phát chạy nền: màn hình khoá, thanh thông báo, tai nghe Bluetooth, widget; tự dừng khi rút tai nghe hay có cuộc
  gọi; phát tiếp sau khi khởi động lại máy.
- **Lắc máy** để nghe thêm hoặc đặt lại hẹn giờ (ba độ nhạy); **úp máy để dừng**, lật lên trong 10 phút là nghe tiếp;
  tuỳ chọn nút Trước/Sau của tai nghe thành lùi/tới 15 giây.
- Tải sách từ máy tính qua Wi-Fi: tự tìm máy tính, ghép nối bằng mã 6 số dùng một lần, đồng bộ chỗ nghe và dấu trang
  hai chiều.
- **Nghe thẳng thư viện máy tính, không cần tải về**: sách trên máy tính hiện trong Thư viện điện thoại (nhãn "Máy tính")
  và dùng được đầy đủ - chương, đọc theo, chế độ đọc, nhân vật và câu mẫu giọng, dấu trang, lịch sử. Có bộ nhớ đệm; mất
  kết nối thì báo đúng lý do và bấm phát lại là nghe tiếp đúng chỗ. "Tải về máy" để nghe cả khi không có mạng.
- **Mở file `.abook`** từ trình quản lý file, Zalo, Drive, email ("Mở bằng" hoặc "Chia sẻ" sang ABook), hoặc nút "Mở file
  sách" trong app.

### Liên kết máy tính và điện thoại

- **Điều khiển điện thoại đang phát từ máy tính**: thanh "Đang phát trên <điện thoại>" với phát/dừng, lùi/tới 15 giây.
- **Chuyển máy đang nghe**: "Nghe trên máy tính" (dừng điện thoại, máy tính phát tiếp đúng giây) và "Phát trên điện
  thoại" (ngược lại) - với mọi cuốn, kể cả cuốn điện thoại chưa tải.
- Máy tính: trình phát hiện ở bảng media của Windows (Windows+A) và nhận phím media.
- **Studio từ xa**: điện thoại, máy tính bảng hay máy tính khác cùng mạng mở ABook của máy tính trong trình duyệt
  (`http://<máy tính>:47630`) - xem tiến độ, bắt đầu hay dừng, tạo sách, duyệt "Việc cần duyệt" và "Cần nghe lại", đặt
  bìa, nghe sách. Bật trong Cài đặt → Điện thoại và thiết bị ("Cho phép điều khiển sản xuất từ thiết bị đã ghép"), tắt
  mặc định; trình duyệt ghép bằng mã 6 số như điện thoại. Những gì chỉ có nghĩa trên chính máy tính (mở thư mục, đổi
  cài đặt, ghép thiết bị) không làm được từ xa. App Android có nút **"Studio của máy tính"** trong Tải sách - mở thẳng,
  không phải ghép lần hai. Trên màn hẹp, Studio dùng thanh tab dưới đáy và xếp các bảng thành cột.

### Studio (sản xuất sách nói)

- Studio mới: tạo sách theo từng bước, **hàng đợi sản xuất** (cuốn thứ hai chờ thay vì tranh GPU), tiến trình từng giai
  đoạn (phân tích, phân vai, thu âm và kiểm tra).
- **Truyện kể ngôi thứ nhất**: Studio hỏi "Người kể xưng 'tôi' là ai?" và gợi ý tên; model phân tích nhận đúng người nói
  hơn hẳn (thử trên một chương: 34% lên 89%).
- **"Cần nghe lại"**: nghe các câu khâu tự kiểm tra nghi ngờ, bấm Ổn hoặc Cần thu lại.
- **"Việc cần duyệt"**: những chỗ máy không chắc, xếp theo lợi trên mỗi lần bấm - cách đọc tên riêng, nhân vật nam hay nữ,
  người gọi hay người nói, vai phụ không tên, ai nói câu này, bản thu lỗi. Máy vẫn tự quyết và chạy tiếp.
- **Sửa cách đọc tên ngay trong "Việc cần duyệt"**: nghe máy đang đọc tên ấy thế nào, bấm "Đúng rồi" hoặc gõ cách đọc khác.
  Không phải dừng sách: dây chuyền áp ở chương kế tiếp và thu lại đúng những câu đã thu có tên ấy - kể cả sách đã xong.
- **Sửa "ai nói câu này" ngay trong "Việc cần duyệt"**: mỗi người máy nghi là một nút (cùng "Người kể", "Vai phụ không
  tên", "Giữ nguyên"). Câu chuyển sang đúng giọng sẵn có của người ấy và được thu lại ở chương kế tiếp.

### Sửa lỗi

- Tên giọng theo đúng VieNeu hiện hành: "Minh Quân Pro" giờ là **Hải Đăng**, "Anh Khôi" là **Thiện Minh**, "Mạnh Dũng" là
  **Quốc Tuấn**. Sách đã làm không đổi gì, chỉ đổi tên hiện ra.

- Android: nút Back đóng màn "Đang nghe" thay vì thoát app; không còn crash khi thoát.
- Windows: shortcut Start Menu mang mã nhận diện của app, để bảng media và thanh tác vụ hiện đúng tên, biểu tượng.
- Sách không còn kẹt ở lần chạy tiếp theo sau khi một câu từng được thu lại cho rõ bị thu lại lần nữa (khi chữ đọc đổi,
  bản thu hỏng, hay người nghe sửa cách đọc tên).
- Điện thoại: một cuốn mở từ file `.abook` và cùng cuốn ấy trên máy tính không còn thành hai cuốn trong thư viện - gộp
  làm một, chỗ nghe đồng bộ tiếp với máy tính, audio đã có không phải tải lại.
- Điện thoại: nghe bằng trình phát (màn hình khoá, tai nghe) giờ báo chỗ nghe về máy tính - mỗi phút khi đang phát và
  ngay khi dừng. Trước đây chỉ dấu trang và thao tác trên màn hình mới đồng bộ.
- Máy tính: mở lại app không còn ghi chỗ nghe dở của cuốn gần nhất về 0:00 của chương (trình phát nạp sẵn cuốn ấy nhưng
  lưu vị trí trước khi kịp nạp audio).
- Điện thoại: mở trang sách là hỏi máy tính chỗ nghe, hồ sơ mới nhất - trước đây chỉ biết khi chính điện thoại phát hay
  dừng cuốn ấy.
- Truyện Trung, Việt: nhân vật được gọi bằng tên ("Du", "Tháo") không còn thành giọng thứ hai của chính người ấy (Chu
  Du, Tào Tháo). Thử trên Tam quốc diễn nghĩa: số câu đọc đúng giọng người nói tăng rõ ở mọi model phân tích.
- Danh sách nhân vật viết tên theo đúng chữ của sách ("HOÀNG CÁI", không còn "HOANG CAI" hay "KHỐNG MINH" khi model phân
  tích viết thiếu hay sai dấu).
- Dựng sổ nhân vật cho cuốn dài nhanh hơn khoảng 20 giây (đếm tên trong sách).
- Truyện viết thoại bằng gạch đầu dòng (văn Việt): câu trả lời không còn bị đọc bằng giọng của chính người vừa hỏi khi
  hai lượt nói liền nhau không có lời dẫn. Thử trên Tắt đèn: 11 trên 112 câu thoại của ba chương.
- Người được gọi theo tên chồng hay tên con ("chị Dậu", "mẹ Dần") không còn bị gộp chung một giọng với người mang tên ấy.
- Tên nhân vật bị viết sai một chữ cái vẫn về đúng giọng của người ấy, kể cả khi cái tên sai tình cờ nằm trong một chữ
  khác của sách ("An Dậu" trong "Văn Dậu"); tên Việt không còn bị nhập nhầm sang một họ khác chỉ vì lệch một chữ cái
  ("Tương" / "Lương").
- Điện thoại: hướng dẫn "Kết nối với máy tính" nêu đủ bước - bấm "Ghép thiết bị mới" trên máy tính thì mã 6 số mới hiện.

### Lưu ý khi nâng cấp

- Sách đang làm dở từ bản trước **không tiếp tục được** (khâu phân tích đã đổi) - tạo sách mới từ cùng nguồn.
- Dữ liệu nghe (chỗ đang nghe, dấu trang, lịch sử) chuyển sang dạng **hồ sơ nghe** độc lập với sách, tự động khi mở app:
  mỗi cuốn đang nghe thành một hồ sơ "Mặc định", máy tính và điện thoại nhận ra là cùng một hồ sơ. Không mất gì.
- Mã sách đổi sang dạng mới (không chứa đường dẫn). Chỗ nghe, hồ sơ nghe, phán quyết nghe lại tự chuyển sang mã mới khi
  mở app lần đầu; bản trước khi chuyển được giữ cạnh file gốc (`*.pre-ids.bak`). Máy tính khác đã ghép tự nhận ra sách
  cũ của máy này dưới mã mới.
- Android: app đổi mã thành `com.ngdtuanh.abook`, nên ABook cài thành **một app mới** bên cạnh "Ebook Reader" cũ, không
  mang theo sách đã tải hay chỗ đang nghe. Ghép nối lại với máy tính, tải lại sách (chỗ nghe đồng bộ từ máy tính về), rồi
  gỡ app cũ.
- Android: APK phát hành ký bằng khoá phát hành của dự án. Điện thoại đã cài một bản ABook thử (dựng từ mã nguồn) phải
  **gỡ bản ấy trước** - Android không cài đè một app khác chữ ký - rồi ghép lại và tải lại sách như trên.

## [0.3.0] và trước

Các bản dây chuyền trước đây (alpha) ghi ở `VERSIONS.md`, kèm lý do và bằng chứng đo cho từng thay đổi.

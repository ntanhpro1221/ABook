# Đối soát catalog và cổng 0.4.181

Đối chiếu với v0.4.180 ngày 02-12-2026. Đây là kiểm metadata và dữ liệu nguồn hiện có;
không phải một lượt nghe/model mới hay chứng nhận phát hành.

## Catalog OST (Q03/Q04)

Nhận riêng catalog/schema từ 21 commit lịch sử, không nhận review pin hay audio.
1.514 → 1.541 mục; 27 bản ghi thêm, gồm 24 bản dùng được và 3 bản bị từ chối vì giọng hát.
Giữ đúng tên bản phối, nguồn tải lại và giới hạn suy luận về quan hệ giai điệu;
không đổi bản tải lại thành chính chủ. Metadata không cấp quyền phân phối audio.
Kiểm cục bộ 24 file riêng: đủ file, byte-size và SHA-256 khớp catalog riêng; không chép audio vào repo.
Ba mục bị loại không có file audio được giữ. Các số vocal/preview/decode là provenance của lượt nhập cũ,
chưa được đo lại ở đợt CPU này.

| Commit | Nhận vào catalog công khai | Mục |
|---|---|---|
| `ed2d10664` | Metadata; giữ cờ loại và danh tính bản phối | `r7fe-1-x1`, `r7ff8-1-x1`, `r7mgs4-1-x1` |
| `d8da64e3a` | Metadata; giữ cờ loại và danh tính bản phối | `r7fe-1-x1`, `r7lb-1-x1`, `r7pokemon-1-x1` |
| `5d944e219` | Metadata; giữ cờ loại và danh tính bản phối | `r7flow-1-x1` (loại), `r7ghibli-1-x1` |
| `ae5eb5f5e` | Metadata; giữ cờ loại và danh tính bản phối | `r7mgs-1-x1` (loại), `r7mgs-1-x2` |
| `5d8930342` | Metadata; giữ cờ loại và danh tính bản phối | `r7geass-1-x1`, `r7geass-1-x2` |
| `06559a127` | Metadata; giữ cờ loại và danh tính bản phối | `r7civ-1-x1`, `r7geass-1-x1` |
| `ca76f823e` | Metadata; giữ cờ loại và danh tính bản phối | `r7eva-1-x1` (loại) |
| `5bf3e1840` | Metadata; giữ cờ loại và danh tính bản phối | `r7aot-1-x1` |
| `77170739a` | Metadata; giữ cờ loại và danh tính bản phối | `r7belle-1-x1` |
| `0c1234950` | Metadata; giữ cờ loại và danh tính bản phối | `r7hoshi-1-x1` |
| `4a0961fa9` | Metadata; giữ cờ loại và danh tính bản phối | `r7madoka-1-x1` |
| `579cd680c` | Metadata; giữ cờ loại và danh tính bản phối | `r7porco-1-x2` |
| `43f951c15` | Metadata; giữ cờ loại và danh tính bản phối | `r7fe-2-x1` |
| `e8173009e` | Metadata; giữ cờ loại và danh tính bản phối | `r7bioshock-1-x1` |
| `48a545c96` | Metadata; giữ cờ loại và danh tính bản phối | `r7eva-1-x1` |
| `b4fcdc9ba` | Metadata; giữ cờ loại và danh tính bản phối | `r7eva-1-x1` (loại), `r7eva-2-x1` |
| `8dae2358a` | Metadata; giữ cờ loại và danh tính bản phối | `r7cm5-1-x1`, `r7dq11-1-x1` |
| `c5a615717` | Metadata; giữ cờ loại và danh tính bản phối | `r7jojonetflix-1-x1` |
| `cd510e74c` | Metadata; giữ cờ loại và danh tính bản phối | `r7guren_epica-1-x1` |
| `010108869` | Metadata; giữ cờ loại và danh tính bản phối | `r7nodame-1-x1` |
| `b91f040c0` | Metadata; giữ cờ loại và danh tính bản phối | `r7kiki_karaoke-1-x1` |

Đo lại bằng bộ chuẩn hoá và các danh sách nguồn đã lưu của ostaudit (không tìm/tải mới):

- 53 danh sách có mục đọc được; 351 bài, 326 tác phẩm. Đạt số lượng ≥25 danh sách; chưa duyệt lại tính độc lập từng trang trong đợt này.
- Top 100: 89/100 có bản ghi, 80/100 dùng được.
- Top 300: 244/300 có bản ghi, 219/300 dùng được.
- Nhóm ≥2 phiếu: 63/65 có bản ghi, 59/65 dùng được; tác phẩm top 100: 94/100.
- Thứ tự: số danh sách giảm dần, rồi tên tác phẩm/bài. Nhiều bài một phiếu làm top100/top300 nhạy với tên và alias.
- Đây là khớp tên chính xác sau chuẩn hoá. Bản phối mang tên khác không tự được tính là bài gốc; không đổi alias để tăng số.
- Còn thiếu nguồn chính chủ/bản không lời cho nhiều bài; cover, bản sai danh tính và bản có lời không được coi là audio dùng được.

## Cổng và dữ liệu (Q01/Q02/Q05/Q06)

- Q01 vẫn ở chế độ báo cáo: chưa đủ ảnh/cây đúng HEAD của cả Android, Qt và web cùng kiểm lỗi/ngoại lệ. Không bật strict chỉ từ unit test.
- Q02 gỡ miễn trừ cả hai file TLS đã ship. Đồng hồ cache giả giữ nguyên; observer dùng TestTime. Socket mù đợi cuộc đua thực đóng, không có deadline mô phỏng cạnh tranh.
- Q05 đã tìm thấy nguồn/context calibration riêng, đủ 442 ID/hash. Replay P5 còn 19/442 lệch oracle, bằng đúng 180. Không gọi unavailable, không đổi oracle hay ngưỡng. Kết quả này chưa đạt calibration.
- Q06 đếm mới bằng ruff hiện tại: 3.655 finding / 914 file trước sửa. Chỉ sửa finding cụ thể trong tooling/test ngoài file khoá: biến thừa, import trùng và capture biến vòng lặp của gate. Không thêm ignore/noqa; nợ toàn repo vẫn còn.

## Trạng thái tài liệu (Q07)

OPTIMISATION_QUEUE và phần nghiên cứu STUDIO_REVIEW giữ các số đo lịch sử; không áp số alpha cũ làm tốc độ của bản mới.
Package hiện tại là `abook`, desktop native Qt; đề xuất Tauri hoặc “chờ gộp” trong nhật ký cũ không tự thành backlog mới.
Model analyzer mặc định vẫn v5. B/B2 opt-in không có bằng chứng model thắng mới; không công bố chất lượng B2.
S09 (catalog nhạc offline) hoãn. Android Lưu tạo bản mới có chủ ý; không tự ghi đè URI SAF đã nhớ.
Manifest tích hợp ngoài repo giữ HEAD, hash, test và artifact thực; chỉ có asset sau khi gate/build cây cuối đạt.

## Kiểm sau tích hợp

Các review độc lập đã chỉ ra lỗi chọn hồ sơ cast Qt, đóng phiên trước ACK, phản hồi chuyển phát cũ tác động sách mới,
ownership peer Qt và áp mẫu bỏ model mặc định. Bản sửa tích hợp giữ request theo đúng phiên/hồ sơ và chờ ACK.
U01 không còn nhận khung ripple làm bằng chứng phản hồi tab: producer hiện tại chỉ có số chẩn đoán;
checker từ chối chứng nhận khi thiếu mốc khung thực sự vẽ tab đích, và kiểm cả mốc hoàn tất khung.
Không suy hiệu năng OPPO từ renderer phần mềm.

Tên gốc chương Studio chưa có API trả tên hiển thị gốc đầy đủ ở tầng store khoá. Không đưa nhãn SQLite/tên file
lên làm tên gốc; tạm bỏ preview ấy cho Studio. Tên gốc package có dữ liệu đúng vẫn hiện; lệnh Về tên gốc
và checksum audio được kiểm riêng. Không sửa store hay dữ liệu nguồn để tạo một preview giả.

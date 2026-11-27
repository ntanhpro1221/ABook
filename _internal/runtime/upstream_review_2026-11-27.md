# Soát thượng nguồn 27-11 (deps179, so với 18-11)

Dữ liệu đầu vào: `D:/Novels/ABook/_internal/runtime/upstream_full.json`, lượt daily 27-11 06:17:02;
log ba ngày 25/26/27-11 lần lượt báo **17/17/18 gói**. Gói mới vào danh sách ngày 27 là sea-g2p.
Đã đọc bản soát 18-11, `docs/DEPENDENCIES.md` trong cây và kết quả deps175b.
Cây riêng `dev/deps179` bắt đầu từ `be07d0b64` (ứng viên 0.4.178), không sửa cây phát hành/venv dùng chung.
Phiên bản trong bảng là ghim ở commit gốc, không phải ghim dev cũ của bản soát 18-11.

Nguồn mạng được đọc lại trong phiên này: metadata PyPI theo phiên bản, release notes và advisory chính thức.
JSON nguồn đầy đủ, URL, SHA-256 và lỗi tải nằm ngoài repo tại `CX/deps179/sources*`.
“Không thấy CVE” dưới đây nghĩa là metadata phiên bản và release notes đã đọc không liệt kê CVE mới;
không phải chứng nhận không có lỗ hổng trong mọi thư viện C/C++ đóng kèm.

## Điều chỉnh so với bản 18-11

- Brotli **1.2.1**, setuptools **81.0.0**, CTranslate2 **4.9.0** và PySide6 **6.11.3** đã có trong ứng viên gốc.
  Không làm lại các bước nâng 18-11. Bộ đo transcript deps175b chỉ chứng minh 4.8.2 -> 4.9.0,
  không chứng minh 4.9.1.
- **cryptography 50.0.2 mang OpenSSL 4.0.3, một bản vá bảo mật**, dù changelog wrapper chỉ ghi build lại wheel.
  Không lặp lại kết luận cũ rằng không có vá bảo mật.
- **filelock 3.32.3 có 12 advisory** theo PyPI và dải ảnh hưởng của GitHub Advisory Database;
  phần lớn sửa ở 4.2.1, một mục sửa ở 4.0.9. Có đường WindowsFileLock mà HF cache dùng.
- **imageio-ffmpeg 0.8.1 mang FFmpeg 9.0.2** trên Windows x64; 0.6.0 mang 7.1. Đây là đổi bộ mã hoá,
  phải đo output, không chỉ kiểm `import`.
- Setuptools 84.2.1 và hub 2.5.0 không phải bước nâng độc lập hợp lệ: bị metadata của nhóm giữ nguyên chặn.

## Bảng

| Gói | Ghim gốc -> mới nhất trong JSON | Loại | Quyết định lượt này |
|---|---|---|---|
| setuptools | 81.0.0 -> 84.2.1 | a, bị chặn | Giữ 81.0.0: torch 2.11.0 yêu cầu `<82` |
| PySide6 | 6.11.3 -> 6.12.0 | b, cấu trúc wheel đổi | Giữ; không coi đổi WebEngine/Pdf thành wheel riêng là bản vá nhỏ đã chứng minh an toàn |
| imageio-ffmpeg | 0.6.0 -> 0.8.1 | b, chưa đạt kiểm âm thanh | Giữ 0.6.0: full-check phát hiện 9.0.2 nhận nhầm WAV tổng hợp hợp lệ là MPEG-TS; hoàn lại lần nâng thử |
| ctranslate2 | 4.9.0 -> 4.9.1 | b, ASR | Giữ; Lead xếp phép đo transcript CPU/GPU |
| torch | 2.11.0+cu128 -> 2.15.0 | a/b, số học/ABI | Giữ, không chạm GPU |
| torchaudio | 2.11.0+cu128 -> 2.11.1 | b, ABI | Giữ cùng nhóm torch |
| torchvision | 0.26.0+cu128 -> 0.29.2 | b, model | Giữ cùng nhóm torch/UTMOS |
| huggingface-hub | 1.33.0 -> 2.5.0 | b, bị chặn | Giữ: gradio 6.16.0 và tokenizers 0.23.2 yêu cầu `<2` |
| timm | 1.0.30 -> 1.0.31 | b, MOS/model | Giữ |
| transformers | 5.18.0 -> 5.24.1 | b, model/CLAP | Giữ |
| vieneu | 3.8.3 -> 3.8.5 | b, sinh audio | Giữ |
| sea-g2p | 0.10.0 -> 0.11.0 | b, âm vị/nhãn | Giữ |
| pytest | 9.1.1 -> 9.2.0 | c, dev | Nâng |
| ruff | 0.16.10 -> 0.17.6 | c, dev | Nâng; nợ lint nền ghi riêng, không che bằng ignore |
| cryptography | 50.0.0 -> 50.0.2 | a, OpenSSL đóng kèm | Nâng |
| gradio | 6.16.0 -> 6.32.0 | b, UI web | Giữ theo phạm vi Lead |
| filelock | 3.32.3 -> 4.3.1 | a, cache lock | Nâng, kiểm tranh chấp khoá Windows/HF |
| platformdirs | 4.11.0 -> 4.14.8 | c, đường cache | Nâng, kiểm đường app/cache Windows |

## Chi tiết và Cách kiểm

### setuptools 81.0.0 -> 84.2.1 (a, giữ vì ràng buộc)
- Changelog: 83.0.0 sửa MANIFEST.in/NFC-NFD trên macOS (**CVE-2026-59890**, GHSA-h35f-9h28-mq5c);
  84.1.0 chặn archive traversal GHSA-grgh-hr87-3jpw và wheel namespace path escape GHSA-xmj3-9gf7-h52w.
  84.2.1 sửa tag/ABI extension. CVE-2025-47273 đã sửa từ 78.1.1, nên ghim 81.0.0 đã có bản vá cũ đó.
- Ảnh hưởng: build/cài, không trực tiếp sinh audio/ASR hay UI. Các API giải nén/build từ nguồn không tin cậy có rủi ro;
  không gọi các API này trong đường đọc sách. Riêng bản vá MANIFEST.in là macOS, sản phẩm đang dùng Windows.
- **Quyết:** giữ vì `Requires-Dist: setuptools<82` của torch 2.11.0. Không ép resolver hoặc đổi torch để lấy backend mới.
- **Cách kiểm lần sau:** nâng nhóm torch trong venv riêng, `uv pip check`, build wheel và editable install, các test setup/runtime.
- Nguồn: [history](https://setuptools.pypa.io/en/latest/history.html), [torch metadata](https://pypi.org/pypi/torch/2.11.0/json),
  [CVE/advisory](https://github.com/advisories/GHSA-h35f-9h28-mq5c).

### PySide6 6.11.3 -> 6.12.0 (b, giữ)
- Qt for Python 6.12 thêm QtQmlFeatures, đổi qualified name lớp lồng, thay mặc định deploy thành standalone.
  Metadata tách `PySide6_WebEngine==6.12.0.140` và `PySide6_Pdf==6.12.0.140` khỏi Addons.
- Ảnh hưởng: vỏ Python QtWidgets/WebEngine/Multimedia, không phải Qt C++ SDK đang ghim 6.11.3 của app đóng gói.
  Hai hệ Qt có phép kiểm khác nhau; không dùng kết quả Qt C++ làm chứng minh cho wheel PySide6 mới.
- Không thấy CVE trong metadata hai phiên bản PySide6. Việc đó không quét hết Chromium/FFmpeg trong Qt.
- **Quyết:** giữ; 6.12.0 không chỉ thay revision vá của cấu trúc hiện có. Không nâng SDK C++ hoặc QWindowKit trong việc phụ thuộc Python này.
- **Cách kiểm lần sau:** venv riêng đủ các wheel tách mới, `test_gui_layout`, startup, import desktop/gui, QWebEngine tải HTML cục bộ + JS,
  mở/đóng offscreen và bộ Qt C++; chỉ nhận sau khi cả hai lớp qua.
- Nguồn: [release notes](https://doc.qt.io/qtforpython-6/release_notes/pyside6_release_notes.html),
  [metadata](https://pypi.org/pypi/PySide6/6.12.0/json).

### imageio-ffmpeg 0.6.0 -> 0.8.1 (b, đo rồi giữ 0.6.0)
- 0.8.0 chuyển sang binary upstream; 0.8.1 chọn binary theo kiến trúc interpreter Windows. Không liệt kê CVE wrapper.
  Binary x64 đo được: FFmpeg **7.1 -> 9.0.2**. Không suy ra bộ codec mới giữ byte từ việc wrapper API không đổi.
- Ảnh hưởng: mã hoá/ghép MP3, decode kiểm toàn chương và các bộ lọc âm thanh. Không đổi model/phân vai.
- Phép thử đầu bằng sine tự sinh, 24 kHz mono, 2 s: MP3 128 kbps và WAV `atempo=1.25` đều giải mã sạch;
  PCM sau giải mã bằng **cùng decoder 7.1** trùng từng byte. Byte container khác ở cả MP3/WAV (không dùng hash container để nói giọng đổi).
  Kích thước PCM MP3 96.000 byte, atempo 76.798 byte. Ma trận sine/noise/impulse tổng hợp mở rộng có **15/15 cặp PCM trùng**:
  8/16/24 kHz mono, 44,1/48 kHz stereo; mỗi cấu hình encode, ghép hai đoạn và resample+volume, full-decode sạch.
  Đây là chứng cứ tổng hợp có giới hạn, không phải mọi bản thu/ngưỡng âm lượng.
- Full-check continuation phát hiện công cụ đo video UI còn dùng `-vsync 0`, bị binary 9.0.2 từ chối
  (`Unrecognized option 'vsync'`). Đổi cả đường decode frame và showinfo sang `-fps_mode passthrough`,
  giữ timestamp/frame nguồn theo [tài liệu FFmpeg](https://ffmpeg.org/ffmpeg.html#Advanced-options).
  Bộ kiểm wheel/video/occurrence G2P sau sửa: **41 passed, 0 failed/error**; không thêm nhánh tương thích cũ.
  Mã hoá/ghép audio không dùng tuỳ chọn video này; quality implementation hash không đổi thêm.
- **Quyết định cuối: giữ 0.6.0, hoàn lại lần nâng thử.** Full pytest sau sửa venv phát hiện thêm một WAV stereo
  gần ngược pha tự sinh trong `test_export_music`: 7.1 đọc được, 9.0.2 nhận nhầm là MPEG-TS và báo không tìm được codec.
  So trực tiếp cùng file tái hiện khác biệt ở cả decode một/hai kênh; 7.1 cho -10,9 LUFS stereo và -36,5 LUFS folded,
  9.0.2 trả lỗi trước đo. Vì vậy không tạo sidecar bù mono và bài xuất nhạc thất bại.
  Ma trận 15/15 trước đó vẫn đúng cho các tín hiệu đã đo nhưng chưa bao phủ ca này; không dùng nó để nhận bản nâng.
  Chỉ giữ 5 gói nâng còn lại; không sửa thuật toán/mức âm lượng hoặc nới test để nhận binary mới.
  Sau hoàn lại: **60 passed, 0 failed/error** ở bộ xuất nhạc/runtime/startup/lock/freeze/video, 71,91 s;
  bài stereo gần ngược pha từng lỗi đã qua. Lock chỉ đổi lại imageio-ffmpeg, Studio requirements sinh lại chính thức.
- **Cách kiểm:** mở rộng tín hiệu tổng hợp nhiều rate/kênh, ghép + encode + full decode; chạy test_audio_io, tempo/âm lượng/chapter liên quan.
  So PCM bằng decoder cố định; kiểm sample count, rate, channel, peak/RMS và thời gian. Có mẫu PCM đổi thì ghi rõ và không gọi là byte-identical.
  Thêm vào kế hoạch đo ngoài repo các cặp stereo cùng/khác/gần ngược pha và container autodetection;
  yêu cầu decode thành công, sidecar bù mono và mức trộn đúng trước khi nhận lại 0.8.1/binary sửa lỗi.
- Nguồn: [0.8.0](https://github.com/imageio/imageio-ffmpeg/releases/tag/v0.8.0),
  [0.8.1](https://github.com/imageio/imageio-ffmpeg/releases/tag/v0.8.1), [wheel metadata](https://pypi.org/pypi/imageio-ffmpeg/0.8.1/json).

### ctranslate2 4.9.0 -> 4.9.1 (b, giữ)
- 4.9.1 thêm Blackwell target cho CUDA 12, làm `flash_attention` thật sự tác động Whisper encoder;
  sửa converter Gemma/Phi/T5, kiểm token ID vô hiệu logits. Không thấy CVE trong metadata/release.
- Ảnh hưởng: đường Whisper ASR/beam, có thể đổi transcript, WER và verdict. Bản vá Windows/Ruy đã nằm trong 4.9.0 gốc.
- **Quyết:** không nâng. Blackwell build mới và encoder thay đổi cần đo, kể cả khi decoder weights giữ nguyên.
- **Cách kiểm:** hai venv riêng 4.9.0/4.9.1, bộ WAV khoá + model revision hiện tại, hai lần lạnh mỗi bản.
  CPU int8 100 mẫu cùng thứ tự, GPU fp16 200 mẫu do Lead xếp ô; ghi hash UTF-8 transcript raw và canonical,
  segment/timestamp/verdict, thời gian và 10 lần thoát tiến trình. Byte khác phải tính WER và verdict trên đúng WAV trước nhận.
- Nguồn: [release](https://github.com/OpenNMT/CTranslate2/releases/tag/v4.9.1).

### torch 2.11.0+cu128 -> 2.15.0 (a/b, giữ)
- Release mới thay đổi compile/export, kernel và attention; cùng seed không đảm bảo cùng RNG/số học.
  Index cu128 trong snapshot daily dừng ở 2.11.0; không thay bằng wheel CPU chỉ để thoả số phiên bản.
- Metadata ghim liệt kê **CVE-2025-3000 / GHSA-rrmf-rvhw-rf47**, sửa 2.13.0: memory corruption ở `torch.jit.script`.
  Advisory chính thức chấm Low, cần gọi JIT với input đối kháng; đó không phải đường văn bản truyện trực tiếp được compile.
- Ảnh hưởng cao: TTS waveform, UTMOS, CLAP, ABI torchaudio/vision và CUDA runtime. Cu130 còn phải chứng minh cung cấp cuBLAS12 cho CT2.
- **Quyết:** giữ theo lệnh không đổi nhóm model/GPU.
- **Cách kiểm:** Lead xếp GPU, cài bộ ABI tương thích vào venv riêng, kiểm DLL + CUDA trước, rồi WAV raw/PCM hash,
  MOS/ASR/CLAP và seed lặp; báo bất kỳ thay đổi nào, không dùng phần trăm hiệu năng chưa đo.
- Nguồn: [releases](https://github.com/pytorch/pytorch/releases/tag/v2.15.0),
  [advisory](https://github.com/advisories/GHSA-rrmf-rvhw-rf47).

### torchaudio 2.11.0+cu128 -> 2.11.1 (b, giữ)
- 2.11.1 đóng gói wheel `py3-none`, khai báo `torch>=2.11`, chỉ từ chối CUDA major khác (minor khác được phép).
  Không có tính năng audio mới hay CVE được liệt kê.
- Ảnh hưởng: decode/resample và import ABI của nhóm model; wheel PyPI không tự chứng minh đúng biến thể CUDA đang dùng.
- **Quyết:** giữ cùng torch, không nâng riêng chỉ vì bản vá.
- **Cách kiểm:** cặp ABI trong venv riêng, waveform resample từng byte + sample count, UTMOS trên WAV khoá và full test;
  Lead kiểm GPU/DLL khi đến lượt nhóm torch.
- Nguồn: [release](https://github.com/pytorch/audio/releases/tag/v2.11.1).

### torchvision 0.26.0+cu128 -> 0.29.2 (b, giữ)
- 0.29.2 yêu cầu PyTorch 2.14 trở lên, dùng wheel `py3-none`; sửa giải nén tar với `filter='data'` chống path traversal,
  thêm kiểm input cho kernel CPU roi_align/roi_pool/ps_roi_* để tránh truy cập ngoài vùng nhớ. Không thấy CVE được gán
  trong metadata, nhưng release có hardening bảo mật; cần xem cả dải 0.27–0.29.
- Ảnh hưởng: timm/UTMOS, preprocessing và import extension; không trực tiếp đổi nhãn người nói nhưng có thể đổi điểm MOS.
- **Quyết:** giữ bộ torch/vision đã ghim.
- **Cách kiểm:** metadata dependency torch đúng cặp, import operators trong venv riêng, preprocessing tensor hash,
  UTMOS cùng checkpoint/revision trên bộ khoá; GPU chỉ do Lead xếp.
- Nguồn: [release](https://github.com/pytorch/vision/releases/tag/v0.29.2),
  [metadata](https://pypi.org/pypi/torchvision/0.29.2/json).

### huggingface-hub 1.33.0 -> 2.5.0 (b, bị chặn)
- 2.5 thêm revoke token, network policy cho sandbox, giao dịch fsspec bucket; từ 2.0 đổi HTTP stack sang httpx2.
  2.4 có sửa đường tải file/path; không thấy CVE phiên bản trong metadata đã đọc.
- Ảnh hưởng: cache/revision/offline/download, có thể đổi đường snapshot mà runtime_contract kiểm.
- **Quyết:** giữ. `gradio==6.16.0` và `tokenizers==0.23.2` đều yêu cầu hub `<2`; không nâng hai gói UI/model bị cấm để phá chốt này.
- **Cách kiểm lần sau:** resolver của toàn bộ nhóm tương thích; cache tạm riêng, revision cụ thể;
  so refs/snapshot trước/sau, chặn mạng offline bằng phép thử thật, `test_offline_guard_names`, runtime và setup.
- Nguồn: [2.5 release](https://github.com/huggingface/huggingface_hub/releases/tag/v2.5.0),
  [gradio metadata](https://pypi.org/pypi/gradio/6.16.0/json), [tokenizers metadata](https://pypi.org/pypi/tokenizers/0.23.2/json).

### timm 1.0.30 -> 1.0.31 (b, giữ)
- 1.0.31 sửa `reset_classifier()`/checkpoint reload và vị trí normalization, mở `forward_intermediates()`/
  `prune_intermediate_layers()` cho mọi model, sửa metadata feature/pooling và loader grayscale/non-RGB.
  Không thấy CVE trong metadata. Preprocessing của UTMOS vẫn cần đo trước khi nhận.
- Ảnh hưởng: điểm MOS và preprocessing; không kết luận không đổi điểm từ tên “minor”.
- **Quyết:** giữ theo lệnh.
- **Cách kiểm:** cùng EfficientNet revision/checkpoint, tensor preprocessing và điểm UTMOS trên WAV khoá,
  hai lần lặp mỗi môi trường; ghi max/mean delta, verdict flips. Làm cùng transformers nhưng đo từng gói trước rồi đo cặp.
- Nguồn: [release](https://github.com/huggingface/pytorch-image-models/releases/tag/v1.0.31).

### transformers 5.18.0 -> 5.24.1 (b, giữ)
- 5.24.1 sửa tương thích vLLM/cache, MBart signature, OmniASR audio padding mask, Llama4/dory và distributed checkpoint.
  Dải nâng đi qua 5.22.2 siết Jinja sandbox và 5.23 thay đổi processing/audio extra. Không thấy CVE trong metadata ghim/mới.
- Ảnh hưởng: VieNeu sinh waveform và CLAP `music_student`, model dùng trong script đo; có thể thay preprocessing/defaults.
- **Quyết:** không nâng.
- **Cách kiểm:** CLAP embedding cùng mẫu tổng hợp/nhạc được phép dùng, so tensor + max delta (mốc 1e-5 chỉ là tiêu chí đề xuất);
  UTMOS và TTS WAV từng byte trên bộ khoá; ghi khác biệt waveform, MOS, transcript/verdict. Lead xếp GPU, không chạy model thật lượt này.
- Nguồn: [release](https://github.com/huggingface/transformers/releases/tag/v5.24.1),
  [5.23](https://github.com/huggingface/transformers/releases/tag/v5.23.0).

### vieneu 3.8.3 -> 3.8.5 (b, giữ)
- Tag compare 3.8.3...3.8.5: harden serving/API, nhả stream slot khi ngắt client, khoá CUDA graph capture tránh GPU work khác;
  3.8.5 sửa custom v3 Turbo backend/config và fallback system temp khi cache không ghi được. Tag tồn tại nhưng API release `v3.8.5` trả 404;
  không giả có release note riêng: dùng compare và metadata PyPI. Không thấy CVE được liệt kê.
- Ảnh hưởng: chính engine tạo giọng, CUDA capture và backend routing; rủi ro đổi waveform/độ dài/thoát tiến trình.
- **Quyết:** giữ 3.8.3, model revision/voice pool giữ ghim.
- **Cách kiểm:** bộ text/seed/preset khoá ở ngoài repo, hai lần mỗi SDK; hash WAV raw/PCM, frames/sample count, latency/RTF,
  peak/RMS và transcript/verdict. Lượt GPU do Lead xếp; không mở backend mới trong phép so.
- Nguồn: [compare chính thức](https://github.com/pnnbao97/VieNeu-TTS/compare/v3.8.3...v3.8.5),
  [metadata](https://pypi.org/pypi/vieneu/3.8.5/json).

### sea-g2p 0.10.0 -> 0.11.0 (b, giữ)
- Bản 26-11 thay cách đọc dấu gạch chéo giữa từ, bỏ Markdown và thêm từ điển thương hiệu tiếng Việt.
  Đây là thay đổi text/phoneme thật, khác bản 0.10 chỉ tách C ABI. Không thấy CVE trong metadata/release.
- Ảnh hưởng: phiên âm đầu vào TTS, so âm vị anchor tên, parity Python/JNI và nhãn/cache đọc tên.
- **Quyết:** không nâng Python hoặc DLL JNI.
- **Cách kiểm:** đối chiếu toàn bộ fixture phát âm Python/JNI và private locked-name corpus, hash chuỗi phoneme/normalized text;
  mọi delta phải được phân loại bằng nguồn, không chép text/phoneme riêng vào repo/report.
  Sau đó Lead đo WAV/transcript cho mẫu có delta trên model hiện hành.
- Nguồn: [release](https://github.com/pnnbao97/sea-g2p/releases/tag/v0.11.0).

### pytest 9.1.1 -> 9.2.0 (c, nâng)
- Tham số indirect/ids/scope của parametrize trở thành keyword-only, `-c` báo lỗi đường cấu hình không hợp lệ;
  startup plugin import error có exit code phân biệt. Không được gọi chung là “không breaking”. Không thấy CVE trong metadata.
- Ảnh hưởng: test collection/runner, không đi vào runtime Studio.
- **Cách kiểm:** test runtime/setup/TLS/signature trước; full pytest sau dòng gate 3 kết thúc và heavy_slot `deps179`,
  đọc JUnit + failed/error/skip, không chỉ exit code.
- Nguồn: [changelog](https://docs.pytest.org/en/stable/changelog.html#pytest-9-2-0-2026-10-27).

### ruff 0.16.10 -> 0.17.6 (c, nâng; nợ lint nền)
- 0.17 đổi default rule set/Unicode 17, binary ký mã; 0.17.6 sửa F823 và các false positive/fix.
  Không thấy CVE trong metadata/release. Chỉ ảnh hưởng công cụ dev.
- **Cách kiểm:** cùng lệnh `ruff check <toàn repo> --output-format json` bằng binary cũ/mới trên cùng cây trước sửa:
  **3.582 -> 3.570 cảnh báo**. So từng path/vị trí/code sau chuẩn hoá separator Windows: **14 bỏ, 2 thêm**.
  Hai mục mới là UTC alias trong script benchmark và gộp `if` lồng ở script audit gate.
  Đã sửa hai mục, không đổi thuật toán audio/nhãn; **153 test release gate qua**. Lượt lint sau sửa còn **3.568 cảnh báo/905 file**.
- Không thêm ignore/exclude/noqa để che nợ. JSON đầy đủ ở CX. Dọn hàng trăm file còn lại là thay đổi riêng cần chốt phạm vi.
- **Quyết:** nhận công cụ mới và xử lý hai finding mới; **yêu cầu lint toàn repo sạch CHƯA đạt** vì nợ nền còn 3.568 mục.
- Nguồn: [0.17.0](https://github.com/astral-sh/ruff/releases/tag/0.17.0),
  [0.17.6](https://github.com/astral-sh/ruff/releases/tag/0.17.6).

### cryptography 50.0.0 -> 50.0.2 (a, nâng)
- Wheel 50.0.1/50.0.2 chuyển OpenSSL 4.0.2/4.0.3. OpenSSL 4.0.3 là security patch,
  gồm CVE-2026-84782 (DTLS), 84783 (X.509 concurrent use-after-free), 35189 (CRLDP allocation),
  35191/42772 (QUIC), 54872 (EC timing), cùng các mục khác trong release chính thức.
  CVE-2026-69247 của wrapper đã được sửa ở 50.0.0 gốc.
- Ảnh hưởng: extra dev/test ký Ed25519 và chứng chỉ TLS; app verify Ed25519 bằng Python thuần.
  Không suy rằng mọi lỗ DTLS/QUIC đều với tới app chỉ vì wheel chứa OpenSSL.
- **Cách kiểm:** kiểm OpenSSL thực trong wheel, ký/verify, test_minisign_verify, remote_config, updater, sync_tls_pinning;
  lock và Studio closure phải khớp (extra dev không thêm vào danh sách Studio).
- Nguồn: [wrapper changelog](https://cryptography.io/en/latest/changelog/),
  [OpenSSL 4.0.3](https://github.com/openssl/openssl/releases/tag/openssl-4.0.3).

### gradio 6.16.0 -> 6.32.0 (b, giữ)
- 6.32 yêu cầu login cho MCP server khi app có auth; sửa xoá cached file sớm trên Windows,
  event deferred và lỗi quyền camera. Không thấy CVE trong metadata đã đọc.
- Ảnh hưởng: UI web/server phụ thuộc kéo theo từ SDK; đổi auth/cache/UI là ngoài phạm vi nhóm an toàn lượt này.
- **Quyết:** giữ theo lệnh Lead, không dùng nâng gradio làm cớ kéo hub 2 vào.
- **Cách kiểm:** venv riêng, xác minh app không bật MCP ngoài ý muốn, smoke auth/session/upload/cache riêng,
  vitest đầy đủ và luồng Qt WebEngine local; không khởi động dịch vụ/model thật.
- Nguồn: [release](https://github.com/gradio-app/gradio/releases/tag/gradio%406.32.0).

### filelock 3.32.3 -> 4.3.1 (a, nâng)
- 4.2.1 sửa 11 advisory, 4.0.9 sửa CVE-2026-112936. Các CVE còn lại:
  **112940, 112913, 112907, 112938, 112910, 112909, 112911, 112939, 112915, 112935, 112908** (đều tiền tố CVE-2026-).
  Dải ảnh hưởng chính thức đều bao gồm 3.32.3. 4.3 thêm release timeout Windows;
  compare 4.3.0...4.3.1 chỉ đổi kiểm thử/đóng bản.
- Ảnh hưởng: khoá cache HF/torch, không tính toán waveform/nhãn. WindowsFileLock/ACL có đường liên quan;
  các lỗi Unix/strict/ReadWriteLock chỉ với tới nếu dùng đúng API và thư mục có người khác ghi được.
- **Cách kiểm:** resolver không đổi nhóm model, pip check; tranh chấp hai process, timeout/reentrant/release/reacquire,
  HF WeakFileLock trên cache tạm, setup/offline/runtime tests. Không chạy exploit trên cache người dùng.
- Nguồn: [4.2.1](https://github.com/tox-dev/filelock/releases/tag/4.2.1),
  [advisory WindowsFileLock](https://github.com/advisories/GHSA-8mx5-7m5m-r77g),
  [4.3.1 compare](https://github.com/tox-dev/filelock/compare/4.3.0...4.3.1).

### platformdirs 4.11.0 -> 4.14.8 (c, nâng)
- 4.14.8 kiểm cây cha/symlink của XDG/Unix runtime path; Windows bỏ UNC override sai server/share hoặc có `.`/`..`;
  sửa nested-directory sâu và thứ tự context isolated_dirs. Không thấy CVE trong metadata.
- Ảnh hưởng: đường cache/preferences của thư viện phụ thuộc, có thể đổi chỗ ghi nếu override không hợp lệ;
  không đổi thuật toán audio/ASR/phân tích.
- **Cách kiểm:** snapshot app/data/cache/config Windows trước/sau ở context tạm, đường mặc định phải giữ;
  override sai phải từ chối an toàn; test setup/cache/offline. Không ghi thư mục người dùng trong smoke.
- Nguồn: [release](https://github.com/tox-dev/platformdirs/releases/tag/4.14.8).

## Python chặn và các gói không cũ

Interpreter thực tế **3.11.9**; `requires-python` project cho phép 3.11/3.12 không làm interpreter tự nâng.
Metadata PyPI của **numpy 2.5.5, scipy 1.18.1, librosa 1.0.1 đều yêu cầu >=3.12**.
Giữ numpy 2.4.6, scipy 1.17.1, librosa 0.11.0. Nâng Python là việc toolchain riêng cần đo lại model/codec.
Nguồn: [numpy](https://pypi.org/pypi/numpy/2.5.5/json), [scipy](https://pypi.org/pypi/scipy/1.18.1/json),
[librosa](https://pypi.org/pypi/librosa/1.0.1/json).

Các mục JSON còn lại đã đọc, không nằm trong 18 gói cũ: requests 2.34.2, psutil 7.2.2, soundfile 0.14.0,
pyloudnorm 0.2.0, openai-whisper 20250625, faster-whisper 1.2.1, brotli 1.2.1 đều khớp latest theo snapshot.
Không ép nâng, không đổi revision model hoặc Ollama. Faster-whisper model, wav2vec2, EfficientNet và UTMOS source vẫn ghim;
VieNeu `main` khác ghim ở GGUF/ONNX và metadata, không lấy thay cho snapshot hiện hành.

## Kế hoạch đo nhóm giữ nguyên và giới hạn lượt này

1. Khóa manifest ngoài repo gồm ID băm, SHA-256 WAV/text/model/settings, thứ tự, seed/preset, compute_type và phiên bản;
   dùng bộ 200 WAV/100 CPU của deps175b nếu Lead xác nhận còn nguyên, không chép nội dung riêng vào code/test/report.
2. Với mỗi gói, hai môi trường A/B chỉ khác đúng gói/cặp ABI bắt buộc. Hai lượt mỗi môi trường để biết tự tất định trước so chéo.
   Báo số mẫu giống/khác byte raw/canonical, sample count, WER/MOS/CLAP và verdict flips, latency median/p95, memory và exit status.
3. CTranslate2 CPU int8: 100 WAV, cùng revision và tham số decode, 10 tiến trình lạnh kiểm thoát; GPU fp16 200 WAV do Lead xếp ô.
   Torch/transformers/timm/VieNeu: Lead xếp GPU, so waveform/MOS/embedding trước khi nghĩ đến gộp.
4. sea-g2p: parity Python/JNI và hash output chuẩn hoá trước, sau đó chỉ đo audio của mẫu delta.
5. **Lượt này không chạy bất kỳ model thật nào**, kể cả faster-whisper CPU int8, vì luật Lead cấm model thật toàn cục.
   Vì vậy số WAV/transcript model đo mới = **0**. Kiểm capability CPU không nạp model được ghi riêng, không gọi nó là phép đo transcript.
   Capability CPU thực: CT2 4.9.0/4.9.1 đều báo float32, int8, int8_float32; import+query 0,103/0,400 s,
   **0 model load**. Không diễn giải thời gian import thành latency ASR.
   Kết quả 100/100 CPU và 200/200 GPU trong deps175b là bằng chứng lịch sử của cặp 4.8.2/4.9.0, không tái sử dụng cho 4.9.1.

## Kết quả thực thi deps179

Số cuối cùng, commit theo nhóm, hash khoá trước/sau, bộ kiểm liên quan/full pytest/vitest/Qt,
leak scan và nợ lint được cập nhật ở đây sau khi chạy. Gate 3 rel178 phải có dòng kết thúc trước full pytest;
việc nặng giữ heavy_slot tên `deps179`, nguồn AC và RAM trống >=6 GiB.

### Bằng chứng trước full check
- 18/18 bản latest trong JSON được đối chiếu lại với endpoint PyPI hiện tại trong phiên này: không đổi.
- 150 test runtime/setup/chữ ký/TLS: **150 passed, 0 failed/error** (147,20 s).
- 168 test mã hoá/ghép/range/setup/runtime/lock: **168 passed, 0 failed/error** (124,99 s).
- Một cảnh báo anyio dùng tên CallSpec2 đã deprecate dưới pytest 9.2; chưa phải lỗi, không nâng anyio ngoài phạm vi.
- Windows FileLock tranh chấp hai process, timeout, reentrant, release/reacquire và HF WeakFileLock: qua.
- platformdirs 4.11.0/4.14.8: sáu đường mặc định Windows data/cache/config/log/site giữ nguyên; smoke không tạo thư mục người dùng.
- cryptography wheel thực tế: **OpenSSL 4.0.3 29 Sep 2026**, ký/verify Ed25519 qua.
- Venv riêng `CX/deps179/venv`; Studio requirements được sinh bằng script chính thức với pip riêng, **99 gói**, không lệch lock.
- Commits: `16c411ba8` dev tools/cryptography; `81058903c` filelock/platformdirs; `5cb244627` imageio-ffmpeg.
- Hash khoá trước: `6e6ccdaa20bd30bc84455c141e8be6b21bf5d37823fb5436c2342a447e177e04`.
- Hash sau nhóm nâng: `f7d0dd6e30181a2d521ae97c48316335037d7b3f8d9f2d0312c63421bfdbaf25`.
  Hash đổi là đúng trên nhánh dev; không thêm đường tương thích hoặc sửa dự án đang có.
- **Full pytest, vitest, Qt và leak scan cuối chưa có kết quả tại thời điểm ghi mục này**; cập nhật sau khi gate 3 kết thúc.
- **Lint toàn repo chưa sạch**: không che 3.568 lỗi nền bằng ignore/exclude và chưa dọn diện rộng vào thay đổi phụ thuộc.

### Bổ sung kiểm lint và nhánh còn tương thích
- PyPI release files (bỏ prerelease/yanked): cao nhất dưới 82 của setuptools là **81.0.0**, dưới 2 của hub là **1.33.0**,
  dưới 6.12 của PySide6 là **6.11.3**. Không có bản vá nhánh thấp hơn bị bỏ sót.
- `lint-delta.json`: đối chiếu ban đầu phải chuẩn hoá slash/backslash; phép so path thô đầu tiên không có giá trị,
  đã ghi đính chính trong PROGRESS. Kết quả đúng: 14 finding bỏ, 2 finding thêm; hai finding thêm đã sửa.
- `gate-tests.xml`: **153 passed / 0 failed / 0 error**, 26,50 s. Không có thay đổi ở bộ suy luận/âm thanh/nhãn.

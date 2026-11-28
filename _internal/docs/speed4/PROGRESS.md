# speed4

- Bước 0: Đọc báo cáo speed3; tạo worktree ABook_speed4, dev/speed4 từ dev/speed2 (4eae194b2). Không checkout/reset/stash cây gốc.
- Bước 6 trước sửa: abook.quality_policy.quality_implementation_hash = 7ae0b98f94cc4336603d5123f700e7d23b4ed043df1010ac15dcce5e1733e26f.
- Đã rà config, analysis, pipeline, database, quality_policy, UI/webui và các test critic. Ledger/evidence chỉ bắt khi critic được bật; đường commit không critic đã có sẵn.
- Bước 1–2: Bỏ hai override và luật bắt critic của high_quality; giữ gate opt-in, sửa comment delivery. Test critic cũ chuyển sang chọn critic rõ ràng.
- Bước 3: Sửa catalog UI thành “Phân tích từng đoạn, kiểm tra đầu ra”, tái sinh nguồn web/Qt/Android đồng nhất.
- Bước 4: Thêm chương giả lập 11 đoạn/3 batch trên ProjectDB thật; kiểm số request, reopen, không ledger critic khi tắt và opt-in vẫn có 3 critic. Đang chạy test liên quan.
- Bước 5: Cập nhật ANALYSIS_DISAGREEMENT_POLICY, VRAM_AND_CONTEXT, PIPELINE_OVERVIEW, TEST_REPORT và invariant AGENTS; dẫn số speed3, không chép truyện.
- Bước 6 sau sửa: implementation hash = cc5448a5595d17d8a5f0b3628debcadfe046113a68215a0a7b13d6ee463c2045. Hash đổi bình thường trên nhánh dev, không sửa production.
- Xác minh: regression mới 5 passed/0 failed; UI catalog 5980 keys/5 outputs/0 stale; compileall abook/tests/scripts và lint E9,F63,F7,F82 qua. Lần test liên quan đầu 1217 passed/4 failed do setup test mới dùng replace_chapter_segments lên chương đã có dữ liệu và control sai; đã sửa fixture, 5/5 qua và đang chạy lại toàn nhóm.
- Đang chạy toàn bộ pytest tests với CUDA_VISIBLE_DEVICES=-1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1; mọi request analysis trong regression dùng fake HTTP, không LLM/GPU thật.
- Sửa môi trường test: npm ci --ignore-scripts --no-audit --no-fund theo package-lock (không đổi lockfile). Lượt liên quan trước cài có 1234 passed/1 failed vì thiếu typescript; kiểm lại UI + supervisor 25 passed/0 failed.
- Script runner được thêm guard __main__ cho Windows multiprocessing; dừng đúng cây tiến trình của lượt full đầu bị kẹt, không tác động tiến trình ứng dụng. Lượt full có guard đang chạy lại.
- Test liên quan cuối: 1235 passed/0 failed trong 261,94 giây (config, regression mới, analysis_required, analysis_replay, database_safety, quality_policy, ui_strings, npc_local_chapter_scope).
- AST analysis.py trùng base 4eae194b2: critic opt-in/gate không đổi hành vi. Hash sau đo lại vẫn cc5448a5595d17d8a5f0b3628debcadfe046113a68215a0a7b13d6ee463c2045.
- Bước 4 hoàn tất: toàn bộ _internal/tests: 14926 passed/2 failed/0 errors/19 skipped/298 warnings trong 4378.69 giây.
- Lỗi lượt full: guard phát hiện đường dẫn riêng tư trong artifact/script tạm; báo cáo parity UI chưa sinh lại sau đổi chữ. Đã chuyển artifact ra thư mục kết quả và sinh lại UI_PARITY.md/UI_PARITY_QT.md. Rerun guard + hai kiểm tra parity: 3 passed/0 failed. Không sửa luật guard hay code sản phẩm để né kiểm tra.
- Bước 7: Đã rà diff, hash và scope; chuẩn bị commit tiếng Anh với trailer Co-Authored-By theo yêu cầu. Không push/merge/phát hành.

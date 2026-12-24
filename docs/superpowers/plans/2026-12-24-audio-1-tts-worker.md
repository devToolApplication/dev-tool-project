# Audio 1: Worker đọc lô nhiều chương

**Goal:** `tools/tts-worker` nhận `n` chương, đọc song song trên GPU, trả MP3 từng chương.
**Spec:** `../specs/2026-12-24-chapter-audio-design.md` §5.3. Hợp đồng: `2026-12-24-audio-0-overview.md`.
**Test:** `cd tools/tts-worker && python -m pytest -q` (engine giả).

### Task 1: API theo lô
**Files:** `app/main.py`, `tests/test_api.py`
**Produces:** `Engine.synthesize_batch(texts: list[str], voice: str | None) -> list[np.ndarray]` (thay `synthesize`);
`group_by_voice(contents, chunk=64) -> list[tuple[voice, list[(content_index, item_index, text)]]]`.
Giới hạn: 1..50 content, id `^[A-Za-z0-9._-]{1,128}$` không trùng, mỗi content ≤ 100 000 ký tự, `text` có chữ hoặc số
(đoạn chỉ dấu câu bị bỏ; content rỗng sau khi bỏ → 422). Bỏ dạng `{text, voice}` cũ.

- [ ] Viết test đỏ:
  - `test_batch_returns_one_mp3_per_content`: 2 content → 2 MP3 khác nhau, `status == "done"`.
  - `test_engine_called_per_voice_across_contents`: giọng A,B,A,B trên 2 content → engine nhận đúng 2 lời gọi, mỗi lời một giọng.
  - `test_audio_keeps_item_order`: engine giả trả biên độ theo text → MP3/PCM đúng thứ tự gốc.
  - `test_failed_voice_call_fails_only_its_contents`.
  - `test_rejects`: 0 content, 51 content, id trùng, giọng lạ, quá dài → 422.
- [ ] Chạy, thấy đỏ. Cài đặt: ghép PCM từng content, nghỉ 0,45 s giữa các đoạn, ffmpeg → MP3 64k.
- [ ] Test xanh, commit.

### Task 2: `/v1/status`
**Files:** `app/main.py`, `tests/test_api.py`
- [ ] Test đỏ `test_status_reports_busy_pending_and_accepted_jobs` (engine giả chặn bằng `threading.Event`):
  đang chạy `{busy:true, pending:0, acceptedJobs:1}`; xong `busy:false`. Không khoá → 401.
- [ ] Cài đặt, xanh, commit.

### Task 3: VieNeu theo lô, chứng chỉ từ môi trường, cài trên máy trống
**Files:** `app/engine.py`, `start.sh`, `requirements-gpu.txt` (mới, `vieneu[cuda]==3.9.1`), `install.sh` (mới), `README.md`
- `synthesize_batch` gọi `model.infer_batch(texts, voice=preset, batch_size=int(TTS_GPU_BATCH or 32))`.
- `start.sh`: nếu có `TTS_CERT_PEM_B64` và `TTS_KEY_PEM_B64` thì giải mã vào `CERT_DIR` (quyền 600), không tự sinh.
- `install.sh`: cài `ffmpeg openssl`, chọn requirements theo `nvidia-smi`, rồi `exec sh start.sh`.
- [ ] Chạy thật trên máy phiên (CPU): lô 2 chương ngắn, 2 giọng, qua HTTPS với chứng chỉ truyền bằng biến môi trường.
  Expected: hai MP3 nghe được, `/v1/status` đúng.
- [ ] Commit, push. Ghi commit id này để làm mặc định cho script cấu hình máy (file 2).

GPU chưa kiểm được ở bước này; kiểm ở bước thử thật cuối file 2.

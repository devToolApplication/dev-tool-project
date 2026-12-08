# T6 — AI job, thảo luận, chart, realtime, P3 (file `40-ai-job-backend.md`, tiền tố AI)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T4 và T5 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md`, `discussion.md`, `chart.md`
- `docs/superpowers/plans/2026-12-04-tradebot-p3-ai.md` (Task 1–13)

**Phạm vi:**
- Review AI (API-002):
  - tạo review kèm bằng chứng;
  - `EvidenceValidator` từ chối bằng chứng trỏ tới lệnh, nhóm hay cửa sổ không tồn tại;
  - nhiều phiên bản review, `latest`.
- Thảo luận (API-003):
  - tạo luồng với từng loại anchor (RUN, REVIEW_ITEM, LOSS_GROUP, TRADE, WINDOW, INSTRUMENT);
  - trả lời → `AWAITING_AI`;
  - resolve tạo ghi chú;
  - reopen;
  - chuyển trạng thái sai → lỗi;
  - `/threads/awaiting-ai`.
- Ghi chú (API-004): OPERATOR sửa hoặc xoá ghi chú của mình, không đụng được của người khác; ADMIN sửa hoặc xoá mọi ghi chú.
- AI job:
  - tạo cho từng loại (`REVIEW_RUN`, `REPLY_THREADS`, `EXPLORE_IDEA`, `DRAFT_RULE`, `COMPARE_RUNS`), quyền theo loại (`AI_JOB_TYPE_FORBIDDEN`);
  - trùng `targetKey` → 409 `AI_JOB_ALREADY_RUNNING` kèm `data.jobId`;
  - ngân sách EXPLORE > 200 → 422;
  - playbook ACTIVE mới nhất;
  - runner claim qua `dispatchingUntil` (hai pod không gửi trùng).
- Guard:
  - ghi `ai_job_logs` (seq, method, path, status, elapsedMs, createdRefs);
  - từ chối thì có `rejected.code`;
  - đếm lời gọi và backtest so với giới hạn.
- Callback, dừng, quá giờ:
  - callback COMPLETED với output đúng hoặc sai `outputSchema`;
  - callback sai `azp`;
  - stop → cancel bên ai-agent-mcrs, huỷ run QUEUED của job, guard chặn tiếp;
  - stop job đã kết thúc → 409;
  - callback đến sau STOPPED chỉ lưu `lateResult`;
  - quá giờ → `TIMED_OUT`.
- STOMP:
  - CONNECT không token bị từ chối;
  - VIEWER nhận `/topic/signals`, `/topic/ai-jobs`, `/topic/ai-jobs.{id}`, `/topic/candles.live.{id}`;
  - payload đúng như plan.
- Chart (API-010):
  - candles (tối đa 5000 nến, cờ `incomplete`);
  - indicators (5 loại spec, spec sai → `INDICATOR_SPEC_INVALID`, giá trị EMA trùng với evaluator);
  - overlays, signals.
- Ops overview `GET /v1/admin/ops/overview`: đủ 5 khối, OPERATOR được, VIEWER bị 403.
- Luồng thật (đánh dấu rõ): `REVIEW_RUN` trên run walk-forward thật, có agent thật, review có bằng chứng bấm được; dừng giữa chừng.

**Output:**
- `docs/superpowers/test-cases/tradebot/40-ai-job-backend.md`;
- playbook, thread, job mẫu trong mục "40" của `02-test-data.md`;
- điền cột TC trong `99-traceability.md`.

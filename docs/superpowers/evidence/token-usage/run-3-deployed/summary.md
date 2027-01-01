# Token usage deployed E2E

- Overall: PASS
- Started: 2027-01-01T19:57:21.041Z
- Finished: 2027-01-01T19:57:53.774Z
- Web URL: https://devtool.169.58.153.62.nip.io/ai-agent/token-usage
- SDK API: https://api.169.58.153.62.nip.io/ai-agent-sdk-service
- MCRS API: https://api.169.58.153.62.nip.io/ai-agent-mcrs
- 7-day range (Vietnam time): 2026-12-27..2027-01-02
- 91-day range: 2026-10-04..2027-01-02
- Blocked unsafe requests: 0

## Results
- D-01: PASS — 401/403/200 and 400 for 91 days; 7 consecutive rows 2026-12-27..2027-01-02 with required keys.
- D-02: PASS — Published diagram auth statuses 401/403/200; GET list selected flow translation.chapter.
- D-03: PASS — Title/menu, translated strings, API total or empty state, console errors and 375px overflow checked; blocked writes=0.

## Evidence
- `logs/requests.jsonl` and `logs/browser.log` contain redacted records only.
- Browser tokens, cookies, passwords, and browser storage are not saved.

## Deploy
- sdk #181 (47cc5b8), mcrs #216 (107bc8b), web #159 (7e35873, image 7e35873-159, deployment 1/1 ready).
- Mốc quay lại: sdk #180, mcrs #215, web #158.

## Đối chiếu Mongo thật (chỉ đọc, ai-agent-mcrs.ai_task_runs, nhóm theo created_at giờ Việt Nam)
Sáu ngày 2026-12-27..2027-01-01 khớp bảng trên màn ở số task, vào mới, từ cache, đầu ra.

## Chưa có
- Bảng theo bước trống: run cũ chưa nạp usageContext; chưa có run mới nào sau khi deploy.

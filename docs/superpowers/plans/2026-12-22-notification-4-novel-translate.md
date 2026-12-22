# Plan 4/5: `novel-translate-service` gửi sự kiện, web bỏ polling 2 giây

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tiến trình dịch cập nhật bằng sự kiện; chương xong, lỗi hoặc bị chặn thì lên chuông.

**Architecture:** Port `ToolEventPublisher`, cài đặt HTTP bằng `createApiClient` như `agentSdkClient.ts`. `PipelineService` gọi port sau khi đã lưu trạng thái.

**Spec:** `docs/superpowers/specs/2026-12-22-notification-center-design.md` (mục 7). **Cần plan 3** (hợp đồng `ToolEvent` nằm ở đó).

**Repo:** `novel-translate-service`, `dev-tool-web`. Nhánh đề xuất `feature/20261222_notification`; hỏi trước khi tạo.

## Global Constraints

- Gửi bất đồng bộ, tối đa 3 lần, hỏng thì log và bỏ. Không bao giờ làm lỗi hay chậm pipeline.
- `resource`: `{ kind: 'translation.pipeline', id: pipelineId }`. `eventId`: `randomUUID()`, giữ nguyên qua các lần retry.
- `type`: `translation.pipeline.changed` (không `notify`) hoặc `translation.pipeline.finished` (có `notify`).
- Thiếu `TOOL_MCRS_BASE_URL` thì không gửi, service vẫn chạy.

## Review Focus

1. QA FAIL rồi tự sửa (EDIT): chưa phải kết thúc, không được báo lỗi (Task 1).
2. Job treo bị `reconcileTimeouts` đóng: phải báo lỗi (Task 1).
3. Callback gửi lại (agent retry): không lên chuông hai lần (Task 1).
4. Sự kiện kết thúc đến khi web mất kết nối: nối lại phải thấy trạng thái xong (Task 2).
5. `tool-mcrs` treo, không trả lời: callback vẫn trả 204 ngay (Task 1).

---

### Task 1: publisher và điểm phát

**Files:**
- Create: `src/modules/translation-job/domain/toolEventPublisher.ts` (port), `src/integrations/tool-mcrs/httpToolEventPublisher.ts`
- Modify: `src/modules/translation-job/application/pipelineService.ts` (dep `events: ToolEventPublisher`), `src/app.ts`, `cicd/k8s/k8s-configmap.yaml` (`TOOL_MCRS_BASE_URL=http://tool-mcrs/tool-mcrs`), `.env.example` nếu có
- Test: `src/integrations/tool-mcrs/httpToolEventPublisher.test.ts`, `application/pipelineService.events.test.ts`

**Interfaces (Produces):**

```ts
export interface ToolEventPublisher { publish(event: ToolEvent): void; } // không ném, không await
export function createHttpToolEventPublisher(config: { baseUrl: string; credentials: ClientCredentials; fetcher?: typeof fetch; retryDependencies?: RetryPolicyDependencies }): ToolEventPublisher;
```

`notify`: `{ severity, titleKey: 'notification.translation.finished|failed|blocked', params: { chapter }, link }`; `link` là route chi tiết truyện của web (lấy đúng path trong `dev-tool-web` `features/novel-translate` routes, thay id).

- [ ] **Step 1: Test fail:** publisher: `POST /v1/internal/events` với Bearer; `publish` trả về ngay khi fetcher không bao giờ resolve; 500 cả 3 lần → log, không ném, cùng `eventId`; `baseUrl` rỗng → không gọi. Pipeline (fake publisher): mỗi lần job được tạo hoặc đóng → một `changed`; `MEMORY_EXTRACT` PASSED → `finished` `success`; `NARRATE` PASSED → `finished` `success`; TRANSLATE FAILED → `error`; BLOCKED → `error` với key `blocked`; QA FAILED còn lượt sửa → không có `finished`; QA FAILED hết lượt → `finished` `error`; `startStage` không khởi động được → `finished` `error`; callback lặp → không sự kiện mới; `reconcileTimeouts` → `error`; publisher ném lỗi giả → `handleCallback` vẫn thành công.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Cài đặt. Phát `finished` tại: nhánh `outcome !== "PASSED"` khi không chuyển sang EDIT; nhánh `MEMORY_EXTRACT`; nhánh `next === undefined`; `catch` của `startStage`; `reconcileTimeouts`. Phát `changed` sau `jobRepo.create` và sau `finishIfRunning`.
- [ ] **Step 4:** `npm run typecheck && npm test` → PASS. **Step 5:** commit `feat: publish pipeline events to tool-mcrs`.

### Task 2: web bỏ polling

**Files (`dev-tool-web`):**
- Modify: `features/novel-translate/stores/translation-pipeline.store.ts` + spec; `pages/novel-detail/*` (nút làm mới khi socket không `connected`)

**Interfaces (Consumes):** `ResourceRefreshService.watch('translation.pipeline', () => pipelineId)`, `NOTIFICATION_SOCKET.status`.

- [ ] **Step 1: Spec fail:** xoá test polling; `POLL_INTERVAL_MS` không còn; sau `trigger` gọi `getStatus` đúng 1 lần, không gọi thêm khi chạy đồng hồ giả 60 giây; mỗi lô sự kiện → 1 lần `getStatus`; lô có `translation.pipeline.finished` → `finished` tăng 1 và ngừng theo dõi; lô `[]` (nối lại) mà `isPipelineTerminal(status)` → `finished` tăng 1; phương thức `refreshNow()` tải lại; lỗi `getStatus` → `error`.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt: đăng ký `watch` **trước** lần `getStatus` đầu; `stopPolling` đổi tên `stopWatching`, bỏ `doneReadings`.
- [ ] **Step 4:** `npm run test && npm run lint && npm run typecheck` → PASS. **Step 5:** commit.
- [ ] **Step 6 (cần người dùng):** deploy service trước, web sau.

## Đối chiếu checklist review

- [ ] Port trong `domain`, HTTP trong `integrations/`, `PipelineService` không biết HTTP.
- [ ] Test lỗi và timeout của lời gọi ngoài; `npm test` pass.
- [ ] Secret không vào ConfigMap; web có spec, chữ qua i18n.

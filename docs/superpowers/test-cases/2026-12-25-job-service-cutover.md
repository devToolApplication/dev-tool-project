# Runbook cutover job-service sang core-lib

Nhánh `feature/20261225_job_service_core_lib` ở 4 repo: `develop-tool-nodejs-core-lib`, `job-service`, `dev-tool-web`, `server-install`.
Mọi `<...>` bên dưới phải thay bằng giá trị thật. Không in, không dán giá trị secret vào chat, ticket hay file trong repo.

**Trạng thái:** chưa diễn tập trên dữ liệu thật. Phần Diễn tập chưa đạt thì không mở cửa sổ cutover.

## Lưu ý trước cutover (từ định nghĩa job thật, 2026-12-25)

- 5 job nhúng credential Keycloak trong job. Bản đang chạy trên production **không hỗ trợ**, nên chúng đang `FAILED` (`Unsupported auth type`).
- Migration chuyển credential thành Secret (`job-auth-<clientId>-<hash>`), đổi job sang `SECRET_REF`, không tắt job. Sau cutover job đang bật `AI_TASK_RECOVERY` sẽ **bắt đầu chạy thật**. Chưa muốn thì tắt trước.
- Client secret từng nằm dạng thô trong `job_configs` (có thể cả trong audit log và bản dump): nên đổi (rotate) client secret của các client này sau cutover.
- `KOC_DISCOVERY_WORKFLOW_CONTINUOUS` (timeout 2 giờ) đã được xóa mềm trên production ngày 2026-12-25 theo yêu cầu. Giới hạn còn lại: bản mới hỏng với job có timeout trên 300.000 ms (không job nào còn lại vượt mức này); đừng nạp thẳng job như vậy vào DB.
- `job_runs` có run `RUNNING` kẹt từ trước, nên bước "không còn run RUNNING" chỉ cần chắc không có run nào đang thực sự chạy.

## Kết quả dry-run dự kiến (suy ra từ dữ liệu production, chưa chạy thật)

- `convertedJobs`: 5 job dùng credential nhúng (`AI_AGENT_JOB_KOC_PHASE1/2/3`, `AI_TASK_RECOVERY`, và job KOC đã xóa mềm). `blockers` rỗng.
- `problems`: 3 secret không giải mã được bằng khóa nào đang biết: `trade_bot_secret`, `KEYCLOAK_DEV_TOOL_SERVICE_AUTH`, `codex-live-quant-token-...`. Không job đang bật hay service target nào dùng chúng (chỉ job quant đã tắt dùng secret codex). Vì có `problems` nên lệnh thoát mã 1, nhưng `--apply` vẫn ghi phần còn lại. Còn khóa cũ thì truyền `JOB_LEGACY_ENCRYPTION_KEY`; không còn thì nhập lại hoặc xóa 3 secret đó.
- Pod production không đặt `SECRET_ENCRYPTION_KEY`; `job-service-keycloak` đang mã hóa bằng khóa mặc định công khai trong mã nguồn. Migration mã hóa lại; nên rotate client secret của nó.

## 0. Trước đó: publish core 1.5.0

1. Merge nhánh core-lib, chạy workflow `Publish core packages` (`workflow_dispatch`).
2. Trong `job-service`: sinh lại lockfile rồi commit. Lockfile hiện tại đã bỏ `resolved`/`integrity` của các gói core vì được cài từ registry cục bộ.

```bash
rm -rf node_modules package-lock.json && npm install
```

```bash
npm run typecheck && npm test && npm run lint && npm run build && npm run arch:check
```

## 1. Chuẩn bị

1. Liệt kê **tên key** (không in giá trị):

```bash
kubectl describe secret job-service-secret -n <namespace>
```

```bash
kubectl describe secret keycloak-secret -n <namespace>
```

2. Nếu có `SECRET_ENCRYPTION_KEY` cũ (ở secret hoặc env của deployment): khi chạy migration, đặt giá trị đó vào `JOB_LEGACY_ENCRYPTION_KEY`.
3. Nếu có `KEYCLOAK_ISSUER_URI`: so với `OAUTH2_ISSUER_URI` trong `cicd/k8s/config.env`. Bản cũ ưu tiên biến này.
4. Xác nhận secret `elastic-ca` và `redis-secret`, `mongodb-secret`, `elastic-log-secret` có trong namespace. Bản mới kiểm TLS tới Elasticsearch.
5. Áp chart `4.jenkins-agent` của `server-install` (chưa render bằng cluster thật).
6. Kiểm pipeline chung của Jenkins gắn tag image theo commit (TC-B9-03, chưa kiểm được từ repo).
7. Ghi lại image tag đang chạy của job-service và web, và lưu manifest hiện tại:

```bash
kubectl get deploy,svc,ingress,configmap -n <namespace> -o yaml > job-service-before.yaml
```

## 2. Diễn tập (trước cửa sổ)

Chạy từ một máy có Node 24, đã checkout nhánh mới của `job-service`. Dùng DB riêng, không dùng DB đang chạy.

```bash
npm ci && npm run build
```

1. Dump DB thật và restore sang DB diễn tập:

```bash
mongodump --uri "$PROD_URI" --db job-service --archive=job-service.archive
```

```bash
mongorestore --uri "$REHEARSAL_URI" --archive=job-service.archive --nsFrom 'job-service.*' --nsTo 'job-service-rehearsal.*'
```

2. Đặt `MONGODB_URI`, `MONGODB_DB=job-service-rehearsal`, `JOB_SECRET_ENCRYPTION_KEY` (và `JOB_LEGACY_ENCRYPTION_KEY` nếu có) trong shell, rồi dry-run:

```bash
npm run migrate:standard
```

Đọc kết quả JSON:

| Trường | Ý nghĩa | Việc phải làm |
|---|---|---|
| `blockers` | job chặn việc ghi; có một mục thì `--apply` không ghi gì | sửa dữ liệu rồi chạy lại |
| `problems` | secret không giải được hoặc không hỗ trợ | tạo lại secret đó sau cutover |
| `disabledJobs` | job sẽ bị tắt | xác nhận chấp nhận được |
| `convertedJobs` | job được chuyển credential sang Secret | kiểm danh sách đúng |
| `strippedHeaders` | header vẫn lưu nhưng không được gửi đi | kiểm job có phụ thuộc không |

Lệnh trả exit code 1 khi `problems` hoặc `blockers` không rỗng.

3. Ghi thật, rồi chạy lại lần nữa (lần hai không được đổi gì: `reencrypted` bằng 0):

```bash
npm run migrate:standard -- --apply
```

```bash
npm run migrate:standard -- --apply
```

4. Chạy bản mới trỏ vào DB diễn tập với `JOB_SCHEDULER_ENABLED=false`, kiểm mở được danh sách job, service, secret.
5. Thử đường lùi: `mongorestore --drop` từ archive vào DB diễn tập.

Kết quả diễn tập (điền sau khi chạy): _chưa chạy_.

## 3. Cutover

1. Thêm khóa mã hóa mới vào secret đang chạy. **Không** `kubectl apply` file mẫu `job-service-secret.yaml`: file để giá trị rỗng nên sẽ xóa client secret.

```bash
kubectl patch secret job-service-secret -n <namespace> --type merge -p "{\"stringData\":{\"JOB_SECRET_ENCRYPTION_KEY\":\"$(openssl rand -base64 32)\"}}"
```

Lưu khóa này ở nơi an toàn. Mất khóa thì không giải được secret trong DB. Giữ nguyên `API_TOKEN` để còn rollback.

2. Kiểm không còn run `RUNNING` trong `job_runs`.
3. Dừng job-service, xác nhận hết pod:

```bash
kubectl scale deploy/job-service -n <namespace> --replicas=0
```

```bash
kubectl get pods -n <namespace> -l app.kubernetes.io/name=job-service
```

4. Dump:

```bash
mongodump --uri "$PROD_URI" --db job-service --archive=job-service-cutover.archive
```

5. Với `MONGODB_DB=job-service`: dry-run, đọc kết quả như phần Diễn tập, rồi `--apply`. Khóa `JOB_SECRET_ENCRYPTION_KEY` phải **đúng là khóa vừa patch**.
6. Deploy job-service, rồi web, rồi theo dõi:

```bash
kubectl rollout status deploy/job-service -n <namespace>
```

## 4. Kiểm sau deploy

- Pod Ready; log có `JOB_SCHEDULER` với `enabled: true`.
- Web mở được màn service và màn secret.
- Chạy tay một job:

```bash
curl -X POST "https://<host>/job-service/v1/admin/job-configs/<code>/actions/run" -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: cutover-1"
```

- `tradebot-tick` chạy đúng một lần mỗi lịch.
- Log vào index `logs-job-service-default`.

## 5. Khi rollout hỏng

Pipeline tự `rollout undo` về **code cũ trên dữ liệu đã chuyển**; code cũ không giải được secret mới. Ngay lập tức:

```bash
kubectl scale deploy/job-service -n <namespace> --replicas=0
```

Xác nhận hết pod, rồi chọn: sửa và deploy lại, hoặc rollback đầy đủ.

## 6. Rollback đầy đủ

1. Scale 0, xác nhận hết pod.
2. Khôi phục dữ liệu:

```bash
mongorestore --uri "$PROD_URI" --drop --archive=job-service-cutover.archive
```

3. Áp lại Deployment, ConfigMap, Service, Ingress từ `job-service-before.yaml` (`rollout undo` không trả lại Service, Ingress, Secret).
4. Deploy lại image tag cũ của job-service và web.

Các run phát sinh sau khi mở lại sẽ mất.

## Giới hạn đã biết

- Phản hồi 401 không có header của `helmet`: core không cho gắn middleware trước lớp xác thực.
- `/v1/quant-backtest` và `/internal/v1` đã bỏ; nơi nào còn gọi sẽ nhận lỗi.

# server-install: cấu hình realm Keycloak dạng code cho tradebot — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đưa role, group, client Keycloak của tradebot vào repo `server-install` và áp bằng `./install.sh <cụm> --keycloak-realm`, kèm Secret cho tradebot và `tradebot-mcp`.

**Architecture:** File realm (YAML, không chứa secret) ở `platform/110-keycloak/realm/`. `install.sh` thêm chế độ `--keycloak-realm`: áp Secret ở namespace `authentication`, tạo ConfigMap từ thư mục realm, chạy Job `keycloak-config-cli` (đăng nhập bằng client `realm-config-cli`, không dùng admin) với `IMPORT_MANAGED_*=no-delete`. Kiểm tra trong `--validate-only` và test bash giả lập `kubectl`.

**Tech Stack:** Bash, kubectl, `adorsys/keycloak-config-cli`, Keycloak (Helm Bitnami `24.7.6`), test bash tự viết (`tests/install-test.sh`).

**Spec:** `docs/superpowers/specs/tradebot/server-install.md`. Rule: `docs/standards/rules/be-keycloak-authorization-rules.md` mục 2, 3, 6, 7, 10; `docs/standards/rules/deployment-k8s-rules.md` mục 4.

**Nhánh:** `feature/20261202_tradebot_service` trong `infra/server-install` (hiện đang ở `feature/20261204_k8s_deployment_migration`: tạo nhánh mới từ nhánh đó nếu plan k8s chưa merge).

## Global Constraints

- Không file nào trong `platform/110-keycloak/realm/` chứa giá trị secret; chỉ `${TÊN_BIẾN}`.
- File secret thật `clusters/<cụm>/secrets/**/*-secret.env` bị Git bỏ qua; không commit. Các file `*.yaml` secret đang nằm untracked trong `clusters/devtool-vps/secrets/dev-tool-application/` không được `git add`.
- `install.sh` không in giá trị secret, kể cả khi chạy `bash -x` (giữ cơ chế `disable_xtrace`).
- Áp realm idempotent; không xoá role/group/client tạo tay (`no-delete`).
- Không dùng `KEYCLOAK_ADMIN*` (đã bị `validate_secret_file` chặn).
- `bash -n install.sh tests/install-test.sh` và `bash tests/install-test.sh` pass.

## Review Focus

1. `keycloak-config-cli` ghi đè danh sách role service account của client đã có (`ai-agent-mcrs`, job-service) làm mất role cũ → phải liệt kê đủ role hiện có. Task 3.
2. Biến `${…}` trong realm không có trong `keycloak-clients-secret.env` → Job lỗi giữa chừng; `--validate-only` phải bắt trước. Task 2.
3. Job cũ cùng tên còn tồn tại làm `kubectl apply` thất bại → xoá Job cũ trước khi tạo. Task 4.
4. Token `trade-bot-ai` có `TRADE_BOT_SERVICE` do gán nhầm → kiểm tra claim sau khi áp. Task 6.
5. `aud` thiếu `trade-bot-mcrs` trong token người dùng `dev-tool-web` → frontend nhận 401. Task 3, Task 6.

---

### Task 1: Khung thư mục realm và README

**Files:**
- Create: `platform/110-keycloak/realm/README.md`
- Create: `platform/110-keycloak/realm/roles/trade-bot.yaml`
- Create: `platform/110-keycloak/realm/roles/ai-agent.yaml`
- Create: `platform/110-keycloak/realm/groups/trade-bot.yaml`

- [ ] **Step 1: Kiểm tra role đang có trên cụm**

Run (người có quyền admin chạy tay, chỉ đọc): `kubectl --context devtool-vps -n authentication exec deploy/keycloak -- /opt/bitnami/keycloak/bin/kcadm.sh get roles -r develop_tool_realm --fields name` (sau khi `kcadm.sh config credentials`).
Expected: danh sách role; ghi lại xem đã có `AI_AGENT_SERVICE`, `AI_SDK_SERVICE` chưa. Có rồi thì vẫn khai báo trong file (no-delete, cập nhật mô tả).

- [ ] **Step 2: Viết file role**

```yaml
# platform/110-keycloak/realm/roles/trade-bot.yaml
realm: develop_tool_realm
roles:
  realm:
    - name: TRADE_BOT_VIEWER
      description: Xem mọi màn hình tradebot trừ Vận hành
    - name: TRADE_BOT_OPERATOR
      description: Comment, chốt luồng, vận hành runtime, AI job loại review
      composite: true
      composites:
        realm: [TRADE_BOT_VIEWER]
    - name: TRADE_BOT_ADMIN
      description: Sửa cấu hình, duyệt/tắt setup, quản lý coin
      composite: true
      composites:
        # trade_bot_admin là role cũ, giữ làm con trong thời gian chuyển (trade-bot-mcrs-migration.md 4.3)
        realm: [TRADE_BOT_OPERATOR, trade_bot_admin]
    - name: TRADE_BOT_AI
      description: MCP server tradebot-mcp gọi thay agent, client trade-bot-ai (ADR-001)
    - name: TRADE_BOT_SERVICE
      description: Service khác gọi /v1/internal/** của tradebot
```

```yaml
# platform/110-keycloak/realm/roles/ai-agent.yaml
realm: develop_tool_realm
roles:
  realm:
    - name: AI_AGENT_SERVICE
      description: Service khác gọi /v1/internal/** của ai-agent-mcrs
    - name: AI_SDK_SERVICE
      description: ai-agent-mcrs gọi /v1/internal/** của ai-agent-sdk-service
```

```yaml
# platform/110-keycloak/realm/groups/trade-bot.yaml
realm: develop_tool_realm
groups:
  - name: trade-bot-viewers
    realmRoles: [TRADE_BOT_VIEWER]
  - name: trade-bot-operators
    realmRoles: [TRADE_BOT_OPERATOR]
  - name: trade-bot-admins
    realmRoles: [TRADE_BOT_ADMIN]
```

Nếu role `trade_bot_admin` không tồn tại trên cụm thì bỏ khỏi `composites` (config-cli báo lỗi khi composite trỏ tới role không có).

- [ ] **Step 3: Viết README**

`platform/110-keycloak/realm/README.md` gồm: mục đích (rule mục 6, 10); cách thêm role/client (sửa file + PR, mỗi role service account có comment lý do); cách áp (`./install.sh <cụm> --keycloak-realm`); bootstrap client `realm-config-cli` (Task 2 Step 1); quy tắc: không ghi secret, gán người vào group làm trên giao diện.

- [ ] **Step 4: Commit**

```bash
git add platform/110-keycloak/realm
git commit -m "feat(keycloak): add trade-bot roles and groups as code"
```

### Task 2: Kiểm tra realm trong `--validate-only`

**Files:**
- Modify: `install.sh` (hàm `validate_realm_files`, chế độ mới)
- Modify: `tests/install-test.sh`
- Create: `clusters/devtool-vps/secrets/authentication/keycloak-clients-secret.env.example`
- Create: `clusters/devtool-vps/secrets/authentication/realm-config-cli-secret.env.example`

**Interfaces:**
- Produces: `validate_realm_files <realm_dir> <clients_secret_file>`: lỗi `REALM_VARIABLE_MISSING name=<VAR>` khi biến trong realm không có trong file secret; lỗi `REALM_SECRET_LITERAL file=<f>` khi phát hiện khoá `secret:` có giá trị không phải `${…}`.

- [ ] **Step 1: Bootstrap (làm tay một lần, ghi vào README)**

Trên giao diện admin Keycloak, realm `develop_tool_realm`: tạo client `realm-config-cli`, Client authentication bật, Service accounts bật, Standard flow tắt. Tab Service account roles: client `realm-management` → `manage-realm`, `manage-clients`, `manage-users`, `view-realm`. Ghi client secret vào `clusters/devtool-vps/secrets/authentication/realm-config-cli-secret.env` (không commit):

```
KEYCLOAK_CONFIG_CLI_CLIENT_ID=realm-config-cli
KEYCLOAK_CONFIG_CLI_CLIENT_SECRET=<giá trị>
```

- [ ] **Step 2: Viết test thất bại**

Thêm vào `tests/install-test.sh`, trước dòng `printf 'TEST_OK …'`:

```bash
AUTH_DIR="$WORK_DIR/clusters/devtool-vps/secrets/authentication"
REALM_DIR="$WORK_DIR/platform/110-keycloak/realm"
mkdir -p "$AUTH_DIR" "$REALM_DIR/clients"
printf 'KEYCLOAK_CONFIG_CLI_CLIENT_ID=realm-config-cli\nKEYCLOAK_CONFIG_CLI_CLIENT_SECRET=fixture-value\n' > "$AUTH_DIR/realm-config-cli-secret.env"
printf 'TRADE_BOT_MCRS_CLIENT_SECRET=fixture-value\n' > "$AUTH_DIR/keycloak-clients-secret.env"
printf 'TEST_SECRET_VALUE=fixture-value\n' > "$FIXTURE"

printf 'clients:\n  - clientId: trade-bot-mcrs\n    secret: ${TRADE_BOT_MCRS_CLIENT_SECRET}\n' > "$REALM_DIR/clients/trade-bot-mcrs.yaml"
realm_ok="$("$WORK_DIR/install.sh" devtool-vps --validate-only)"
[[ "$realm_ok" == *"REALM_VALIDATION_OK files=1"* ]]

printf 'clients:\n  - clientId: trade-bot-ai\n    secret: ${TRADE_BOT_AI_CLIENT_SECRET}\n' > "$REALM_DIR/clients/trade-bot-ai.yaml"
if missing_out="$("$WORK_DIR/install.sh" devtool-vps --validate-only 2>&1)"; then
  printf 'TEST_FAILED case=realm_variable_missing\n' >&2; exit 1
fi
[[ "$missing_out" == *"REALM_VARIABLE_MISSING name=TRADE_BOT_AI_CLIENT_SECRET"* ]]
rm "$REALM_DIR/clients/trade-bot-ai.yaml"

printf 'clients:\n  - clientId: leak\n    secret: plain-text\n' > "$REALM_DIR/clients/leak.yaml"
if leak_out="$("$WORK_DIR/install.sh" devtool-vps --validate-only 2>&1)"; then
  printf 'TEST_FAILED case=realm_secret_literal\n' >&2; exit 1
fi
[[ "$leak_out" == *"REALM_SECRET_LITERAL"* ]]
[[ "$leak_out" != *"plain-text"* ]]
rm "$REALM_DIR/clients/leak.yaml"
```

Sửa dòng `TEST_OK` thêm `,realm_ok,realm_variable_missing,realm_secret_literal`.

- [ ] **Step 3: Chạy test, xác nhận lỗi**

Run: `bash tests/install-test.sh`
Expected: FAIL (chưa có `REALM_VALIDATION_OK`).

- [ ] **Step 4: Viết code trong `install.sh`**

```bash
REALM_DIR="$ROOT_DIR/platform/110-keycloak/realm"

validate_realm_files() {
  local realm_dir="$1" clients_secret_file="$2"
  local file var count=0
  declare -A defined=()

  if [[ -f "$clients_secret_file" ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%$'\r'}"
      [[ "$line" =~ ^[A-Z][A-Z0-9_]*= ]] && defined["${line%%=*}"]=1
    done < "$clients_secret_file"
  fi

  shopt -s nullglob globstar
  for file in "$realm_dir"/**/*.yaml; do
    count=$((count + 1))
    # Khoá secret phải trỏ biến, không chứa giá trị (rule Keycloak 10.2).
    if grep -Eq '^[[:space:]]*secret:[[:space:]]*[^$[:space:]]' "$file"; then
      fail "REALM_SECRET_LITERAL" "file=${file#$ROOT_DIR/}"
    fi
    while IFS= read -r var; do
      [[ -n "${defined[$var]+present}" ]] || fail "REALM_VARIABLE_MISSING" "name=$var"
    done < <(grep -oE '\$\{[A-Z][A-Z0-9_]*\}' "$file" | tr -d '${}' | sort -u)
  done
  shopt -u nullglob globstar
  printf 'REALM_VALIDATION_OK files=%s\n' "$count"
}
```

Gọi trong nhánh `--validate-only` (sau `collect_secret_files`), bọc `disable_xtrace`/`restore_xtrace`:

```bash
AUTH_SECRETS_DIR="$CLUSTER_DIR/secrets/authentication"
if [[ -d "$REALM_DIR" ]]; then
  disable_xtrace
  validate_realm_files "$REALM_DIR" "$AUTH_SECRETS_DIR/keycloak-clients-secret.env"
  restore_xtrace
fi
```

Trong test, `ROOT_DIR` của bản copy là `$WORK_DIR`, nên `REALM_DIR` trỏ đúng thư mục giả lập.

Hai file `.env.example` liệt kê đủ khoá với giá trị `<điền giá trị>`.

- [ ] **Step 5: Chạy test**

Run: `bash -n install.sh tests/install-test.sh && bash tests/install-test.sh`
Expected: `TEST_OK cases=…,realm_ok,realm_variable_missing,realm_secret_literal`.

- [ ] **Step 6: Commit**

```bash
git add install.sh tests/install-test.sh clusters/devtool-vps/secrets/authentication/*.env.example
git commit -m "feat(install): validate keycloak realm files"
```

### Task 3: Khai báo client

**Files:**
- Create: `platform/110-keycloak/realm/clients/trade-bot-mcrs.yaml`
- Create: `platform/110-keycloak/realm/clients/trade-bot-ai.yaml`
- Create: `platform/110-keycloak/realm/clients/dev-tool-web.yaml`
- Create: `platform/110-keycloak/realm/clients/ai-agent-mcrs.yaml`
- Create: `platform/110-keycloak/realm/clients/job-service.yaml`

- [ ] **Step 1: Lấy cấu hình hiện có của các client đã tồn tại**

Run (admin chạy tay): `kcadm.sh get clients -r develop_tool_realm -q clientId=ai-agent-mcrs` và `kcadm.sh get users -r develop_tool_realm -q username=service-account-ai-agent-mcrs` rồi `kcadm.sh get-roles -r develop_tool_realm --uusername service-account-ai-agent-mcrs`. Làm tương tự cho client của job-service (tên client ghi trong secret `KEYCLOAK_CLIENT_CREDENTIALS` của job-service) và `dev-tool-web`.
Expected: danh sách role hiện có của từng service account. Ghi lại để liệt kê đủ ở Step 2.

- [ ] **Step 2: Viết file client**

```yaml
# platform/110-keycloak/realm/clients/trade-bot-mcrs.yaml
realm: develop_tool_realm
clients:
  - clientId: trade-bot-mcrs
    name: trade-bot-mcrs
    enabled: true
    publicClient: false
    serviceAccountsEnabled: true
    standardFlowEnabled: false
    directAccessGrantsEnabled: false
    secret: ${TRADE_BOT_MCRS_CLIENT_SECRET}
    protocolMappers:
      - name: audience-ai-agent-mcrs
        protocol: openid-connect
        protocolMapper: oidc-audience-mapper
        config: { included.client.audience: ai-agent-mcrs, access.token.claim: "true", id.token.claim: "false" }
users:
  - username: service-account-trade-bot-mcrs
    serviceAccountClientId: trade-bot-mcrs
    enabled: true
    realmRoles:
      # Gọi POST/GET /v1/internal/sdk/tasks/runs của ai-agent-mcrs để chạy và huỷ AI job.
      - AI_AGENT_SERVICE
```

```yaml
# platform/110-keycloak/realm/clients/trade-bot-ai.yaml
realm: develop_tool_realm
clients:
  - clientId: trade-bot-ai
    enabled: true
    publicClient: false
    serviceAccountsEnabled: true
    standardFlowEnabled: false
    directAccessGrantsEnabled: false
    secret: ${TRADE_BOT_AI_CLIENT_SECRET}
    protocolMappers:
      - name: audience-trade-bot-mcrs
        protocol: openid-connect
        protocolMapper: oidc-audience-mapper
        config: { included.client.audience: trade-bot-mcrs, access.token.claim: "true", id.token.claim: "false" }
users:
  - username: service-account-trade-bot-ai
    serviceAccountClientId: trade-bot-ai
    enabled: true
    realmRoles:
      # tradebot-mcp gọi API cho AI của tradebot thay agent tradebot-analyst. KHÔNG thêm TRADE_BOT_SERVICE.
      - TRADE_BOT_AI
```

```yaml
# platform/110-keycloak/realm/clients/ai-agent-mcrs.yaml  (client đã có: chỉ thêm mapper và role)
realm: develop_tool_realm
clients:
  - clientId: ai-agent-mcrs
    protocolMappers:
      - name: audience-trade-bot-mcrs
        protocol: openid-connect
        protocolMapper: oidc-audience-mapper
        config: { included.client.audience: trade-bot-mcrs, access.token.claim: "true", id.token.claim: "false" }
users:
  - username: service-account-ai-agent-mcrs
    serviceAccountClientId: ai-agent-mcrs
    enabled: true
    realmRoles:
      # <liệt kê đủ role hiện có từ Step 1, mỗi role một comment lý do>
      # Callback AI job: POST /trade-bot-mcrs/v1/internal/ai-jobs/{id}/callback (do ai-agent-sdk-service gửi bằng credentials này).
      - TRADE_BOT_SERVICE
      # Huỷ task: POST /v1/internal/ai/tasks/runs/{taskId}/cancel của ai-agent-sdk-service.
      - AI_SDK_SERVICE
```

`job-service.yaml` làm như `ai-agent-mcrs.yaml`: thêm audience mapper `trade-bot-mcrs` và role `TRADE_BOT_SERVICE` (comment: job `tradebot-tick`). `dev-tool-web.yaml`: chỉ thêm audience mapper `trade-bot-mcrs`.

Nếu `ai-agent-mcrs` chưa có audience mapper `ai-agent-sdk-service` mà spec migration sdk yêu cầu, thêm luôn ở đây.

- [ ] **Step 3: Thêm biến vào file secret thật và kiểm tra**

Sinh secret: `openssl rand -base64 32`. Ghi `TRADE_BOT_MCRS_CLIENT_SECRET`, `TRADE_BOT_AI_CLIENT_SECRET` vào `clusters/devtool-vps/secrets/authentication/keycloak-clients-secret.env`.
Run: `./install.sh devtool-vps --validate-only`
Expected: `REALM_VALIDATION_OK files=8`.

- [ ] **Step 4: Commit**

```bash
git add platform/110-keycloak/realm/clients
git commit -m "feat(keycloak): add tradebot clients and service account roles"
```

### Task 4: Chế độ `--keycloak-realm`

**Files:**
- Create: `platform/110-keycloak/realm/job/keycloak-config-cli.yaml`
- Modify: `install.sh` (chế độ mới, hàm `apply_keycloak_realm`)
- Modify: `tests/install-test.sh`

**Interfaces:**
- Produces: `./install.sh <cụm> --keycloak-realm` in `REALM_APPLIED job=keycloak-config-cli namespace=authentication`; lỗi `REALM_JOB_FAILED` kèm log Job (đã lọc, không có secret).

- [ ] **Step 1: Ghim phiên bản**

Run: `kubectl --context devtool-vps -n authentication get pod -l app.kubernetes.io/name=keycloak -o jsonpath='{.items[0].spec.containers[0].image}'`
Expected: tag Keycloak (ví dụ `26.1.x`). Chọn image `adorsys/keycloak-config-cli:<bản mới nhất>-<cùng major.minor Keycloak>` trên Docker Hub.

- [ ] **Step 2: Viết manifest Job**

```yaml
# platform/110-keycloak/realm/job/keycloak-config-cli.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: keycloak-config-cli
  namespace: authentication
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      securityContext: { runAsNonRoot: true, runAsUser: 1001 }
      containers:
        - name: keycloak-config-cli
          image: adorsys/keycloak-config-cli:<tag từ Step 1>
          env:
            - { name: KEYCLOAK_URL, value: "http://keycloak.authentication.svc.cluster.local" }
            - { name: KEYCLOAK_GRANT_TYPE, value: client_credentials }
            - { name: KEYCLOAK_LOGIN_REALM, value: develop_tool_realm }
            - name: KEYCLOAK_CLIENT_ID
              valueFrom: { secretKeyRef: { name: realm-config-cli-secret, key: KEYCLOAK_CONFIG_CLI_CLIENT_ID } }
            - name: KEYCLOAK_CLIENT_SECRET
              valueFrom: { secretKeyRef: { name: realm-config-cli-secret, key: KEYCLOAK_CONFIG_CLI_CLIENT_SECRET } }
            - { name: IMPORT_FILES_LOCATIONS, value: "/config/*" }
            - { name: IMPORT_VAR_SUBSTITUTION_ENABLED, value: "true" }
            - { name: IMPORT_MANAGED_ROLE, value: no-delete }
            - { name: IMPORT_MANAGED_GROUP, value: no-delete }
            - { name: IMPORT_MANAGED_CLIENT, value: no-delete }
            - { name: IMPORT_MANAGED_CLIENT_SCOPE, value: no-delete }
            - { name: IMPORT_MANAGED_USER, value: no-delete }
            - { name: IMPORT_MANAGED_REQUIRED_ACTION, value: no-delete }
            - { name: IMPORT_REMOTE_STATE_ENABLED, value: "true" }
          envFrom:
            - secretRef: { name: keycloak-clients-secret }
          volumeMounts:
            - { name: realm, mountPath: /config, readOnly: true }
      volumes:
        - name: realm
          configMap: { name: keycloak-realm-config }
```

Đối chiếu tên biến môi trường với tài liệu của đúng phiên bản `keycloak-config-cli` (tên có thể khác giữa các bản, ví dụ bản cũ dùng `IMPORT_VARSUBSTITUTION`). Service Keycloak và cổng lấy từ `kubectl -n authentication get svc`.

- [ ] **Step 3: Viết test thất bại**

Trong `tests/install-test.sh`, mở rộng hàm `kubectl` giả để chấp nhận và ghi log các lệnh: `get namespace authentication`, `create secret generic keycloak-clients-secret …`, `create secret generic realm-config-cli-secret …`, `create configmap keycloak-realm-config …`, `delete job keycloak-config-cli --ignore-not-found`, `apply -f <job>`, `wait --for=condition=complete job/keycloak-config-cli --timeout=300s`. Thêm:

```bash
realm_apply="$("$WORK_DIR/install.sh" devtool-vps --keycloak-realm)"
[[ "$realm_apply" == *"REALM_APPLIED job=keycloak-config-cli namespace=authentication"* ]]
[[ "$realm_apply" != *"fixture-value"* ]]
grep -q -- 'create configmap keycloak-realm-config' "$KUBECTL_LOG"
grep -q -- 'delete job keycloak-config-cli' "$KUBECTL_LOG"
grep -q -- 'wait --for=condition=complete job/keycloak-config-cli' "$KUBECTL_LOG"
```

Copy thêm `platform/110-keycloak/realm/job/keycloak-config-cli.yaml` vào `$WORK_DIR` ở đầu test.

- [ ] **Step 4: Chạy test, xác nhận lỗi**

Run: `bash tests/install-test.sh`
Expected: FAIL (`usage` vì chưa có chế độ).

- [ ] **Step 5: Viết code**

```bash
AUTH_NAMESPACE="authentication"

apply_keycloak_realm() {
  local secret_file job_file="$REALM_DIR/job/keycloak-config-cli.yaml"
  kubectl --context "$KUBE_CONTEXT" get namespace "$AUTH_NAMESPACE" >/dev/null 2>&1 \
    || fail "NAMESPACE_MISSING" "namespace=$AUTH_NAMESPACE"

  for secret_file in "$AUTH_SECRETS_DIR"/keycloak-clients-secret.env "$AUTH_SECRETS_DIR"/realm-config-cli-secret.env; do
    [[ -f "$secret_file" ]] || fail "SECRET_FILE_MISSING" "path=${secret_file#$ROOT_DIR/}"
    validate_secret_file "$secret_file"
    kubectl --context "$KUBE_CONTEXT" create secret generic "$(basename "$secret_file" .env)" \
      --namespace "$AUTH_NAMESPACE" --from-env-file="$secret_file" --dry-run=client -o yaml \
    | kubectl --context "$KUBE_CONTEXT" apply -f - >/dev/null
  done

  # ConfigMap phẳng: tên file dạng <thư mục>-<file>.yaml để không trùng.
  local args=() file
  shopt -s nullglob
  for file in "$REALM_DIR"/roles/*.yaml "$REALM_DIR"/groups/*.yaml "$REALM_DIR"/clients/*.yaml; do
    args+=("--from-file=$(basename "$(dirname "$file")")-$(basename "$file")=$file")
  done
  shopt -u nullglob
  kubectl --context "$KUBE_CONTEXT" create configmap keycloak-realm-config --namespace "$AUTH_NAMESPACE" \
    "${args[@]}" --dry-run=client -o yaml | kubectl --context "$KUBE_CONTEXT" apply -f - >/dev/null

  kubectl --context "$KUBE_CONTEXT" delete job keycloak-config-cli --namespace "$AUTH_NAMESPACE" --ignore-not-found >/dev/null
  kubectl --context "$KUBE_CONTEXT" apply -f "$job_file" >/dev/null
  if ! kubectl --context "$KUBE_CONTEXT" wait --for=condition=complete job/keycloak-config-cli \
       --namespace "$AUTH_NAMESPACE" --timeout=300s >/dev/null; then
    kubectl --context "$KUBE_CONTEXT" logs job/keycloak-config-cli --namespace "$AUTH_NAMESPACE" --tail=100 >&2 || true
    fail "REALM_JOB_FAILED" "namespace=$AUTH_NAMESPACE"
  fi
  printf 'REALM_APPLIED job=keycloak-config-cli namespace=%s\n' "$AUTH_NAMESPACE"
}
```

Thêm `--keycloak-realm` vào kiểm tra `MODE` và `usage`. Luồng: `--keycloak-realm` chỉ chạy `check_kubernetes_target`, `validate_realm_files`, `apply_keycloak_realm` (bọc `disable_xtrace`); `--all` chạy thêm `apply_keycloak_realm` sau `apply_secrets` khi thư mục realm tồn tại.

- [ ] **Step 6: Chạy test**

Run: `bash -n install.sh tests/install-test.sh && bash tests/install-test.sh`
Expected: `TEST_OK …`.

- [ ] **Step 7: Commit**

```bash
git add install.sh tests/install-test.sh platform/110-keycloak/realm/job
git commit -m "feat(install): apply keycloak realm with keycloak-config-cli"
```

### Task 5: Secret của tradebot, `tradebot-mcp`, `ai-agent-sdk-service`

**Files:**
- Create: `clusters/devtool-vps/secrets/dev-tool-application/trade-bot-mcrs-secret.env.example`
- Create: `clusters/devtool-vps/secrets/dev-tool-application/tradebot-mcp-secret.env.example`
- Modify: `clusters/devtool-vps/README.md` (mục Secret tradebot, `tradebot-mcp`, `TRADEBOT_MCP_TOKEN`)

- [ ] **Step 1: Viết file mẫu**

```
# trade-bot-mcrs-secret.env.example — khoá theo trade-bot-mcrs-migration.md mục 5.2 và services/trade-bot-mcrs/cicd/k8s/secret.keys
MONGODB_URI=<mongodb://trade-bot-mcrs:<pass>@mongodb.../trade-bot-mcrs>
SERVICE_CLIENT_ID=trade-bot-mcrs
SERVICE_CLIENT_SECRET=<bằng TRADE_BOT_MCRS_CLIENT_SECRET trong authentication/keycloak-clients-secret.env>
```

```
# tradebot-mcp-secret.env.example
KEYCLOAK_TOKEN_URL=<https://<keycloak>/realms/develop_tool_realm/protocol/openid-connect/token>
TRADEBOT_AI_CLIENT_ID=trade-bot-ai
TRADEBOT_AI_CLIENT_SECRET=<bằng TRADE_BOT_AI_CLIENT_SECRET>
TRADEBOT_MCP_TOKEN=<openssl rand -base64 32; cùng giá trị trong ai-agent-sdk-secret>
```

Đối chiếu khoá của `trade-bot-mcrs` với file `cicd/k8s/secret.keys` của service (plan migration Task 8 tạo file này). `tradebot-mcp` chạy cùng namespace `dev-tool-application` để dùng chung cơ chế áp Secret hiện có.

- [ ] **Step 2: Ghi chú thêm `TRADEBOT_MCP_TOKEN` vào secret của `ai-agent-sdk-service`** trong README cụm; xoá `quant-backtest-secret`, `quant-backtest-ingress-tls` khỏi hướng dẫn (gỡ thật trên cụm sau Phase 4).

- [ ] **Step 3: Validate và commit**

Run: `./install.sh devtool-vps --validate-only`
Expected: `VALIDATION_OK …` và `REALM_VALIDATION_OK …`.

```bash
git add clusters/devtool-vps/secrets/dev-tool-application/*.env.example clusters/devtool-vps/README.md
git commit -m "docs(cluster): add tradebot and tradebot-mcp secret templates"
```

### Task 6: Áp lên cụm và kiểm tra token

- [ ] **Step 1:** `./install.sh devtool-vps --keycloak-realm` → `REALM_APPLIED`. Chạy lại lần hai → Job vẫn thành công, log config-cli không báo thay đổi (hoặc chỉ "unchanged").
- [ ] **Step 2:** Lấy token từng client bằng client credentials và giải mã phần payload (không in token đầy đủ ra nơi lưu log):

```bash
token_claims() { curl -s -d grant_type=client_credentials -d client_id="$1" -d client_secret="$2" "$TOKEN_URL" \
  | jq -r .access_token | cut -d. -f2 | base64 -d 2>/dev/null | jq '{azp, aud, roles: .realm_access.roles}'; }
```

Expected:
- `trade-bot-mcrs`: roles có `AI_AGENT_SERVICE`, `aud` có `ai-agent-mcrs`.
- `trade-bot-ai`: roles có `TRADE_BOT_AI`, **không** có `TRADE_BOT_SERVICE`; `aud` có `trade-bot-mcrs`.
- `ai-agent-mcrs`: thêm `TRADE_BOT_SERVICE`, `AI_SDK_SERVICE`, các role cũ vẫn còn.
- client job-service: thêm `TRADE_BOT_SERVICE`, role cũ còn.
- [ ] **Step 3:** Đăng nhập `dev-tool-web` bằng một user trong group `trade-bot-viewers`: token có `TRADE_BOT_VIEWER` và `aud` có `trade-bot-mcrs`.
- [ ] **Step 4:** Đưa người đang có `trade_bot_admin` vào group `trade-bot-admins` (giao diện admin).
- [ ] **Step 5:** Kiểm tra role và group tạo tay khác vẫn còn (`kcadm.sh get roles`, so với danh sách ở Task 1 Step 1).

## Self-Review

- Spec mục 2 (cấu trúc): Task 1, 3, 4. Mục 3 (role): Task 1. Mục 4 (group): Task 1, Task 6 Step 4. Mục 5 (client, comment lý do, client đã có): Task 3. Mục 6 (áp cấu hình, `--validate-only`, no-delete, bootstrap): Task 2, 4. Mục 7 (Secret): Task 5. Mục 8 (kiểm thử): Task 2, 4, 6.
- Tên file secret `keycloak-clients-secret.env` khác rule (`keycloak-clients.env`) như spec đã ghi.

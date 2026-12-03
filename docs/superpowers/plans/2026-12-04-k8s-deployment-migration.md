# K8s Deployment Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đưa mọi service về `docs/standards/rules/deployment-k8s-rules.md`: cấu trúc `cicd/k8s` thống nhất, ConfigMap và Secret tách riêng, Deployment có probe và rollout an toàn, Dockerfile non-root, pipeline Jenkins có kiểm tra secret và chờ rollout.

**Architecture:** Mỗi service có `cicd/k8s/` với `config.env`, `secret.keys`, `secret.example.env`, `configmap.yaml`, `deployment.yaml` và scripts render/apply. Giá trị secret thật chỉ nằm ở `server-install/clusters/<cụm>/secrets/`. Pipeline Jenkins apply rồi chờ `rollout status`, hỏng thì `rollout undo`.

**Tech Stack:** Kubernetes, Helm không dùng, Kaniko, Jenkins, Bash, Docker (Java 21 JRE non-root; Node.js 24 alpine non-root), Spring Boot (Java) và `core-starter` (Node.js).

**Spec:** `docs/standards/rules/deployment-k8s-rules.md` (nguồn chính: mục 2, 3, 4, 5, 6, 7, 8, 9, 11). Dẫn chiếu: `docs/standards/specs/modules/*` (cổng và probe), `docs/standards/specs/trade-bot-mcrs-migration.md` mục 5, `docs/standards/specs/ai-agent-sdk-service-migration.md`.

## Global Constraints

- Tên file cố định: `cicd/k8s/{config.env, secret.keys, secret.example.env, configmap.yaml, deployment.yaml}`, scripts `cicd/scripts/{render-configmap.sh, check-secret.sh, render-deployment.sh, apply-and-wait.sh}`.
- `.gitignore` có `cicd/k8s/*.env` với ngoại lệ `!cicd/k8s/config.env` và `!cicd/k8s/secret.example.env`.
- Cổng `8080` cho API, `8081` cho actuator; actuator không nằm trong Ingress.
- `requests.memory = limits.memory`; Java dùng `MaxRAMPercentage`.
- RollingUpdate `maxUnavailable: 0`; có `checksum/config`; PDB khi `replicas ≥ 2`.
- Pod non-root, `readOnlyRootFilesystem`, bỏ capability, không mount service account token.
- Image tag theo commit, không `latest`; base image ghim version.
- Secret của service là `<service>-secret`; không mount Secret của service khác.

## Review Focus

1. `config.env` chứa giá trị bí mật → render-configmap phải từ chối. Task 2.
2. Secret thật bị commit vào repo service → `.gitignore` và check-secret phải chặn. Task 3.
3. Rollout hỏng vẫn báo thành công → pipeline phải chờ `rollout status` và `rollout undo`. Task 5.
4. Actuator lộ qua Ingress → manifest phải không có route tới cổng 8081. Task 4.
5. Pod chạy root hoặc có `latest` tag → Dockerfile và pipeline phải từ chối. Task 6.

---

### Task 1: Chuẩn cấu trúc và scripts dùng chung

**Files (trong repo mỗi service):**
- Create: `cicd/scripts/render-configmap.sh`, `cicd/scripts/check-secret.sh`, `cicd/scripts/render-deployment.sh`, `cicd/scripts/apply-and-wait.sh`
- Create: `cicd/k8s/config.env`, `cicd/k8s/secret.keys`, `cicd/k8s/secret.example.env`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: không có.
- Produces: script đọc `config.env` và `secret.keys` và xuất `configmap.yaml`.

- [ ] **Step 1: Viết test render-configmap từ chối secret**

Fixture `config.env` có `DB_PASSWORD=x` → script exit khác 0, in tên key.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Run: `bash cicd/scripts/render-configmap.sh` với fixture
Expected: FAIL (chưa có script).

- [ ] **Step 3: Implement scripts**

Từ chối key khớp `*SECRET*|*PASSWORD*|*TOKEN*|*_KEY` (Rule Deploy 4.5, 3.4).

- [ ] **Step 4: Chạy lại**

Expected: exit 0 với config hợp lệ.

- [ ] **Step 5: Commit**

```bash
git add cicd/scripts cicd/k8s/config.env cicd/k8s/secret.keys cicd/k8s/secret.example.env .gitignore
git commit -m "ops(k8s): add shared render and secret check scripts"
```

### Task 2: ConfigMap và tên biến chuẩn

**Files (mỗi service):**
- Modify: `cicd/k8s/config.env` (tên biến đúng bảng Rule Deploy 3.6)
- Create: `cicd/k8s/configmap.yaml`

**Interfaces:**
- Consumes: Task 1.
- Produces: ConfigMap `<service>-config`.

- [ ] **Step 1: Viết test tên biến**

Mọi key trong `config.env` nằm trong bảng 3.6; key thừa → FAIL.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL với key cũ như `REDIS_*` khi service đã bỏ Redis.

- [ ] **Step 3: Sửa `config.env` và tạo `configmap.yaml`**

Với `trade-bot-mcrs`, bỏ `REDIS_*` theo `specs/trade-bot-mcrs-migration.md` mục 3.1.

- [ ] **Step 4: Chạy lại**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add cicd/k8s/config.env cicd/k8s/configmap.yaml
git commit -m "ops(k8s): align config keys with core env contract"
```

### Task 3: Secret riêng và kiểm tra

**Files (mỗi service):**
- Modify: `cicd/k8s/secret.keys` (liệt kê đủ key)
- Modify: `cicd/k8s/secret.example.env` (giá trị rỗng)
- Create: `server-install/clusters/<cụm>/secrets/dev-tool-application/<service>-secret.env` (repo `server-install`, không commit giá trị thật ở repo service)

**Interfaces:**
- Consumes: Task 1.
- Produces: Secret `<service>-secret` với đúng key trong `secret.keys`.

- [ ] **Step 1: Viết test check-secret**

`secret.example.env` có giá trị không rỗng → exit khác 0.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL trước khi làm sạch file mẫu.

- [ ] **Step 3: Làm sạch file mẫu, tạo Secret ở `server-install`**

Không đưa `KEYCLOAK_ADMIN*` vào Secret (Rule Deploy 4.2).

- [ ] **Step 4: Chạy lại**

Run: `bash cicd/scripts/check-secret.sh`
Expected: exit 0.

- [ ] **Step 5: Commit**

```bash
git add cicd/k8s/secret.keys cicd/k8s/secret.example.env
git commit -m "ops(k8s): separate secret keys from values per service"
```

### Task 4: Deployment, Service và Ingress

**Files (mỗi service):**
- Create: `cicd/k8s/deployment.yaml` (Deployment, Service `ClusterIP`, Ingress với `ingressClassName`, PDB khi `replicas ≥ 2`)

**Interfaces:**
- Consumes: Task 2, 3.
- Produces: Deployment với probe `startupProbe` `/actuator/health/liveness`, `readinessProbe`, `livenessProbe` đúng endpoint; `checksum/config` annotation.

- [ ] **Step 1: Viết test manifest**

`kubeconform` hoặc `kubectl apply --dry-run=server` pass; Ingress không trỏ tới cổng 8081.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Run: `kubectl apply --dry-run=client -f cicd/k8s/deployment.yaml`
Expected: FAIL trước khi sửa manifest cũ.

- [ ] **Step 3: Viết manifest theo mẫu 5.6**

`requests.memory = limits.memory`; RollingUpdate `maxUnavailable: 0`; pod non-root, `readOnlyRootFilesystem`.

- [ ] **Step 4: Chạy lại**

Expected: dry-run pass.

- [ ] **Step 5: Commit**

```bash
git add cicd/k8s/deployment.yaml
git commit -m "ops(k8s): standard deployment, service and ingress manifests"
```

### Task 5: Pipeline Jenkins và rollout

**Files (mỗi service):**
- Modify: `Jenkinsfile` (stage bắt buộc theo Rule Deploy 8.1)
- Modify: `cicd/scripts/apply-and-wait.sh`

**Interfaces:**
- Consumes: Task 1–4.
- Produces: pipeline gồm test, check-secret, render, build image, apply, `rollout status`, rollback khi hỏng.

- [ ] **Step 1: Viết test pipeline giả lập**

Giả lập rollout hỏng → script gọi `kubectl rollout undo` và exit khác 0.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL.

- [ ] **Step 3: Implement**

`kubectl apply --server-side` rồi `kubectl rollout status`; không dùng `rollout restart` không chờ (`specs/trade-bot-mcrs-migration.md` mục 5).

- [ ] **Step 4: Chạy lại**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add Jenkinsfile cicd/scripts/apply-and-wait.sh
git commit -m "ops(ci): wait for rollout and roll back on failure"
```

### Task 6: Dockerfile và tag image

**Files (mỗi service):**
- Modify: `Dockerfile` (non-root, base image ghim version, `ENTRYPOINT` dạng mảng)
- Modify: `Jenkinsfile` (tag theo commit)

**Interfaces:**
- Consumes: Task 5.
- Produces: image non-root, tag `${GIT_COMMIT}`.

- [ ] **Step 1: Viết test image**

`docker run --rm <image> id -u` → khác `0`; tag không chứa `latest`.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL với Dockerfile cũ chạy root.

- [ ] **Step 3: Sửa Dockerfile**

Node.js: không chứa token npm trong image (Rule Deploy 7.1).

- [ ] **Step 4: Chạy lại**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile Jenkinsfile
git commit -m "build: non-root image pinned base and commit-based tags"
```

### Task 7: Checklist review cuối cho mỗi service

**Files:**
- Create: `docs/deploy-checklist.md` (copy checklist mục 11 của rule, mỗi service tick)

**Interfaces:**
- Consumes: Task 1–6.
- Produces: báo cáo tick từng dòng cho từng service.

- [ ] **Step 1: Chạy checklist trên mỗi service**

Mỗi dòng checklist có bằng chứng (lệnh hoặc file).

- [ ] **Step 2: Sửa các dòng chưa đạt**

- [ ] **Step 3: Commit**

```bash
git add docs/deploy-checklist.md
git commit -m "docs(k8s): record deployment checklist results per service"
```

---

## Self-Review

**Spec coverage:** Rule Deploy mục 2 → Task 1; mục 3 → Task 2; mục 4 → Task 3; mục 5 → Task 4; mục 6 → Task 4; mục 7 → Task 6; mục 8 → Task 5, 6; mục 9 → Task 2 (biến env ánh xạ); mục 11 → Task 7. Khớp.

**Type consistency:** tên secret `<service>-secret`, configmap `<service>-config`, script đường dẫn đều nhất quán.

**Review Focus:** mỗi dòng có task và bước kiểm thử tương ứng.

**Proportion:** Plan tham chiếu rule; không chép manifest mẫu.

**Lưu ý:** Plan áp dụng cho mọi service trong `D:\Code/services`. Task 3 cần repo `server-install` (chưa xác nhận trong workspace này).

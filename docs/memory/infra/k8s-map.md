---
title: Bản đồ k8s
type: infra
permalink: code/infra/k8s-map
tags:
- k8s
- infra
- secrets
updated: '2026-12-09'
---

# Bản đồ k8s

Context `kubernetes-admin@kubernetes`. Ingress dùng domain `*.169.58.153.62.nip.io`. Ghi chú này chỉ ghi **tên** secret, không ghi giá trị.

## Observations
- [namespace] `db`: MongoDB (NodePort 32017, StatefulSet `mongodb`, auth Secret `mongodb-auth`), Redis (NodePort 32002), Postgres (NodePort 31542), Kafka
- [namespace] `system-infra`: Elasticsearch và Kibana (secret `elastic-static-credentials`), Obot (`obot-obot`)
- [namespace] `obot-mcp`: các pod MCP do Obot chạy. Secret `<id>-mcp-config` chứa env của từng server. Ví dụ: `ms1nh8fx` là MongoDB, `ms19q9kw` là Elasticsearch, `ms1lw9fx` là Jenkins, `ms1xl6c5` là Keycloak, `ms1xmzbr` là Grafana
- [namespace] `cicd-jenkins`: Jenkins (secret `jenkins` chứa user và mật khẩu admin)
- [namespace] `dev-tool-application`: các service của dự án. Secret `mongodb-secret` và `elastic-log-secret`. Ingress `api.*` và `devtool.*`
- [namespace] `authentication`: Keycloak (`keycloak.*`). `monitoring`: Grafana (`grafana.*`)
- [gotcha] Namespace `obot-mcp` bật PodSecurity `restricted`. Pod debug phải đặt `runAsNonRoot` và `seccompProfile: RuntimeDefault`
- [gotcha] Jenkins trả URL job dạng `jenkins.103.77.243.66.nip.io`, khác domain ingress. Chưa xác nhận nguyên nhân

## Relations
- relates_to [[MongoDB MCP trên Obot crash vì thiếu HOME]]
- relates_to [[Tech stack và bố cục dự án]]

- [status] 2026-12-09: MongoDB 8.3.8 StatefulSet `db/mongodb` is configured as replica set `rs0`, one replica, one `PRIMARY` member. `hello` reports `setName=rs0`, `isWritablePrimary=true`.
- [verification] A temporary database transaction probe committed one insert and aborted another; commit visibility and abort rollback matched expectations. The probe database was dropped and verified absent. Transactions are usable; this single-member replica set is not highly available.

- [gotcha] 2026-12-09: Trade-bot tests from the workstation use Mongo NodePort `169.58.153.62:32017` directly; measured driver RTT was ~0.21–0.26 s. Tests that assert local-Mongo performance budgets need interpretation against this network cost. External repository tests must use a distinct database per class under `trade-bot-mcrs-e2e-*`; sharing one database while each class drops it causes `DatabaseDropPending` contention. Grant `dbOwner` only on exact test databases and remove the temporary user/databases after the run.
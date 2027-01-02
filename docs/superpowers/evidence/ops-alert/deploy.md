# Ops alert: triển khai 2027-01-02 (UTC)

- Merge: ai-agent-mcrs `ccf26ae` (master), ai-agent-sdk-service `b0b0671` (master), server-install `d9e5330` (main).
- Jenkins: ai-agent-sdk-service #183 SUCCESS, ai-agent-mcrs #218 SUCCESS (image `ccf26ae-218`). Rollback về #182 và #217.
- Pod mới của cả hai service Ready, 0 restart. Log mcrs (400 dòng cuối) không có ERROR.
- DB: flow `ops.diagnose` publishedVersion 1, prompt `ops.diagnose` version 1.
- obot-mcp/kubernetes-mcp-readonly: đã apply, pod Ready.
- Keycloak: đã tạo role `AI_AGENT_ALERT`. Client `alertmanager` CHƯA tạo.
- Chưa nghiệm thu: cảnh báo thật, 401/403 trên cụm, quyền thực tế của MCP chỉ đọc.

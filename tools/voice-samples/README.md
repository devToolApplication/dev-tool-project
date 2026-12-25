# Mẫu giọng đọc

```sh
python make.py out                                   # 25 mp3 và voices.json; chạy được trên CPU
API_BASE=... TOKEN=... LLM_TYPE=vieneu-v3 node upload.mjs out
```

`TOKEN` cần quyền upload file (`FILE_ADMIN`) và quản lý cấu hình máy (`TOOL_ADMIN`).
`upload.mjs` thay danh sách `voices` của cấu hình bằng danh sách giọng đã đọc mẫu.

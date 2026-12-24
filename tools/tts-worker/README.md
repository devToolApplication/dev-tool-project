# tts-worker

Server Python đọc văn bản tiếng Việt thành MP3 bằng VieNeu-TTS. Chạy trên máy thuê ở Vast.ai,
service gọi thẳng qua IP công khai của máy.

## Chạy

```bash
TTS_API_KEY=$(openssl rand -hex 32) ./start.sh
```

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `TTS_API_KEY` | bắt buộc, từ 24 ký tự | khoá `Authorization: Bearer` |
| `TTS_VOICE` | `Quỳnh Anh` | giọng mặc định |
| `PORT` | `8443` | cổng HTTPS |

Trên Vast: dựng image từ `Dockerfile`, mở cổng 8443, đặt `TTS_API_KEY` trong env của máy.
IP và cổng ngoài lấy từ `public_ipaddr` và `ports` của instance.

## API

| Gọi | Kết quả |
|---|---|
| `GET /health` | `{"status":"ok"}`, không cần khoá |
| `GET /v1/voices` | danh sách giọng |
| `POST /v1/jobs` `{"text": "...", "voice": "..."}` | 202, `{"id", "status", "done", "total", "error"}` |
| `GET /v1/jobs/{id}` | trạng thái: `queued`, `running`, `done`, `failed` |
| `GET /v1/jobs/{id}/audio` | MP3; 409 nếu chưa xong |

Mỗi dòng là một đoạn. Tối đa 100.000 ký tự, 5 việc chờ; việc chạy lần lượt và mất khi server khởi động lại.

Chứng chỉ là tự ký: bên gọi lấy `cert.pem` (hoặc ghim dấu vân tay `start.sh` in ra), không tắt kiểm tra TLS.

## Test

```bash
pip install -r requirements-dev.txt && python -m pytest
```

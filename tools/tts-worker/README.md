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
| `TTS_GPU_BATCH` | `32` | số đoạn GPU đọc cùng lúc |
| `TTS_CERT_PEM_B64`, `TTS_KEY_PEM_B64` | trống | chứng chỉ và private key (base64) do bên thuê cấp; trống thì tự sinh |

Trên máy trống: tải thư mục này rồi chạy `sh install.sh` (cài ffmpeg, openssl, VieNeu bản GPU nếu có `nvidia-smi`,
rồi chạy `start.sh`). Mở cổng 8443, đặt `TTS_API_KEY` trong env của máy. IP và cổng ngoài lấy từ `public_ipaddr`
và `ports` của instance. `Dockerfile` là bản CPU.

## API

| Gọi | Kết quả |
|---|---|
| `GET /health` | `{"status":"ok"}`, không cần khoá |
| `GET /v1/voices` | danh sách giọng |
| `POST /v1/jobs` `{"contents": [{"id": "...", "items": [{"text": "...", "voice": "..."}]}]}` | 202, `{"id", "status", "contents": [{"id", "status", "done", "total", "error"}]}` |
| `GET /v1/jobs/{id}` | như trên; `status`: `queued`, `running`, `done`, `failed` |
| `GET /v1/jobs/{id}/contents/{contentId}/audio` | MP3; 409 nếu chưa xong |
| `GET /v1/status` | `{"busy", "pending", "acceptedJobs"}` |

Mỗi việc 1–50 chương, mỗi chương tối đa 100.000 ký tự; đoạn chỉ có dấu câu bị bỏ. Một chương lỗi không làm hỏng
chương khác; việc chỉ `failed` khi mọi chương lỗi, nên phải đọc trạng thái từng chương. Tối đa 5 việc chờ; việc chạy
lần lượt và mất khi server khởi động lại.

Chứng chỉ là tự ký: bên gọi lấy `cert.pem` (hoặc ghim dấu vân tay `start.sh` in ra), không tắt kiểm tra TLS.

## Test

```bash
pip install -r requirements-dev.txt && python -m pytest
```

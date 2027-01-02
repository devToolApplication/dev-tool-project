# video-worker

HTTPS FastAPI worker for generating scene illustrations and composing still-image videos. Production uses an NVIDIA GPU;
tests use a fake engine and the local `ffmpeg` executable without loading model packages.

## Run

```bash
VIDEO_API_KEY=$(openssl rand -hex 32) ./start.sh
```

| Variable | Default | Description |
|---|---|---|
| `VIDEO_API_KEY` | required, 24+ characters | Bearer key for `/v1` |
| `VIDEO_MAX_PENDING` | `1` | Maximum queued and running jobs |
| `VIDEO_WORK_DIR` | `/tmp/video-worker` | Temporary assets and rendered contents |
| `PORT` | `8443` | HTTPS port |
| `VIDEO_CERT_PEM_B64`, `VIDEO_KEY_PEM_B64` | empty | Base64 certificate and private key; empty values generate a self-signed certificate |
| `CERT_DIR` | `/tmp/video-cert` | Certificate directory |
| `VIDEO_FONT` | `DejaVu Sans` | Font family or font file used for subtitle rendering |
| `VIDEO_STYLE` | `ancient chinese fantasy` | Style suffix added to model prompts |

On a clean Debian/Ubuntu machine, run `sh install.sh`. It installs `ffmpeg`, OpenSSL, Vietnamese-capable DejaVu fonts, and GPU requirements when
`nvidia-smi` is available. `start.sh` prints the certificate fingerprint; callers must pin/use that certificate rather
than disable TLS verification.

The engine loads `cagliostrolab/animagine-xl-3.1` and the SDXL IP-Adapter Plus weights on first startup. It uses
FP16, CPU offload, 26 steps, guidance 6, and adapter scale 0.25 with a reference image or 0 without one.

## API

| Request | Result |
|---|---|
| `GET /health` | Public `{"status":"ok"}` |
| `GET /v1/status` | `{"busy","pending","acceptedJobs"}` |
| `PUT /v1/assets/{id}` | Upload PNG/JPEG image or supported audio bytes |
| `POST /v1/jobs` with `{"type":"SAMPLE","samples":[{"id","prompt","kind","referenceAssetId?"}]}` | `202`; generates PNG contents; optional `referenceAssetId` must name an uploaded image |
| `POST /v1/jobs` with `{"type":"VIDEO","id","width","height","subtitles","scenes":[{"start","end","prompt","caption","sampleAssetIds"}]}` | `202`; optional `audioAssetId` and `bgmAssetId` |
| `GET /v1/jobs/{id}` | Job and per-content statuses |
| `GET /v1/jobs/{id}/contents/{contentId}/file` | PNG for SAMPLE or MP4 for VIDEO; `409` until done |

All `/v1` routes require `Authorization: Bearer ...`. Invalid requests return `422`, a full queue returns `429`, and
outputs over 209715200 bytes fail with `VIDEO_TOO_LARGE`. Jobs run serially and temporary state is lost on restart.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q -p no:cacheprovider
```

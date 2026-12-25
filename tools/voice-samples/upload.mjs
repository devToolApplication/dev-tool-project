// Đẩy mẫu giọng lên file-mcrs (group Pinata `tts-voice-samples`) rồi ghi vào cấu hình máy.
// Dùng: API_BASE=https://api.example TOKEN=... LLM_TYPE=vieneu-v3 node upload.mjs <thư mục mẫu>
// FILE_URL và TOOL_URL đặt riêng được khi hai service không chung một địa chỉ (chạy local).
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

const GROUP = 'tts-voice-samples';
const { API_BASE, TOKEN, LLM_TYPE, FILE_URL = `${API_BASE}/file-mcrs`, TOOL_URL = `${API_BASE}/tool-mcrs` } = process.env;
const [dir] = process.argv.slice(2);
if (!TOKEN || !LLM_TYPE || !dir) throw new Error('need TOKEN, LLM_TYPE and the samples directory');

async function call(url, init = {}) {
  const response = await fetch(url, { ...init, headers: { authorization: `Bearer ${TOKEN}`, ...init.headers } });
  const body = await response.json();
  if (!response.ok) throw new Error(`${init.method ?? 'GET'} ${url} -> ${response.status} ${body.errorCode ?? ''} ${body.errorMessage ?? ''}`);
  return body.data;
}

const profileUrl = `${TOOL_URL}/v1/admin/tts-profiles/${LLM_TYPE}`;
const profile = await call(profileUrl);
const voices = JSON.parse(await readFile(join(dir, 'voices.json'), 'utf8'));
const samples = { ...profile.voiceSamples };
const save = () => call(profileUrl, { method: 'PUT', headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ ...profile, voices, voiceSamples: samples }) });

for (const voice of voices) {
  if (samples[voice]) continue;
  const fileName = `${voice}.mp3`;
  const form = new FormData();
  form.append('file', new Blob([await readFile(join(dir, fileName))], { type: 'audio/mpeg' }), fileName);
  form.append('metadata', JSON.stringify({ fileName, group: GROUP }));
  samples[voice] = (await call(`${FILE_URL}/v1/upload`, { method: 'POST', body: form, headers: { 'idempotency-key': crypto.randomUUID() } })).id;
  await save(); // lưu sau từng giọng: chạy lại không upload trùng
  console.log('uploaded', voice);
}
await save();
console.log(`profile ${LLM_TYPE}: ${voices.length} voices, ${Object.keys(samples).length} samples`);

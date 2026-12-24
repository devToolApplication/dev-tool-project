---
name: feature-flow
description: Quy trình bắt buộc để phát triển hoặc thay đổi tính năng trong dự án này, theo thứ tự làm rõ yêu cầu → viết testcase → review testcase → dev → review dev → test, và ghi lại vào thiết kế chung docs/system-design/. Dùng skill này mỗi khi người dùng muốn thêm tính năng, sửa hành vi, đổi luồng nghiệp vụ, thêm API hay màn hình, sửa bug làm đổi hành vi, hoặc hỏi "làm chức năng X", "bổ sung luồng Y", "thiết kế luồng", "viết testcase cho luồng", kể cả khi họ không nhắc đến flow hay test.
---

# Feature flow

Sáu bước, đi theo thứ tự. Mỗi bước có đầu ra và một cổng phải qua. Lý do tách như vậy: testcase viết trước từ yêu cầu (không phải từ code) thì mới bắt được lỗi hiểu sai; review danh sách trước khi dev thì sai sót còn rẻ; và mọi thứ đã chốt nằm trong `docs/system-design/` để lần sau không phải hỏi lại.

Báo cho người dùng đang ở bước nào (`Bước 2/6: viết testcase`).

## Khi tài liệu mâu thuẫn

Thứ tự ưu tiên, trên thắng dưới:

1. Rule trong `docs/standards/` (và `CLAUDE.md`).
2. Spec, contract, `design.md`, AC đã duyệt.
3. `plan.md` đã duyệt.
4. Code đang có.

Gặp mâu thuẫn, hoặc spec không nói tới, thì dừng và trả `BLOCKED` kèm hai chỗ đang lệch. Không tự chọn một bên rồi làm tiếp: đó là lúc sản phẩm bắt đầu trôi khỏi spec mà không ai biết. Người dùng chốt xong thì ghi vào `decisions.md` và sửa tài liệu sai.

## Khóa nội dung đã duyệt

`scripts/gate.py` (chạy từ gốc repo, `<thay-doi>` là `docs/system-design/flows/<luồng>/reports/<yyyymmdd>-<tên>`):

| Lúc | Ai chạy | Lệnh |
|---|---|---|
| Người dùng duyệt AC + plan | phiên chính | `gate.py approve spec <thay-doi>` |
| Review testcase `PASS` | phiên chính | `gate.py approve tests <thay-doi>` |
| Cuối bước 4 | `flow-dev` | `gate.py verify <thay-doi> --require-tests` |
| Bước 5 và 6 | reviewer, tester | `gate.py verify <thay-doi> --require-tests` |

`verify` báo lỗi khi AC, plan hay danh sách testcase (ID, AC, mô tả, loại) bị đổi sau duyệt, khi AC thiếu task hoặc testcase, và khi có file bị sửa ngoài plan. Lỗi của `verify` là lỗi chặn. Không sửa `lock.json` bằng tay. Cần đổi nội dung đã khóa thì ghi quyết định vào `decisions.md`, hỏi người dùng, rồi `approve ... --decision D-<MA>-nnn`.

## Chia việc cho subagent

Phiên chính chỉ điều phối: giao việc, hỏi người dùng, giữ cổng. Mỗi bước giao cho một subagent riêng, để người review không mang theo suy nghĩ của người viết.

| Bước | Subagent |
|---|---|
| 1 Làm rõ yêu cầu | `flow-clarify` |
| 2 Viết testcase | `flow-test-writer` |
| 3 Review testcase | `flow-test-reviewer` |
| 4 Dev | `flow-dev` |
| 5 Review dev | `flow-dev-reviewer` |
| 6 Test | `flow-tester` |

- Mỗi vai ghi báo cáo vào `flows/<ten-luong>/reports/<yyyymmdd>-<ten-thay-doi>/` (chi tiết ở `references/roles/_common.md`). Đọc file đó trước khi qua cổng, và đưa đường dẫn cho người dùng.
- Chạy tuần tự. Khi giao, đưa tên luồng, tên thay đổi, yêu cầu, và phản hồi review nếu là vòng sửa.
- `PASS` → bước sau. `FAIL` → giao lại bước được chỉ ra. `BLOCKED` → phiên chính hỏi người dùng rồi giao lại.
- Một cổng `FAIL` 3 lần liên tiếp thì dừng và hỏi người dùng.
- Không tạo được subagent thì phiên chính tự làm theo file vai trong `references/roles/` và nói rõ là tự review.
- Việc nhỏ (mục cuối): chỉ cần subagent cho hai bước review.

## Công cụ và model cho từng vai

`models.json` (cạnh file này) quy định mỗi vai chạy bằng gì. Đọc nó trước khi giao việc; đổi model thì sửa ở đó, không chọn model ngay trong lời giao việc.

| `runner` | Phiên chính là Claude Code | Phiên chính là Codex |
|---|---|---|
| `claude` | tạo subagent cùng tên vai; `model` khác rỗng thì truyền vào | không gọi được Claude từ đây: dừng và báo người dùng |
| `codex` | chạy `scripts/run_codex.py <vai>`, đưa việc được giao qua stdin, chạy nền | tạo subagent Codex cùng tên vai |

`network: true` cho Codex truy cập mạng trong sandbox (chỉ `flow-tester` cần, để chạy E2E thật; người dùng đã đồng ý 2026-12-25). `model` và `effort` rỗng nghĩa là dùng mặc định; khác rỗng thì truyền vào khi tạo subagent. Vai chạy Codex đổi model hay effort thì sửa cả `.codex/agents/<vai>.toml`. Với `claude` chỉ nhận `sonnet`, `opus`, `haiku`, `fable`. Codex lỗi hoặc hết hạn mức thì báo người dùng, không lặng lẽ chuyển sang công cụ khác. Báo cáo ghi công cụ và model đã chạy.

## Chỗ ghi

```
docs/system-design/
├── README.md              # chức năng hệ thống + bảng luồng
└── flows/<ten-luong>/
    ├── design.md          # luồng hiện tại: actor, các bước, API, dữ liệu, tiêu chí chấp nhận (AC)
    ├── testcases.md       # toàn bộ testcase của luồng
    ├── decisions.md       # các quyết định của luồng và lý do
    └── reports/<yyyymmdd>-<ten-thay-doi>/   # báo cáo từng bước
```

Mẫu nằm ở `assets/templates/` cạnh file này. `docs/standards/` vẫn là rule bắt buộc; ở đây không chép lại rule, spec cũ thì dẫn link.

## Bước 1: Làm rõ yêu cầu

1. Đọc `docs/system-design/README.md`. Chưa có thì tạo: liệt kê service và chức năng từ code thật (controller, module, route), chỗ không chắc ghi "chưa xác minh".
2. **Tìm luồng cũ trước khi tạo mới.** Đối chiếu bảng luồng theo nghiệp vụ, endpoint, màn hình, entity; grep thêm trong `flows/`. Cũng xem `docs/memory/` (bm_search, project `code`) và `docs/superpowers/specs/`.
   - Có luồng cùng nghiệp vụ → bổ sung vào luồng đó.
   - Chưa có → tạo thư mục mới từ mẫu, thêm dòng vào bảng luồng.
   - Lưng chừng (gần giống hai luồng) → hỏi người dùng. Hai luồng trùng nhau sẽ lệch dần và không ai biết cái nào đúng.
3. Đọc rule theo `CLAUDE.md` (BE/FE/Keycloak/Flowable/K8s) và `CLAUDE.md` của service liên quan.
4. Hỏi những gì code và tài liệu không trả lời được: phạm vi, ngoài phạm vi, phân quyền, lỗi và biên. Mỗi lần hỏi ít câu, có phương án đề xuất.
5. Ghi vào `design.md`: luồng, AC đánh số `AC-<MA>-01` (kiểm chứng được, không viết "chạy tốt"). Mỗi lựa chọn vừa chốt ghi một mục trong `decisions.md`.

6. Viết `plan.md` trong thư mục thay đổi theo mẫu: mỗi task thuộc AC nào, package/module nào, được sửa file nào.

**Cổng:** người dùng đồng ý AC và plan. Đồng ý rồi thì chạy `gate.py approve spec`. Chưa đồng ý thì không sang bước 2.

## Bước 2: Viết testcase

Chỉ viết **danh sách testcase** vào `testcases.md`. **Chưa viết code test**; code test viết ở bước 6, sau khi dev xong.

1. Mỗi AC ít nhất một case, cộng case lỗi, biên, phân quyền (endpoint BE: 401/403/2xx).
2. Mỗi case ghi Given / When / Then đủ cụ thể để người khác viết được test mà không phải hỏi lại, và ghi loại (`unit`, `integration`, `api-real`, `ui-real`).
3. Cột "File test" để `—`, trạng thái `planned`.

Sửa luồng cũ: giữ ID cũ, không đánh số lại. Case không còn đúng thì sửa nội dung hoặc đặt `retired` kèm mã quyết định, không xóa.

## Bước 3: Review testcase

`flow-test-reviewer` chỉ nhận `design.md` và `testcases.md`. Checklist:

- AC nào chưa có case? Case nào không gắn AC nào?
- Then có kiểm được hành vi thật không, hay chung chung?
- Thiếu case lỗi, biên, phân quyền, chạy lặp/đồng thời nào?
- AC nhìn thấy từ ngoài đã có case `api-real` / `ui-real` chưa?
- Luồng cũ: thay đổi này có phá case cũ nào?

**Cổng:** hết lỗi chặn, rồi chạy `gate.py approve tests` (khóa danh sách testcase). Có lỗi → quay lại bước 2. Lỗi là do yêu cầu mơ hồ → quay lại bước 1.

## Bước 4: Dev

Làm lần lượt từng task trong `plan.md`, viết code đúng AC và testcase đã duyệt, theo rule của stack; bước này chỉ cần build được. Cần sửa file ngoài plan thì dừng, trả `BLOCKED` kèm lý do để xin mở rộng plan. Không sửa testcase cho khớp code: nếu testcase sai, quay lại bước 2-3 và ghi lý do vào `decisions.md`. Quyết định kỹ thuật phát sinh cũng ghi vào đó ngay, lúc còn nhớ lý do.

## Bước 5: Review dev

`flow-dev-reviewer` đọc diff cùng `design.md`: đúng AC, đúng rule (checklist mục 12 của rule BE, checklist rule FE), bảo mật, không có thay đổi ngoài phạm vi. Đồng thời xem code đã đáp ứng từng testcase chưa. Lập bảng đối chiếu: mỗi AC và mỗi task chỉ ra `file:dòng` thực hiện và testcase tương ứng. Không chỉ ra được thì tính là chưa làm.

**Cổng:** hết lỗi chặn. Sửa xong review lại phần đã sửa.

## Bước 6: Test

1. Viết code test theo đúng từng case đã duyệt: unit/integration (JUnit, `.spec.ts`, `node --test`) và E2E thật theo `references/e2e.md`. Tên test chứa ID; điền cột "File test". Assert lấy từ Then của testcase, không lấy từ hành vi code đang có: code lệch testcase là `fail`, không sửa test cho khớp.
2. Chạy test của service bị đụng (`mvn test`, `npm run test`), FE thêm Playwright và lint. Bật service và app thật, chạy E2E thật (xong thì tắt server đã bật). Không chạy được thì kết quả là `BLOCKED`, không phải đạt.
3. Cập nhật trạng thái từng case: `pass` / `fail`. Chưa chạy được thì giữ nguyên và ghi vì sao, không đánh `pass` theo suy đoán.
4. Cập nhật `design.md` theo đúng cái đã làm, cột "Cập nhật" trong bảng luồng, và phần chức năng hệ thống nếu có chức năng mới.
5. Chạy `python .agents/skills/feature-flow/scripts/check_flows.py` và `gate.py verify <thay-doi> --require-tests` từ gốc repo.

Fail → quay lại bước 4. Báo cáo cuối: AC nào đạt, lệnh đã chạy và kết quả, cái gì chưa kiểm được.

## Việc nhỏ

Sửa bug nhỏ vẫn đi đủ thứ tự nhưng gọn: một dòng AC, plan một task, một testcase tái hiện lỗi, review ngắn. Đổi text, format, config không đổi hành vi thì không cần flow này. Người dùng bảo bỏ bước nào thì bỏ, và nói rõ trong báo cáo cuối.

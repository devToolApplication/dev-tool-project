# E2E thật: gọi API thật, thao tác giao diện thật

Unit test chỉ chứng minh từng mảnh đúng. E2E thật chứng minh các mảnh nối được với nhau: token, quyền, route, dữ liệu trong DB. Vì vậy ở đây **không mock gì cả**.

## Khi nào cần

| Thay đổi đụng tới | Bắt buộc | Loại trong testcases.md |
|---|---|---|
| Endpoint, quyền, gọi giữa service | API thật | `api-real` |
| Màn hình, thao tác người dùng | Giao diện thật | `ui-real` |

Mỗi AC nhìn thấy được từ bên ngoài cần ít nhất một case `api-real` hoặc `ui-real`.

Lưu ý: `e2e/` và `playwright.config.ts` của `dev-tool-web` chạy `start:mock` và bỏ qua đăng nhập. Chúng vẫn có ích cho giao diện, nhưng **không được tính** là E2E thật.

## Chỗ viết và cách chạy

Trong `web/dev-tool-web` (dùng một runner cho cả API lẫn giao diện, kể cả luồng chỉ có backend):

```
e2e-real/<ten-luong>.api.spec.ts    # fixture `request` của Playwright
e2e-real/<ten-luong>.ui.spec.ts     # trình duyệt thật
```

```bash
npx playwright test --config playwright.real.config.ts e2e-real/<ten-luong>
```

App và các service phải đang chạy. App chạy bằng `npm run start:dev`, không dùng `start:mock`.

## Quy tắc viết

- Cấm `page.route`, mock provider, bypass đăng nhập, dữ liệu giả thay cho phản hồi API.
- Đăng nhập Keycloak thật bằng tài khoản test. Biến lấy từ `.env` cục bộ (tên trong `.env.example`); không in giá trị, không commit.
- API: kiểm status, envelope, và đọc lại bằng API khác để chắc dữ liệu đã lưu. Endpoint có phân quyền: 401, 403, 2xx bằng token thật.
- Giao diện: thao tác như người dùng, chờ phản hồi mạng thật, tải lại trang để kiểm dữ liệu còn, không có lỗi console. Chụp màn hình ở bước quan trọng.
- Dữ liệu test đặt tiền tố `e2e-`, tự tạo và tự dọn; không phụ thuộc bản ghi có sẵn, không sửa hay xóa dữ liệu không do test tạo.

## Môi trường và an toàn

- Mặc định chạy local. Môi trường dùng chung chỉ khi người dùng chỉ định. **Không bao giờ chạy lên production.**
- Trước khi chạy, xác nhận app đang gọi API tới đúng môi trường test (xem request thật trên mạng). Không chắc thì `BLOCKED`.
- Thao tác tốn tiền hoặc không hoàn tác được (gọi AI agent thật, đặt lệnh, gửi tin ra ngoài, xóa hàng loạt): hỏi người dùng trước.
- Thiếu service, tài khoản hay cấu hình: trả `BLOCKED`, ghi thiếu gì. Không thay bằng mock, không đánh `pass`, không tự skip.

## Bằng chứng trong báo cáo

Môi trường (URL), service đã chạy và commit, lệnh, số case pass/fail, đường dẫn ảnh chụp và trace, dữ liệu `e2e-` còn sót.

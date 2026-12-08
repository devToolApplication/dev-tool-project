---
title: Chạy Playwright E2E cho dev-tool-web
type: environment
permalink: code/environment/playwright-e2e
tags:
- playwright
- e2e
- fe
- keycloak
updated: 2026-12-08
---

# Chạy Playwright E2E cho dev-tool-web

## Observations
- [gotcha] Trang đăng nhập là Keycloak. Test phải điền username và password, submit, rồi mới vào được các route cần đăng nhập
- [gotcha] Tài khoản test không lưu trong repo hay trong sổ tay. Lấy từ người quản lý môi trường dev hoặc biến môi trường cục bộ, không commit
- [fix] Chạy test xong (pass hay fail) phải dừng dev server đã khởi động. Nên dùng `webServer` trong cấu hình Playwright vì nó tự dừng
- [fix] Nếu tự `Start-Process`, ghi lại PID rồi `Stop-Process` khi xong
- [why] Từng có tiến trình `ng serve` hoặc storybook bị bỏ quên, chiếm tài nguyên máy

## Relations
- relates_to [[Tech stack và bố cục dự án]]

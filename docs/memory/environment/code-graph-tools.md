---
title: Công cụ tra cấu trúc code
type: environment
permalink: code/environment/code-graph-tools
tags:
- gitnexus
- codegraph
- tooling
updated: 2026-12-08
---

# Công cụ tra cấu trúc code

## Observations
- [gotcha] Bản ghi cũ hướng dẫn dùng codegraph tại `.codegraph/codegraph.db`. Thư mục này không còn tồn tại (kiểm tra ngày 2026-12-08)
- [fix] Muốn tra ai gọi ai, hàm nào ảnh hưởng hàm nào, luồng thực thi: dùng gitnexus MCP (`query`, `context`, `impact`)
- [gotcha] gitnexus chỉ trả kết quả khi repo đã được index. Ngày 2026-12-08, `list_repos` trả về danh sách rỗng, cần chạy `gitnexus analyze` trước
- [why] Cấu trúc code để gitnexus lo, sổ tay chỉ ghi phần "vì sao" và "cẩn thận chỗ này"

## Relations
- relates_to [[MCP nằm trong cấu hình dự án]]

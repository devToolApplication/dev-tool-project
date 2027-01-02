# Đo model vẽ tranh trên máy thuê — 2027-01-02

- Máy: RTX 3060 12 GB, Hàn Quốc, 0,064 USD/giờ. Đã huỷ hết; danh sách instance rỗng.
- Tổng chi: 4,829 → 4,648 USD (0,18 USD), gồm lượt máy tự dừng giữa chừng và lượt hỏng do log cắt dòng.
- Model: `cagliostrolab/animagine-xl-3.1` + `h94/IP-Adapter`, 1344x768, 26 bước, cpu offload.
- Tốc độ: khoảng 25 giây/ảnh (đo qua mốc log). Cài đặt và tải model: 5–6 phút.

| Cách giữ nhân vật | Kết quả |
|---|---|
| IP-Adapter plus 0.55 | Giữ mặt rất tốt nhưng chép bố cục ảnh mẫu, bỏ qua lời tả. Loại. |
| IP-Adapter plus 0.25 | Theo lời tả, giữ tóc và trang phục khá tốt. Chọn. |
| plus-face 0.5 | Theo lời tả, giữ mặt tốt, trang phục lệch hơn. |
| Chỉ lời tả | Theo lời tả tốt nhất, nhân vật trôi nhiều hơn. |

Yếu: cảnh hai nhân vật có ảnh mẫu bị lẫn màu tóc và áo. Không ảnh mẫu thì đúng hơn nhưng nên vẽ xa.

`anh-so-sanh.jpg` cột `none` = chỉ lời tả, `low` = plus 0.25, `face` = plus-face 0.5. `video-thu.mp4`: 42 giây, không tiếng, ghép ngoài máy thuê, ảnh phóng từ 896 px.

<div align="center">
  <img src="custom_components/ricoh_im4500/brand/icon@2x.png" width="138" alt="Ricoh IM C4500 Full Monitoring icon" />

  # Ricoh IM C4500 Full Monitoring

  **Counter · CMYK toner · Paper · Printer alerts · Premium Lovelace cards**

  [![Version](https://img.shields.io/badge/version-0.2.0-245cc5?style=flat-square)](https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring/releases)
  [![HACS / Marketplace](https://img.shields.io/badge/Marketplace-HACS-1d9ba8?style=flat-square)](https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring)
  [![License: MIT](https://img.shields.io/badge/license-MIT-566078?style=flat-square)](LICENSE)

  **CÀI NHANH VÀO HOME ASSISTANT**

  [![Open repository in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=khaisilk1910&repository=ricoh_im_c4500_full_monitoring&category=integration)

  [![Open repository in HACS (legacy) or Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=khaisilk1910&repository=ricoh_im_c4500_full_monitoring&category=integration)

  **ĐÃ CÀI XONG? THÊM MÁY IN**

  [![Add integration to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ricoh_im4500)
</div>

> [!IMPORTANT]
> Nút **Marketplace/HACS** mở trang repository trên Home Assistant của bạn để **cài đặt mã**; nút **Add Integration** mở biểu mẫu cấu hình **sau khi đã cài** và khởi động lại Home Assistant. Các nút không tự cài đặt mà không có xác nhận. Nếu repository chưa được xuất bản vào catalog, chọn **Add from link / Custom repositories** theo hướng dẫn bên dưới.

## Tính năng

- **307+ Ricoh private-MIB counters** (số lượng thực tế phụ thuộc firmware); giữ tên/OID/loại counter để đối chiếu.
- **Sáu bộ đếm như bảng Counter của máy:** Copier Color, Copier B&W, Printer Color, Printer B&W, Color Total và B&W Total.
- **Toner CMYK:** Black, Cyan, Magenta, Yellow và dung lượng còn trống của hộp mực thải (khi máy công bố qua SNMP).
- **Cảnh báo máy:** kẹt giấy, hết giấy, nắp mở, tình trạng lỗi/cảnh báo, diễn giải nội dung lỗi từ Printer-MIB. Mã dịch vụ SCxxx chỉ hiện khi firmware trả về.
- **Ba thẻ Lovelace** tự phục vụ: Tổng quan, Cảnh báo và Sáu counter, có editor trực quan và tự đăng ký resource ở dashboard Storage mode.
- **Local polling** qua SNMP; không gọi SNMP từ thẻ UI, không gửi SNMP SET, không dùng cloud.
- **Khởi động nhẹ:** lịch SNMP ban đầu chạy nền; có diagnostics (che mật khẩu), log lỗi và tùy chọn chu kỳ cập nhật.

## Ví dụ 6 counter

| Chỉ số | Giá trị trên báo cáo mẫu |
|:--|--:|
| Copier Color | 18.077 |
| Copier B&W | 71.971 |
| Printer Color | 323.964 |
| Printer B&W | 102.167 |
| **Color Total** | **342.041** |
| **B&W Total** | **174.138** |

*Đây là giá trị từ ảnh báo cáo mẫu, không phải số liệu cố định trong chương trình. Sensor lấy dữ liệu theo từng kỳ đọc SNMP.*

## Cài đặt bằng Marketplace (Home Assistant 2026.11+)

1. Bấm nút **Open repository in Home Assistant Marketplace** ở đầu README; chọn Home Assistant instance của bạn.
2. Nếu repository chưa được liệt kê hoặc không mở được, vào **Settings → Marketplace → Add from link** và nhập:
   ```text
   https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring
   ```
3. Chọn loại **Integration** nếu giao diện hỏi, chọn **Install**.
4. **Restart Home Assistant** sau khi cài mã tích hợp.
5. Bấm **Add Integration** ở đầu README, hoặc vào **Settings → Devices & services → Add integration** và tìm `Ricoh IM C4500 Full Monitoring`.
6. Nhập địa chỉ máy in, SNMPv2c hoặc SNMPv3, tài khoản/community và chu kỳ đọc. Sau khi thêm, vào **Dashboard → Edit → Add card**, tìm `Ricoh IM C4500`.

**Home Assistant trước 2026.11:** nếu đang dùng HACS, bấm nút **HACS** bên trên; nếu không mở được, vào **HACS → ⋮ → Custom repositories**, điền URL repository, loại **Integration**, rồi tải về và restart HA.

### Cài đặt thủ công / nâng cấp từ v0.1.7

1. **Sao lưu** thư mục `custom_components/ricoh_im4500` hiện tại.
2. Chép toàn bộ thư mục `custom_components/ricoh_im4500` trong repo này vào thư mục `/config/custom_components/ricoh_im4500/` của Home Assistant.
3. Khởi động lại Home Assistant. **Không cần xóa thiết bị Ricoh đã cấu hình**; thiết bị sẽ giữ domain `ricoh_im4500`.
4. Kiểm tra thẻ trên Dashboard. Nếu resource chưa được tự đăng ký, thêm `/ricoh-im-c4500/ricoh-im-c4500-card.js?v=0.2.0` dạng **JavaScript module** trong **Settings → Dashboards → Resources** (Storage mode). Dashboard YAML mode cần khai báo resource theo tài liệu kỹ thuật.

## Ví dụ thẻ Lovelace

**Tổng quan**
```yaml
type: custom:ricoh-im-c4500-card
title: Ricoh IM C4500
host: 192.168.1.50
view: all
appearance: auto
show_faults: true
show_counter: true
show_toner: true
```

**Cảnh báo / hiện nội dung lỗi**
```yaml
type: custom:ricoh-im-c4500-alerts
title: Cảnh báo Ricoh
host: 192.168.1.50
```

**Sáu bộ đếm**
```yaml
type: custom:ricoh-im-c4500-counters
host: 192.168.1.50
```

Thay IP ví dụ bằng IP của máy in; cũng có thể chọn máy trong **visual card editor**. Muốn **chỉ hiện thẻ khi có lỗi**, xem [`examples/only_when_error.yaml`](examples/only_when_error.yaml).

## Hỗ trợ & yêu cầu

- Home Assistant **2026.3+** (local branding); thiết kế hỗ trợ Marketplace của 2026.11+. **Chưa kiểm tra end-to-end trên tất cả phiên bản Home Assistant.**
- Máy in Ricoh IM C4500 (ưu tiên) hoặc máy Ricoh có OID/MIB tương thích. UDP 161 từ **máy chủ Home Assistant** đến máy in phải thông.
- SNMPv2c read-only trên mạng LAN tin cậy hoặc SNMPv3 SHA/AES với thông số đúng trên máy. Ưu tiên SNMPv3 khi có thể; không đưa UDP 161 ra Internet.
- Các sensor báo lỗi chỉ có dữ liệu khi thiết bị cung cấp các OID liên quan; không suy đoán mã SCxxx.
- Nếu có lỗi, vào **Settings → System → Logs** và tìm `custom_components.ricoh_im4500`. Tải diagnostics trong trang thiết bị, kiểm tra dữ liệu nhạy cảm trước khi chia sẻ.

## Phát triển, kiểm thử và phát hành

```bash
python -m unittest discover -s tests -v
node --check custom_components/ricoh_im4500/www/ricoh-im-c4500-card.js
node tests/test_card.cjs
```

- CI gồm **unit tests**, **HACS/Marketplace validation** và **hassfest**; trạng thái cuối cùng xem ở tab [Actions](https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring/actions).
- Khi phát hành, tạo GitHub Release tag **`v0.2.0`** tương ứng `manifest.json` version `0.2.0`. Repository **public**, bật Issues, thêm description và topics (`home-assistant`, `ricoh`, `snmp`, `printer`, `lovelace`, `hacs`).
- Để có mặt trong **catalog công khai** phải gửi đề nghị và qua kiểm duyệt; custom repository có thể dùng trước. Nút Add nhanh chỉ hoạt động sau khi các file đã có trên GitHub.
- Mã nguồn và UI: [docs/TECHNICAL.md](docs/TECHNICAL.md) · [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [PUBLISHING.md](PUBLISHING.md).

**Miễn trừ:** Dự án cộng đồng không liên kết chính thức với Ricoh hoặc Home Assistant. Icon đồ họa là tác phẩm độc lập, không phải nhãn hiệu/logo Ricoh chính thức. Bản v0.2.0 được kiểm thử ở mức mã nguồn và dữ liệu SNMP mẫu; chưa có xác nhận thử nghiệm trực tiếp trên máy của bạn.

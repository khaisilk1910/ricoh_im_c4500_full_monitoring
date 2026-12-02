<div align="center">
  <img src="custom_components/ricoh_im4500/brand/icon@2x.png" width="138" alt="Ricoh IM C4500 Full Monitoring icon" />

  # Ricoh IM C4500 Full Monitoring

  **Counter · CMYK toner · Paper · Printer alerts · Premium Lovelace cards · Chốt kỳ thủ công**

  [![Version](https://img.shields.io/badge/version-0.3.1-245cc5?style=flat-square)](https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring/releases)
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

## FIX v0.3.1 - Correct color accounting from Ricoh Counter report

The prior 0.3.0 implementation wrongly used `Copy:Full Color + Print:Full Color` for `Color Total`, excluding single/two-color pages. **This could reject a legitimate closing reading as "larger than current".** Version 0.3.1 matches the printer's printed report:

| HA metric key | Real Ricoh SNMP source | Original type |
|---|---|---|
| `summary_color_total` | `...19.5.1.9.21`, `Total Prints: Color` | `608` |
| `summary_bw_total` | `...19.5.1.9.22`, `Total Prints: Black & White` | `609` |
| `summary_copy_color` | `Counter:Copy:Total - Counter:Copy:Black & White` | `200 - 201` |
| `summary_print_color` | `Counter:Print:Total - Counter:Print:Black & White` | `400 - 401` |
| `summary_copy_bw` | `Counter:Copy:Black & White` | `201` |
| `summary_print_bw` | `Counter:Print:Black & White` | `401` |

The two report totals are read **directly**, never reconstructed from Full Color-only rows. These OID row numbers are verified on the user's IM C4500 capture; the implementation resolves counter rows by original label plus type, not hardcoded row position. A `counter_report_consistency` diagnostic compares Color + B&W to machine total and logs mismatches on change. Existing sensor entity IDs and saved closing dates are preserved.

**Verified in the user's SNMP sample:** Color 342352 + B&W 175660 = Machine Total 518012. Therefore the 2026-11-17 closing values Color 342041 / B&W 174138 are valid for that sample. These are historical sample values, not live readings.

**Upgrade:** overwrite `custom_components/ricoh_im4500`, fully restart HA and hard-refresh the dashboard. Check the new `summary_color_total` and `summary_bw_total` state attributes for the direct SNMP `oid` and confirm `counter_report_consistency` is OK before entering the Nov 17 closing numbers. Do not delete the integration; a baseline already saved in an earlier version should be reviewed with the corrected totals.

## Chốt chỉ tiêu thủ công (từ v0.3.0) — Chốt chỉ tiêu linh hoạt, không cố định ngày

**Nhập trực tiếp ngày và số chốt kỳ trước trên thẻ**, Home Assistant sẽ lưu mốc vào sensor và tự tính sản lượng kỳ này bằng công thức `counter hiện tại − số chốt đã lưu`. Không tự reset ngày 1. Có nút **Sửa mốc** hoặc **Chốt kỳ mới** bất kỳ ngày nào, cùng lịch sử chốt bền vững.

| Chỉ tiêu | Hạn mức | Thông báo một lần khi đạt |
|---|---:|---:|
| Đen trắng | 2.500 trang/kỳ | **2.000** trang |
| Màu | 500 trang/kỳ | **450** trang |

**Thẻ Lovelace thêm mới:**

```yaml
type: custom:ricoh-im-c4500-quota
title: Chỉ tiêu in theo kỳ
host: 192.168.202.15
appearance: auto
```

- Ghi lại số chốt và ngày chốt **không cố định**, không cần file YAML package hoặc Utility Meter của bản hướng dẫn cũ.
- Tự phát thông báo trong Home Assistant khi đạt các ngưỡng 2.000/450, hoặc chạm hạn mức 2.500/500 (mỗi ngưỡng một lần một kỳ, không lặp khi restart).
- Sensor `quota_bw_used`, `quota_color_used`, hai sensor số trang còn lại, sensor ngày/mốc chốt, lịch sử và bốn binary sensor cảnh báo.
- Không chạy thêm SNMP từ Lovelace và không làm thay đổi thông số máy in.

**Xem trước thẻ chốt kỳ (ảnh minh họa, không phải dữ liệu máy trực tiếp):**

![Ricoh quota desktop](docs/quota_desktop.png)

[Ảnh giao diện điện thoại](docs/quota_mobile.png)

**[HƯỚNG DẪN CHỐT SỐ TỪNG BƯỚC](docs/MANUAL_QUOTA.md)** · [YAML THẺ MẪU](examples/quota_card.yaml)

## Tính năng

- **307+ Ricoh private-MIB counters** (số lượng thực tế phụ thuộc firmware); giữ tên/OID/loại counter để đối chiếu.
- **Sáu bộ đếm như bảng Counter của máy:** Copier Color, Copier B&W, Printer Color, Printer B&W, Color Total và B&W Total.
- **Toner CMYK:** Black, Cyan, Magenta, Yellow và dung lượng còn trống của hộp mực thải (khi máy công bố qua SNMP).
- **Cảnh báo máy:** kẹt giấy, hết giấy, nắp mở, tình trạng lỗi/cảnh báo, diễn giải nội dung lỗi từ Printer-MIB. Mã dịch vụ SCxxx chỉ hiện khi firmware trả về.
- **Bốn thẻ Lovelace** tự phục vụ: Tổng quan, Cảnh báo và Sáu counter, có editor trực quan và tự đăng ký resource ở dashboard Storage mode.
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
4. Kiểm tra thẻ trên Dashboard. Nếu resource chưa được tự đăng ký, thêm `/ricoh-im-c4500/ricoh-im-c4500-card.js?v=0.3.1` dạng **JavaScript module** trong **Settings → Dashboards → Resources** (Storage mode). Dashboard YAML mode cần khai báo resource theo tài liệu kỹ thuật.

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

**Thẻ nhập chỉ tiêu và ngày chốt (mới)**
```yaml
type: custom:ricoh-im-c4500-quota
title: Chỉ tiêu in kỳ hiện tại
host: 192.168.202.15
appearance: auto
```

Thẻ sẽ xuất hiện trong Lovelace Card Picker sau khi resource v0.3.1 được nạp. Xem [hướng dẫn chi tiết](docs/MANUAL_QUOTA.md).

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
- Khi phát hành, tạo GitHub Release tag **`v0.3.1`** tương ứng `manifest.json` version `0.3.1`. Repository **public**, bật Issues, thêm description và topics (`home-assistant`, `ricoh`, `snmp`, `printer`, `lovelace`, `hacs`).
- Để có mặt trong **catalog công khai** phải gửi đề nghị và qua kiểm duyệt; custom repository có thể dùng trước. Nút Add nhanh chỉ hoạt động sau khi các file đã có trên GitHub.
- Mã nguồn và UI: [docs/TECHNICAL.md](docs/TECHNICAL.md) · [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [PUBLISHING.md](PUBLISHING.md).

**Miễn trừ:** Dự án cộng đồng không liên kết chính thức với Ricoh hoặc Home Assistant. Icon đồ họa là tác phẩm độc lập, không phải nhãn hiệu/logo Ricoh chính thức. Bản v0.3.1 được kiểm thử ở mức mã nguồn, mô phỏng và giao diện trình duyệt; chưa được xác nhận hoạt động trực tiếp trên Home Assistant của bạn.

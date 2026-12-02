# Chốt kỳ in thủ công (Ricoh IM C4500)

## Vì sao dùng kỳ chốt thủ công?

Ngày chốt công nợ không cố định. **Không sử dụng Utility Meter tự reset ngày 1**. Thẻ lấy hai bộ đếm tích lũy thực tế trên máy Ricoh và hai số chốt bạn nhập trên biên bản:

```text
In đen trắng kỳ này = B&W Total hiện tại - B&W Total lúc chốt trước
In màu kỳ này       = Color Total hiện tại - Color Total lúc chốt trước
```

Hai loại counter **Color Total** và **B&W Total** của Ricoh được tích hợp tính từ Copy + Printer (đúng hình báo cáo của bạn), không dùng các bộ đếm kỹ thuật khác.

## Cách thêm thẻ

Sau khi đã cài/restart integration v0.3.1, vào **Dashboard → Edit → Add Card** tìm **Ricoh IM C4500 • Chốt số & Hạn mức**. Hoặc dán:

```yaml
type: custom:ricoh-im-c4500-quota
title: Chỉ tiêu in kỳ hiện tại
host: 192.168.202.15
appearance: auto
```

Thẻ gồm:

- Tiến độ sử dụng **B&W** theo hạn mức **2.500** trang, cảnh báo tại **2.000**.
- Tiến độ sử dụng **Color** theo hạn mức **500** trang, cảnh báo tại **450**.
- Ngày chốt có thể thay đổi và **hai ô nhập số chốt tích lũy**.
- Nút **Lấy counter hiện tại** để điền nhanh (kiểm tra lại ngày chốt trước khi lưu).
- Nút **Lưu số chốt kỳ trước** ở lần đầu. Các lần sau: **Sửa mốc hiện tại** (không đóng kỳ), hoặc **Chốt kỳ mới** (lưu kỳ cũ vào lịch sử và bắt đầu lại).
- Lịch sử tối đa 36 kỳ đã chốt.

## Ví dụ

Trên biên bản kỳ trước:

| Chỉ số | Số chốt trên biên bản |
|---|---:|
| B & W Total | 174.138 |
| Color Total | 342.041 |

Nhập **174138** và **342041** (không có dấu chấm phân cách), chọn **ngày chốt thực tế**, bấm **Lưu số chốt kỳ trước**. Giả sử counter hiện tại là 176.138 B&W và 342.491 màu, hệ thống hiện 2.000 / 2.500 B&W và 450 / 500 màu, sinh **2 thông báo cảnh báo** trong Home Assistant.

Nếu chốt mới vào bất cứ ngày nào, nhập số chốt mới. Mốc mới được lưu bền vững ở `.storage/ricoh_im4500_quota_<entry_id>` và các sensor tự tính lại theo kỳ mới. **Dữ liệu không bị mất khi restart**. Nếu nhập sai mốc, dùng **Sửa mốc hiện tại**. Thẻ không tác động vào số counter phần cứng máy in.

## Sensor mới

Tích hợp tạo thêm 8 sensor: `quota_bw_used`, `quota_color_used`, `quota_bw_remaining`, `quota_color_remaining`, `quota_bw_baseline`, `quota_color_baseline`, `quota_period_date`, `quota_history_count`. Đồng thời có 4 binary sensor đánh dấu ngưỡng cảnh báo và hạn mức (`quota_bw_warning_reached`, `quota_color_warning_reached`, `quota_bw_limit_reached`, `quota_color_limit_reached`).

Entity ID trong Home Assistant tùy tên thiết bị; tìm theo thuộc tính `ricoh_metric_key` hoặc UI **Devices & services → Ricoh → Entities**.

## Thông báo

Tích hợp tạo **Persistent Notification** khi B&W dùng >= 2.000, Color >= 450; nếu vượt 2.500/500 sẽ có thêm cảnh báo hạn mức. Mỗi ngưỡng chỉ phát sinh một lần trong **mỗi kỳ chốt**; dấu đã gửi được lưu vào bộ nhớ bền vững để không lặp sau khi restart. Một lần sửa mốc không tự xóa dấu đã gửi; **chốt kỳ mới** sẽ bắt đầu ngưỡng mới.

**Lưu ý:** Persistent Notification hiển thị trong Home Assistant, không tự gửi push đến điện thoại. Nếu muốn thông báo điện thoại, tạo automation khi binary sensor chuyển từ `off` sang `on`; ví dụ trong `examples/mobile_notification.yaml` (thay entity ID và notify service cho phù hợp).

## Bảo vệ dữ liệu

- Hai số chốt phải là **số nguyên không âm**, không vượt tổng counter máy đang đọc; không nhận ngày tương lai.
- Khi bắt đầu kỳ mới, số chốt không được nhỏ hơn kỳ trước; ngày chốt cũng không được lùi.
- Nếu máy bị reset bộ đếm và tổng hiện tại < mốc đã chốt, sensor sản lượng trả `unknown` thay vì số âm, ghi lỗi log để bạn xử lý; **không cảnh báo sai**.
- Dữ liệu chốt và lịch sử được giữ theo config entry của từng máy; không lưu trên trình duyệt hay gửi ra Internet.
- Thẻ chỉ đọc entity state và gọi service sau khi bạn bấm lưu; không yêu cầu SNMP GET mới mỗi lần mở Dashboard.
- Lúc khởi động, việc đọc một tệp JSON nhỏ không chặn quá trình quét SNMP chạy nền.

## Dịch vụ Home Assistant

```yaml
action: ricoh_im4500.set_closing_counters
data:
  entry_id: "ENTRY_ID_XEM_TU_THUOC_TINH_ENTITY"
  closing_date: "2026-11-18"
  bw_counter: 174138
  color_counter: 342041
  new_period: true
```

`new_period: false` là sửa mốc hiện tại (không tạo lịch sử kỳ mới). Có thể gọi action này từ **Developer Tools → Actions** nếu không dùng Dashboard.

## Nếu cần chốt một phần sản lượng trong tháng đầu tiên

Chỉ có thể tính chính xác số trang sau khi nhập **đúng counter tích lũy tại ngày chốt**. Không thể suy ngược sản lượng ngày trước khi nhập từ tổng máy hiện tại nếu không có biên bản/ảnh hoặc log chốt. Không giả lập dữ liệu lịch sử thiếu.


## Fix v0.3.1 - Closing numbers larger than the current color counter

Update to v0.3.1 before saving the 17 Nov 2026 closing: B&W `174138`, Color `342041`. The correct `Color Total` is the Ricoh-reported `Total Prints: Color` (type 608), not only `Full Color` pages. Verify the sensor `summary_color_total` points to the real printer OID shown in its attributes, and that `counter_report_consistency` indicates that color + B&W matches Machine Total. The integration does not silently accept an impossible negative consumption.

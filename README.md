# Ricoh IM C4500 / IM 4500 Full Counters cho Home Assistant

**Phiên bản 0.1.7 (thử nghiệm).** Tích hợp chỉ đọc dữ liệu SNMP, không gửi SNMP SET.

## Kiểm chứng bằng dữ liệu thật của IM C4500

Bản này được kiểm thử với bản ghi `snmpwalk -v2c -c public -On 192.168.202.15 1.3.6.1.4.1.367.3.2.1.2.19` do người dùng cung cấp. Bộ phân tích đọc **307/307 counter** trong bảng Ricoh và nhận diện đúng các trị số mẫu:

| Loại | Chỉ số | Giá trị trong bản ghi |
|---|---|---:|
| Machine Total | `19.1.0` / `19.5.1.9.1` | 518012 |
| Print Total | `19.2.0` / `19.5.1.9.8` | 427904 |
| Copy Total | `19.4.0` / `19.5.1.9.2` | 90108 |
| Print B&W | `19.5.1.9.9` | 103629 |
| Print Full Color | `19.5.1.9.11` | 323238 |
| Copy B&W | `19.5.1.9.3` | 72031 |
| Copy Full Color | `19.5.1.9.5` | 18077 |
| Duplex sides | `19.5.1.9.48` | 33435 |
| Scan >= A3 | `19.5.1.9.126` | 83 |
| Scan < A3 | `19.5.1.9.127` | 27550 |

Tất cả OID trong bảng phải thêm tiền tố `1.3.6.1.4.1.367.3.2.1.2.`. Các giá trị trên là **ảnh chụp tại thời điểm người dùng quét**, KHÔNG phải dữ liệu cập nhật trực tiếp.



## v0.1.7 – Sửa lỗi kết nối `no_readable_oids` dù SNMP thực tế có dữ liệu

- Nguyên nhân có khả năng cao: PySNMP (mặc định `lookupMib=True` ở GET/GETNEXT) có thể trả tên OID dạng ký hiệu như `SNMPv2-MIB::sysDescr.0`, trong khi code cũ chỉ chấp nhận chuỗi số `1.3.6.1.2.1.1.1.0`. Điều đó khiến bước probe báo sai `no_readable_oids` ngay cả khi máy phản hồi dữ liệu.
- Đã bật `lookupMib=False` với GET/GETNEXT và chuẩn hóa OID về dạng số qua `getOid()` khi PySNMP vẫn trả dạng MIB.
- Giữ nguyên 307 counter, 4 toner, hộp mực thải, khay giấy, bảng cảnh báo lỗi của v0.1.6.
- Kiểm thử trong môi trường mô phỏng: thành công; **chưa thử kết nối Home Assistant thật từ mạng của bạn**. Nếu vẫn lỗi, hãy chạy `snmpget` từ chính môi trường Home Assistant để phân biệt vấn đề mạng và quyền truy cập.

## v0.1.6 – Giám sát lỗi, cảnh báo, kẹt giấy, cửa mở

Bổ sung platform **binary_sensor** với các entity:

- `printer_problem`: Máy in đang lỗi (báo lỗi nghiêm trọng, lỗi từ Host Resources hoặc nắp đang mở).
- `printer_warning`: Máy có cảnh báo không nghiêm trọng.
- `paper_jam`: Máy báo kẹt giấy.
- `paper_empty`: Máy báo hết giấy (lấy trạng thái máy báo, **không** coi khay bypass trống là lỗi).
- `any_cover_open`: Một trong các nắp máy đang mở.
- `cover_open_*`: Từng nắp máy, ví dụ Front Cover, Right Cover, ADF Cover.

Các sensor thông tin:

- `active_alerts`, `critical_alerts`, `warning_alerts`: số cảnh báo **đang hoạt động**.
- `current_error_message`: nội dung cảnh báo và toàn bộ mã/độ nghiêm trọng trong thuộc tính `alerts`.
- `console_message`: thông báo đang hiển thị trên máy in (Printer-MIB).
- `historical_critical_events`, `historical_all_events`: số **sự kiện từ lần khởi động**, không phải số lỗi hiện hành.
- `fault_monitoring`: tình trạng phát hiện OID lỗi.

Nguồn SNMP:

```text
1.3.6.1.2.1.43.18.1.1       prtAlertTable (cảnh báo đang tồn tại)
1.3.6.1.2.1.43.6.1.1        prtCoverTable (nắp mở/đóng)
1.3.6.1.2.1.43.16.5.1.2     prtConsoleDisplayBufferText
1.3.6.1.2.1.43.5.1.1.18.1  prtAlertCriticalEvents
1.3.6.1.2.1.43.5.1.1.19.1  prtAlertAllEvents
1.3.6.1.2.1.25.3.5.1        hrPrinterTable (nếu firmware hỗ trợ)
```

**Đối chiếu với lần quét thật của máy:** lần quét trước có 8 nắp trong trạng thái `4` (đóng) và dòng màn hình `Ready`; hai bộ đếm tổng sự kiện lỗi lịch sử là `158` critical và `2768` all events. `prtAlertTable` không có row nào vào lúc quét (không thấy lỗi hiện hành lúc đó), do vậy **chưa có bản ghi lỗi thật để kiểm nghiệm dịch mã chi tiết trên IM C4500**.

**Không được hiểu `historical_critical_events=158` là máy đang có 158 lỗi!** Đây là tổng sự kiện kể từ lần khởi động; có thể bị reset. Nếu máy không hỗ trợ OID lỗi, `binary_sensor` tổng sẽ thành `unavailable` thay vì tự báo bình thường. Thiết bị mất mạng cũng sẽ làm các entity `unavailable`.

Bản 0.1.6 chưa được xác minh với máy đang gặp lỗi thực tế; mức cảnh báo và mã SC của Ricoh có thể không được firmware công bố qua SNMP. Không tự kích hoạt lỗi bằng cách mở cửa/nắp khi máy đang in.

### Ví dụ tự động thông báo điện thoại

Trong Home Assistant, tạo Automation có Trigger: binary_sensor **Máy in đang lỗi** chuyển sang **On**, Action: gửi `notify.mobile_app_TEN_DIEN_THOAI`. Thêm Automation thứ hai nếu muốn nhận thông báo khi entity chuyển sang `unavailable` (mất SNMP/mạng). Chọn entity ID thực tế tại Developer Tools > States vì HA tự tạo tên entity theo cấu hình.

Dùng khoảng cập nhật 60–120 giây khi cần nhận lỗi nhanh (tích hợp thăm dò theo chu kỳ, **không nhận trap tức thì**).

---

## Đọc mực CMYK và hộp mực thải (mới v0.1.5)

Bản ghi Printer-MIB gốc của IM C4500 xác nhận 5 vật tư:

| Sensor mới | Loại | Mức mực theo bản ghi | OID `1.3.6.1.2.1.43.11.1.1.9.*` |
|---|---|---:|---|
| `toner_black` | Black (K) | 30% | `.1.1` |
| `toner_cyan` | Cyan (C) | 50% | `.1.3` |
| `toner_magenta` | Magenta (M) | 60% | `.1.4` |
| `toner_yellow` | Yellow (Y) | 40% | `.1.5` |
| `waste_toner_free` | Chỗ trống hộp mực thải | 100% | `.1.2` |

Cột `.6` là tên vật tư; `.4` là class (3 = vật tư tiêu hao, 4 = receptacle), `.5` là type (3 = toner, 4 = waste toner), `.8` là capacity (bản ghi: 100), `.9` là level.

**Quan trọng**: theo RFC 3805, mức `prtMarkerSuppliesLevel` của hộp mực thải là **chỗ trống còn lại**, không phải phần hộp đã đầy. `100/100` là 100% chỗ trống, không phải báo đầy. Với toner thường, `30/100` tương đương 30% còn lại. Các trạng thái SNMP âm `-1`, `-2`, `-3` không được coi là phần trăm; khi không có dữ liệu đủ chính xác, sensor không được tạo.

Các sensor mới có tên tiếng Việt rõ ràng và ID ổn định bất kể thứ tự vật tư. Sensor `toner_low_count` đếm màu mực còn ≤ 20%; từ đây có thể tạo automation cảnh báo. Tất cả sensor giữ OID/giá trị gốc trong thuộc tính. Các sensor `standard_supply_*` cũ vẫn được giữ để tương thích với v0.1.4.

Các giá trị trên là tại thời điểm quét; Home Assistant sẽ tự đọc lại mỗi chu kỳ. `SNMPv2c` được xác minh bằng bản ghi thực tế, còn SNMPv3 vẫn chưa được xác minh hoạt động trên máy này.

## Cài đặt trên Home Assistant

1. Giải nén file ZIP.
2. Chép cả thư mục `custom_components/ricoh_im4500/` vào `/config/custom_components/ricoh_im4500/`, ghi đè phiên bản cũ.
3. Khởi động lại Home Assistant **hoàn toàn**.
4. Mở **Settings > Devices & Services > Add Integration**; tìm **Ricoh IM 4500 / IM C4500 Full Counters**.
5. Đặt Host `192.168.202.15` (hoặc IP mới của máy), Port `161`, version `v2c` và community `public` **để thử ngay trên mạng cục bộ của bạn**. Poll interval nên để `300` giây hoặc dài hơn.
6. Sau khi hoàn tất, vào thiết bị Ricoh và kiểm tra `Ricoh counter ... [#1]`, `[#2]`, `[#8]`; mục `Số counter Ricoh phát hiện` nên là 307 với firmware như bản ghi.

**Bảo mật:** SNMPv2c không mã hóa. `public` chỉ nên dùng để thử trên LAN được kiểm soát. Sau khi chạy được, tạo một community read-only khó đoán và giới hạn `Manager Address` vào IP Home Assistant; ưu tiên khắc phục SNMPv3 cho sử dụng lâu dài. Không mở UDP 161 ra Internet. Không cần quyền read-write, không cần bật trap.

## Đọc toàn bộ counter, không đoán index

Bảng: `1.3.6.1.4.1.367.3.2.1.2.19.5.1`

- `.2.{index}`: mã loại counter.
- `.3.{index}`: mã thay đổi/tăng.
- `.4.{index}`: mã đơn vị; lưu giá trị gốc.
- `.5.{index}`: tên counter của máy (ưu tiên dùng làm tên sensor).
- `.6.{index}`: mô tả.
- `.7.{index}`, `.8.{index}`: tối đa / tối thiểu.
- `.9.{index}`: giá trị counter **thực tế**.

Mỗi row có `.9` hợp lệ sẽ tạo một sensor riêng, với `original_name`, `counter_type`, `counter_unit_code`, `oid`, `index` và các thông số khác trong attributes. Các counter có cùng giá trị/tên nhưng khác index vẫn được giữ riêng để không bỏ sót dữ liệu. Tích hợp còn đọc scalar tổng, tình trạng, khay giấy, marker, vật tư và cảnh báo mà máy trả về. Dữ liệu từ các bảng phụ không được đảm bảo trên mọi firmware.

**Lưu ý về đơn vị:** Trong dữ liệu thật, mã đơn vị `51` ở các counter `Coverage` cho giá trị lớn (thí dụ `2003803`), **không phải phần trăm 0–100**. Phiên bản này giữ giá trị thô và không gán nhầm dấu `%`. Mã `64` (time) cũng giữ giá trị thô vì cần tài liệu xác nhận quy đổi sang đơn vị thời gian.

## SNMPv3 vẫn đang được chẩn đoán

Trong các lần thử trước, SNMPv3 AuthPriv SHA1/AES128 với `context_name=GWNCS` nhận `no_readable_oids`, nhưng thử độc lập SNMPv2c đã trả **2937 OID**, trong đó có 307 giá trị counter. Điều này chứng minh **SNMPv2c hoạt động**, không chứng minh SNMPv3 đã được sửa. Nếu cần SNMPv3, cần thử Net-SNMP trên chính máy chạy Home Assistant với cả context `GWNCS` và context trống, sử dụng cùng tài khoản/mật khẩu đã đặt trong Ricoh.

## Các sửa đổi trong v0.1.4 và v0.1.5

- Dựa trên capture thật của Ricoh IM C4500: parser được xác thực đủ 307 row, giá trị và tên.
- Ưu tiên tên gốc từ SNMP, thay vì nhãn hardcode có thể làm sai nghĩa.
- BULKWALK và WALK bật `lexicographicMode=False`, chỉ giữ OID trong subtree được yêu cầu. Tránh đọc lan sang phần MIB khác (đặc biệt Printer-MIB).
- Counter Coverage unit `51` không còn được hiển thị nhầm thành `%`; time unit `64` giữ nguyên dữ liệu thô.
- Vẫn giữ giao diện SNMPv2c/SNMPv3 và cơ chế kiểm tra lỗi từ v0.1.3.

## Kiểm thử

Từ thư mục giải nén (máy có Python):

```sh
python -m unittest discover -s tests -v
```

Các bài kiểm thử và parser chạy được mà không cần Home Assistant. **Chưa kiểm chứng kết nối trực tiếp của bản v0.1.4 với máy in hay cài đặt thật vào Home Assistant**. Sau khi cài, kiểm tra `Settings > System > Logs` nếu máy báo lỗi. Không gửi mật khẩu trong log công khai.

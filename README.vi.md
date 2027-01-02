# Smart Kettle

Đưa máy nước nóng uống liền Yunmi/Viomi đời cũ (`yunmi.kettle.r2`) vào Home Assistant, chạy trong mạng nhà, không qua đám mây.

[English](README.md)

> **Về dự án này:** Mình là dân tay ngang, không biết code. Mình chỉ nêu ý tưởng từ nhu cầu ở nhà, còn toàn bộ code do [Claude](https://claude.ai) (AI của Anthropic) viết. Bạn dùng thì lưu ý điều này giúp mình. Rất mong được mọi người báo lỗi, góp ý và sửa code.

> **Bản thử nghiệm:** đã qua test tự động. Phần đọc số liệu dựa trên câu trả lời của máy `yunmi.kettle.r2` thật.

## Vì sao cần

Các máy này dùng giao thức miIO cũ. Xiaomi Miot Auto hỏi theo kiểu MIoT nên máy báo lỗi `-4004`, và thực thể hiện ra không có số liệu.

## Tính năng

- Thẻ **bình nước nóng**: nhiệt độ nước, chế độ đang chọn, chỉnh nhiệt độ nút nước ấm (tới 90 °C)
- Cảm biến **nhiệt độ nước**, **nhiệt độ đang đặt**, **TDS**, **thời gian lưu nước**
- Ba cảm biến chẩn đoán, mặc định tắt: mã trạng thái, chu kỳ nhắc uống nước, số lần uống nước
- Đặt nhiệt độ xong thì đọc lại để chắc máy đã nhận
- Tự lấy IP và token từ Xiaomi Miot Auto nếu máy đã có ở đó
- Chọn được thời gian quét từ 5 đến 300 giây (mặc định 30) trong phần **Cấu hình**
- Tự cập nhật khi máy đổi IP, nếu Home Assistant thấy được DHCP của mạng nhà

Chưa có: bật/tắt, khóa trẻ em, rót nước và đổi chế độ từ xa. Chưa tìm thấy lệnh tương ứng.

## Model

| Model | Tình trạng |
|---|---|
| `yunmi.kettle.r2` | Đã thử đọc số liệu trên máy thật |
| `yunmi.kettle.r1`, `yunmi.kettle.r3` | Cùng bộ lệnh theo các dự án khác, chưa thử |

## Cài đặt

Cần Home Assistant 2026.10 trở lên.

**HACS:** ⋮ → Custom repositories → thêm `https://github.com/haigaru/ha-smart-kettle`, loại **Integration** → tải về → khởi động lại Home Assistant.

**Thủ công:** chép `custom_components/smart_kettle` vào thư mục `custom_components` của Home Assistant rồi khởi động lại.

Sau đó vào **Cài đặt → Thiết bị & dịch vụ → Thêm tích hợp → Smart Kettle**.

## Cảm ơn

Bộ lệnh tham khảo từ [lukezzz/homeassistant-yunmi-kettle](https://github.com/lukezzz/homeassistant-yunmi-kettle) và [goto100/homeassistant-yunmi](https://github.com/goto100/homeassistant-yunmi).

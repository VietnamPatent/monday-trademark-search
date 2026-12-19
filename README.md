# Công cụ tra cứu nhãn hiệu nội bộ (bản thử nghiệm giai đoạn 0)

Mô phỏng cú pháp IP-Search trên kho text tự dựng; ảnh mẫu nhãn lấy trực tiếp từ WIPO Publish.
Tài liệu nghiên cứu: https://claude.ai/artifact/3q1napwB9DMPRawXakFiqD

## Cấu trúc
- `tra_cuu/chuan_hoa.py` chuẩn hóa (bỏ dấu, tách từ), khóa đồng âm, khóa thị giác, tách yếu tố yếu viết dính
- `tra_cuu/chi_muc.py` chỉ mục trong bộ nhớ (từ vựng + CSR, chuỗi gộp cho regex, nhóm dạng bit)
- `tra_cuu/cau_lenh.py` bộ dịch câu lệnh IP-Search: = == === != !==, * ? _, +/-, (..)&n, ~n, AND/OR/AND NOT/OR NOT, ngoặc
- `tra_cuu/truc.py` sinh dòng tra theo trục Sổ tay v1.1 (tt, bh, tu, tien, hau, giua, dau-cuoi, thay1, bot1, them1, hv-ke, dong-am, thi-giac, tach-ghep, hv-tu, and, chu-roi, nuot, phuong-ngu, gan-giong)
- `tra_cuu/cham_diem.py` chấm điểm và mức CAO/TRUNG BÌNH/THẤP; bảng nhóm liên quan Phụ lục 2
- `tra_cuu/nhanh.py` tra nhanh một nhãn: sinh trục, chạy trên nhóm trùng + liên quan, lọc sơ bộ, chấm kỹ
- `nap/wipo_publish.py` nạp danh sách WIPO Publish theo lát số đơn (ngoài giờ hành chính, nghỉ ≥1,5 s, robots.txt, dừng khi gặp CAPTCHA)
- `api.py` API + trang tra nhanh cho Cloud Run; `appsheet/Code.gs` cầu nối AppSheet Core
- `data/kid_n25.txt` mẫu thật 989 đơn (WIPO Publish, MK:*KID* AND NCL:25, 19/12/2026); `data/vang_alittlekid.txt` tập vàng
- `kiem_thu/` kiểm thử (`python -m pytest kiem_thu -q`); `kiem_toc_do.py` đo tốc độ trên kho giả lập 1 triệu nhãn

## Chạy thử
    pip install -r requirements.txt
    python -m pytest kiem_thu -q
    uvicorn api:app --port 8080        # mở http://localhost:8080/?nhan=alittleKid.&nhom=25,35

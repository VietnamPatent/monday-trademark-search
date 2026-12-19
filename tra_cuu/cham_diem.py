"""Chấm độ tương tự giữa nhãn tra cứu và nhãn đối chứng, xếp mức CAO / TRUNG BÌNH / THẤP.

Đặc trưng (Sổ tay v1.1 Phần III, IV):
- cấu trúc: Damerau-Levenshtein trên phần mạnh viết liền; chứa trọn; trùng đầu/cuối theo quy tắc
  độ dài (2-3 ký tự: chỉ trùng toàn bộ; 4-5: xét 3-4 ký tự đầu/cuối; trên 5: 4-5 ký tự);
- phát âm: so khóa đồng âm; thị giác: so khóa thị giác;
- từ: tỉ lệ từ mạnh của nhãn tra cứu có mặt (trùng hoặc lệch 1 ký tự) trong đối chứng;
- hàng hóa: trùng nhóm, nhóm liên quan (Phụ lục 2), khác;
- hiệu lực: đơn bị từ chối, rút, từ bỏ không là căn cứ từ chối (ghi chú, hạ mức).
Ngưỡng ở bản thử là giả định ban đầu; hiệu chỉnh bằng tập vàng (các KẾT QUẢ TRA CỨU đã làm).
"""
from rapidfuzz import fuzz
from rapidfuzz.distance import DamerauLevenshtein as DL, Levenshtein

from . import chuan_hoa as ch

LIEN_QUAN = {
    1: (4, 5, 17, 35, 40), 2: (17, 19, 35, 37, 40, 42), 3: (5, 21, 35, 42, 44),
    4: (1, 35, 37, 40, 42), 5: (1, 3, 10, 35, 42, 44), 6: (11, 17, 19, 20, 35, 37, 40, 42),
    7: (8, 9, 11, 12, 21, 35, 37, 40, 42), 8: (7, 14, 21, 35, 37, 40, 42, 45),
    9: (10, 11, 16, 21, 28, 35, 38, 41, 42, 44), 10: (5, 9, 35, 42, 44),
    11: (6, 7, 9, 19, 20, 35, 37, 40, 42), 12: (7, 35, 37, 42), 13: (28, 35, 42, 45),
    14: (18, 25, 26, 35, 37, 40, 42), 15: (16, 28, 35, 41, 42), 16: (9, 35, 41, 42),
    17: (1, 2, 6, 19, 35, 37, 40, 42), 18: (14, 25, 28, 35, 42, 44),
    19: (2, 6, 11, 17, 35, 37, 40, 42), 20: (6, 21, 28, 35, 42), 21: (3, 8, 20, 35, 42, 44),
    22: (23, 24, 35, 42), 23: (22, 24, 26, 35, 42), 24: (23, 25, 26, 35, 42),
    25: (14, 18, 24, 35, 42), 26: (23, 24, 35, 42), 27: (19, 24, 35, 37, 42),
    28: (9, 16, 18, 20, 25, 35, 41, 42), 29: (5, 30, 31, 32, 33, 35, 42, 43),
    30: (1, 5, 29, 31, 32, 33, 35, 42, 43), 31: (5, 29, 30, 32, 35, 42, 43, 44),
    32: (5, 29, 30, 31, 33, 35, 42, 43), 33: (5, 29, 30, 31, 32, 35, 42, 43),
    34: (4, 14, 35, 42),
}
for _c in range(35, 46):
    LIEN_QUAN[_c] = tuple(x for x in range(35, 46) if x != _c)

KHONG_HIEU_LUC = {'TU CHOI', 'RUT DON', 'TU BO'}
TU_YEU_CHUNG = {  # yếu tố mô tả hay gặp; bổ sung tự động bằng tần suất trong nhóm
    'FASHION', 'SHOP', 'STORE', 'STYLE', 'CLOTHING', 'CLOTHES', 'WEAR', 'BABY', 'KIDS', 'KID',
    'MOM', 'BOUTIQUE', 'COLLECTION', 'DESIGN', 'BY', 'FOR', 'THE', 'AND', 'OF', 'CO', 'LTD',
    'VN', 'VIETNAM', 'VIET', 'NAM', 'THOI', 'TRANG', 'CUA', 'CHO', 'BE', 'SINCE', 'MADE', 'IN',
    'JEANS', 'PREMIUM', 'OFFICIAL', 'COM', 'WWW',
}


def nhom_lien_quan(nhom):
    kq = set()
    for c in nhom:
        kq.update(LIEN_QUAN.get(c, ()))
    kq.update((35, 42))
    return kq - set(nhom)


def _manh(tu, yeu):
    m = [w for w in tu if w not in yeu and not w.isdigit()]
    return m or tu


def so_dai(a, b, k):
    return a[:k] == b[:k] or a[-k:] == b[-k:]


def cham(q, c_nhan, c_nhom, c_trang_thai, q_nhom, yeu=TU_YEU_CHUNG):
    """Trả về dict điểm và lý do; với nhãn có yếu tố yếu viết dính (ALITTLEKID), so cả các lõi
    đã tách (ALITTLE, LITTLE) và lấy kết quả cao nhất."""
    q_tu = ch.tu_cua(ch.dang_bo(q))
    manh = _manh(q_tu, yeu)
    bien = [q]
    if len(manh) == 1:
        bien += [x for x in ch.phan_ra(manh[0], yeu)[1:]]
    tot = None
    for b in bien:
        d = _cham1(b, c_nhan, c_nhom, c_trang_thai, q_nhom, yeu)
        if b != q and d['diem'] > 0:
            d['ly_do'].insert(0, f'so theo lõi "{b}"')
        if tot is None or d['diem'] > tot['diem']:
            tot = d
    return tot


def _cham1(q, c_nhan, c_nhom, c_trang_thai, q_nhom, yeu):
    q_tu = ch.tu_cua(ch.dang_bo(q))
    c_tu = ch.tu_cua(ch.dang_bo(c_nhan))
    qm, cm_ = _manh(q_tu, yeu), _manh(c_tu, yeu)
    q_loi, c_loi, c_lien = ''.join(qm), ''.join(cm_), ''.join(c_tu)
    ly_do = []

    cau_truc = DL.normalized_similarity(q_loi, c_loi)
    if len(q_loi) >= 4 and q_loi in c_lien:
        cau_truc = max(cau_truc, 0.92)
        ly_do.append('chứa trọn phần mạnh')
    elif len(c_loi) >= 4 and c_loi in ''.join(q_tu):
        cau_truc = max(cau_truc, 0.85)
        ly_do.append('phần mạnh đối chứng nằm trong nhãn tra cứu')
    if len(q_loi) >= 6 and len(c_lien) > len(q_loi):   # nhãn tra cứu nằm gần trọn trong đối chứng
        cau_truc = max(cau_truc, fuzz.partial_ratio(q_loi, c_lien) / 100 * 0.9)
    L = len(q_loi)
    if L <= 3:
        if q_loi in c_tu or q_loi == c_loi:
            cau_truc = max(cau_truc, 0.9)
            ly_do.append('trùng toàn bộ (nhãn ngắn)')
        else:
            cau_truc = min(cau_truc, 0.6)
    else:
        k = 3 if L <= 5 else 4
        if len(c_loi) >= k and so_dai(q_loi, c_loi, k):
            cau_truc = min(1.0, cau_truc + 0.08)
            ly_do.append(f'trùng {k} ký tự đầu/cuối')

    am = DL.normalized_similarity(ch.khoa_am(q_loi), ch.khoa_am(c_loi))
    hinh = DL.normalized_similarity(ch.khoa_hinh(q_loi), ch.khoa_hinh(c_loi))
    if am >= 0.99 and cau_truc < 0.99:
        ly_do.append('trùng khóa đồng âm')
    if hinh >= 0.99 and cau_truc < 0.99:
        ly_do.append('trùng khóa thị giác')

    co = 0
    for w in qm:
        if any(w == x or (len(w) >= 4 and Levenshtein.distance(w, x) <= 1) for x in c_tu):
            co += 1
    ty_le_tu = co / len(qm)
    if ty_le_tu and len(qm) > 1:
        ly_do.append(f'có {co}/{len(qm)} từ mạnh')

    diem = max(cau_truc, am * 0.96, hinh * 0.94, ty_le_tu * 0.9 if len(qm) > 1 else 0)

    qn = set(q_nhom)
    cn = set(c_nhom)
    if qn & cn:
        hh, hh_txt = 1.0, 'trùng nhóm ' + ','.join(map(str, sorted(qn & cn)))
    elif nhom_lien_quan(qn) & cn:
        hh, hh_txt = 0.75, 'nhóm liên quan ' + ','.join(map(str, sorted(nhom_lien_quan(qn) & cn)))
    else:
        hh, hh_txt = 0.4, 'nhóm khác'

    tt = ch.dang_bo(c_trang_thai)
    con_hl = tt not in KHONG_HIEU_LUC
    if diem >= 0.85 and hh >= 0.75:
        muc = 'CAO'
    elif diem >= 0.72 and hh >= 0.75 or diem >= 0.9:
        muc = 'TRUNG BÌNH'
    else:
        muc = 'THẤP'
    if not con_hl and muc != 'THẤP':
        ly_do.append(f'{c_trang_thai}: không là căn cứ từ chối')
        muc = 'THẤP'
    if tt == 'HET HAN':
        ly_do.append('hết hạn: kiểm ngày, còn là căn cứ nếu chưa quá 5 năm (Đ.74.2.h)')
    return {'diem': round(diem, 3), 'cau_truc': round(cau_truc, 3), 'am': round(am, 3),
            'hinh': round(hinh, 3), 'tu': round(ty_le_tu, 3), 'hang_hoa': hh_txt, 'muc': muc,
            'ly_do': ly_do}

"""Chuẩn hóa chuỗi nhãn hiệu và sinh khóa so khớp.

Ba dạng lưu cho mỗi nhãn:
- dang_dau  : viết hoa, giữ dấu tiếng Việt (toán tử == của IP-Search).
- dang_bo   : viết hoa, bỏ dấu, Đ -> D (toán tử =, mặc định).
- khoa_am / khoa_hinh : khóa đồng âm và khóa thị giác theo Sổ tay v1.1 mục 3.5.3, 3.5.4,
  dùng cho chấm điểm và tìm ứng viên nhanh, không dùng cho câu lệnh IP-Search.

Ranh giới từ: mọi ký tự không phải chữ hoặc số đều tách từ (IP-Search: "ESOP-KID", "KID'S ZOO"
khớp KID; "B.T.KIDS" không khớp KID).
"""
import re
import unicodedata

TU = re.compile(r'[^\W_]+')   # chữ hoặc số liền nhau (mọi bảng chữ)


def nfc(s):
    return unicodedata.normalize('NFC', s or '')


def bo_dau(s):
    """Bỏ dấu tiếng Việt, đổi Đ thành D."""
    s = nfc(s).replace('Đ', 'D').replace('đ', 'd')
    return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c))


def dang_dau(s):
    """Viết hoa, giữ dấu, gộp khoảng trắng."""
    return ' '.join(nfc(s).upper().split())


def dang_bo(s):
    """Viết hoa, bỏ dấu, gộp khoảng trắng."""
    return ' '.join(bo_dau(s).upper().split())


def tu_cua(s_hoa):
    """Danh sách từ của một chuỗi đã viết hoa (chữ và số liền nhau)."""
    return TU.findall(s_hoa)


def lien(s_hoa):
    """Chuỗi bỏ mọi ký tự không phải chữ, số (dạng viết liền)."""
    return ''.join(TU.findall(s_hoa))


# ---------------------------------------------------------------------------------------------
# Khóa đồng âm (Sổ tay 3.5.3): B/P, C/K(/Q), I/Y, N/L, F/PH, CH/TR, X/S, SH/S, J/GI/Z/R/D
# ---------------------------------------------------------------------------------------------
_AM_CUM = [  # thứ tự quan trọng: cụm dài trước
    ('PH', 'F'), ('SH', 'S'), ('TR', 'C'), ('CH', 'C'), ('GI', 'Z'), ('QU', 'KW'), ('CK', 'K'),
    ('GH', 'G'), ('NGH', 'NG'), ('KH', 'K'), ('TH', 'T'),
]
_AM_KY = str.maketrans({'P': 'B', 'C': 'K', 'Q': 'K', 'Y': 'I', 'L': 'N', 'X': 'S',
                        'J': 'Z', 'R': 'Z', 'D': 'Z', 'W': 'V'})


def khoa_am(s):
    """Khóa đồng âm của chuỗi (bỏ dấu, liền), gộp ký tự đôi. Đ giữ âm D cứng (ký hiệu T không
    dùng vì T là âm khác), D thường nhập nhóm Z theo Sổ tay."""
    w = nfc(s).upper().replace('Đ', '§').replace('@', 'A')
    w = ''.join(TU.findall(bo_dau(w).upper().replace('§', '0D0')))
    for a, b in _AM_CUM:
        w = w.replace(a, b)
    w = w.translate(_AM_KY).replace('0Z0', 'D')
    return re.sub(r'(.)\1+', r'\1', w)


# ---------------------------------------------------------------------------------------------
# Khóa thị giác (Sổ tay 3.5.4): P/B, L/I, M/N, G/C, O/Q, a/@; thêm số dễ nhầm chữ.
# ---------------------------------------------------------------------------------------------
_HINH_KY = str.maketrans({'B': 'P', 'L': 'I', '1': 'I', 'J': 'I', 'M': 'N', 'G': 'C',
                          'Q': 'O', '0': 'O', '@': 'A', '5': 'S', '8': 'P', 'V': 'U'})


def khoa_hinh(s):
    """Khóa thị giác của chuỗi (bỏ dấu, liền)."""
    w = lien(dang_bo(s).replace('@', 'A'))
    w = w.replace('RN', 'M').replace('VV', 'W').replace('CL', 'D')
    return w.translate(_HINH_KY)


MAO_TU = ('THE', 'AN', 'A')


def phan_ra(w, yeu):
    """Tách yếu tố yếu viết dính vào từ mạnh: ALITTLEKID -> {ALITTLEKID, ALITTLE, LITTLE}.
    Bỏ từ yếu (dài từ 3) ở đầu/cuối và mạo từ tiếng Anh ở đầu, khi phần còn lại dài từ 3."""
    kq = [w]
    hang = [w]
    while hang:
        x = hang.pop()
        for y in yeu:
            if len(y) >= 3 and len(x) - len(y) >= 3:
                for z in ((x[:-len(y)],) if x.endswith(y) else ()) + ((x[len(y):],) if x.startswith(y) else ()):
                    if z not in kq:
                        kq.append(z); hang.append(z)
        for m in MAO_TU:
            if x.startswith(m) and len(x) - len(m) >= 4 and x[len(m):] not in kq:
                kq.append(x[len(m):]); hang.append(x[len(m):])
    return kq

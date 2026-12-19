"""Sinh dòng tra cứu theo các trục của Sổ tay v1.1, viết bằng cú pháp IP-Search.

Mỗi dòng sinh ra là (loai_bien_the, toan_tu, noi_dung). Cùng một danh sách dòng chạy được trên
bộ máy cục bộ (cau_lenh.BoMay) và dán được vào IP-Search để đối chiếu.
Phần cơ học phỏng theo scripts/kiem_ke_hoach.py của skill tra-cuu-nhan-hieu (sinh_ky_tu,
thay_cap); các trục ngữ nghĩa (dịch, phiên âm) cần từ điển, chưa làm ở bản thử.
"""
from . import chuan_hoa as ch

CAP_DONG_AM = (('B', 'P'), ('C', 'K'), ('I', 'Y'), ('N', 'L'), ('F', 'PH'), ('CH', 'TR'),
               ('X', 'S'), ('J', 'Z'), ('J', 'R'), ('J', 'D'), ('GI', 'Z'), ('GI', 'R'),
               ('GI', 'D'), ('J', 'GI'), ('SH', 'S'), ('C', 'Q'), ('K', 'Q'), ('V', 'W'))
CAP_THI_GIAC = (('P', 'B'), ('L', 'I'), ('M', 'N'), ('G', 'C'), ('O', 'Q'), ('A', '@'),
                ('O', '0'), ('I', '1'), ('S', '5'))
PHUONG_NGU = (('ẬT', 'ỰT'), ('ẤT', 'ỨT'), ('CH', 'TR'), ('S', 'X'), ('D', 'V'), ('D', 'GI'),
              ('UYÊN', 'IÊN'), ('ANH', 'ĂN'))


def thay_cap(w, cap):
    kq = []
    for a, b in cap:
        for x, y in ((a, b), (b, a)):
            i = w.find(x)
            while i >= 0:
                kq.append(w[:i] + y + w[i + len(x):])
                i = w.find(x, i + 1)
    return kq


def _don_vi(tu, yeu):
    """Đơn vị để sinh biến thể ký tự: các từ mạnh dài từ 3 ký tự; nhãn một từ thì cả chuỗi."""
    manh = [w for w in tu if w not in yeu] or tu
    if len(manh) > 1:
        manh = [w for w in manh if len(w) >= 3] or manh
    kq = []
    for w in manh:
        pr = ch.phan_ra(w, yeu)
        loi_cuoi = [x for x in pr if len(ch.phan_ra(x, yeu)) == 1]
        for x in pr:
            if x not in [k for k, _ in kq]:
                kq.append((x, x == w or x in loi_cuoi))
    return kq


def sinh(nhan, yeu=(), toi_da_moi_loai=40):
    """Danh sách (loai, toan_tu, noi_dung) cho một nhãn chữ."""
    dau = ch.dang_dau(nhan)
    bo = ch.dang_bo(nhan)
    tu = ch.tu_cua(bo)
    tu_dau = ch.tu_cua(dau)
    yeu = {ch.dang_bo(y) for y in yeu}
    if not tu:
        return []
    nhieu = len(tu) > 1
    lien = ''.join(tu)
    dong = []

    def them(loai, nd, tt='='):
        if nd and (loai, tt, nd) not in seen:
            seen.add((loai, tt, nd))
            dong.append((loai, tt, nd))
    seen = set()

    them('tt', bo, '===')
    if dau != bo:
        them('dau', dau, '==')
    them('bh', '*' + '*'.join(tu) + '*')
    if nhieu:
        for w in tu:
            them('tu', w)
        them('tach-ghep', lien)
        them('and', ' '.join('+' + w for w in tu))
        if len(tu) >= 3:
            for i, a in enumerate(tu):
                for b in tu[i + 1:]:
                    them('and', f'+{a} +{b}')
        for i in range(len(tu) - 1):
            hv = tu[:i] + [tu[i + 1], tu[i]] + tu[i + 2:]
            them('hv-tu', '*' + '*'.join(hv) + '*')
        for i, (a, b) in enumerate(zip(tu, tu[1:])):
            if a[-1] == b[0]:
                them('nuot', ''.join(tu[:i + 1]) + ''.join(tu[i + 1:])[1:])
    if not nhieu and lien.isalpha() and 2 <= len(lien) <= 4:
        them('chu-roi', '*'.join(lien))
    for w, day_du in _don_vi(tu, yeu):
        n = len(w)
        dem = {}

        def t(loai, nd, tt='='):
            if dem.get(loai, 0) < toi_da_moi_loai:
                dem[loai] = dem.get(loai, 0) + 1
                them(loai, nd, tt)
        if n >= 3:
            for k in range(3, n + 1):
                t('tien', w[:k] + '*')
                t('hau', '*' + w[n - k:])
        if n >= 5 and day_du:
            for k in (3, 4):
                for i in range(1, n - k):
                    t('giua', '*' + w[i:i + k] + '*')
        if n >= 4 and day_du:
            for h in (2, 3):
                for c in (2, 3):
                    if h + c <= n:
                        t('dau-cuoi', w[:h] + '*' + w[n - c:])
        for i in range(n):
            t('thay1', w[:i] + '_' + w[i + 1:])
        if n >= 3:
            for i in range(n):
                t('bot1', w[:i] + '?' + w[i + 1:])
        if n >= 2:
            t('them1', '?'.join(w))
        for i in range(n - 1):
            if w[i] != w[i + 1]:
                t('hv-ke', w[:i] + w[i + 1] + w[i] + w[i + 2:])
        for v in thay_cap(w, CAP_DONG_AM):
            t('dong-am', v)
        if day_du:
            for v in thay_cap(w, CAP_THI_GIAC):
                t('thi-giac', v)
        if w not in tu:                      # phần mạnh tách từ từ dính liền: tra như một từ
            them('tu', w)
        if not nhieu and n >= 6:
            for i in range(3, n - 2):
                t('tach-ghep', w[:i] + '*' + w[i:])
        t('gan-giong', w + ('~1' if n <= 5 else '~2'))
    for w in tu_dau:
        if ch.bo_dau(w) != w:
            for v in thay_cap(w, PHUONG_NGU):
                them('phuong-ngu', v, '==')
    return dong

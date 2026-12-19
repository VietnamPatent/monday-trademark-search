"""Bộ dịch câu lệnh kiểu IP-Search.

Một truy vấn gồm nhiều dòng điều kiện, mỗi dòng:
    [LIÊN KẾT] [(...] Ô TOÁN_TỬ NỘI_DUNG [...)]
LIÊN KẾT (đặt ở đầu dòng sau, nối với dòng trước): AND, OR, AND NOT, OR NOT; mặc định AND.
Ô: nhan-hieu (mặc định), chu-don, nhom, trang-thai, so-don.
TOÁN_TỬ: =  (bỏ dấu, không phân biệt hoa thường; mặc định)
         == (đúng dấu)   === (trùng cả chuỗi, không nhận ký tự đại diện)
         != (không chứa, bỏ dấu)   !== (không chứa, đúng dấu)
NỘI_DUNG (ô chữ), theo hướng dẫn F2 và phép thử 16/11/2026:
    khoảng trắng = OR theo từ; +từ bắt buộc; -từ loại; (a b c)&2 hoặc &50% ít nhất k từ;
    * 0+ ký tự, vượt khoảng trắng; ? 0-1 ký tự; _ đúng 1 ký tự; từ~1, từ~2 gần giống;
    từ^5 trọng số (bỏ qua vì kết quả sắp theo số đơn); "a b" cụm từ liền nhau.
Kết quả sắp theo số đơn như IP-Search.
"""
import re
import time

import numpy as np
from rapidfuzz import process
from rapidfuzz.distance import Levenshtein

from . import chuan_hoa as ch
from .chi_muc import Khung

O_TRUONG = {'nhan-hieu': 'nhan', 'nhan': 'nhan', 'nh': 'nhan', 'chu-don': 'chu', 'chu': 'chu'}
TOAN_TU = ('===', '!==', '==', '!=', '=')
LIEN_KET = ('AND NOT', 'OR NOT', 'AND', 'OR')
TRAI = r'(?<![^\W_])'      # trước không phải chữ/số
PHAI = r'(?![^\W_])'       # sau không phải chữ/số
NGAN = r'(?:[^\w\n]|_)+'    # khoảng cách giữa hai từ trong cụm

DONG = re.compile(
    r'^\s*(?:(AND NOT|OR NOT|AND|OR)\s+)?(\(*)\s*(?:([a-z\-]+)\s*)?(===|!==|==|!=|=)?\s*(.*?)\s*(\)*)\s*$',
    re.I)


class LoiCauLenh(ValueError):
    pass


# ---------------------------------------------------------------------------------------------
# Tách nội dung ô chữ thành mệnh đề
# ---------------------------------------------------------------------------------------------
MENH_DE = re.compile(r'''
    (?P<nhom>[+-]?\((?P<ds>[^()]*)\)&(?P<k>\d+%?))   # (a b c)&2
  | (?P<cum>[+-]?"[^"]*")                               # "cụm từ"
  | (?P<tu>\S+)                                         # từ, có thể có + - * ? _ ~n ^n
''', re.X)


def tach_noi_dung(nd):
    """Trả về danh sách (dau, loai, gia_tri) với dau trong '+', '-', '' ."""
    kq = []
    for m in MENH_DE.finditer(nd):
        if m.group('nhom'):
            s = m.group('nhom')
            dau = s[0] if s[0] in '+-' else ''
            kq.append((dau or '+', 'nhom', (m.group('ds').split(), m.group('k'))))
        elif m.group('cum'):
            s = m.group('cum')
            dau = s[0] if s[0] in '+-' else ''
            kq.append((dau, 'cum', s.lstrip('+-').strip('"')))
        else:
            s = m.group('tu')
            dau = s[0] if s[0] in '+-' and len(s) > 1 else ''
            kq.append((dau, 'tu', s[len(dau):]))
    return kq


# ---------------------------------------------------------------------------------------------
# So khớp một từ
# ---------------------------------------------------------------------------------------------
def mau_ky_tu_dai_dien(tu):
    """Regex của một từ có * ? _ (ranh giới từ ở hai đầu, trừ khi đầu/cuối là *)."""
    dau_sao, cuoi_sao = tu.startswith('*'), tu.endswith('*')
    loi = tu.strip('*')
    phan = []
    for c in loi:
        if c == '*':
            phan.append(r'[^\n]*?')
        elif c == '?':
            phan.append(r'[^\n]?')
        elif c == '_':
            phan.append(r'[^\n]')
        else:
            phan.append(re.escape(c))
    if not loi:
        return None
    return re.compile(('' if dau_sao else TRAI) + ''.join(phan) + ('' if cuoi_sao else PHAI))


class BoMay:
    """Chạy câu lệnh trên một ChiMuc."""

    def __init__(self, cm):
        self.cm = cm
        self._pv = (None, None)

    def _mat_na_pv(self, pham_vi):
        """Mặt nạ của phạm vi, lưu tạm theo đối tượng (một lượt tra nhanh dùng một phạm vi)."""
        if self._pv[0] is not pham_vi:
            self._pv = (pham_vi, self._tu_mat_na(pham_vi))
        return self._pv[1]

    def _rong(self):
        return np.zeros(self.cm.n, dtype=bool)

    def _tu_mat_na(self, dong):
        m = self._rong()
        if len(dong):
            m[np.asarray(dong, dtype=np.int64)] = True
        return m

    def khop_tu(self, truong, dang, tu, pham_vi=None):
        """Mặt nạ bool các dòng có từ khớp."""
        cm = self.cm
        tv = cm.tv[truong, dang]
        chuan = ch.dang_dau if dang == 'dau' else ch.dang_bo
        tu = re.sub(r'\^\d+(\.\d+)?$', '', tu)
        m = re.fullmatch(r'(.+?)~(\d*)', tu)
        if m and not any(c in m.group(1) for c in '*?_'):
            goc = chuan(m.group(1))
            n = int(m.group(2)) if m.group(2) else (1 if len(goc) <= 5 else 2)
            n = min(n, 2)
            ks = []
            for L in range(max(1, len(goc) - n), len(goc) + n + 1):
                ds, chi = tv.theo_dai(L)
                if ds:
                    hop = process.extract(goc, ds, scorer=Levenshtein.distance, score_cutoff=n,
                                          limit=None)
                    ks += [chi[k] for _, _, k in hop]
            return self._tu_mat_na(tv.dong_cua_nhieu(ks))
        tu = chuan(tu)
        if any(c in tu for c in '*?_'):
            rx = mau_ky_tu_dai_dien(tu)
            if rx is None:                       # chỉ có '*': mọi dòng có giá trị
                return np.array([bool(v) for v in cm.gia_tri[truong, dang]])
            loi = tu.strip('*')
            if '*' not in loi and re.fullmatch(r'[\w?]+', loi):
                # mẫu nằm trong một từ (KI_, KID?, *KID, *ANA*): regex trên từ vựng, vì '*' ở
                # đầu/cuối vượt khoảng trắng cũng chỉ cần một từ chứa phần lõi
                rx_tu = re.compile(('' if tu.startswith('*') else '^') + rx.pattern.replace(TRAI, '').replace(PHAI, '')
                                   + ('' if tu.endswith('*') else '$'), re.M)
                ks = tv.khung.dong_khop(rx_tu)
                return self._tu_mat_na(tv.dong_cua_nhieu(ks))
            tien = re.match(r'[^\W_]+', tu)
            if tien and not tu.startswith('*'):
                # có tiền tố chữ đứng đầu từ (KID*, PA*OL): khoảng nhị phân rồi kiểm lại
                dong = np.unique(tv.dong_cua_nhieu(list(tv.khoang_tien_to(tien.group(0)))))
                if re.fullmatch(r'[^\W_]+\*', tu) or len(dong) == 0:
                    return self._tu_mat_na(dong)
                if pham_vi is not None:
                    dong = dong[self._mat_na_pv(pham_vi)[dong]]
                gt = cm.gia_tri[truong, dang]
                return self._tu_mat_na(Khung([gt[i] for i in dong], dong).dong_khop(rx))
            k = cm.khung[truong, dang] if pham_vi is None else cm.khung_con(truong, dang, pham_vi)
            return self._tu_mat_na(k.dong_khop(rx))
        cac_tu = ch.tu_cua(tu)
        if len(cac_tu) == 1:
            k = tv.chi_so(cac_tu[0])
            return self._tu_mat_na(tv.dong_cua(k)) if k >= 0 else self._rong()
        if not cac_tu:
            return self._rong()
        return self.khop_cum(truong, dang, cac_tu, pham_vi)

    def khop_cum(self, truong, dang, cac_tu, pham_vi=None):
        cm = self.cm
        rx = re.compile(TRAI + NGAN.join(re.escape(w) for w in cac_tu) + PHAI)
        k = cm.khung[truong, dang] if pham_vi is None else cm.khung_con(truong, dang, pham_vi)
        return self._tu_mat_na(k.dong_khop(rx))

    def khop_noi_dung(self, truong, dang, nd, pham_vi=None):
        bat_buoc, tuy_chon, loai = [], [], []
        for dau, loai_md, gt in tach_noi_dung(nd):
            if loai_md == 'nhom':
                ds, k = gt
                mats = [self.khop_tu(truong, dang, w, pham_vi) for w in ds]
                dem = np.sum(mats, axis=0) if mats else np.zeros(self.cm.n)
                can = (int(k[:-1]) * len(ds) + 99) // 100 if k.endswith('%') else int(k)
                mn = dem >= max(can, 1)
            elif loai_md == 'cum':
                cac_tu = ch.tu_cua((ch.dang_dau if dang == 'dau' else ch.dang_bo)(gt))
                mn = self.khop_cum(truong, dang, cac_tu, pham_vi) if cac_tu else self._rong()
            else:
                mn = self.khop_tu(truong, dang, gt, pham_vi)
            {'+': bat_buoc, '-': loai}.get(dau, tuy_chon).append(mn)
        if bat_buoc:
            kq = np.logical_and.reduce(bat_buoc)
        elif tuy_chon:
            kq = np.logical_or.reduce(tuy_chon)
        else:
            kq = self._rong()
        for mn in loai:
            kq &= ~mn
        return kq

    # -- một dòng điều kiện -----------------------------------------------------------------
    def chay_dong(self, o, tt, nd, pham_vi=None):
        cm = self.cm
        o = (o or 'nhan-hieu').lower()
        tt = tt or '='
        if o in ('nhom', 'nhom-sp-dv', 'nice'):
            cac = [int(x) for x in re.split(r'[,\s]+', nd) if x.isdigit()]
            m = cm.nhom_bit & np.uint64(sum(1 << c for c in cac)) != 0
            return ~m if tt.startswith('!') else m
        if o in ('trang-thai', 'tt'):
            ma = [k for k, t in enumerate(cm.ten_trang_thai) if ch.dang_bo(t) == ch.dang_bo(nd)]
            m = np.isin(cm.trang_thai_ma, ma)
            return ~m if tt.startswith('!') else m
        if o in ('so-don', 'so'):
            s = re.sub(r'[^0-9*]', '', nd)
            rx = re.compile(re.escape(s).replace(r'\*', '.*') + '$')
            m = np.array([bool(rx.match(x[1:]) or rx.match(x)) for x in cm.so_don])
            return ~m if tt.startswith('!') else m
        truong = O_TRUONG.get(o)
        if truong is None:
            raise LoiCauLenh(f'Ô không hỗ trợ: {o}')
        if tt == '===':
            if any(c in nd for c in '*?_'):
                return self._rong()          # === không nhận ký tự đại diện (phép thử === KID* = 0)
            dang = 'dau' if ch.bo_dau(nd) != nd else 'bo'
            dich = (ch.dang_dau if dang == 'dau' else ch.dang_bo)(nd)
            return np.array([v == dich for v in cm.gia_tri[truong, dang]])
        dang = 'dau' if tt in ('==', '!==') else 'bo'
        m = self.khop_noi_dung(truong, dang, nd, pham_vi)
        return ~m if tt.startswith('!') else m

    # -- cả truy vấn ------------------------------------------------------------------------
    def phan_tich(self, van_ban):
        dong = []
        for raw in van_ban.strip().splitlines():
            if not raw.strip() or raw.strip().startswith('#'):
                continue
            m = DONG.match(raw)
            if not m or not m.group(5):
                continue                     # dòng không có nội dung bị bỏ qua (F2)
            lk, mo, o, tt, nd, dong_ng = m.groups()
            dong.append({'lien_ket': (lk or 'AND').upper(), 'mo': len(mo), 'o': o,
                         'toan_tu': tt or '=', 'noi_dung': nd, 'dong': len(dong_ng)})
        if not dong:
            raise LoiCauLenh('Truy vấn rỗng')
        return dong

    def dong_nhanh(self, o, tt, nd, pham_vi):
        """Một dòng điều kiện, trả về mảng dòng trong phạm vi, không sắp xếp (cho tra nhanh)."""
        m = self.chay_dong(o, tt, nd, pham_vi) & self._mat_na_pv(pham_vi)
        return np.flatnonzero(m)

    def chay(self, van_ban, pham_vi=None):
        """Trả về (mảng dòng theo thứ tự số đơn, thông tin)."""
        t0 = time.time()
        dong = self.phan_tich(van_ban)
        # dãy ký hiệu cho thuật toán sân ga: mặt nạ, toán tử, ngoặc
        ky_hieu = []
        for i, d in enumerate(dong):
            if i:
                ky_hieu.append(d['lien_ket'])
            ky_hieu += ['('] * d['mo']
            ky_hieu.append(self.chay_dong(d['o'], d['toan_tu'], d['noi_dung'], pham_vi))
            ky_hieu += [')'] * d['dong']
        uu_tien = {'AND': 2, 'AND NOT': 2, 'OR': 1, 'OR NOT': 1}
        ra, ngan_xep = [], []
        for k in ky_hieu:
            if isinstance(k, np.ndarray):
                ra.append(k)
            elif k == '(':
                ngan_xep.append(k)
            elif k == ')':
                while ngan_xep and ngan_xep[-1] != '(':
                    ra.append(ngan_xep.pop())
                if ngan_xep:
                    ngan_xep.pop()
            else:
                while ngan_xep and ngan_xep[-1] != '(' and uu_tien[ngan_xep[-1]] >= uu_tien[k]:
                    ra.append(ngan_xep.pop())
                ngan_xep.append(k)
        while ngan_xep:
            k = ngan_xep.pop()
            if k != '(':
                ra.append(k)
        st = []
        for k in ra:
            if isinstance(k, np.ndarray):
                st.append(k)
                continue
            b, a = st.pop(), st.pop()
            st.append({'AND': a & b, 'OR': a | b, 'AND NOT': a & ~b, 'OR NOT': a | ~b}[k])
        mat_na = st[-1]
        if pham_vi is not None:
            mat_na = mat_na & self._mat_na_pv(pham_vi)
        dong_kq = self.cm.thu_tu[mat_na[self.cm.thu_tu]]
        return dong_kq, {'so_kq': int(len(dong_kq)), 'ms': round((time.time() - t0) * 1000, 1),
                         'dong': dong}

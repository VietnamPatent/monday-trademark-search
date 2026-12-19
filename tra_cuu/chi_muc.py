"""Chỉ mục trong bộ nhớ cho khoảng 1 triệu nhãn hiệu (chỉ text).

Lưu theo cột để tiết kiệm RAM. Mỗi trường chữ (nhãn, chủ đơn) có hai dạng: 'bo' (bỏ dấu) và
'dau' (giữ dấu). Với mỗi dạng:
- chuỗi gộp các giá trị nối bằng '\n' (Khung) để chạy regex cho mẫu có '*' ở đầu;
- từ vựng đã sắp xếp + danh sách dòng dạng CSR (post, ptr): tra từ trọn bằng tìm nhị phân,
  tra tiền tố (KID*) bằng khoảng nhị phân, tra mẫu một từ (KI_, KID?) bằng regex trên từ vựng;
- RapidFuzz trên từ vựng cho gần giống (~1, ~2).
Nhóm Nice lưu dạng mặt nạ bit (nhóm 1..45 vừa trong uint64).
"""
import bisect
import gzip
import pickle
import time

import numpy as np

from . import chuan_hoa as ch

TRUONG_CHU = ('nhan', 'chu')          # nhãn hiệu, chủ đơn


def doc_tep(duong):
    """Đọc tệp mẫu 'so_don|nhan|nhom|trang_thai[|chu_don|ngay_nop|so_bang|ngay_cap]'."""
    ban_ghi = []
    with open(duong, encoding='utf-8') as f:
        for dong in f:
            dong = dong.rstrip('\n')
            if not dong or dong.startswith('#'):
                continue
            p = dong.split('|')
            p += [''] * (8 - len(p))
            ban_ghi.append({
                'so_don': p[0], 'nhan': p[1],
                'nhom': [int(x) for x in p[2].split(',') if x.strip().isdigit()],
                'trang_thai': p[3], 'chu': p[4], 'ngay_nop': p[5], 'so_bang': p[6],
                'ngay_cap': p[7],
            })
    return ban_ghi


class Khung:
    """Chuỗi gộp của một tập dòng, cho regex."""

    def __init__(self, gia_tri, dong):
        self.dong = np.asarray(dong, dtype=np.int64)
        self.van = '\n'.join(gia_tri)
        dai = np.fromiter((len(v) + 1 for v in gia_tri), dtype=np.int64, count=len(gia_tri))
        self.bat_dau = np.concatenate(([0], np.cumsum(dai)[:-1])) if len(gia_tri) else dai

    def vi_tri_dong(self, vi_tri):
        i = np.searchsorted(self.bat_dau, np.asarray(vi_tri), side='right') - 1
        return self.dong[i]

    def dong_khop(self, rx):
        vt = [m.start() for m in rx.finditer(self.van)]
        if not vt:
            return np.empty(0, dtype=np.int64)
        return np.unique(self.vi_tri_dong(vt))


class TuVung:
    """Từ vựng sắp xếp và danh sách dòng CSR của một trường, một dạng."""

    def __init__(self, gia_tri):
        cap_tu, cap_dong = [], []
        for i, v in enumerate(gia_tri):
            for w in set(ch.tu_cua(v)):
                cap_tu.append(w)
                cap_dong.append(i)
        self.tu = sorted(set(cap_tu))
        so = {w: k for k, w in enumerate(self.tu)}
        ma = np.fromiter((so[w] for w in cap_tu), dtype=np.int32, count=len(cap_tu))
        del so
        thu_tu = np.argsort(ma, kind='stable')
        self.post = np.asarray(cap_dong, dtype=np.int32)[thu_tu]
        self.ptr = np.concatenate(([0], np.cumsum(np.bincount(ma, minlength=len(self.tu)))))
        self.khung = Khung(self.tu, range(len(self.tu)))   # regex trên từ vựng
        dai = np.fromiter((len(w) for w in self.tu), dtype=np.int32, count=len(self.tu))
        self._dai = dai
        self._nhom_dai = {}

    def theo_dai(self, L):
        """(danh sách từ dài L, mảng chỉ số trong từ vựng), lưu tạm."""
        v = self._nhom_dai.get(L)
        if v is None:
            chi = np.nonzero(self._dai == L)[0]
            v = ([self.tu[k] for k in chi], chi)
            self._nhom_dai[L] = v
        return v

    def chi_so(self, w):
        k = bisect.bisect_left(self.tu, w)
        return k if k < len(self.tu) and self.tu[k] == w else -1

    def dong_cua(self, k):
        return self.post[self.ptr[k]:self.ptr[k + 1]]

    def dong_cua_nhieu(self, ks):
        if len(ks) == 0:
            return np.empty(0, dtype=np.int32)
        return np.concatenate([self.dong_cua(k) for k in ks])

    def khoang_tien_to(self, p):
        a = bisect.bisect_left(self.tu, p)
        b = bisect.bisect_left(self.tu, p + '\U0010ffff')
        return range(a, b)


class ChiMuc:
    def __init__(self, ban_ghi):
        t0 = time.time()
        self.n = len(ban_ghi)
        self.so_don = [b['so_don'] for b in ban_ghi]
        self.nhan = [b['nhan'] for b in ban_ghi]
        self.chu = [b.get('chu', '') or '' for b in ban_ghi]
        nhan_tt = sorted({b['trang_thai'] for b in ban_ghi})
        ma_tt = {t: k for k, t in enumerate(nhan_tt)}
        self.ten_trang_thai = nhan_tt
        self.trang_thai_ma = np.fromiter((ma_tt[b['trang_thai']] for b in ban_ghi),
                                         dtype=np.int16, count=self.n)
        self.phu = {i: {k: b[k] for k in ('ngay_nop', 'so_bang', 'ngay_cap') if b.get(k)}
                    for i, b in enumerate(ban_ghi) if any(b.get(k) for k in ('ngay_nop', 'so_bang', 'ngay_cap'))}
        bit = np.zeros(self.n, dtype=np.uint64)
        for i, b in enumerate(ban_ghi):
            v = 0
            for c in b['nhom']:
                if 1 <= c <= 63:
                    v |= 1 << c
            bit[i] = v
        self.nhom_bit = bit
        self.thu_tu = np.argsort(np.array(self.so_don, dtype=object), kind='stable')
        self.gia_tri, self.khung, self.tv = {}, {}, {}
        for tr, goc in (('nhan', self.nhan), ('chu', self.chu)):
            for dang, ham in (('bo', ch.dang_bo), ('dau', ch.dang_dau)):
                gt = [ham(x) for x in goc]
                if dang == 'dau' and tr == 'nhan':
                    # tiết kiệm RAM: dạng giữ dấu trùng dạng bỏ dấu thì dùng chung đối tượng chuỗi
                    bo = self.gia_tri[tr, 'bo']
                    gt = [b if a == b else a for a, b in zip(gt, bo)]
                self.gia_tri[tr, dang] = gt
                self.khung[tr, dang] = Khung(gt, range(self.n))
                self.tv[tr, dang] = TuVung(gt)
        self._khung_con = {}
        self.thoi_gian_dung = time.time() - t0

    # -- truy cập bản ghi -------------------------------------------------------------------
    def trang_thai(self, i):
        return self.ten_trang_thai[self.trang_thai_ma[i]]

    def nhom(self, i):
        v = int(self.nhom_bit[i])
        return [c for c in range(1, 64) if v >> c & 1]

    def ban_ghi(self, i):
        d = {'so_don': self.so_don[i], 'nhan': self.nhan[i], 'nhom': self.nhom(i),
             'trang_thai': self.trang_thai(i), 'chu': self.chu[i]}
        d.update(self.phu.get(i, {}))
        return d

    def dong_theo_nhom(self, nhom):
        mat_na = np.uint64(0)
        for c in nhom:
            mat_na |= np.uint64(1 << c)
        return np.nonzero(self.nhom_bit & mat_na)[0]

    def khung_con(self, truong, dang, dong):
        khoa = (truong, dang, len(dong), hash(np.asarray(dong).tobytes()))
        k = self._khung_con.get(khoa)
        if k is None:
            gt = self.gia_tri[truong, dang]
            k = Khung([gt[i] for i in dong], dong)
            if len(self._khung_con) > 16:
                self._khung_con.clear()
            self._khung_con[khoa] = k
        return k

    # -- lưu, nạp ---------------------------------------------------------------------------
    def luu(self, duong):
        tam, self._khung_con = self._khung_con, {}
        with gzip.open(duong, 'wb', compresslevel=3) as f:
            pickle.dump(self, f, protocol=pickle.HIGHEST_PROTOCOL)
        self._khung_con = tam

    @staticmethod
    def nap(duong):
        with gzip.open(duong, 'rb') as f:
            return pickle.load(f)

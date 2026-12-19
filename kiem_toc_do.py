"""Đo tốc độ trên kho giả lập 1 triệu nhãn (ghép ngẫu nhiên từ của mẫu thật + chuỗi ngẫu nhiên)."""
import random, resource, string, sys, time
sys.path.insert(0, '.')
from tra_cuu.chi_muc import ChiMuc, doc_tep
from tra_cuu.cau_lenh import BoMay
from tra_cuu.nhanh import tra_nhanh
from tra_cuu import chuan_hoa as ch

random.seed(1)
mau = doc_tep('data/kid_n25.txt')
tu = sorted({w for b in mau for w in ch.tu_cua(ch.dang_bo(b['nhan']))})
# kho từ giả 300.000 từ, rút theo phân bố Zipf (gần với kho nhãn thật: nhiều từ lặp lại)
KHO = [''.join(random.choice('ABCDEFGHIKLMNOPRSTUVXYZ') for _ in range(random.randint(3, 9)))
       for _ in range(300_000)]
TRONG = [1 / (k + 1) for k in range(len(KHO))]
_hang = []
def tu_gia():
    if not _hang:
        _hang.extend(random.choices(KHO, weights=TRONG, k=200_000))
    return _hang.pop()
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
bg = list(mau)
for i in range(N - len(mau)):
    k = random.choice((1, 1, 2, 2, 3, 4))
    nhan = ' '.join(random.choice(tu) if random.random() < 0.05 else tu_gia() for _ in range(k))
    nhom = random.sample(range(1, 46), random.choice((1, 1, 2, 3, 5)))
    bg.append({'so_don': f'4{200000000 + i:09d}', 'nhan': nhan, 'nhom': nhom,
               'trang_thai': random.choice(('Cấp bằng', 'Đang giải quyết', 'Từ chối', 'Hết hạn')),
               'chu': '', 'ngay_nop': '', 'so_bang': '', 'ngay_cap': ''})
t = time.time(); cm = ChiMuc(bg); print(f'từ vựng {len(cm.tv["nhan","bo"].tu):,}; dựng chỉ mục {N:,} nhãn: {time.time()-t:.1f} s; RAM tối đa {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f} MB')
bm = BoMay(cm)
for q in ('nhan-hieu = KID', 'nhan-hieu = KID*', 'nhan-hieu = *KID', 'nhan-hieu = *KID*', 'nhan-hieu = KID~1',
          'nhan-hieu = +LITTLE +KID', 'nhan-hieu = KID*\nAND nhom = 25'):
    kq, info = bm.chay(q)
    print(f'{q!r:40} {info["so_kq"]:8,} kq  {info["ms"]:7.1f} ms')
for q, nhom in (('alittleKid.', [14, 18, 25, 35, 40, 42]), ('MIKIDO', [25]), ('KIDOO STUDIO', [25])):
    r = tra_nhanh(cm, q, nhom)
    print(f'tra nhanh {q!r}: {r["so_cau_lenh"]} câu lệnh trên {r["so_nhan_trong_pham_vi"]:,} nhãn, {r["so_ung_vien"]:,} ứng viên; tra {r["ms_tra"]:,} ms + chấm {r["ms_cham"]:,} ms = {r["ms_tong"]:,} ms; mức {r["muc"]}')
    cham = sorted(r['nhat_ky'], key=lambda x: -x['ms'])[:4]
    print('   chậm nhất:', [(x['cau_lenh'], x['ms']) for x in cham])

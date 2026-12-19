"""Tra cứu nhanh một nhãn chữ: sinh trục -> chạy trên nhóm trùng và nhóm liên quan -> chấm điểm.

Trả về danh sách đối chứng đã xếp hạng kèm nhật ký câu lệnh (mỗi dòng: trục, câu lệnh, số kết
quả), để người tra cứu kiểm lại hoặc dán sang IP-Search đối chiếu.
"""
import time
from collections import Counter, defaultdict

import numpy as np
from rapidfuzz import fuzz, process

from . import chuan_hoa as ch
from . import truc
from .cau_lenh import BoMay
from .cham_diem import TU_YEU_CHUNG, cham, nhom_lien_quan

THU_TU_MUC = {'CAO': 0, 'TRUNG BÌNH': 1, 'THẤP': 2}


def tu_yeu_theo_tan_suat(cm, dong, nguong=0.01, toi_thieu=30):
    """Từ xuất hiện trong trên 1% nhãn của phạm vi (và ít nhất 30 nhãn) coi là yếu."""
    dem = Counter()
    gt = cm.gia_tri['nhan', 'bo']
    for i in dong:
        dem.update(set(ch.tu_cua(gt[i])))
    gioi_han = max(toi_thieu, nguong * len(dong))
    return {w for w, k in dem.items() if k >= gioi_han}


def tra_nhanh(cm, nhan, nhom, mo_rong_lien_quan=True, toi_da=200, tu_yeu_them=(), so_cham_ky=800):
    t0 = time.time()
    bm = BoMay(cm)
    nhom = list(nhom)
    pv_nhom = set(nhom) | (nhom_lien_quan(nhom) if mo_rong_lien_quan else set())
    pham_vi = cm.dong_theo_nhom(pv_nhom)
    yeu = (TU_YEU_CHUNG | tu_yeu_theo_tan_suat(cm, pham_vi) | {ch.dang_bo(x) for x in tu_yeu_them})
    q_tu = ch.tu_cua(ch.dang_bo(nhan))
    yeu_dung = yeu - set(q_tu) if len([w for w in q_tu if w not in yeu]) == 0 else yeu
    dong_lenh = truc.sinh(nhan, yeu=yeu_dung)
    nhat_ky = []
    trung = defaultdict(list)
    for loai, tt, nd in dong_lenh:
        t1 = time.time()
        kq = bm.dong_nhanh('nhan-hieu', tt, nd, pham_vi)
        nhat_ky.append({'truc': loai, 'cau_lenh': f'{tt} {nd}', 'so_kq': int(len(kq)),
                        'ms': round((time.time() - t1) * 1000, 1)})
        for i in kq:
            trung[int(i)].append(loai)
    t_tra = time.time() - t0
    # Lọc sơ bộ bằng phép tính véc-tơ (RapidFuzz, đa luồng), chỉ chấm kỹ so_cham_ky ứng viên
    ung_vien = np.fromiter(trung.keys(), dtype=np.int64, count=len(trung))
    gt = cm.gia_tri['nhan', 'bo']
    c_lien = [ch.lien(gt[i]) for i in ung_vien]
    manh = [w for w in q_tu if w not in yeu_dung] or q_tu
    loi = {''.join(manh)}
    if len(manh) == 1:
        loi.update(ch.phan_ra(manh[0], yeu_dung))
    loi = sorted(loi)
    if len(ung_vien):
        r1 = process.cdist(loi, c_lien, scorer=fuzz.ratio, workers=-1).max(axis=0)
        r2 = process.cdist(loi, c_lien, scorer=fuzz.partial_ratio, workers=-1).max(axis=0)
        so_bo = np.maximum(r1, r2 * 0.9) + np.array([len(set(trung[i])) for i in ung_vien]) * 2
        chon = ung_vien[np.argsort(-so_bo, kind='stable')[:so_cham_ky]]
    else:
        chon = ung_vien
    ket_qua = []
    for i in chon:
        i = int(i)
        cac_truc = trung[i]
        b = cm.ban_ghi(i)
        d = cham(nhan, b['nhan'], b['nhom'], b['trang_thai'], nhom, yeu=yeu)
        d.update({'so_don': b['so_don'], 'nhan': b['nhan'], 'nhom': b['nhom'],
                  'trang_thai': b['trang_thai'], 'truc': sorted(set(cac_truc)),
                  'so_truc': len(set(cac_truc))})
        ket_qua.append(d)
    ket_qua.sort(key=lambda d: (THU_TU_MUC[d['muc']], -d['diem'], -d['so_truc'], d['so_don']))
    dem_muc = Counter(d['muc'] for d in ket_qua)
    return {
        'nhan': nhan, 'nhom': nhom, 'pham_vi_nhom': sorted(pv_nhom), 'so_nhan_trong_pham_vi':
        int(len(pham_vi)), 'so_cau_lenh': len(dong_lenh), 'so_ung_vien': len(trung), 'so_cham_ky': len(ket_qua),
        'muc': dict(dem_muc), 'ms_tra': round(t_tra * 1000),
        'ms_cham': round((time.time() - t0 - t_tra) * 1000), 'ms_tong':
        round((time.time() - t0) * 1000), 'tu_yeu': sorted(w for w in yeu_dung if w in
                                                           set(ch.tu_cua(ch.dang_bo(nhan)))),
        'ket_qua': ket_qua[:toi_da], 'nhat_ky': nhat_ky,
    }

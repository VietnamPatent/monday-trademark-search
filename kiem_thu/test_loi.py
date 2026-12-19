"""Kiểm thử lõi: chạy `python -m pytest kiem_thu -q` từ thư mục tra-cuu-app."""
import os, sys
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, GOC)
from tra_cuu import chuan_hoa as ch
from tra_cuu.chi_muc import ChiMuc, doc_tep
from tra_cuu.cau_lenh import BoMay
from tra_cuu.nhanh import tra_nhanh
from nap.wipo_publish import DocHitlist, chuyen_dong

CM = ChiMuc(doc_tep(os.path.join(GOC, 'data', 'kid_n25.txt')))
BM = BoMay(CM)


def dem(q):
    return BM.chay(q)[1]['so_kq']


def test_chuan_hoa():
    assert ch.dang_bo('Đức Hằng') == 'DUC HANG'
    assert ch.tu_cua("KID'S ZOO") == ['KID', 'S', 'ZOO']
    assert ch.tu_cua('B.T.KIDS') == ['B', 'T', 'KIDS']
    assert ch.khoa_am('TRINH') == ch.khoa_am('CHINH')
    assert 'LITTLE' in ch.phan_ra('ALITTLEKID', {'KID'})


def test_ngu_nghia_ip_search_tren_mau():
    # Mẫu = 989 đơn WIPO Publish MK:*KID* nhóm 25 (19/12/2026). Đáp án IP-Search 16/11/2026 trên
    # 1.066 đơn *KID* nhóm 25, quy theo tỉ lệ 989/1066: KID≈105, KID*≈700, *KID≈162, KIDS≈516.
    assert dem('nhan-hieu = *KID*') == 989
    assert 100 <= dem('nhan-hieu = KID') <= 110
    assert 680 <= dem('nhan-hieu = KID*') <= 710
    assert 155 <= dem('nhan-hieu = *KID') <= 170
    assert 505 <= dem('nhan-hieu = KIDS') <= 525
    assert dem('nhan-hieu = LITTLEKID') == 0          # không bỏ khoảng trắng
    assert dem('nhan-hieu === KID*') == 0              # === không nhận ký tự đại diện
    assert dem('nhan-hieu === OZ KID') == 1
    # ? = 0 hoặc 1 ký tự: KID? = KID ∪ KID_ (IP-Search: |KI?| = |KI| + |KI_| - 1)
    hop = set(BM.chay('nhan-hieu = KID')[0]) | set(BM.chay('nhan-hieu = KID_')[0])
    assert dem('nhan-hieu = KID?') == len(hop)


def test_lien_ket_va_ngoac():
    a = dem('nhan-hieu = KID*')
    b = dem('nhan-hieu = KIDS')
    assert dem('nhan-hieu = KID*\nAND NOT nhan-hieu = KIDS') == a - len(
        set(BM.chay('nhan-hieu = KID*')[0]) & set(BM.chay('nhan-hieu = KIDS')[0]))
    assert dem('nhan-hieu = KID*\nAND nhan-hieu != KIDS') == dem('nhan-hieu = KID*\nAND NOT nhan-hieu = KIDS')
    assert dem('(nhan-hieu = KIDS\nOR nhan-hieu = KID)\nAND nhom = 18') <= dem('nhan-hieu = KIDS KID')
    assert dem('nhan-hieu = KIDS KID') == len(set(BM.chay('nhan-hieu = KIDS')[0]) | set(BM.chay('nhan-hieu = KID')[0]))
    assert dem('nhan-hieu = +BABY +KIDS') == dem('nhan-hieu = (BABY KIDS)&2')


def test_tra_nhanh_alittlekid_bat_doi_chung_cua_tham_dinh_vien():
    r = tra_nhanh(CM, 'alittleKid.', [14, 18, 25, 35, 40, 42])
    dau = r['ket_qua'][0]
    assert dau['so_don'] == '4201938406' and dau['muc'] == 'CAO'   # Little Angel KIDS COLLECTION


def test_doc_hitlist():
    d = DocHitlist()
    d.feed(open(os.path.join(GOC, 'kiem_thu', 'mau_hitlist.html'), encoding='utf-8').read())
    assert len(d.dong) == 2 and 'navigator-next' in d.trang_sau
    r = chuyen_dong(d.dong[0])
    assert r[:4] == ['4202554072', 'mimiOi MOM & KID', '25', 'Cấp bằng']
    assert r[6] == '4-0657030-000'

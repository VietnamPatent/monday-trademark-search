"""API tra cứu nội bộ (Cloud Run). Chạy thử: uvicorn api:app --port 8080

Biến môi trường:
  CHI_MUC   đường dẫn chỉ mục đã dựng (.pkl.gz) hoặc thư mục/tệp dữ liệu TSV để dựng khi khởi động
  KHOA_API  khóa bắt buộc ở tiêu đề X-Api-Key (Apps Script của AppSheet gửi kèm)
Ảnh mẫu nhãn không lưu: trang trỏ thẳng tới ảnh thu nhỏ công khai của WIPO Publish.
"""
import glob
import html
import os
import time

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse

from tra_cuu.cau_lenh import BoMay, LoiCauLenh
from tra_cuu.chi_muc import ChiMuc, doc_tep
from tra_cuu.nhanh import tra_nhanh

WIPO = 'https://wipopublish.ipvietnam.gov.vn/wopublish-search'


def _nap():
    nguon = os.environ.get('CHI_MUC', os.path.join(os.path.dirname(__file__), 'data', 'kid_n25.txt'))
    if nguon.endswith('.pkl.gz'):
        return ChiMuc.nap(nguon)
    tep = sorted(glob.glob(os.path.join(nguon, '*.tsv'))) if os.path.isdir(nguon) else [nguon]
    bg = []
    for t in tep:
        bg += doc_tep(t)
    return ChiMuc(bg)


CM = _nap()
BM = BoMay(CM)
app = FastAPI(title='Tra cứu nhãn hiệu nội bộ', version='0.1')


def kiem_khoa(x_api_key: str = Header(default='')):
    can = os.environ.get('KHOA_API')
    if can and x_api_key != can:
        raise HTTPException(401, 'Sai khóa API')


def mo_ta(i, them=None):
    b = CM.ban_ghi(i)
    so = b['so_don']
    b['so_don_hien_thi'] = f'{so[0]}-{so[1:5]}-{so[5:]}' if len(so) == 10 else so
    b['link_chi_tiet'] = f'{WIPO}/public/detail/trademarks?id=VN{so}'
    b['anh'] = f'{WIPO}/service/trademarks/application/VN{so}/thumbnail'
    if them:
        b.update(them)
    return b


@app.get('/suc-khoe')
def suc_khoe():
    return {'so_nhan': CM.n, 'dung_chi_muc_s': round(CM.thoi_gian_dung, 1)}


@app.get('/tra', dependencies=[Depends(kiem_khoa)])
def tra(q: str = Query(..., description='Các dòng điều kiện kiểu IP-Search, cách nhau bằng xuống dòng'),
        trang: int = 1, co_trang: int = 200):
    try:
        dong, info = BM.chay(q)
    except LoiCauLenh as e:
        raise HTTPException(400, str(e))
    a = (trang - 1) * co_trang
    return {'so_kq': info['so_kq'], 'ms': info['ms'], 'trang': trang,
            'ket_qua': [mo_ta(int(i)) for i in dong[a:a + co_trang]]}


@app.get('/tra-nhanh', dependencies=[Depends(kiem_khoa)])
def api_tra_nhanh(nhan: str, nhom: str = '25', toi_da: int = 100):
    cac_nhom = [int(x) for x in nhom.replace(' ', '').split(',') if x.isdigit()]
    r = tra_nhanh(CM, nhan, cac_nhom, toi_da=toi_da)
    for d in r['ket_qua']:
        so = d['so_don']
        d['link_chi_tiet'] = f'{WIPO}/public/detail/trademarks?id=VN{so}'
        d['anh'] = f'{WIPO}/service/trademarks/application/VN{so}/thumbnail'
    return r


@app.get('/don/{so_don}', dependencies=[Depends(kiem_khoa)])
def don(so_don: str):
    """Tra một đơn theo số đơn (4-2025-54072, 4202554072, VN-4-2025-54072) hoặc số bằng."""
    s = ''.join(c for c in so_don if c.isdigit())
    for i, x in enumerate(CM.so_don):
        if x == s:
            return mo_ta(i)
    for i, ph in CM.phu.items():
        if ''.join(c for c in ph.get('so_bang', '') if c.isdigit()) == s:
            return mo_ta(i)
    raise HTTPException(404, 'Không có trong kho')


TRANG = """<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tra cứu nhanh</title>
<style>body{font-family:system-ui,sans-serif;margin:24px;max-width:1100px}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #ddd;padding:6px;text-align:left;font-size:14px;vertical-align:top}
.CAO{color:#b00020;font-weight:600}.TB{color:#a15c00}.THAP{color:#555}img{max-height:48px}
input{padding:6px;font-size:15px}small{color:#666}</style>
<form><input name="nhan" placeholder="Nhãn hiệu" value="{nhan}" size="30">
<input name="nhom" placeholder="Nhóm, ví dụ 25,35" value="{nhom}" size="14"> <button>Tra</button></form>
{than}</html>"""


@app.get('/', response_class=HTMLResponse)
def trang_chu(nhan: str = '', nhom: str = '25', key: str = ''):
    can = os.environ.get('KHOA_API')
    if can and key != can and nhan:
        raise HTTPException(401, 'Sai khóa')
    than = ''
    if nhan:
        r = api_tra_nhanh(nhan, nhom, 100)
        dong = []
        for d in r['ket_qua']:
            lop = {'CAO': 'CAO', 'TRUNG BÌNH': 'TB'}.get(d['muc'], 'THAP')
            dong.append(
                f"<tr><td class='{lop}'>{d['muc']}<br><small>{d['diem']:.2f}</small></td>"
                f"<td><img loading='lazy' src='{d['anh']}' alt=''></td>"
                f"<td><a href='{d['link_chi_tiet']}' target='_blank'>{html.escape(d['nhan'])}</a></td>"
                f"<td>{d['so_don']}</td><td>{','.join(map(str, d['nhom']))}</td>"
                f"<td>{html.escape(d['trang_thai'])}</td>"
                f"<td><small>{html.escape('; '.join(d['ly_do']))}<br>trục: {', '.join(d['truc'])}</small></td></tr>")
        than = (f"<p>{r['so_cau_lenh']} câu lệnh trên {r['so_nhan_trong_pham_vi']:,} nhãn thuộc nhóm "
                f"{', '.join(map(str, r['pham_vi_nhom']))}; {r['so_ung_vien']:,} ứng viên; "
                f"{r['ms_tong']:,} ms. Mức: {r['muc']}</p><table><tr><th>Mức</th><th>Mẫu</th><th>Nhãn</th>"
                f"<th>Số đơn</th><th>Nhóm</th><th>Trạng thái</th><th>Lý do</th></tr>{''.join(dong)}</table>")
    return TRANG.replace('{nhan}', html.escape(nhan)).replace('{nhom}', html.escape(nhom)).replace('{than}', than)

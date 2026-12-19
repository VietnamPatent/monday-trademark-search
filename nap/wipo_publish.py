"""Nạp danh sách đơn nhãn hiệu từ WIPO Publish (Cục SHTT) theo lát số đơn.

Chạy trên máy văn phòng hoặc Cloud Run job, KHÔNG chạy trong giờ hành chính (mặc định chỉ chạy
18:00-07:00 giờ Việt Nam và cả ngày Chủ nhật), nghỉ tối thiểu 1,5 giây giữa hai trang, tôn trọng
robots.txt. Chỉ đọc trang danh sách (hitlist, 50 dòng/trang); không mở trang chi tiết, không vượt
CAPTCHA. Gặp CAPTCHA hoặc lỗi liên tiếp thì dừng hẳn.

Đầu ra: TSV nối thêm 'so_don|nhan|nhom|trang_thai|chu_don|ngay_nop|so_bang|ngay_cap|ngay_cong_bo',
kèm tệp trạng thái các lát đã xong để chạy tiếp được.

Ví dụ:
    python -m nap.wipo_publish --nam 2025 --ra data/wipo_2025.tsv
    python -m nap.wipo_publish --truy-van "MK:KID AND NCL:25" --ra data/kid.tsv --bo-gio
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.robotparser
from html.parser import HTMLParser
from urllib.parse import quote, urljoin

GOC = 'https://wipopublish.ipvietnam.gov.vn/wopublish-search/public/trademarks'
UA = 'Mozilla/5.0 (compatible; tra-cuu-noi-bo/0.1; +nguon-cong-khai)'
COT = ('MK', 'AFNB_ORI', 'AFDT', 'PBDT', 'RENB', 'REDT', 'APNA', 'NCL', 'STLB')
NGHI_TOI_THIEU = 1.5


class DocHitlist(HTMLParser):
    """Lấy các dòng <tr id="VN4..."> và các ô <span class="rs-XXX">, cùng liên kết trang sau."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.dong, self._hien, self._o, self._chu = [], None, None, []
        self.trang_sau = None
        self.co_captcha = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'tr' and (a.get('id') or '').startswith('VN4'):
            self._hien = {'id': a['id']}
        elif tag == 'span' and self._hien is not None:
            for c in (a.get('class') or '').split():
                if c.startswith('rs-') and c[3:] in COT:
                    self._o, self._chu = c[3:], []
        elif tag == 'a' and 'navigator-next' in (a.get('href') or ''):
            self.trang_sau = a['href']
        if 'captcha' in ' '.join(str(v) for v in a.values()).lower():
            self.co_captcha = True

    def handle_endtag(self, tag):
        if tag == 'span' and self._o:
            self._hien[self._o] = ' '.join(''.join(self._chu).split())
            self._o = None
        elif tag == 'tr' and self._hien is not None:
            self.dong.append(self._hien)
            self._hien = None

    def handle_data(self, data):
        if self._o:
            self._chu.append(data)


def chuyen_dong(d):
    """Dòng hitlist -> bản ghi TSV."""
    so = d['id'][2:]                                   # VN4202554072 -> 4202554072
    return [so, d.get('MK', ''), d.get('NCL', '').replace(' ', ''), d.get('STLB', ''),
            d.get('APNA', ''), d.get('AFDT', ''), d.get('RENB', ''), d.get('REDT', ''),
            d.get('PBDT', '')]


def trong_gio_cho_phep(bo_gio=False):
    if bo_gio:
        return True
    gio_vn = dt.datetime.now(dt.timezone(dt.timedelta(hours=7)))
    return gio_vn.weekday() == 6 or gio_vn.hour >= 18 or gio_vn.hour < 7


class Phien:
    def __init__(self, nghi=NGHI_TOI_THIEU, bo_gio=False):
        import requests
        self.s = requests.Session()
        self.s.headers.update({'User-Agent': UA, 'Accept-Language': 'vi,en;q=0.5'})
        self.nghi = max(NGHI_TOI_THIEU, nghi)
        self.bo_gio = bo_gio
        self._lan_cuoi = 0.0
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = self.s.get('https://wipopublish.ipvietnam.gov.vn/robots.txt', timeout=30)
            rp.parse(r.text.splitlines() if r.ok else [])
        except Exception:
            rp.parse([])
        self.robots = rp

    def lay(self, url):
        if not self.robots.can_fetch(UA, url):
            raise SystemExit(f'robots.txt không cho phép: {url}')
        while not trong_gio_cho_phep(self.bo_gio):
            print('Đang giờ hành chính, chờ 10 phút...', file=sys.stderr)
            time.sleep(600)
        cho = self._lan_cuoi + self.nghi - time.time()
        if cho > 0:
            time.sleep(cho)
        for lan in range(3):
            try:
                r = self.s.get(url, timeout=60)
                self._lan_cuoi = time.time()
                if r.status_code == 200:
                    return r.url, r.text
                print(f'HTTP {r.status_code} ({url}), thử lại sau {30 * (lan + 1)} s',
                      file=sys.stderr)
            except Exception as e:                    # mạng chập chờn
                print(f'Lỗi {e!r}, thử lại', file=sys.stderr)
            time.sleep(30 * (lan + 1))
        raise SystemExit('Lỗi liên tiếp, dừng để không gây tải cho máy chủ.')

    def tai_truy_van(self, q, toi_da_trang=10_000):
        """Sinh các dòng của một truy vấn, theo liên kết trang sau của Wicket."""
        url = f'{GOC}?query={quote(q, safe=":*[]")}'
        for _ in range(toi_da_trang):
            url_that, van = self.lay(url)
            doc = DocHitlist()
            doc.feed(van)
            if doc.co_captcha and not doc.dong:
                raise SystemExit('Gặp CAPTCHA, dừng (không vượt CAPTCHA).')
            for d in doc.dong:
                yield chuyen_dong(d)
            if not doc.trang_sau or not doc.dong:
                return
            url = urljoin(url_that, html.unescape(doc.trang_sau))


def lat_theo_nam(nam):
    """100 lát theo hai chữ số đầu của số thứ tự đơn: VN-4-YYYY-00* ... VN-4-YYYY-99*
    (mỗi lát tối đa 1.000 đơn, tức 20 trang)."""
    return [f'AFNB_ORI:VN-4-{nam}-{a}{b}*' for a in range(10) for b in range(10)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--nam', type=int, nargs='*', default=[])
    ap.add_argument('--truy-van', action='append', default=[])
    ap.add_argument('--ra', required=True)
    ap.add_argument('--nghi', type=float, default=2.0)
    ap.add_argument('--bo-gio', action='store_true', help='cho chạy cả giờ hành chính (chỉ thử nhỏ)')
    a = ap.parse_args(argv)
    lat = list(a.truy_van)
    for n in a.nam:
        lat += lat_theo_nam(n)
    tt_tep = a.ra + '.trang-thai.json'
    xong = set(json.load(open(tt_tep))) if os.path.exists(tt_tep) else set()
    ph = Phien(a.nghi, a.bo_gio)
    with open(a.ra, 'a', encoding='utf-8') as f:
        for q in lat:
            if q in xong:
                continue
            n = 0
            for rec in ph.tai_truy_van(q):
                f.write('|'.join(x.replace('|', '/') for x in rec) + '\n')
                n += 1
            f.flush()
            xong.add(q)
            json.dump(sorted(xong), open(tt_tep, 'w'))
            print(f'{q}: {n} dòng', file=sys.stderr)


if __name__ == '__main__':
    main()

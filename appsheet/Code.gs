/**
 * Apps Script cho AppSheet (gói Core): bot của AppSheet gọi hàm này khi một hồ sơ có số đơn
 * hoặc số bằng mới, để điền thông tin chính xác (nhãn, nhóm, chủ đơn, ngày nộp, số bằng,
 * ngày cấp, trạng thái) phục vụ gia hạn, sửa đổi.
 * Cài đặt: Script Properties -> API_URL (địa chỉ Cloud Run), API_KEY (khóa nội bộ).
 * Trong AppSheet: Automation -> Bot -> Task "Call a script" -> traDon([So don]).
 */
function traDon(soDon) {
  var p = PropertiesService.getScriptProperties();
  var url = p.getProperty('API_URL') + '/don/' + encodeURIComponent(soDon);
  var r = UrlFetchApp.fetch(url, {headers: {'X-Api-Key': p.getProperty('API_KEY')}, muteHttpExceptions: true});
  if (r.getResponseCode() !== 200) return JSON.stringify({loi: r.getResponseCode()});
  return r.getContentText();   // AppSheet đọc kết quả trả về của script (JSON)
}

/** Ghi thẳng vào Google Sheet nguồn của AppSheet: cột A = số đơn, điền B..H. */
function capNhatBang(tenTrang) {
  var sh = SpreadsheetApp.getActive().getSheetByName(tenTrang || 'HoSo');
  var v = sh.getDataRange().getValues();
  for (var i = 1; i < v.length; i++) {
    if (!v[i][0] || v[i][1]) continue;              // chưa có số đơn hoặc đã điền
    var d = JSON.parse(traDon(String(v[i][0])));
    if (d.loi) continue;
    sh.getRange(i + 1, 2, 1, 7).setValues([[d.nhan, (d.nhom || []).join(','), d.chu || '',
      d.ngay_nop || '', d.so_bang || '', d.ngay_cap || '', d.trang_thai]]);
    Utilities.sleep(200);
  }
}

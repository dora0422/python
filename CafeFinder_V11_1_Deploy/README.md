# CafeFinder V11.1 | 台北咖啡廳探索

Python + Streamlit 多來源咖啡廳搜尋專題。

## 執行

`python -m pip install -r requirements.txt`

`python -m streamlit run app.py`

## 部署

GitHub 儲存庫根目錄放置本資料夾內的檔案，Streamlit Community Cloud 入口為 `app.py`，Python 建議 3.12。

在 Streamlit 的 Secrets 設定 `GOOGLE_MAPS_API_KEY` 與 `ADMIN_REVIEW_PASSWORD`（自訂長密碼）；不得提交真正的 `.streamlit/secrets.toml`。Google Demo Key 僅限測試與原型展示，正式上線須依 Google 規範使用正式金鑰及配額。不設定金鑰仍可使用公開資料來源。

本包只含原始內建 CSV，不含本機使用者回報、快取、金鑰、資料庫或收藏。雲端本機 SQLite / 快取不保證永久保存。Google 資料不永久存入 CSV；公開來源資訊可能缺漏或過時。

資料來源：Cafe Nomad、OpenStreetMap（ODbL）、內建 CSV，以及選用 Google Places API。

V11.1 穩定性修補：暫停瀏覽器自動定位與自動收藏儲存；保留手動座標、距離篩選及排序、工作階段收藏與 JSON 匯入匯出。

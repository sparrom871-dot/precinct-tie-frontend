# 投開票所同票分析前端

Streamlit 介面將單一場選舉的 CSV 送至 FastAPI，顯示票差分布、同票明細與檢定結果。

## 啟動

從後端 repo 執行 `docker compose up --build`，再開啟 `http://localhost:8501`。Compose 使用 `BACKEND_URL=http://backend:8000` 連接 API。[後端啟動與展示手冊](https://github.com/sparrom871-dot/precinct-tie-backend-v2)

若兩個 repo 放在同一層，可在後端目錄執行 `FRONTEND_CONTEXT=../precinct-tie-frontend docker compose up --build`，以測試目前的前端程式碼。

若要單獨在本機執行前端，請先啟動後端並安裝 `requirements.txt`，再指定 API 位址：

```bash
BACKEND_URL=http://127.0.0.1:8000 streamlit run app.py
```

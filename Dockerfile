FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY tra_cuu tra_cuu
COPY nap nap
COPY api.py .
# Chỉ mục dựng sẵn tải từ Cloud Storage khi triển khai (gcsfuse hoặc bước tải), đặt CHI_MUC trỏ tới tệp
ENV CHI_MUC=/data/chi_muc.pkl.gz
CMD exec uvicorn api:app --host 0.0.0.0 --port ${PORT:-8080}

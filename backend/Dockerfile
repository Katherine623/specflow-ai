FROM python:3.12-slim
# 映像預設正式模式，未指定 APP_ENV 時不開放本機註冊與預設帳號。docker-compose.yml 另行指定本機模式。
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_ENV=production
WORKDIR /srv
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd -u 10001 --create-home app
COPY . .
USER app
# 後端只經由同機 nginx 或主機 127.0.0.1 連入，來源位址由 nginx 寫入 X-Forwarded-For，
# 因此信任代理標頭才能讓登入與請求次數限制以實際使用者計算。
CMD ["sh","-c","alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log --proxy-headers --forwarded-allow-ips '*'"]

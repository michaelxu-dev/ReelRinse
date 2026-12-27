FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 rr
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements-web.txt
COPY clean.py ./
COPY backend/*.py ./backend/
COPY profiles/portrait.json ./profiles/
RUN install -d -m 700 -o 10001 -g 10001 /home/rr/devices
USER 10001:10001
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","3003","--no-access-log","--no-proxy-headers","--no-server-header"]

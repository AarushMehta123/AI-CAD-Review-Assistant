# API image for a free Hugging Face Docker Space (also runs anywhere Docker does).
FROM python:3.12-slim

# The OCCT (cadquery-ocp) and VTK wheels link against these X11/OpenGL
# libraries even though the API never opens a window.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libgl1 libegl1 libglu1-mesa libgomp1 libfontconfig1 libfreetype6 \
      libx11-6 libxext6 libxrender1 libxt6 libxi6 libxcursor1 libxinerama1 libxrandr2 \
 && rm -rf /var/lib/apt/lists/*

# Hugging Face runs Spaces as uid 1000.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user . .

# The container disk is wiped on restart: it is only a cache. Accounts, records
# and uploaded files live in the database named by AIEDA_DATABASE_URL (a Space
# secret). The site is served over HTTPS, so the session cookie is Secure.
ENV AIEDA_ENVIRONMENT=production \
    AIEDA_DATA_DIR=/tmp/aieda \
    AIEDA_SESSION_COOKIE_SECURE=true \
    AIEDA_MAX_UPLOAD_BYTES=26214400

# Vercel's container runtime sets $PORT; Hugging Face uses 7860.
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips '*'"]

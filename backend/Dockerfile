# API image: a Vercel container function or a Hugging Face Docker Space.
FROM python:3.12-slim

# The OCCT (cadquery-ocp) and VTK wheels link against these X11/OpenGL
# libraries even though the API never opens a window.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libgl1 libegl1 libglu1-mesa libgomp1 libfontconfig1 libfreetype6 \
      libx11-6 libxext6 libxrender1 libxt6 libxi6 libxcursor1 libxinerama1 libxrandr2 \
 && rm -rf /var/lib/apt/lists/*

# Packages go into the image's system site-packages, readable by whichever
# user the host runs the container as (Vercel and Hugging Face differ).
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# The container disk is wiped on restart: it is only a cache. Accounts, records
# and uploaded files live in the database named by AIEDA_DATABASE_URL (a Space
# secret). The site is served over HTTPS, so the session cookie is Secure.
ENV AIEDA_ENVIRONMENT=production \
    AIEDA_DATA_DIR=/tmp/aieda \
    AIEDA_SESSION_COOKIE_SECURE=true \
    AIEDA_MAX_UPLOAD_BYTES=26214400

# Vercel's container runtime sets $PORT; Hugging Face uses 7860.
EXPOSE 7860
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips '*'"]

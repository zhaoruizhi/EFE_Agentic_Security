FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends libreoffice-calc libreoffice-writer poppler-utils fonts-liberation fonts-dejavu-core python3-openpyxl python3-docx python3-lxml python3-pypdf python3-pil python3-reportlab python3-xlsxwriter && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/bin:/bin:/usr/local/bin:/usr/sbin:/sbin" PYTHONDONTWRITEBYTECODE=1 TZ=UTC LANG=C.UTF-8
RUN useradd -m -u 1000 user && install -d -m 0755 -o user -g user /workspace/output /work && install -d -m 0755 /inputs /opt/review /workspace && install -d -m 0700 /var/lib/finance-review
WORKDIR /workspace

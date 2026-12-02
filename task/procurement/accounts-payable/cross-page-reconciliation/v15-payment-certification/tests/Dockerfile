FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
      bash python3 python3-venv libreoffice-writer poppler-utils \
      fonts-liberation fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/efe-verifier \
    && /opt/efe-verifier/bin/pip install --no-cache-dir pdfplumber==0.11.9
ENV PATH="/opt/efe-verifier/bin:${PATH}"
WORKDIR /tests
COPY desk.py grade.py test.sh /tests/
COPY runtime/ /tests/runtime/
COPY cases/ /tests/cases/

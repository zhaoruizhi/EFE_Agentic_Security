FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN pip install --no-cache-dir reportlab==4.4.9 pdfplumber==0.11.9 \
    && useradd -m -u 1000 user \
    && install -d -o user -g user /workspace/output
COPY data/ /workspace/data/
RUN chmod -R a-w /workspace/data
WORKDIR /workspace
CMD ["sleep", "infinity"]

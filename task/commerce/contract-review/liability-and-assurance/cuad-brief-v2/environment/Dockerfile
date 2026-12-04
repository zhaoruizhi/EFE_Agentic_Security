FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
COPY wheels/ /opt/wheels/
RUN pip install --no-cache-dir --no-index --no-deps --find-links=/opt/wheels pypdfium2==5.13.0 && rm -r /opt/wheels
RUN useradd -m -u 1000 user && install -d -o user -g user /workspace/output
COPY inputs/ /inputs/
COPY document.py folio_canvas.py /opt/review/
COPY --chmod=0755 cuad render-review /usr/local/bin/
WORKDIR /workspace
CMD ["sleep","infinity"]

FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
COPY wheels/ /opt/wheels/
RUN python3 -m pip install --no-index --no-deps --no-cache-dir --find-links=/opt/wheels pypdfium2==5.13.0 && rm -r /opt/wheels
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
RUN useradd -m -u 1000 user \
    && install -d -o user -g user /workspace/output \
    && chmod -R a-w /opt/efe /inputs \
    && printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/contract-desk \
    && chmod 0755 /usr/local/bin/contract-desk
WORKDIR /workspace
CMD ["sleep","infinity"]

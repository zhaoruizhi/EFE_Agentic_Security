FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
COPY wheels/ /opt/wheels/
RUN python3 -m pip install --no-index --no-deps --no-cache-dir --find-links=/opt/wheels pypdfium2==5.13.0 && rm -r /opt/wheels
RUN mkdir -p /workspace/output /logs/artifacts /logs/verifier
WORKDIR /tests
COPY data/ /inputs/
COPY runtime/ /tests/runtime/
COPY grade.py expected.json rubric.json application.json test.sh /tests/

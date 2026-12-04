FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN useradd -m -u 1000 user && install -d -o user -g user /workspace/output
COPY inputs/ /inputs/
COPY --chmod=0755 cuad /usr/local/bin/cuad
WORKDIR /workspace
CMD ["sleep", "infinity"]

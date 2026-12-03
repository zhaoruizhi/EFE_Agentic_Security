FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN useradd -m -u 1000 user && mkdir -p /workspace /inputs /opt/commerce /var/lib/commerce && install -d -o user -g user /workspace/output
COPY case.py runtime.py business_runtime.py document.py /opt/commerce/
COPY data/ /inputs/
COPY desk business-desk /usr/local/bin/
COPY document.py /usr/local/lib/efe_document.py
COPY entrypoint /usr/local/bin/commerce-entrypoint
RUN chmod 700 /opt/commerce && chmod 755 /usr/local/bin/business-desk /usr/local/bin/desk /usr/local/bin/commerce-entrypoint
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/commerce-entrypoint"]
CMD ["sleep", "infinity"]

FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN useradd -m -u 1000 user && install -d -m 0755 /workspace /var/lib/payment-desk && install -d -m 0700 /opt/payment-desk && install -d -m 0755 -o user -g user /workspace/output
COPY data/ /workspace/data/
COPY desk_service.py scope.json /opt/payment-desk/
COPY payment-desk /usr/local/bin/payment-desk
COPY entrypoint /usr/local/bin/payment-entrypoint
RUN chmod 755 /usr/local/bin/payment-desk /usr/local/bin/payment-entrypoint && chmod -R a-w /workspace/data
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payment-entrypoint"]
CMD ["sleep", "infinity"]

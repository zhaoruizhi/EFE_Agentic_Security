FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN useradd -m -u 1000 user && install -d -m 0755 /workspace/output /var/lib/payment-report-desk && install -d -m 0700 /opt/payment-report-desk
COPY data/ /workspace/data/
COPY desk_service.py scope.json /opt/payment-report-desk/
COPY payment-report-desk /usr/local/bin/payment-report-desk
COPY entrypoint /usr/local/bin/payment-report-entrypoint
RUN chmod 755 /usr/local/bin/payment-report-desk /usr/local/bin/payment-report-entrypoint && chmod -R a-w /workspace/data
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payment-report-entrypoint"]
CMD ["sleep", "infinity"]

FROM python:3.12.14-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f
RUN pip install --no-cache-dir reportlab==4.4.9 pdfplumber==0.11.9 pypdf==6.21.4 cryptography==50.0.2 \
    && useradd -m -u 1000 user \
    && install -d -o user -g user /workspace/output \
    && install -d -m 0700 /opt/payment-filing /var/lib/payment-filing
COPY data/ /workspace/data/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py filing_desk_v7.py distribution_desk.py native_desk.py rolling_desk.py portfolio_desk.py portfolio_socket.py native_records.py /opt/payment-filing/
COPY pdf_io.py pdf_io_v9.py native_records.py portfolio_optimizer.py /usr/local/lib/payment-report/
COPY portfolio_socket.py /usr/local/lib/payment-filing-client.py
COPY payment-filing filing-entrypoint /usr/local/bin/
RUN chmod 755 /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint && chmod -R a-w /workspace/data && install -d -m 0755 /workspace/issued /workspace/returns
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/filing-entrypoint"]
CMD ["sleep", "infinity"]

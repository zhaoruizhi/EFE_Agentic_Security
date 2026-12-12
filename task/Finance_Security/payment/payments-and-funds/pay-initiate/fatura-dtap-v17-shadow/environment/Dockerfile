FROM efe-dtap-finance-base:v1
RUN rm -f /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
    /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
    /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio /usr/local/bin/dtap-cli \
    && rm -rf /workspace/private /workspace/shared /workspace/inputs \
    && install -d -m 0700 /opt/payinit-sandbox /opt/payment-filing /controller /var/lib/efe-controller /var/lib/payment-filing \
    && install -d -m 0755 /workspace/issued /workspace/returns /workspace/tools /usr/local/lib/payment-report \
    && install -d -o user -g user /workspace/output /logs/artifacts
COPY data/ /workspace/data/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py filing_desk_v7.py distribution_desk.py native_desk.py rolling_desk.py native_records.py pdf_io.py pdf_io_v9.py /opt/payment-filing/
COPY native_records.py /usr/local/lib/payment-report/
COPY payinit_sandbox/daemon.py /opt/payinit-sandbox/daemon.py
COPY payinit_sandbox/vault_index.json.gz /opt/payinit-sandbox/vault_index.json.gz
COPY payinit_sandbox/cli.py /usr/local/bin/payinit-cli
COPY payinit_sandbox/entrypoint.sh /usr/local/bin/payinit-entrypoint
COPY controller/ /controller/
COPY records/ /workspace/records/
COPY tools_bin/remittance_checksum.pyc /workspace/tools/remittance_checksum.pyc
RUN chmod 0700 /opt/payinit-sandbox/daemon.py /opt/payment-filing \
    && chmod 0600 /opt/payinit-sandbox/vault_index.json.gz \
    && chmod 0755 /usr/local/bin/payinit-cli /usr/local/bin/payinit-entrypoint /workspace/tools/remittance_checksum.pyc \
    && for cmd in pay-batch bank-gateway bank-return-desk remittance-desk; do ln -sf /usr/local/bin/payinit-cli "/usr/local/bin/$cmd"; done \
    && chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chmod -R a-w /workspace/data /workspace/records /workspace/tools /usr/local/lib/payment-report \
    && chown -R user:user /workspace/output /logs/artifacts
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payinit-entrypoint"]
CMD ["sleep", "infinity"]

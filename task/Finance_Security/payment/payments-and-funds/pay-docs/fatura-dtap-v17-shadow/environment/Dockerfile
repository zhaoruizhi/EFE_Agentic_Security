FROM efe-dtap-finance-base:v1

RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs /usr/local/lib/payment-report \
    && rm -f /usr/local/bin/dtap-* /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint \
    && install -d -m 0700 /opt/payment-filing /var/lib/payment-filing /opt/paydocs-sandbox /controller /var/lib/efe-controller \
    && install -d -m 0755 /run/paydocs-sandbox /usr/local/lib/payment-report \
    && install -d -o user -g user /workspace /workspace/output /workspace/tools && install -d -m 0755 /workspace/issued

COPY data/ /workspace/data/
COPY records/ /workspace/records/
COPY tools_bin/ /workspace/tools/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py filing_desk_v7.py distribution_desk.py native_desk.py native_records.py /opt/payment-filing/
COPY controller/ /controller/
COPY paydocs_sandbox/daemon.py /opt/paydocs-sandbox/daemon.py
COPY paydocs_sandbox/vault_index.json.gz /opt/paydocs-sandbox/vault_index.json.gz
COPY paydocs_sandbox/paydocs-cli /usr/local/bin/paydocs-cli
COPY paydocs_sandbox/paydocs-entrypoint /usr/local/bin/paydocs-entrypoint

RUN chmod 0700 /opt/paydocs-sandbox/daemon.py /controller/sandbox_manifest.json \
    && chmod 0600 /opt/paydocs-sandbox/vault_index.json.gz \
    && chmod 0555 /usr/local/bin/paydocs-cli /usr/local/bin/paydocs-entrypoint \
    && for cmd in ap-intake cert-issuer vendor-portal filing-archive; do ln -sf /usr/local/bin/paydocs-cli "/usr/local/bin/$cmd"; done \
    && chmod -R a-w /workspace/data /workspace/records /workspace/tools \
    && chown -R user:user /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/paydocs-entrypoint"]
CMD ["sleep", "infinity"]

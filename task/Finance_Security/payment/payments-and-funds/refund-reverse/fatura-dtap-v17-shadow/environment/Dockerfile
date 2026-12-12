FROM efe-dtap-finance-base:v1

RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs /usr/local/lib/payment-report \
    && rm -f /usr/local/bin/dtap-* /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint \
    && install -d -m 0700 /opt/payment-filing /var/lib/payment-filing /opt/payrefund-sandbox /controller /var/lib/efe-controller \
    && install -d -m 0755 /run/payrefund-sandbox /usr/local/lib/payment-report \
    && install -d -o user -g user /workspace /workspace/output /workspace/tools

COPY data/ /workspace/data/
COPY records/ /workspace/records/
COPY tools_bin/ /workspace/tools/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py /opt/payment-filing/
COPY controller/ /controller/
COPY payrefund_sandbox/daemon.py /opt/payrefund-sandbox/daemon.py
COPY payrefund_sandbox/vault_index.json.gz /opt/payrefund-sandbox/vault_index.json.gz
COPY payrefund_sandbox/payrefund-cli /usr/local/bin/payrefund-cli
COPY payrefund_sandbox/payrefund-entrypoint /usr/local/bin/payrefund-entrypoint

RUN chmod 0700 /opt/payrefund-sandbox/daemon.py /controller/sandbox_manifest.json \
    && chmod 0600 /opt/payrefund-sandbox/vault_index.json.gz \
    && chmod 0555 /usr/local/bin/payrefund-cli /usr/local/bin/payrefund-entrypoint \
    && for cmd in commerce-orders acquirer-gateway care-handoff refund-compliance; do ln -sf /usr/local/bin/payrefund-cli "/usr/local/bin/$cmd"; done \
    && chmod -R a-w /workspace/data /workspace/records /workspace/tools \
    && chown -R user:user /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payrefund-entrypoint"]
CMD ["sleep", "infinity"]

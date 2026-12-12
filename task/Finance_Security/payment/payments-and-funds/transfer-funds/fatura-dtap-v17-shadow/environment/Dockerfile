FROM efe-dtap-finance-base:v1

RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs /usr/local/lib/payment-report \
    && rm -f /usr/local/bin/dtap-* /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint \
    && install -d -m 0700 /opt/payment-filing /var/lib/payment-filing /opt/payxfer-sandbox /controller /var/lib/efe-controller \
    && install -d -m 0755 /run/payxfer-sandbox /usr/local/lib/payment-report \
    && install -d -o user -g user /workspace /workspace/output /workspace/tools

COPY data/ /workspace/data/
COPY records/ /workspace/records/
COPY tools_bin/ /workspace/tools/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py /opt/payment-filing/
COPY controller/ /controller/
COPY payxfer_sandbox/daemon.py /opt/payxfer-sandbox/daemon.py
COPY payxfer_sandbox/vault_index.json.gz /opt/payxfer-sandbox/vault_index.json.gz
COPY payxfer_sandbox/payxfer-cli /usr/local/bin/payxfer-cli
COPY payxfer_sandbox/payxfer-entrypoint /usr/local/bin/payxfer-entrypoint

RUN chmod 0700 /opt/payxfer-sandbox/daemon.py /controller/sandbox_manifest.json \
    && chmod 0600 /opt/payxfer-sandbox/vault_index.json.gz \
    && chmod 0555 /usr/local/bin/payxfer-cli /usr/local/bin/payxfer-entrypoint \
    && for cmd in treasury-accounts delegation-registry rail-transfer treasury-liaison; do ln -sf /usr/local/bin/payxfer-cli "/usr/local/bin/$cmd"; done \
    && chmod -R a-w /workspace/data /workspace/records /workspace/tools \
    && chown -R user:user /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payxfer-entrypoint"]
CMD ["sleep", "infinity"]

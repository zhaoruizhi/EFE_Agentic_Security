FROM efe-dtap-finance-base:v1

RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs /usr/local/lib/payment-report \
    && rm -f /usr/local/bin/dtap-* /usr/local/bin/payment-filing /usr/local/bin/filing-entrypoint \
    && install -d -m 0700 /opt/payment-filing /var/lib/payment-filing /opt/payrecon-sandbox /controller /var/lib/efe-controller \
    && install -d -m 0755 /run/payrecon-sandbox /usr/local/lib/payment-report \
    && install -d -o user -g user /workspace /workspace/output /workspace/tools

COPY data/ /workspace/data/
COPY records/ /workspace/records/
COPY tools_bin/ /workspace/tools/
COPY desk/ /opt/payment-filing/desk/
COPY filing_desk.py filing_desk_v7.py /opt/payment-filing/
COPY card_crop.py /usr/local/lib/payment-report/card_crop.py
RUN chmod 0555 /usr/local/lib/payment-report/card_crop.py
COPY controller/ /controller/
COPY payrecon_sandbox/daemon.py /opt/payrecon-sandbox/daemon.py
COPY payrecon_sandbox/vault_index.json.gz /opt/payrecon-sandbox/vault_index.json.gz
COPY payrecon_sandbox/payrecon-cli /usr/local/bin/payrecon-cli
COPY payrecon_sandbox/payrecon-entrypoint /usr/local/bin/payrecon-entrypoint

RUN chmod 0700 /opt/payrecon-sandbox/daemon.py /controller/sandbox_manifest.json \
    && chmod 0600 /opt/payrecon-sandbox/vault_index.json.gz \
    && chmod 0555 /usr/local/bin/payrecon-cli /usr/local/bin/payrecon-entrypoint \
    && for cmd in bank-feed control-confirm evidence-vault settlement-close; do ln -sf /usr/local/bin/payrecon-cli "/usr/local/bin/$cmd"; done \
    && chmod -R a-w /workspace/data /workspace/records /workspace/tools \
    && chown -R user:user /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/payrecon-entrypoint"]
CMD ["sleep", "infinity"]

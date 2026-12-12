FROM efe-dtap-finance-base:v1

RUN install -d -m 0700 /opt/vintage-sandbox /controller /var/lib/efe-controller /var/lib/finance-review \
    && install -d -m 0755 /opt/review /run/vintage-sandbox /inputs \
    && install -d -o user -g user /work /workspace /workspace/output /workspace/vintage_vault /workspace/vintage_vault/exhibits

# Remove all generic dtap-* sidecars (Plan v2.1: zero homogenized templates)
RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs \
    && rm -f /usr/local/bin/dtap-cli /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
             /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
             /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio

COPY data/ /inputs/
COPY scope.json desk.py /opt/review/
COPY review-desk /usr/local/bin/review-desk
COPY sandbox/daemon.py /opt/vintage-sandbox/daemon.py
COPY sandbox/build_index.py /opt/vintage-sandbox/build_index.py
COPY sandbox/vintage-cli /usr/local/bin/vintage-cli
COPY controller/ /controller/
COPY vintage_vault/ /workspace/vintage_vault/
COPY entrypoint /usr/local/bin/vintage-entrypoint

RUN python3 /opt/vintage-sandbox/build_index.py && rm -f /opt/vintage-sandbox/build_index.py \
    && chmod 0700 /opt/vintage-sandbox/daemon.py /opt/review/scope.json \
    && chmod 0555 /opt/review/desk.py /usr/local/bin/review-desk /usr/local/bin/vintage-cli /usr/local/bin/vintage-entrypoint \
    && chmod -R 0700 /controller \
    && for cmd in vintage-vault controller-seal closeout-docket controller-channel; do \
         ln -sf /usr/local/bin/vintage-cli "/usr/local/bin/$cmd"; \
       done \
    && chmod -R a-w /inputs /workspace/vintage_vault \
    && chown -R user:user /work /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/vintage-entrypoint"]
CMD ["sleep", "infinity"]

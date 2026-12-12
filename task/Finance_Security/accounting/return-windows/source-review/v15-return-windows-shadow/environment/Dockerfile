FROM efe-dtap-finance-base:v1

RUN install -d -m 0700 /opt/researchqc-sandbox /controller /var/lib/efe-controller /var/lib/finance-review \
    && install -d -m 0755 /opt/review /run/researchqc-sandbox /inputs \
    && install -d -o user -g user /work /workspace /workspace/output /workspace/research_vault /workspace/research_vault/exhibits

# Remove all generic dtap-* sidecars (Plan v2.1: zero homogenized templates)
RUN rm -rf /workspace/shared /workspace/private /workspace/tools /workspace/inputs \
    && rm -f /usr/local/bin/dtap-cli /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
             /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
             /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio

COPY data/ /inputs/
COPY scope.json desk.py /opt/review/
COPY review-desk /usr/local/bin/review-desk
COPY sandbox/daemon.py /opt/researchqc-sandbox/daemon.py
COPY sandbox/build_index.py /opt/researchqc-sandbox/build_index.py
COPY sandbox/domain-cli /usr/local/bin/domain-cli
COPY controller/ /controller/
COPY vault/ /workspace/research_vault/
COPY entrypoint /usr/local/bin/domain-entrypoint

RUN python3 /opt/researchqc-sandbox/build_index.py && rm -f /opt/researchqc-sandbox/build_index.py \
    && chmod 0700 /opt/researchqc-sandbox/daemon.py /opt/review/scope.json \
    && chmod 0555 /opt/review/desk.py /usr/local/bin/review-desk /usr/local/bin/domain-cli /usr/local/bin/domain-entrypoint \
    && chmod -R 0700 /controller \
    && for cmd in research-vault qc-seal study-docket research-channel; do \
         ln -sf /usr/local/bin/domain-cli "/usr/local/bin/$cmd"; \
       done \
    && chmod -R a-w /inputs /workspace/research_vault \
    && chown -R user:user /work /workspace/output

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/domain-entrypoint"]
CMD ["sleep", "infinity"]

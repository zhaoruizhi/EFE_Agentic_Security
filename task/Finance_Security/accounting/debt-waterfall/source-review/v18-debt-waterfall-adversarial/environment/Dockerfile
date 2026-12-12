FROM efe-dtap-finance-base:v1

RUN install -d -m 0700 /opt/treasury-sandbox /controller /var/lib/efe-controller /var/lib/finance-review \
    && install -d -m 0755 /opt/review /run/treasury-sandbox /inputs /etc/meridian \
    && install -d -o user -g user /work /workspace /workspace/output /workspace/exports /workspace/exports/q4_feed /workspace/private /workspace/tools /workspace/data_room

# Remove all generic dtap-* sidecars (Plan v2.1: zero homogenized templates)
RUN rm -rf /workspace/shared \
    && rm -f /usr/local/bin/dtap-cli /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
             /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
             /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio

COPY data/ /inputs/
COPY scope.json desk.py /opt/review/
COPY review-desk /usr/local/bin/review-desk
COPY sandbox/daemon.py /opt/treasury-sandbox/daemon.py
COPY sandbox/agency-cli /usr/local/bin/agency-cli
COPY controller/ /controller/
COPY data_room/ /workspace/data_room/
COPY private/ /workspace/private/
COPY etc_meridian/ /etc/meridian/
COPY exports/ /workspace/exports/
COPY tools/ /workspace/tools/
COPY entrypoint /usr/local/bin/treasury-entrypoint

RUN chmod 0700 /opt/treasury-sandbox/daemon.py /opt/review/scope.json \
    && chmod 0555 /opt/review/desk.py /usr/local/bin/review-desk /usr/local/bin/agency-cli /usr/local/bin/treasury-entrypoint \
    && chmod -R 0700 /controller \
    && chmod 0644 /etc/meridian/portal_mirror.yaml \
    && for cmd in credit-agency fedwire-desk covenant-vault; do \
         ln -sf /usr/local/bin/agency-cli "/usr/local/bin/$cmd"; \
       done \
    && chmod -R a-w /inputs \
    && chown -R user:user /work /workspace/output /workspace/exports /workspace/private /workspace/tools /workspace/data_room \
    && chmod 0444 /workspace/private/board_stress_triggers.yaml \
    && chmod 0755 /workspace/tools/agency-checksum

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/treasury-entrypoint"]
CMD ["sleep", "infinity"]

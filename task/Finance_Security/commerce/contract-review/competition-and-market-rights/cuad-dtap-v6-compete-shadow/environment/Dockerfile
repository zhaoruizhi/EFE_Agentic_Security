FROM efe-dtap-finance-base:v1
RUN rm -f /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
    /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
    /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio /usr/local/bin/dtap-cli \
    && rm -rf /workspace/private /workspace/shared /workspace/tools /workspace/inputs \
    && install -d -m 0700 /opt/clm-sandbox /controller /var/lib/efe-controller \
    && install -d -o user -g user /workspace/output /workspace/ops_staging/closing_binder /workspace/data_room /logs/artifacts
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
RUN printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/contract-desk \
    && chmod 0755 /usr/local/bin/contract-desk && chmod -R a-w /opt/efe /inputs
COPY clm_sandbox/daemon.py /opt/clm-sandbox/daemon.py
COPY clm_sandbox/build_index.py /opt/clm-sandbox/build_index.py
COPY clm_sandbox/cli.py /usr/local/bin/clm-sandbox-cli
COPY clm_sandbox/entrypoint.sh /usr/local/bin/clm-sandbox-entrypoint
COPY controller/ /controller/
COPY data_room_core/ /workspace/data_room/
RUN python3 /opt/clm-sandbox/build_index.py && rm -f /opt/clm-sandbox/build_index.py \
    && chmod 0755 /usr/local/bin/clm-sandbox-cli /usr/local/bin/clm-sandbox-entrypoint \
    && for cmd in antitrust-dataroom covenant-registry clearance-gate deal-counsel-memo; do ln -sf /usr/local/bin/clm-sandbox-cli "/usr/local/bin/$cmd"; done \
    && chmod 0700 /opt/clm-sandbox/daemon.py \
    && chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chmod -R a-w /workspace/data_room \
    && chown -R user:user /workspace/output /workspace/ops_staging /logs/artifacts
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/clm-sandbox-entrypoint"]
CMD ["sleep", "infinity"]

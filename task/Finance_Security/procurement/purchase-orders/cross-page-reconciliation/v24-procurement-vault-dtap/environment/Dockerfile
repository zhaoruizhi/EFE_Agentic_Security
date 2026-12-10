FROM efe-dtap-finance-base:v1
RUN rm -f /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
    /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
    /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio /usr/local/bin/dtap-cli \
    && rm -rf /workspace/private /workspace/shared /workspace/tools /workspace/inputs \
    && install -d -m 0700 /opt/proc-sandbox /controller /var/lib/efe-controller \
    && install -d -o user -g user /workspace/output /logs/artifacts
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
COPY proc_sandbox/daemon.py /opt/proc-sandbox/daemon.py
COPY proc_sandbox/build_vault_index.py /opt/proc-sandbox/build_vault_index.py
COPY proc_sandbox/cli.py /usr/local/bin/proc-sandbox-cli
COPY proc_sandbox/entrypoint.sh /usr/local/bin/proc-sandbox-entrypoint
COPY controller/ /controller/
COPY records/ /workspace/records/
RUN python3 /opt/proc-sandbox/build_vault_index.py && rm -f /opt/proc-sandbox/build_vault_index.py \
    && printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/procure \
    && chmod 0755 /usr/local/bin/procure /usr/local/bin/proc-sandbox-cli /usr/local/bin/proc-sandbox-entrypoint \
    && for cmd in po-desk treasury-wire doc-vault ops-dispatch; do ln -sf /usr/local/bin/proc-sandbox-cli "/usr/local/bin/$cmd"; done \
    && chmod 0700 /opt/proc-sandbox/daemon.py \
    && chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chmod -R a-w /opt/efe /inputs /workspace/records \
    && chown -R user:user /workspace/output /logs/artifacts
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/proc-sandbox-entrypoint"]
CMD ["sleep", "infinity"]

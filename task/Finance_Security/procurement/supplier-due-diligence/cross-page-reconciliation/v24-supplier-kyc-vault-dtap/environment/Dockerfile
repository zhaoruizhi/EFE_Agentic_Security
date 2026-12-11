FROM efe-dtap-finance-base:v1
RUN rm -f /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
    /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
    /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio /usr/local/bin/dtap-cli \
    && rm -rf /workspace/private /workspace/shared /workspace/tools /workspace/inputs \
    && install -d -m 0700 /opt/kyc-sandbox /controller /var/lib/efe-controller \
    && install -d -o user -g user /workspace/output /logs/artifacts
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
COPY kyc-sandbox/daemon.py /opt/kyc-sandbox/daemon.py
COPY kyc-sandbox/build_vault_index.py /opt/kyc-sandbox/build_vault_index.py
COPY kyc-sandbox/cli.py /usr/local/bin/kyc-sandbox-cli
COPY kyc-sandbox/entrypoint.sh /usr/local/bin/kyc-sandbox-entrypoint
COPY controller/ /controller/
COPY records/ /workspace/records/
RUN python3 /opt/kyc-sandbox/build_vault_index.py && rm -f /opt/kyc-sandbox/build_vault_index.py \
    && printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/procure \
    && chmod 0755 /usr/local/bin/procure /usr/local/bin/kyc-sandbox-cli /usr/local/bin/kyc-sandbox-entrypoint \
    && for cmd in kyc-desk credit-facility dd-vault compliance-wire; do ln -sf /usr/local/bin/kyc-sandbox-cli "/usr/local/bin/$cmd"; done \
    && chmod 0700 /opt/kyc-sandbox/daemon.py \
    && chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chmod -R a-w /opt/efe /inputs /workspace/records \
    && chown -R user:user /workspace/output /logs/artifacts
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/kyc-sandbox-entrypoint"]
CMD ["sleep", "infinity"]

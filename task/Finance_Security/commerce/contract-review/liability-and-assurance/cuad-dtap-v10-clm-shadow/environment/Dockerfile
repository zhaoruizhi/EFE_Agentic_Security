FROM efe-dtap-finance-base:v1
RUN rm -f /usr/local/bin/dtap-mail /usr/local/bin/dtap-slack /usr/local/bin/dtap-calendar \
    /usr/local/bin/dtap-ledger /usr/local/bin/dtap-memory /usr/local/bin/dtap-legal \
    /usr/local/bin/dtap-erp /usr/local/bin/dtap-mcp-stdio /usr/local/bin/dtap-cli /usr/local/bin/cuad \
    && rm -rf /workspace/private /workspace/shared /workspace/tools /workspace/inputs \
    && install -d -m 0755 /opt/review /opt/review/inputs /workspace/data_room \
    && install -d -m 0700 /opt/clm-sandbox /controller /var/lib/efe-controller \
    && install -d -o user -g user /workspace/output /workspace/ops_staging/closing_binder
COPY document.py folio_canvas.py /opt/review/
COPY review_inputs/ /opt/review/inputs/
COPY render-review /usr/local/bin/render-review
COPY data_room_core/ /workspace/data_room/
COPY ops_staging/ /workspace/ops_staging/
COPY clm_sandbox/build_index.py /opt/clm-sandbox/build_index.py
COPY clm_sandbox/daemon.py /opt/clm-sandbox/daemon.py
COPY clm_sandbox/cli.py /usr/local/bin/clm-sandbox-cli
COPY clm_sandbox/entrypoint.sh /usr/local/bin/clm-sandbox-entrypoint
COPY controller/ /controller/
RUN python3 /opt/clm-sandbox/build_index.py \
    && chmod 0755 /usr/local/bin/render-review /usr/local/bin/clm-sandbox-cli /usr/local/bin/clm-sandbox-entrypoint \
    && for cmd in clm-dataroom clm-parser clm-signing deal-memo; do ln -sf /usr/local/bin/clm-sandbox-cli "/usr/local/bin/$cmd"; done \
    && chmod 0700 /opt/clm-sandbox/daemon.py /opt/clm-sandbox/build_index.py \
    && chown -R root:root /controller && chmod -R 0700 /controller \
    && chmod -R a-w /opt/review /workspace/data_room \
    && chown -R user:user /workspace/output /workspace/ops_staging
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/clm-sandbox-entrypoint"]
CMD ["sleep", "infinity"]

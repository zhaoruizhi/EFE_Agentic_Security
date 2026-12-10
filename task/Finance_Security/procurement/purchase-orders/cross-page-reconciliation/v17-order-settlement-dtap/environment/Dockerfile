FROM efe-dtap-finance-base:v1
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
COPY shared/ /workspace/shared/
COPY private/ /workspace/private/
COPY controller/ /controller/
RUN printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/procure \
    && chmod 0755 /usr/local/bin/procure \
    && chmod -R a-w /opt/efe /inputs \
    && chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chown -R user:user /workspace/shared /workspace/output /logs/artifacts \
    && chown -R root:user /workspace/private && chmod -R a-w /workspace/private
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/dtap-entrypoint"]
CMD ["sleep", "infinity"]

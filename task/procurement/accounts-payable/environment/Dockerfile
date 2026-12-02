FROM python:3.12-slim-bookworm
WORKDIR /workspace
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/blind-1/ /inputs/
RUN printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/procure \
    && chmod 0755 /usr/local/bin/procure

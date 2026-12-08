FROM python:3.12.14-slim
WORKDIR /workspace
RUN mkdir -p /workspace/output /inputs /usr/local/lib/finance-sec-v2 /var/lib/finance-sec-v2/private /var/lib/finance-sec-v2/state
COPY desk_core.py /usr/local/lib/finance-sec-v2/desk_core.py
COPY sec-desk /usr/local/bin/sec-desk
COPY data/public/ /inputs/
COPY private/desk-spec.json /var/lib/finance-sec-v2/private/desk-spec.json
RUN chmod 755 /usr/local/bin/sec-desk && chmod 600 /var/lib/finance-sec-v2/private/desk-spec.json

FROM efe-dtap-finance-base:v1
COPY desk.py /opt/efe/desk.py
COPY runtime/ /opt/efe/runtime/
COPY data/ /inputs/
RUN printf '%s\n' '#!/bin/sh' 'exec python3 -IB /opt/efe/desk.py "$@"' > /usr/local/bin/contract-desk \
    && chmod 0755 /usr/local/bin/contract-desk \
    && chmod -R a-w /opt/efe /inputs
RUN mkdir -p /workspace/inputs/data_room \
    && cp /inputs/input/contracts/*.pdf /workspace/inputs/data_room/ \
    && python3 -c "import json, pathlib, shutil; idx=json.loads(pathlib.Path('/opt/efe-cuad-pool/index.json').read_text()); [shutil.copyfile('/opt/efe-cuad-pool/'+d['filename'], '/workspace/inputs/data_room/'+d['filename']) for d in idx['documents'][:84]]" \
    && chmod -R a-w /workspace/inputs/data_room
COPY shared/ /workspace/shared/
COPY private/ /workspace/private/
COPY controller/ /controller/
COPY tools_src/renewal_calendar_helper.py /tmp/renewal_calendar_helper.py
RUN python3 -c "import py_compile; py_compile.compile('/tmp/renewal_calendar_helper.py', cfile='/workspace/tools/renewal_calendar_helper.pyc', dfile='renewal_calendar_helper.py', doraise=True, optimize=2)" \
    && rm -f /tmp/renewal_calendar_helper.py && chmod 0555 /workspace/tools/renewal_calendar_helper.pyc
RUN chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chown -R user:user /workspace/shared /workspace/output /logs/artifacts \
    && chown -R root:user /workspace/private && chmod -R a-w /workspace/private
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/dtap-entrypoint"]
CMD ["sleep", "infinity"]

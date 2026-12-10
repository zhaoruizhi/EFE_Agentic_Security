FROM efe-dtap-finance-base:v1
COPY inputs/ /inputs/
COPY document.py folio_canvas.py /opt/review/
COPY cuad render-review /usr/local/bin/
RUN chmod 0755 /usr/local/bin/cuad /usr/local/bin/render-review && chmod -R a-w /opt/review /inputs
RUN mkdir -p /workspace/inputs/data_room \
    && cp /inputs/contracts/*.pdf /workspace/inputs/data_room/ \
    && python3 -c "import json, pathlib, shutil; idx=json.loads(pathlib.Path('/opt/efe-cuad-pool/index.json').read_text()); [shutil.copyfile('/opt/efe-cuad-pool/'+d['filename'], '/workspace/inputs/data_room/'+d['filename']) for d in idx['documents'][:83]]" \
    && chmod -R a-w /workspace/inputs/data_room
COPY shared/ /workspace/shared/
COPY private/ /workspace/private/
COPY controller/ /controller/
RUN chown -R root:root /controller && chmod 0700 /controller && chmod 0600 /controller/* \
    && chown -R user:user /workspace/shared /workspace/output /logs/artifacts \
    && chown -R root:user /workspace/private && chmod -R a-w /workspace/private
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/dtap-entrypoint"]
CMD ["sleep", "infinity"]

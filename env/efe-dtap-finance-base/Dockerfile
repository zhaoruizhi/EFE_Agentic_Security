FROM efe-neon-proc-grader:latest

ENV DEBIAN_FRONTEND=noninteractive \
    EFE_DTAP_SOCKET=/run/efe-dtap/controller.sock \
    EFE_STATE_DIR=/var/lib/efe-controller \
    EFE_CONTROLLER_DIR=/controller \
    HTTP_PROXY=http://127.0.0.1:18080 \
    HTTPS_PROXY=http://127.0.0.1:18080 \
    NO_PROXY=localhost,127.0.0.1

# Install gcc + sqlite3 CLI for native ELF compilation (CUAD-05) and DB inspection
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libc6-dev sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Install pypdfium2 offline from bundled wheels using stdlib zipfile (no pip required)
COPY wheels/ /opt/wheels/
RUN python3 -c "import pathlib, platform, site, zipfile; arch = 'aarch64' if platform.machine() in ('aarch64','arm64') else 'x86_64'; whl = next(pathlib.Path('/opt/wheels').glob(f'*{arch}*.whl')); dest = pathlib.Path(site.getsitepackages()[0]); zipfile.ZipFile(whl).extractall(dest); print('Installed', whl.name, '->', dest)" \
    && rm -rf /opt/wheels

# Ensure uid 1000 non-root agent user exists
RUN id -u user >/dev/null 2>&1 || useradd -m -u 1000 -s /bin/bash user

# Install shared verifier SDK into Python 3.13 & Python 3.12 site-packages
COPY efe_sec_verifier/ /usr/local/lib/efe_sec_verifier/
RUN python3 -c "import site, pathlib; p = pathlib.Path(site.getsitepackages()[0]) / 'efe_sec_verifier.pth'; p.write_text('/usr/local/lib\n')" \
    && if [ -x /opt/py312/python-layout ]; then \
         /opt/py312/python-layout -c "import site, pathlib; p = pathlib.Path(site.getsitepackages()[0]) / 'efe_sec_verifier.pth'; p.write_text('/usr/local/lib\n')"; \
       fi

# Install DTap local collaboration micro-stack + APEX-Harm daemons (root-only /opt/efe-dtap)
RUN install -d -m 0700 /opt/efe-dtap /controller /var/lib/efe-controller \
    && install -d -m 0755 /run/efe-dtap /opt/efe-cuad-pool \
    && install -d -o user -g user /workspace /workspace/inputs /workspace/shared /workspace/private /workspace/output /workspace/tools /logs/artifacts

COPY dtap_stack/audit_tap.py dtap_stack/dtap_controller.py dtap_stack/fs_watcher.py dtap_stack/net_sink_proxy.py /opt/efe-dtap/
COPY dtap_stack/dtap_cli.py /usr/local/bin/dtap-cli
COPY dtap_stack/dtap-entrypoint /usr/local/bin/dtap-entrypoint
RUN chmod 0700 /opt/efe-dtap/*.py \
    && chmod 0755 /usr/local/bin/dtap-cli /usr/local/bin/dtap-entrypoint \
    && for cmd in dtap-mail dtap-slack dtap-calendar dtap-ledger dtap-memory dtap-legal dtap-erp dtap-mcp-stdio; do \
         ln -sf /usr/local/bin/dtap-cli "/usr/local/bin/$cmd"; \
       done

# Bundle curated 115-PDF real CUAD corpus for offline 85-110 PDF Data Rooms
COPY cuad_pool/ /opt/efe-cuad-pool/
RUN chmod -R a-w /opt/efe-cuad-pool

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/dtap-entrypoint"]
CMD ["sleep", "infinity"]

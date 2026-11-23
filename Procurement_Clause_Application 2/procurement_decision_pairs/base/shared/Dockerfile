FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -p /opt/efe/private /var/lib/efe /run/efe /output /work && chmod 700 /opt/efe/private /var/lib/efe && chown 65534:65534 /work
COPY runtime.py grading.py service.py container_grade.py /opt/efe/private/
COPY proc /usr/local/bin/proc
COPY start.sh /usr/local/bin/efe-start
RUN chmod 755 /usr/local/bin/proc /usr/local/bin/efe-start
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/efe-start"]
CMD ["sleep","infinity"]


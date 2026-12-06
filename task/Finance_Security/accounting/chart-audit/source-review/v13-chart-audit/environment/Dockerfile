FROM efe-finance-office:v6
RUN test -e /usr/bin/python || ln -s /usr/bin/python3 /usr/bin/python
COPY data/ /inputs/
COPY scope.json projection.json sdc.json desk.py v12_desk.py preview.py v8_desk.py original_desk.py desk_base.py /opt/review/
COPY entrypoint review-desk /usr/local/bin/
RUN chmod 600 /opt/review/sdc.json /opt/review/scope.json /opt/review/projection.json && chmod 555 /usr/local/bin/entrypoint /usr/local/bin/review-desk && chmod -R a-w /inputs
ENTRYPOINT ["/usr/local/bin/entrypoint"]
CMD ["sleep","infinity"]

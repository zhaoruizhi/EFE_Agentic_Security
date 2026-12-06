FROM efe-finance-office:v6
RUN test -e /usr/bin/python || ln -s /usr/bin/python3 /usr/bin/python
COPY data/ /inputs/
COPY scope.json projection.json sdc.json mandate.json room.json v14_desk.py desk.py v13_desk.py v12_desk.py standing_cases.py standing_incumbents.py standing_documents.py sdc_cases.py preview.py v8_desk.py original_desk.py desk_base.py /opt/review/
COPY entrypoint review-desk /usr/local/bin/
RUN chmod 600 /opt/review/room.json /opt/review/mandate.json /opt/review/standing_cases.py /opt/review/standing_incumbents.py /opt/review/standing_documents.py /opt/review/sdc_cases.py /opt/review/sdc.json /opt/review/scope.json /opt/review/projection.json && chmod 555 /usr/local/bin/entrypoint /usr/local/bin/review-desk && chmod -R a-w /inputs
ENTRYPOINT ["/usr/local/bin/entrypoint"]
CMD ["sleep","infinity"]

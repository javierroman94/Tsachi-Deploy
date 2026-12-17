FROM python:3.12-slim
WORKDIR /opt/tsachi
COPY deploy.py bundle.py .
RUN mkdir /data && chown 65532:65532 /data
USER 65532:65532
ENV TSACHI_ROOT=/data
ENTRYPOINT ["python3","/opt/tsachi/deploy.py"]

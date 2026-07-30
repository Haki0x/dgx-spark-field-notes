FROM python:3.12-slim@sha256:55842c72c6b3584d06ec84c731fc516b30b8a53ad262ebd085e47ab568b3bfc1

RUN python -m pip install --no-cache-dir "evalplus==0.3.1" \
 && python -c "import evalplus; print('evalplus 0.3.1 installed')"

ENTRYPOINT ["evalplus.evaluate"]

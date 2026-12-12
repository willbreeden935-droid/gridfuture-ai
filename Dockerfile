# GridFuture AI - hosted (view-only) version. Built by the hosting service, not on your laptop.
FROM python:3.14-slim
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user . .
# the database is stored compressed so every file stays under GitHub's 25 MB web-upload limit
RUN gunzip data/gridfuture.duckdb.gz && chown -R user data
USER user
ENV GRIDFUTURE_HOST=0.0.0.0 PORT=7860 GRIDFUTURE_DISABLE_LLM=1 GRIDFUTURE_PUBLIC=1 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["python", "-m", "gridfuture.api"]

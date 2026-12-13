FROM python:3.13-slim
WORKDIR /app
COPY tracker ./tracker
COPY data ./data
# CLI report mode: no public HTTP listener.
ENTRYPOINT ["python", "-m", "tracker"]
CMD ["--help"]

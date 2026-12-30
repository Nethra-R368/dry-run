# The world as a web server: POST /reset and /step on port 8000.
FROM python:3.13-slim
WORKDIR /app
COPY dryrun ./dryrun
COPY agents ./agents
RUN useradd --create-home nightshift
USER nightshift
EXPOSE 8000
CMD ["python", "-m", "dryrun", "serve", "--port", "8000", "--host", "0.0.0.0"]

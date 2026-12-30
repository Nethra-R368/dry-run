# The world: one night, one try. If the file night.secret is here, it is always the same night; if not, it is a new one.
FROM python:3.13-slim
WORKDIR /world
COPY . .
RUN useradd --no-create-home world && mkdir /night && chown world /night
USER world
CMD ["python", "-m", "dryrun", "night", "--level", "%LEVEL%", "--secret", "night.secret", "--receipt", "/night/receipt.json", "--host", "0.0.0.0"]

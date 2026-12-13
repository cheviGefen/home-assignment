FROM python:3.13-slim-trixie

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
ENV PYTHONPATH=/app/src

# Run as an unprivileged user. Access to the Docker socket is granted
# at run time with `--group-add <socket gid>`.
USER 10001:10001

EXPOSE 5000

HEALTHCHECK --interval=10s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)"]

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--access-logfile", "-", "--no-control-socket", "docker_lister:create_app()"]

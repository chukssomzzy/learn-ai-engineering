# The library app's image. Ready-made: you don't need to change it.
FROM python:3.12-slim

# Print the app's output at once, so `docker compose logs app` shows it.
ENV PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_ROOT_USER_ACTION=ignore

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY library ./library

EXPOSE 8000
CMD ["python", "-m", "library", "serve"]

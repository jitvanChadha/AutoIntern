# Runs AutoIntern's tests in a clean Linux container.
#   docker build -t autointern-tests .
#   docker run --rm autointern-tests

FROM python:3.11-slim

WORKDIR /app

# Packages first: this slow step is reused until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt pytest

# Code last: it changes most often. .dockerignore decides what gets in.
COPY . .

CMD ["python", "-m", "pytest", "-q"]

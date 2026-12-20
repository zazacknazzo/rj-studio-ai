FROM python:3.12-slim-bookworm
WORKDIR /srv
COPY requirements/pilot.txt requirements/ci.lock ./
RUN pip install --no-cache-dir -c ci.lock -r pilot.txt alembic anthropic fastapi pydantic-settings PyNaCl PyYAML python-multipart requests twilio 'uvicorn[standard]' httpx
ENV PYTHONPATH=/srv/src PYTHONDONTWRITEBYTECODE=1 LIVIA_COMPOSE=1
CMD ["python","-m","rj_studio_ai.livia_pg"]

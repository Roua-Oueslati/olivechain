# Image du microservice "notification"
# Construite depuis le dossier services/ pour pouvoir copier la librairie commune.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# 1. Dépendances d'abord (couche mise en cache tant que requirements.txt ne change pas)
COPY notification/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Code : librairie commune + code du service
COPY common/ ./
COPY notification/ ./

# 3. Sécurité : on ne tourne pas en root
RUN useradd --uid 1000 --no-create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

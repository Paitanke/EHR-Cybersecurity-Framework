FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 ehr
COPY core.py app.py seed.py ./
COPY static ./static
RUN mkdir /data && chown ehr:ehr /data
USER ehr
ENV EHR_DB_PATH=/data/ehr.db EHR_SESSION_TTL=900
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

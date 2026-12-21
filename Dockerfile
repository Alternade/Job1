FROM node:20-slim AS ui
WORKDIR /ui
COPY package.json package-lock.json vite.config.js ./
RUN npm install
COPY ["index (1).html", "index.html"]
COPY main.jsx App.jsx api.js styles.css ./src/
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY auth.py db.py discovery.py main.py match.py resume.py sources.py ./
COPY --from=ui /ui/dist /frontend/dist
ENV JOBMATCH_DB=/data/app.db PYTHONUNBUFFERED=1
RUN mkdir -p /data
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]

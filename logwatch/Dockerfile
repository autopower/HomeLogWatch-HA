# The shell of the app. The program is not inside: launcher.py downloads it at the first start and updates it later.
FROM python:3.13-alpine
RUN apk add --no-cache tzdata && pip install --no-cache-dir paho-mqtt==2.1.0
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LOGWATCH_APP=1 LOGWATCH_WEB_PORT=28099
COPY launcher.py /
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s CMD python -c "import time,sys; sys.exit(time.time()-float(open('/tmp/alive').read())>60)"
CMD ["python", "/launcher.py"]

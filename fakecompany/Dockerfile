FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates/ templates/

ENV HOST=0.0.0.0 \
    PORT=443 \
    TLS_CERT=/certs/fakecompany.com/fullchain.pem \
    TLS_KEY=/certs/fakecompany.com/privkey.pem

EXPOSE 443

CMD ["python", "app.py"]

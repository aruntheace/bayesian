FROM python:3.9-slim-buster

ENV PYTHONUNBUFFERED 1

COPY requirements.txt /
RUN pip3 install -r requirements.txt

EXPOSE 3000
WORKDIR /usr/ml

COPY src /usr/ml/src

CMD ["uvicorn", "src.runner:app", "--host", "0.0.0.0", "--port", "3000", "--log-level", "error"]

# development mode
# docker build -t camp-stat . && docker run --rm -p 3000:3000 camp-stat
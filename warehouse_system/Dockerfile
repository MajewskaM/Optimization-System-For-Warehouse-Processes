# Staged process, to reduce image sizes
# prepare dependencies
FROM python:3.13-slim AS prep

# setting environment variables for python optimization
# to not create cash files
ENV PYTHONDONTWRITEBYTECODE=1
# write to loc files directly, to not hold them in the buffer
ENV PYTHONUNBUFFERED=1 

# creating app directory
RUN mkdir /app

# set working directory
WORKDIR /app

# installing dependencies based on requirements.txt file
RUN pip install --upgrade pip 
COPY requirements.txt /app/ 
# usage of docker layer caching (if file do not change, do not reinstall it)
RUN pip install --no-cache-dir -r requirements.txt

# -------------------

FROM python:3.13-slim

# again setting environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1 

RUN mkdir /app

RUN apt-get update && apt-get install -y netcat-openbsd && rm -rf /var/lib/apt/lists/*

# copy dependencies from preparation stage
COPY --from=prep /usr/local/lib/python3.13/site-packages/ /usr/local/lib/python3.13/site-packages/
COPY --from=prep /usr/local/bin/ /usr/local/bin/

# set working directory
WORKDIR /app

COPY . .

# making file executable
RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

CMD ["/app/entrypoint.sh"]
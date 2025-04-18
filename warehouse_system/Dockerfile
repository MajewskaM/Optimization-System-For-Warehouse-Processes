# Staged process, to reduce image sizes and improve security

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


FROM python:3.13-slim

# again setting environment variables for python optimization
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1 

# create new non-root user and give ownership to /app directory
RUN useradd -m -r app_user && \
   mkdir /app && \
   chown -R app_user /app

# copy dependencies from preparation stage
COPY --from=prep /usr/local/lib/python3.13/site-packages/ /usr/local/lib/python3.13/site-packages/
COPY --from=prep /usr/local/bin/ /usr/local/bin/

WORKDIR /app

# copy all project files
COPY --chown=app_user:app_user . .

# switch to created non root user
USER app_user
 
# expose the application port
EXPOSE 8000 

# development: to start django development server
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

RUN python manage.py collectstatic --noinput
FROM docker.io/nginxinc/nginx-unprivileged:stable-alpine
RUN sed -i 's/8080/__PORT__/g' /etc/nginx/conf.d/default.conf
COPY site/ /usr/share/nginx/html/
USER 101
EXPOSE __PORT__

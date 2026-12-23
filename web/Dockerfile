# Static portal + reverse proxy to the API. Runs as the non-root nginx user on port 8080.
FROM nginx:stable-alpine
RUN apk upgrade --no-cache
ENV API_UPSTREAM=api:8000
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY index.html reviewer.html style.css app.js /usr/share/nginx/html/
RUN chown -R nginx:nginx /var/cache/nginx /etc/nginx/conf.d /usr/share/nginx/html \
 && touch /var/run/nginx.pid && chown nginx:nginx /var/run/nginx.pid
USER nginx
EXPOSE 8080

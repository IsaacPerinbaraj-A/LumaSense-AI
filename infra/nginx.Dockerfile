# ---------------------------------------------------------------------------
# LumaSense AI — reverse proxy.
#
#   docker build -f infra/nginx.Dockerfile -t lumasense-nginx infra/
#
# Build context is infra/, unlike the service images: everything this needs is
# in this directory.
#
# The configuration is baked in rather than bind-mounted, so what is running is
# what was reviewed. TLS material is mounted at runtime and is never in an image.
# ---------------------------------------------------------------------------

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/nginx.conf
COPY proxy_common.conf /etc/nginx/proxy_common.conf

# Fails the build on a malformed directive rather than at 3am on the workspace
# PC. `-t` needs the certificate paths to exist, so a throwaway pair is created
# for the check and removed immediately — it is never a usable key.
RUN mkdir -p /etc/nginx/tls /var/www/certbot \
    && apk add --no-cache openssl \
    && openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
        -subj "/CN=build-check" \
        -keyout /etc/nginx/tls/privkey.pem \
        -out /etc/nginx/tls/fullchain.pem 2>/dev/null \
    && nginx -t \
    && rm -f /etc/nginx/tls/privkey.pem /etc/nginx/tls/fullchain.pem \
    && apk del openssl

EXPOSE 80 443

# ---------------------------------------------------------------------------
# LumaSense AI — the resumable upload sidecar.
#
#   docker build -f infra/tusd.Dockerfile -t lumasense-tusd infra/
#
# Build context is infra/.
#
# The API never touches video bytes. A parent's phone uploads here over tus 1.0,
# tusd writes straight to MinIO, and this container tells the API when an upload
# finished. That is the whole reason it exists: a FastAPI worker streaming a
# multi-hundred-megabyte body is a worker not serving anyone else.
#
# The stock image has no shell utilities. The hook needs jq to read tusd's event
# envelope and curl to call the API, so both are added.
# ---------------------------------------------------------------------------

FROM tusproject/tusd:v2.6.0

USER root

RUN apk add --no-cache jq curl

COPY tusd/hooks/ /srv/tusd-hooks/
RUN chmod +x /srv/tusd-hooks/* \
    && chown -R tusd:tusd /srv/tusd-hooks

USER tusd

EXPOSE 1080

# `-behind-proxy` so tusd builds its Location headers from X-Forwarded-*; without
# it a resumed upload is pointed at the container's own address, which the phone
# cannot reach.
ENTRYPOINT ["tusd"]
CMD ["-host", "0.0.0.0", \
     "-port", "1080", \
     "-behind-proxy", \
     "-base-path", "/files/", \
     "-hooks-dir", "/srv/tusd-hooks", \
     "-hooks-enabled-events", "post-finish"]

# LibreChat for Farmanach on a Hugging Face Docker Space.
# Same base as the official template (huggingface.co/spaces/LibreChat/template),
# plus CONFIG_PATH so the Mistral endpoint is read from this repository.
FROM ghcr.io/danny-avila/librechat-dev:latest

EXPOSE 3080
ENV HOST=0.0.0.0
ENV PORT=3080
ENV SESSION_EXPIRY=900000
ENV REFRESH_TOKEN_EXPIRY=604800000

# librechat.yaml is loaded from the public repository at start-up.
ENV CONFIG_PATH=https://raw.githubusercontent.com/ihibti/almanach/main/front/librechat/librechat.yaml

RUN mkdir -p /app/uploads/temp /app/client/public/images/temp /app/api/logs /app/data \
 && chmod -R 777 /app/uploads /app/client/public/images /app/api/logs /app/data

RUN cd /app/api && npm install
CMD ["npm", "run", "backend"]

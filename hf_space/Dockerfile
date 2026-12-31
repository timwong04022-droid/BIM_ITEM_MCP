FROM node:22-slim

WORKDIR /app
COPY cloudflare_worker/src/mcp_core.mjs ./cloudflare_worker/src/mcp_core.mjs
COPY hf_space/server.mjs ./hf_space/server.mjs
COPY data/catalog_public.sqlite ./data/catalog_public.sqlite
COPY public_assets/thumbs ./public_assets/thumbs

ENV BIM_CATALOG_DB=/app/data/catalog_public.sqlite
ENV PORT=7860
EXPOSE 7860

CMD ["node", "hf_space/server.mjs"]

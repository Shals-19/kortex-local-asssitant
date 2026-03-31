# =============================================================================
# KORTEX UI - Multi-stage Dockerfile (Optimized)
# Node 20 with Vite build and aggressive layer caching
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Dependencies - Install node modules (cached layer)
# -----------------------------------------------------------------------------
FROM node:20-alpine as dependencies

WORKDIR /app

# Copy package files ONLY (for better layer caching)
COPY package.json package-lock.json* ./

# Install dependencies (cached unless package.json changes)
RUN npm ci --prefer-offline --no-audit

# -----------------------------------------------------------------------------
# Stage 2: Development - Dev server with hot reload
# -----------------------------------------------------------------------------
FROM node:20-alpine as development

WORKDIR /app

# Copy dependencies from cached stage (large cached layer)
COPY --from=dependencies /app/node_modules ./node_modules

# Copy package files
COPY package.json package-lock.json* ./

# Copy application code (separate layer for frequent changes)
COPY . .

# Create non-root user
RUN addgroup -g 1001 kortex && \
    adduser -D -u 1001 -G kortex kortex && \
    chown -R kortex:kortex /app

USER kortex

EXPOSE 3420

# Development server with hot reload
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3420"]

# -----------------------------------------------------------------------------
# Stage 3: Builder - Build production assets (cached layers)
# -----------------------------------------------------------------------------
FROM node:20-alpine as builder

WORKDIR /app

# Copy dependencies from dependencies stage (large cached layer)
COPY --from=dependencies /app/node_modules ./node_modules

# Copy package files
COPY package.json package-lock.json* ./

# Copy source code (separate layer for frequent changes)
COPY . .

# Build the application with optimizations
ENV NODE_ENV=production
RUN npm run build

# -----------------------------------------------------------------------------
# Stage 4: Production - Nginx serving static files (minimal image)
# -----------------------------------------------------------------------------
FROM nginx:alpine as production

# Copy custom nginx config (cached layer)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy built assets from builder stage (cached unless build changes)
COPY --from=builder /app/dist /usr/share/nginx/html

# Create non-root user for nginx
RUN chown -R nginx:nginx /usr/share/nginx/html && \
    chown -R nginx:nginx /var/cache/nginx && \
    chown -R nginx:nginx /var/log/nginx && \
    touch /var/run/nginx.pid && \
    chown -R nginx:nginx /var/run/nginx.pid

USER nginx

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]

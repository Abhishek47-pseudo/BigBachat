# ==============================================================================
# BigBachat Energy Intelligence & Smart Meter Platform - Frontend Container
# Multi-stage Docker build: Expo Web Bundler -> Production Nginx Alpine
# ==============================================================================

# Stage 1: Build static web application
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependency files
COPY package.json package-lock.json ./

# Install npm dependencies
RUN npm ci --legacy-peer-deps

# Copy application source code
COPY . .

# Set environment flags and build static bundle
ENV NODE_ENV=production \
    EXPO_PUBLIC_API_URL=/api

RUN npx expo export -p web

# Stage 2: Serve static bundle via high-performance Nginx
FROM nginx:1.25-alpine AS runner

# Install curl for container health check
RUN apk add --no-cache curl

# Remove default nginx HTML files
RUN rm -rf /usr/share/nginx/html/*

# Copy built web bundle from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy custom Nginx configuration with API reverse proxy
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose HTTP port
EXPOSE 80

# Container healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:80/healthz || exit 1

# Start Nginx in foreground
CMD ["nginx", "-g", "daemon off;"]

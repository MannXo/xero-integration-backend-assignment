#!/bin/bash
set -e

echo "📁 Copying Nginx config..."
sudo cp infra/nginx/app.conf /etc/nginx/sites-available/invoice-debug

echo "🔗 Creating symlink..."
sudo ln -sf /etc/nginx/sites-available/invoice-debug /etc/nginx/sites-enabled/

echo "🔐 Copying password file..."
sudo cp infra/nginx/.htpasswd /etc/nginx/.htpasswd

echo "🔁 Reloading Nginx..."
sudo nginx -t && sudo systemctl reload nginx

echo "✅ Nginx setup completed!"

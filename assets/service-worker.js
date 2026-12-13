'use strict';
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET' || event.request.mode !== 'navigate' || new URL(event.request.url).origin !== self.location.origin) return;
  event.respondWith(fetch(event.request, {cache: 'no-cache'}).catch(() => new Response('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Connexion indisponible</title><h1>Le Général, célèbre agent IA</h1><p>Connexion momentanément indisponible. Réessayez lorsque le réseau sera rétabli.</p><a href="/">Zone Grise</a></html>',{headers:{'Content-Type':'text/html; charset=utf-8'}})));
});

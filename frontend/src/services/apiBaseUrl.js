export const isPublicTunnelHost = (hostname) => {
  return (
    hostname === 'trycloudflare.com' ||
    hostname.endsWith('.trycloudflare.com') ||
    hostname === 'ngrok-free.app' ||
    hostname.endsWith('.ngrok-free.app')
  );
};

export const getApiBaseUrl = () => {
  const envBaseUrl = import.meta.env.VITE_API_BASE;
  const hostname = window.location.hostname || '';

  // When accessed via a public tunnel, calling localhost:8000 will break.
  // Use same-origin requests (and let the dev server proxy /v1).
  if (isPublicTunnelHost(hostname)) return '';

  return envBaseUrl || 'http://localhost:8000';
};

export const joinUrl = (baseUrl, path) => {
  if (!path.startsWith('/')) path = `/${path}`;
  return baseUrl ? `${baseUrl}${path}` : path;
};


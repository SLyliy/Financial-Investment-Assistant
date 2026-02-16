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
  const origin = window.location.origin || '';

  // When accessed via a public tunnel, calling localhost:8000 will break.
  // Use same-origin requests (and let the dev server proxy /v1).
  if (envBaseUrl) {
    if (envBaseUrl.startsWith('/')) {
      return `${origin}${envBaseUrl}`;
    }
    return envBaseUrl;
  }

  // Default to same-origin + /api (works with Vite proxy in dev).
  if (isPublicTunnelHost(hostname)) return `${origin}/api`;

  return `${origin}/api`;
};

export const joinUrl = (baseUrl, path) => {
  if (!path.startsWith('/')) path = `/${path}`;
  if (!baseUrl) return path;
  if (baseUrl.endsWith('/')) return `${baseUrl.slice(0, -1)}${path}`;
  return `${baseUrl}${path}`;
};

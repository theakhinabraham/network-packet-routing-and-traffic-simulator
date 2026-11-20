// Thin wrapper around fetch for the JSON API.
async function request(method, url, data) {
  const opts = { method, headers: {} };
  if (data !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(data);
  }
  const res = await fetch(url, opts);
  let payload = null;
  try { payload = await res.json(); } catch { payload = null; }
  if (!res.ok) {
    const err = new Error((payload && payload.error) || `Request failed (${res.status})`);
    err.status = res.status;
    err.payload = payload;
    throw err;
  }
  return payload;
}

export const api = {
  get: (url) => request("GET", url),
  post: (url, data = {}) => request("POST", url, data),
  patch: (url, data = {}) => request("PATCH", url, data),
  del: (url) => request("DELETE", url),
};

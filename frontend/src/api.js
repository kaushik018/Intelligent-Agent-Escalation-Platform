// Every call to the server goes through here, so errors always reach the page in plain words.
export async function api(method, path, body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body && { "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the server. Check that it's running, then try again.");
  }
  if (response.ok) return response.status === 204 ? null : response.json();

  const { detail } = await response.json().catch(() => ({}));
  throw new Error(typeof detail === "string" ? detail : "That didn't work. Check what you entered and try again.");
}

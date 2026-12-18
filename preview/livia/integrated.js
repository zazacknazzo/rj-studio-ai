// The local launcher supplies a short-lived bearer in the fragment, never in a request URL.
const key = "livia.operator";
if (location.hash.startsWith("#operador=")) {
  sessionStorage.setItem(key, location.hash.slice(10));
  history.replaceState(null, "", "#inicio");
}
export async function request(command) {
  const response = await fetch(command ? "/api/action" : "/api/state", {
    method: command ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + (sessionStorage.getItem(key) || ""),
      "Content-Type": "application/json",
    },
    body: command ? JSON.stringify(command) : undefined,
    signal: AbortSignal.timeout(5000),
    redirect: "error",
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export function escapeText(value) {
  const el = document.createElement("span");
  el.textContent = value;
  return el.innerHTML;
}

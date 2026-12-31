// Loaded only in the sign-in frame. Do not forward GIS data to any other origin.
if (parent !== window) {
  const send = data => parent.postMessage(data, location.origin);
  const target = document.getElementById("button");
  window.addEventListener("message", function setup(event) {
    if (event.source !== parent || event.origin !== location.origin ||
        !event.data?.client || !event.data?.nonce) return;
    window.removeEventListener("message", setup);
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client?hl=pt_BR";
    script.onerror = () => send({ failed: true });
    script.onload = () => {
      google.accounts.id.initialize({
        client_id: event.data.client,
        nonce: event.data.nonce,
        auto_select: false,
        callback: ({ credential }) => send({ credential }),
      });
      target.replaceChildren();
      google.accounts.id.renderButton(target, {
        type: "standard", theme: "outline", size: "large", shape: "pill",
        text: "continue_with", locale: "pt_BR", width: target.clientWidth,
      });
    };
    document.head.append(script);
  });
  send({ ready: true });
}

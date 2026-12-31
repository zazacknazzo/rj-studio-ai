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
      try {
        google.accounts.id.initialize({
          client_id: event.data.client,
          nonce: event.data.nonce,
          auto_select: false,
          callback: ({ credential }) => send({ credential }),
        });
      } catch {
        return send({ failed: true });
      }

      // GIS takes a pixel width. Refit on rotation without restarting authentication.
      let width;
      const ready = new MutationObserver(() => {
        if (target.querySelector("iframe,button,[role=button]")) {
          ready.disconnect();
          send({ rendered: true });
        }
      });
      ready.observe(target, { childList: true, subtree: true });
      function render() {
        if (!target.clientWidth || target.clientWidth === width) return;
        width = target.clientWidth;
        target.replaceChildren();
        try {
          google.accounts.id.renderButton(target, {
            type: "standard", theme: "filled_black", size: "large", shape: "pill",
            text: "continue_with", locale: "pt_BR", width,
          });
        } catch {
          send({ failed: true });
        }
      }
      // Observe the frame viewport, not the SDK container whose height we change.
      window.addEventListener("resize", render);
      render();
    };
    document.head.append(script);
  });
  send({ ready: true });
}

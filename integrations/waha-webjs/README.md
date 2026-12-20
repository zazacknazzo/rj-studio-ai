# WEBJS login compatibility and session preservation

The temporary local composition pins `devlikeapro/waha:arm-2026.11.1` at
`sha256:1c2fa502d42b62ba10ee9b623a8090469d6baa47b82b8d6ba23b2f9f8e39341e`.
This vendor release already includes the BackendEventBus login-route fix and
the authenticated Socket listeners previously backported in this repository.
No dependency download occurs during the derived-image build.

The remaining Client.js change preserves LocalAuth files on navigation logout,
the failure described in [upstream issue 201987](https://github.com/wwebjs/whatsapp-web.js/issues/201987).
The callback still emits DISCONNECTED/LOGOUT and stops the channel. The backend
closes processing and egress; restarting requires current account verification.
Explicit operator logout still removes credentials. Reconnect/stop in the
operational console does not invoke destructive logout.

The existing safe-events hook records only allowlisted lifecycle diagnostics in
a bounded private file. It never records QR, contacts, message bodies or auth
payloads and cannot change lifecycle behavior.

Source and patched Client.js SHA-256 values are checked in `socket-patch.json`.
A changed source or non-unique hunk fails the build. Build fixtures execute the
actual event registration and logout callbacks for the two routes, re-injection,
profile preservation and explicit logout. These tests make no WhatsApp call.

```sh
docker build -t rj-livia-waha-webjs:20261202 integrations/waha-webjs
```

The private-test Compose override uses this image. The base Compose pin remains
available. Existing session files are preserved; the separate business profile
was paired through the authenticated, in-memory QR in the local console. Real
Customer ingress, response acceptance and delivered ACK were observed on 02/12;
see the operational handoff for the boundaries of this evidence.

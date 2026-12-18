# GUI / UX backlog after week-1 release

1. Team chat: @ mention candidate list regression in real Electron window, keyboard/touch accessibility, long-message wrapping.
2. Analysis page: visible API errors (non-JSON and network), retry button, loading progress and cancel.
3. Upload flow: mobile keyboard-accessible file input, EXIF/Windows timestamp handling, preview and remove file.
4. Mobile layout: no horizontal overflow at 390px; tables become cards; touch targets >=44px.
5. Settings: masked API key, connection test, safer storage (no plaintext leak to git), provider/model presets.
6. Report page: readable evidence chain, warning vs alert distinction, risk forecast card when enabled.
7. Accessibility: aria labels, focus order, dt/dd semantics, dialog escape/focus trap.
8. History: report recovery after refresh, clear local data, export markdown/json.
9. Performance: avoid re-render storms in chat polling, throttle status updates, image lazy loading.
10. Regression: GUI tests + screenshot smoke for desktop and 390px mobile.

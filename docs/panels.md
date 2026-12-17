# Panel integration (experimental)
Pterodactyl and Calagopus: use a compatible Linux x86_64 runtime image containing Python 3 and the TSÁCHI Deploy script. During installation set TSACHI_ROOT to the persistent server directory and call deploy.py install with a pinned version, independently verified HTTPS artifact URL and SHA-256. Startup command: ./current/server (adjust engine arguments to the upstream documentation). Stop before updating. Keep world data outside releases/. Do not install automatically on every startup. Panel-specific egg JSON, engine assets, port settings, shutdown behavior and resource limits require validation against actual panel versions.

## Horizon-specific egg
Import `eggs/egg-nova-horizon.json` into a test nest in Pterodactyl or Calagopus. This is a manual-provisioning template, not an automated Horizon installer. Verify the selected runtime image exists and supports the engine's architecture and libraries. Upload the verified complete upstream distribution into the persistent directory, initialize using upstream instructions, supply legitimate resources, and review the EULA independently. Configure allocations, online mode and firewall. Startup detection is not configured; validate the actual startup log and stop behavior before production. JSON structure tests do not guarantee panel compatibility. The author field is a placeholder, not a contact address.


> The current scripts and templates retain legacy identifiers for compatibility. Use a new, independent deployment root and credentials; see [identity migration](IDENTITY-MIGRATION.md).
